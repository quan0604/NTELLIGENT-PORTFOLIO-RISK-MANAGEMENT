# Đối chiếu trước/sau: calendar=union (D-T24-02)

Tệp máy đọc: `union-truoc-sau.json` (1.333 hàng, mỗi hàng `{endpoint, as_of, field, truoc, sau, khac}`).
Mã băm: `union-truoc-sau.sha256` (kiểu `sha256sum`).

## Hai bên đo

| Bên | Commit | Ghi chú |
|---|---|---|
| SAU | `4554157ef91daa5f55c6139708b6a513e4fa8920` | đầu nhánh `tv2/v2-tich-hop` |
| TRƯỚC | `e8cb7d45bd0f89b029590214015779ff15b7e8af` | merge PR #57, chưa có carry-forward (không có `carry_forward` trong `backend/app/services`) |

## Cách đo (lượt đầu)

- Cùng thế giới dữ liệu: fixture của `backend/tests/test_tv2_calendar_union_pg.py` (XSTC mở cả bốn ngày; HSTC và XTUS nghỉ 11-03; XYZ chỉ có close 11-02; giao dịch ngày 11-02). Tệp này có ở SAU. TRƯỚC không có tệp đó, nên bên TRƯỚC dùng cùng dòng fixture được sao sang.
- Lượt đầu: mỗi bên một PostgreSQL 17 DB riêng (`iprm_truoc`, `iprm_sau`), schema tạo bằng migration thật.
- Đồng hồ cố định (`START` trong conftest). Phiên bản báo cáo ghi cố định (xem Giới hạn).
- Endpoint đo với `as_of` 2026-11-02, 11-03, 11-04, không truyền `calendar` (mặc định): valuation, allocation (`dimension=symbol`), holdings, performance (ALL), risk (ALL). Mã HTTP cả hai bên đều 200.
- Báo cáo: kỳ tùy chọn 2026-11-02 đến 2026-11-04, xlsx và pdf, dựng bằng `process_queued`, tải qua API. Đọc ô XLSX (openpyxl) và dòng chữ PDF (pypdf).
- Quy ước JSON: `<khong_ton_tai>` nghĩa là trường không có ở bên đó; `portfolio_id` là UUID ngẫu nhiên của mỗi DB, đã chuẩn hóa thành `<uuid-ngau-nhien>` (15 hàng, không phải khác biệt hành vi).

## Đo lại ngày 2026-12-06

- SAU: `4554157ef91daa5f55c6139708b6a513e4fa8920`. Đo trên worktree có `backend/` giống hệt 4554157 (commit WIP chỉ đổi `docs/`).
- TRƯỚC: `e8cb7d45bd0f89b029590214015779ff15b7e8af`, worktree detached riêng. Đã kiểm: không có `carry_forward` trong `backend/app` của TRƯỚC.
- DB: `iprm_test` trên container `iprm-goi-dc-pg17` (PostgreSQL 17.12). Mỗi lần pytest tạo một schema riêng bằng migration tới head của cây mã đang chạy. Tệp app được import từ đúng worktree của từng bên (ghi trong `_meta.app_file` của kết quả đo).
- Đo: 15 phản hồi mỗi bên (5 endpoint × 3 ngày), tất cả HTTP 200.
- So với JSON, bằng mã: 1.186 hàng endpoint được tái tạo đủ. Không có hàng nào lệch giá trị. Số hàng `khac` khớp (213). Không có trường nào chỉ có ở một bên. Hai bên không sinh thêm trường nào JSON không có.
- Đếm hàng: 1.333 = 1.186 endpoint + 147 báo cáo. Khác biệt 271 = 213 endpoint + 58 báo cáo. Nhóm: A 42 (`calendar` 6, `primary_exchange` 6, `carry_forward` 30), B 171, C 58. Khớp với các nhóm ở dưới.

| Endpoint | 11-02 | 11-03 | 11-04 |
|---|---|---|---|
| valuation | 2 | 32 | 2 |
| allocation | 0 | 14 | 0 |
| holdings | 0 | 11 | 0 |
| performance | 2 | 25 | 20 |
| risk | 0 | 66 | 39 |

- Chưa đo lại: báo cáo XLSX và PDF (58 hàng nhóm C) và các băm `96c259bd…`, `843a614b…`, `26029f6f…`, `6665e1b0…`. Số của lượt đầu giữ nguyên, chưa xác nhận lại.

### Cách đo lại

