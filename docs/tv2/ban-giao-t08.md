# Bàn giao T08 · Giao dịch, nắm giữ, danh mục mã

| Thông tin | Nội dung |
|---|---|
| Mã task | T08 · TV2 |
| Người kiểm tra | TV1 (luồng nhập giao dịch, danh mục mã, nắm giữ theo hợp đồng) |
| Trạng thái | **Chờ kiểm tra.** Máy đã chạy xanh. Chưa có PR. Chưa đẩy lên remote. |
| Nhánh | `tv2/t08-giao-dich-nam-giu` (worktree `C:\iprm-t08`) |
| Nhánh nền | `origin/main` tại `f19580e` (đã có hợp đồng T08 qua PR #8) |
| Phụ thuộc chưa thỏa | T06 (số migration `0002` trùng, xem mục 5) và T09 (engine chưa hợp nhất vào `main`, xem mục 5) |

"Chờ kiểm tra" nghĩa là TV2 làm xong và kiểm được bằng máy. TV1 chưa nghiệm thu.

## 1. Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| `backend/app/analytics/` | Engine T09 (hàm thuần, Decimal). Nhập nguyên từ `origin/tv3/t09-accounting-engine` (commit `ea4c470`). Không sửa. |
| `backend/app/services/calendar.py` | Lịch XNYS qua `exchange_calendars==4.13.3`, giờ New York, `new_york_today`. |
| `backend/app/services/transactions.py` | Logic ghi giao dịch: thứ tự kiểm tra, khóa gửi lại, ánh xạ field của 409, nắm giữ. |
| `backend/app/services/assets.py` | Tìm mã, đọc file danh mục, nạp danh mục (`upsert`). |
| `backend/app/schemas/transaction.py` | Kiểu vào và ra, giới hạn chữ số, mã lỗi từng trường. |
| `backend/app/api/v1/assets.py` | `GET /api/v1/assets`. |
| `backend/app/api/v1/transactions.py` | `GET`/`POST /portfolios/{id}/transactions`, `GET /portfolios/{id}/holdings`. |
| `backend/app/api/v1/portfolios.py` | `transaction_count` lấy số đếm thật. |
| `backend/app/db/models.py` | Bảng `assets` và `transactions`, ràng buộc theo ERD. |
| `backend/migrations/versions/0002_transactions.py` | Migration tạo hai bảng, chỉ mục, ràng buộc. |
| `backend/app/cli.py` | Lệnh `seed-assets --file`. |
| `backend/tests/fixtures/asset_catalog_t08.json` | Danh mục mã thử: AAA, BBB, DEMO, AAPL, SPY, GLD. |
| `backend/tests/test_transactions_pg.py` | 65 ca PostgreSQL, đi qua HTTP thật. |
| `backend/tests/test_transactions_unit.py` | 43 ca không cần DB (17 hàm test, nhiều ca tham số). |
| [docs/tv2/thu-api-t08.md](./thu-api-t08.md) | Kịch bản thử API bằng PowerShell, dành cho TV1. |
| [docs/tv2/erd.md](./erd.md) | Ghi cột khóa gửi lại đã có trong migration `0002`. |
| [docs/tv2/huong-dan-chay-dev.md](./huong-dan-chay-dev.md) | Thêm bước nạp danh mục mã. |
| [docs/hop-dong/openapi.yaml](../hop-dong/openapi.yaml) | Bốn thao tác T08 đánh dấu `x-status: implemented` (`listAssets`, `listTransactions`, `createTransaction`, `getHoldings`). |

## 2. Thứ tự kiểm tra khi ghi giao dịch

1. Xác thực, CSRF, quyền sở hữu danh mục (trước khi đọc body).
2. Khóa `Idempotency-Key`: khớp định dạng, băm nội dung. Gửi lại cùng nội dung thì trả kết quả cũ (201, `Idempotent-Replayed: true`). Cùng khóa khác nội dung thì 409 `idempotency_key_reused`. Yêu cầu bị từ chối không dùng khóa.
3. Schema: kiểu, chữ số thập phân, giới hạn giá trị, quy tắc theo loại giao dịch.
4. Ngày: không tương lai theo New York, không trước 2015-01-01, lệnh mua và bán phải đúng phiên XNYS.
5. Giá trị lệnh: `quantity × price` từ 0,01 đến 1.000.000.000.000 USD.
6. Khóa dòng danh mục (`FOR UPDATE`), chạy engine T09 với `sequence = last + 1`. Vi phạm thì 409 có `field`, `transaction_id`, `sequence`, `shortfall` đã chuẩn hóa.
7. Ghi bản ghi, cập nhật `last_sequence`, ghi nhật ký `transaction.created`.

Field của 409 theo loại gửi lên: rút tiền và phí thiếu tiền thì `amount`; mua thiếu tiền thì `quantity`; bán thiếu số lượng thì `quantity`; bán thiếu tiền (phí) thì `fee`.

Làm tròn: tiền làm tròn HALF_UP đúng hai chữ số một lần ở biên API. Số lượng bỏ số 0 cuối. Đơn giá tối thiểu hai chữ số.

## 3. Số liệu kiểm tra

| Lệnh | Kết quả |
|---|---|
| `pytest` với `DATABASE_URL_TEST` (PostgreSQL 17) | **492 passed**, 4 cảnh báo, 180 s |
| `pytest` không có DB | 199 passed, 293 skipped (293 = 228 T05 PG + 65 T08 PG) |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 120 ví dụ nhúng, 40 ví dụ trong `mau/`, 15 endpoint implemented. Hợp đồng và JSON mẫu khớp. |
| Ca mới: `test_mau_giao_dich_scenario_matches_the_real_app` | Chạy đúng kịch bản `mau/giao-dich.json` (9 ví dụ, có khóa gửi lại và phụ thuộc trạng thái) trên app thật. |

Kịch bản thử tay theo `thu-api-t08.md` (nắm giữ `as_of=2026-10-15`) kỳ vọng `cash = 498.00`, `DEMO` số lượng 5, `cost_basis = 502.00`, `average_cost = 100.40`. Các số này chưa có ca tự động nào khẳng định; TV1 cần đối chiếu khi chạy tay.

## 4. Sai lệch cần chủ hợp đồng xử lý

1. **Mẫu `giao-dich.json`, ví dụ "Lệnh mua thiếu tiền (field là quantity)", ghi `shortfall = "600.00"`. Số đúng là `504.00`.** Kịch bản có 1.000 nạp, mua 5 DEMO tốn 502, còn 498. Mua 10 DEMO cần 1.002, thiếu 504,00. App tính đúng 504,00. Ca kiểm tra dùng số đúng qua `MAU_SHORTFALL_DA_SUA` trong `test_transactions_pg.py`. Mẫu chưa được sửa, vì hợp đồng không thuộc phạm vi T08.
2. **Quy tắc băm nội dung cho khóa gửi lại mâu thuẫn.** Thẻ QA-C08 ghi chuỗi số so sánh theo giá trị (`"1.0"` bằng `"1"`). Hợp đồng trên `main` ghi chuỗi là chữ nguyên (`"5"` khác `"5.00"`). Code theo hợp đồng. Cần chủ hợp đồng chốt.
3. **`transaction_id` trong mẫu là UUID cố định.** Ca kiểm tra thay bằng id thật của lệnh mua trong cùng kịch bản.

## 5. Phụ thuộc và rủi ro khi hợp nhất

- **Engine T09 chưa có trên `main`.** Đã nhập từ `origin/tv3/t09-accounting-engine` (commit `ea4c470`), có ghi rõ trong message. Khi T09 hợp nhất, nên thay bằng bản chính thức, nếu khác thì chạy lại toàn bộ test.
- **Số migration `0002` trùng với T06.** Nhánh local `tv2/t06-tich-hop` (commit `a1c5f34`) cũng tạo `0002` với bảng `assets` (cột `sector` NOT NULL), `price_history`, `price_sync_runs`. Khi hợp nhất, một trong hai phải đổi số. Bảng `assets` phải gộp, vì T08 nạp danh mục qua `upsert` theo `symbol`.
- **Lịch XNYS cần `exchange_calendars==4.13.3`** (đã ghim trong `pyproject.toml` và `uv.lock`). `tzdata` có sẵn qua pandas.
- Cảnh báo `test_log_hygiene` (db outage) từng lỗi một lần trong lần chạy đầy đủ, rồi pass khi chạy lại riêng và trong suite PG. Chưa tái hiện được.

## 6. Việc chưa làm

- Chưa push nhánh, chưa mở PR, chưa merge. Theo brief, PR do người dùng mở.
- Chưa replay kịch bản `mau/` bằng HTTP thật trong toàn bộ tập thử thủ công của TV1. Ca tự động đã chạy đủ 9 ví dụ.
- Chưa có kiểm tra kiểu (`mypy`/`ruff`). `pyproject.toml` chưa cấu hình.

## 7. Cách chạy lại

```bash
cd backend
uv run --locked python -m app.cli seed-assets --file tests/fixtures/asset_catalog_t08.json
DATABASE_URL_TEST="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/iprm_test" uv run --locked pytest -q
```

Kịch bản thử tay: xem [thu-api-t08.md](./thu-api-t08.md).
