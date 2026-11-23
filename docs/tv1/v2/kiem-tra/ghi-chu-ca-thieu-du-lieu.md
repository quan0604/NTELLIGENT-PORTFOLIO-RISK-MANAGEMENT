# Ca thiếu dữ liệu T22-MD-01 · đối chiếu wireframe

**Mục đích.** Chứng minh quy ước “—” (chưa có số liệu) khác `0` (giá trị thật), nhãn “Dữ liệu mô phỏng” và
`as_of` được mô tả nhất quán giữa hợp đồng API, ma trận trường và wireframe.

**Đầu vào.** `ca-thieu-du-lieu-risk.json` (trường `input`) — trích từ bộ ví dụ hợp đồng v1
`docs/hop-dong/mau/rui-ro.json`, ca *“Thiếu một giá làm data_status là missing_prices”*.
Ví dụ JSON v2 của T23 **chưa bàn giao**, nên ca này tạm dùng bản v1 tương đương; khi T23 giao sẽ thay `input`
bằng ví dụ v2 cùng tình huống, giữ nguyên `expected_ui`.

**Trạng thái mong đợi trên wireframe SCR-V2-05 (Rủi ro).**

| Ô | Dữ liệu API | Hiển thị |
| --- | --- | --- |
| MDD | `value=null`, `status=missing_prices`, `reason=missing_prices` | **“—”** + “Thiếu giá đóng cửa để tính kết quả” |
| Volatility | `16.29`, `status=ok`, `observations=20` | `16,29%`, phụ chú 20 quan sát |
| Tỷ trọng tiền mặt | `0.00`, `status=ok` | `0,00%` — **không** phải “—” |
| Banner thiếu giá | `missing_prices[{symbol:AAA,date:2026-11-02}]`, total 1 | “Thiếu giá đóng cửa tại 1 cặp mã và phiên”, mở rộng thấy `AAA · 2026-11-02` |
| Ngày chốt | `as_of=2026-11-12` | Ghi cạnh mọi số liệu |
| Nhãn mô phỏng | `is_simulated=true` | Chip **“Dữ liệu mô phỏng”** |
| Nguồn giá | `price_source=fixture` | “Bộ dữ liệu mẫu” |

**Ánh xạ ma trận trường.** `MT-05-03` (MDD), `MT-05-01` (Volatility), `MT-05-04` (tập trung vốn),
`MT-03-19` (danh sách thiếu giá), `MT-04-15` (nhãn mô phỏng).

## Cách chạy (checker đọc đúng tệp trong lệnh)

```powershell
python docs/tv1/v2/kiem-tra/check_t22.py
python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-thieu-du-lieu-risk.json
python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-sai-mau.json   # phải FAIL
```

- `--case-file` đọc JSON tại đúng đường dẫn được chỉ định, **kể cả tệp ngoài checkout** (đường dẫn tuyệt đối);
  chạy cùng một fixture trong và ngoài repo phải cho cùng kết quả `exit 0`.
- Chạy với `ca-sai-mau.json` (null nhưng `status=ok`, `missing_prices_total` sai) phải thoát **1** và nêu đúng
  bốn lỗi; dùng làm chứng minh checker không “pass rỗng”.
- Chạy với `ca-sai-thieu-reason.json` (`cash_weight=null`, `status=missing_prices`, **thiếu reason**) phải
  thoát **1**: null luôn cần trạng thái thiếu dữ liệu **và** reason có nội dung.
- **Ca Holdings đúng (thiếu FX, tổng null):** `--case-file docs/tv1/v2/kiem-tra/ca-v2-holdings-thieu-fx-dung.json`
  — checker kiểm `cash` chuỗi Decimal, `cash_by_currency[]`, `amount_base`/`fx_rate` null đi cùng
  `data_status=missing_fx` và `missing_fx[]`, và **`cash_total_base=null`** khi thiếu FX.
- **Ca số dư thực bằng 0:** `--case-file docs/tv1/v2/kiem-tra/ca-v2-holdings-so-du-0.json` — `cash_total_base="0.00"`
  với `data_status=ok` phải PASS (0 là số thật, hiển thị `0,00`).
- **Ca sai tổng:** `--case-file docs/tv1/v2/kiem-tra/ca-v2-holdings-thieu-fx-sai-tong.json` (thiếu FX nhưng tổng
  `0.00`) phải thoát **1** — trái quyết định DO TV2 (tổng phải “—”).
- **Ca sai cấu trúc:** `--case-file docs/tv1/v2/kiem-tra/ca-sai-holdings.json` (amount_base null nhưng
  `missing_fx=[]`) phải thoát **1**.
- T23 **chưa có ví dụ thiếu dữ liệu cho Risk**; ca Risk v1 vẫn là kiểm tham chiếu cho tới khi TV2 bổ sung.
- Khi có ví dụ T23: trỏ `--case-file` vào tệp T23 tương ứng (ví dụ `docs/hop-dong/mau/rui-ro.json` của bản
  2.0.0) và giữ nguyên `--expected` tinh thần của `expected_ui`.

**Cách tái hiện với API (khi có stack v2).**

```powershell
curl.exe -sk "https://localhost:8444/api/v1/portfolios/<id>/risk?period=1M&as_of=2026-11-12" -o risk.json
python docs/tv1/v2/kiem-tra/check_t22.py --case-file risk.json
```


## Ca v2 lấy từ T23-IMP-3 (`afa70aa`)

```powershell
python docs/tv1/v2/kiem-tra/check_holdings_openapi.py --openapi <openapi.yaml> `
  --example docs/tv1/v2/kiem-tra/ca-v2-holdings-thieu-fx-dung.json
python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-v2-holdings-thieu-fx-dung.json
python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-v2-risk-thieu-du-lieu.json
```

- `ca-v2-holdings-thieu-fx-dung.json` và `ca-v2-risk-thieu-du-lieu.json` giữ **nguyên response** của T23-IMP-3.
- `ca-v2-holdings-thieu-fx-sai-tong.json` (tổng `0.00` khi thiếu FX) là ca hồi quy phải **FAIL**.
- `check_holdings_openapi.py` kiểm response theo schema OpenAPI cùng SHA (không cần thư viện YAML).