1. Trong thư mục `backend/` của mỗi bên, sau `uv sync --locked --group dev`, tạo tệp đo tạm `tests/test_tmp_remeasure_union.py` (không commit): dòng 1 đến 141 của `tests/test_tv2_calendar_union_pg.py`, cộng thêm hàm dưới đây.
2. Đặt biến môi trường `DATABASE_URL_TEST=postgresql+psycopg://iprm:<mật khẩu>@127.0.0.1:55695/iprm_test`, `DATABASE_URL` cùng giá trị, `SECRET_KEY` tự sinh, `PYTHONUTF8=1`, và `REMEASURE_OUT=<tệp JSON đầu ra>`. Mật khẩu không ghi vào tệp nào.
3. Chạy `.venv/Scripts/python -m pytest tests/test_tmp_remeasure_union.py -q -p no:cacheprovider --basetemp=<thư mục riêng>`, mỗi bên một lần.
4. So sánh bằng mã: làm phẳng từng phản hồi thành lá `đường.dẫn`. Hàng danh sách lấy khóa theo `symbol|date|exchange`, `key`, hoặc chỉ số. `portfolio_id` chuẩn hóa thành `<uuid-ngau-nhien>`.

```python
DAYS = (D2, D3, D4)
REQUESTS = (
    ("valuation", "valuation?as_of={d}"),
    ("allocation", "allocation?dimension=symbol&as_of={d}"),
    ("holdings", "holdings?as_of={d}"),
    ("performance", "performance?period=ALL&as_of={d}"),
    ("risk", "risk?period=ALL&as_of={d}"),
)


def test_tmp_remeasure_dump(client_a, portfolio: str) -> None:
    import json, os
    from pathlib import Path

    import app as _app

    out: dict = {"_meta": {"app_file": _app.__file__}}
    for day in DAYS:
        for name, template in REQUESTS:
            response = _get(client_a, portfolio, template.format(d=day))
            try:
                body = response.json()
            except ValueError:
                body = response.text
            out[f"{name}|{day}"] = {"http": response.status_code, "body": body}
    Path(os.environ["REMEASURE_OUT"]).write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
```

## Kiểm tính tay

- NAV 11-03: 86.200.000 + ABC 100×10.100 (1.010.000) + DEF 100×1.000 (100.000) + XYZ 5×100×25.900 (12.950.000) = **100.260.000**. SAU trả `nav = 100260000`. TRƯỚC trả `null` (`missing_prices`, thiếu DEF và XYZ ngày 11-03). Đã kiểm lại 2026-12-06 bằng số đo lại.
- NAV 11-02 = 100.000.000 ở cả hai bên.
- NAV 11-04 = `null` ở cả hai bên (XYZ thiếu close 11-04, ca 2 của test). Không có giá tương lai và không điền 0.
- Tiền mặt 86.200.000 và tỷ trọng tiền mặt 85,98% (SAU) khớp tính tay.

## Số hàng khác biệt (271 trên 1.333)

| Endpoint | 11-02 | 11-03 | 11-04 |
|---|---|---|---|
| valuation | 2 | 32 | 2 |
| allocation | 0 | 14 | 0 |
| holdings | 0 | 11 | 0 |
| performance | 2 | 25 | 20 |
| risk | 0 | 66 | 39 |
| báo cáo XLSX (ô) | 30 | | |
| báo cáo PDF (dòng) | 28 | | |

Phân loại theo nguyên nhân (đếm lại bằng mã trên JSON, khớp):

| Nhóm | Số hàng | Nguyên nhân | Trong carry-forward? |
|---|---|---|---|
| A. Trường mới | 42 | `calendar`, `primary_exchange` (ở mọi ngày) và `carry_forward[...]` (30 hàng) | Có, thuộc API calendar=union (5a5856d, 0db6045). Không đổi giá trị. |
| B. Giá trị endpoint | 171 | Xem bảng chi tiết bên dưới | Có |
| C. Báo cáo | 58 | Xem mục "Báo cáo" | Một phần; phần còn lại ghi riêng |

Nhóm B, chi tiết (không có khác biệt nào ở 11-02; số đã đo lại):
- **valuation 11-03** (20 giá trị): NAV `null` → 100.260.000; `data_status` `missing_prices` → `ok`; `missing_prices` bỏ DEF và XYZ; DEF/XYZ có price, price_date, market_value, unrealized; `positions_value` và các `unrealized_*` từ `null` thành số.
- **allocation 11-03** (14): NAV, items ABC/DEF/XYZ, tỷ trọng, `cash.weight`, `missing_prices_total` 2 → 0.
- **holdings 11-03** (11): `market_value_base` và `unrealized_*` của DEF và XYZ; `data_status`.
- **performance 11-03 và 11-04** (21): chuỗi NAV có thêm 11-03 (100.260.000, daily_return 0,26); `twr` 11-03 từ `null` thành 0,26; `twr.observations` 11-04 từ 0 thành 1; `missing_prices`.
- **risk 11-03 và 11-04** (105): tỷ trọng và tập trung (tiền mặt 85,98; XYZ là vị thế lớn nhất 12,92%); ma trận tương quan (số quan sát); `metrics` (Sharpe, biến động có thêm 1 quan sát; mức sụt giảm tối đa từ `no_data` thành `ok` 0,00 ở 11-04).

Mọi khác biệt B đều xuất phát từ việc DEF và XYZ có giá ngày 11-03 nhờ carry-forward, hoặc từ chuỗi NAV có thêm 11-03. Không có khác biệt B ngày 11-02.

## Báo cáo (58 hàng)

Phần này là số của lượt đầu, chưa đo lại (xem "Chưa đo lại" ở trên).

So sánh theo tọa độ ô bị lệch vì có dòng mới. So sánh theo nhãn (cột A cho giá trị ở cột B) cho kết quả sau:

- **Ngoài carry-forward, ghi riêng (C1):** nhãn "Tiền mặt (VND)" đổi thành "Tiền mặt quy đổi (VND)" và có thêm dòng "Số dư tiền mặt (VND)". Giá trị 86.200.000 không đổi. Nguồn: e514230 (báo cáo dùng tổng tiền mặt quy đổi). PDF có cùng thay đổi.
- **Ngoài carry-forward, ghi riêng (C2):** sheet "Giao dịch trong kỳ" có thêm cột H "Thuế" (giá trị 0 ở mọi dòng). PDF có thêm cột "Thuế" (0). Nguồn: 2ef4743 (thêm cột thuế giao dịch).
- **Dịch dòng (C3):** do C1 và C2, các dòng "Hiệu suất" và "Rủi ro" lùi 1 đến 2 dòng, nên khác biệt theo ô phần lớn là dịch dòng. Sau khi khớp theo nhãn, không có giá trị nào khác ngoài C1, C2 và C4.
- **Trong carry-forward (C4):** "Mức sụt giảm tối đa" từ "chưa đủ dữ liệu" thành 0 (cùng cơ chế với risk ALL 11-04 ở endpoint). Chuỗi NAV có thêm 11-03 nên có đủ quan sát.
- **Không đổi theo nhãn:** NAV cuối kỳ "chưa đủ dữ liệu" (đúng ca 2), giá trị vị thế "chưa đủ dữ liệu", TWR "chưa đủ dữ liệu", dòng tiền ròng 100.000.000, lãi/lỗ đã thực hiện 0.
- Mã băm tệp báo cáo khác nhau: XLSX `96c259bd…` (TRƯỚC) và `843a614b…` (SAU); PDF `26029f6f…` và `6665e1b0…`. Không tách thêm phần băm byte.

## Khác biệt ngoài carry-forward (ghi riêng, không gộp vào nhóm B)

1. **Tiền mặt quy đổi** (C1, e514230): đổi nhãn và thêm dòng trong báo cáo. Giá trị không đổi.
2. **Cột thuế** (C2, 2ef4743): thêm cột trong báo cáo XLSX và PDF. Giá trị 0.
3. **Mốc kỳ báo cáo** (2ef4743, tham số `since`): không tách riêng bằng lần chạy thứ ba. Endpoint không truyền `since` nên endpoint không chịu ảnh hưởng. Với báo cáo, mức sụt giảm tối đa (C4) khớp với risk ALL 11-04 của endpoint, nên tôi quy cho carry-forward. Đây là điểm chưa tách hết.

Không tìm thấy khác biệt do mốc kỳ báo cáo hay do cột thuế ảnh hưởng đến giá trị endpoint.

## Giới hạn

- PDF chỉ so sánh chữ trích bằng pypdf theo dòng; không so bố cục và hình.
- Phiên bản báo cáo: lượt đầu ghi cố định chuỗi `medir-fixed` ở cả hai bên. Chuỗi này không có trong repo (grep `backend/` và `docs/` không thấy). Phiên bản thật của app là `API_VERSION` (`backend/app/cli.py`). Vì vậy hàng báo cáo không đo được phiên bản thật.
- Tệp đo tạm không commit. Ai muốn đo lại làm theo mục "Cách đo lại".
- Chỉ đo một danh mục và một kỳ (2026-11-02 đến 2026-11-04). Không đo `calendar=primary` và không đo ca ngoài bộ test.
- Đo trên dữ liệu mô phỏng.
