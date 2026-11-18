# Bàn giao T08 · Giao dịch, nắm giữ, danh mục mã

| Thông tin | Nội dung |
|---|---|
| Mã task | T08 · TV2 |
| Người kiểm tra | TV1 (luồng nhập giao dịch, danh mục mã, nắm giữ theo hợp đồng) |
| Trạng thái | **Chờ kiểm tra.** Đã xử lý QA vòng 1 (QA-T01 đến QA-T07, mục 8) và phát hiện F01 đối chiếu OpenAPI runtime (QA-F01, mục 8). Máy đã chạy xanh. Chưa có PR. Chưa đẩy lên remote. |
| Nhánh | `tv2/t08-giao-dich-nam-giu` (worktree `C:\iprm-t08`) |
| Nhánh nền | `origin/main` tại `f19580e` (hợp đồng T08 đã vào qua PR #8) |
| Engine T09 | Đã hợp nhất vào nhánh bằng merge commit từ `origin/tv3/t09-accounting-engine` tại `46cc73a`. Xem mục 5. |

"Chờ kiểm tra" nghĩa là TV2 làm xong và kiểm được bằng máy. TV1 chưa nghiệm thu.

## 1. Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| `backend/app/analytics/` | Engine T09 (hàm thuần, Decimal). Giữ đúng bản của `tv3/t09-accounting-engine` tại `46cc73a`. Không sửa tay. |
| `backend/app/services/calendar.py` | Lịch XNYS qua `exchange_calendars==4.13.3`, cache theo đồng hồ tiêm vào, dựng lại đúng một lần khi vượt biên. |
| `backend/app/services/transactions.py` | Logic ghi giao dịch: thứ tự kiểm tra, khóa gửi lại, ánh xạ field của 409, nắm giữ. |
| `backend/app/services/assets.py` | Tìm mã, đọc file danh mục, nạp danh mục (`upsert`). |
| `backend/app/schemas/transaction.py` | Kiểu vào và ra, giới hạn chữ số, kiểm định ngày và số bằng chữ số ASCII. |
| `backend/app/api/v1/assets.py` | `GET /api/v1/assets`. |
| `backend/app/api/v1/transactions.py` | `GET`/`POST /portfolios/{id}/transactions`, `GET /portfolios/{id}/holdings`. `offset` tối đa 100000000. |
| `backend/app/api/v1/portfolios.py` | `transaction_count` lấy số đếm thật. |
| `backend/app/db/models.py` | Bảng `assets` và `transactions`, ràng buộc theo ERD. |
| `backend/migrations/versions/0002_transactions.py` | Migration tạo hai bảng, chỉ mục, ràng buộc. Thuộc T08. |
| `backend/app/cli.py` | Lệnh `seed-assets --file`. |
| `backend/tests/data/asset_catalog_t08.json` | Danh mục mã thử: AAA, BBB, DEMO, AAPL, SPY, GLD. |
| `backend/tests/test_transactions_pg.py` | 67 ca PostgreSQL, đi qua HTTP thật. |
| `backend/tests/test_transactions_unit.py` | 64 ca không cần DB. |
| [docs/tv2/thu-api-t08.md](./thu-api-t08.md) | Kịch bản thử API bằng PowerShell, dành cho TV1. |
| [docs/tv2/erd.md](./erd.md) | Ghi cột khóa gửi lại đã có trong migration `0002`. |
| [docs/tv2/huong-dan-chay-dev.md](./huong-dan-chay-dev.md) | Thêm bước nạp danh mục mã. |
| [docs/hop-dong/openapi.yaml](../hop-dong/openapi.yaml) | Bốn thao tác T08 đánh dấu `x-status: implemented`. Thêm 422 cho `listAssets` và `listTransactions`. Sửa ví dụ mua thiếu tiền thành 504.00. |

## 2. Thứ tự kiểm tra khi ghi giao dịch

1. Xác thực, CSRF, quyền sở hữu danh mục (trước khi đọc body).
2. Khóa `Idempotency-Key`: khớp định dạng, băm nội dung. Gửi lại cùng nội dung thì trả kết quả cũ (201, `Idempotent-Replayed: true`). Cùng khóa khác nội dung thì 409 `idempotency_key_reused`. Yêu cầu bị từ chối không dùng khóa.
3. Schema: kiểu, chữ số thập phân, giới hạn giá trị, quy tắc theo loại giao dịch. Ngày `trade_date` và `as_of` phải đúng `YYYY-MM-DD` bằng chữ số ASCII trước khi parse.
4. Ngày: không tương lai theo New York, không trước 2015-01-01. Lệnh mua và bán phải đúng phiên XNYS. Ngày ngoài phạm vi lịch thì 422 `out_of_range`.
5. Giá trị lệnh: `quantity × price` từ 0,01 đến 1.000.000.000.000 USD.
6. Khóa dòng danh mục (`FOR UPDATE`), chạy engine T09 với `sequence = last + 1`. Vi phạm thì 409 có `field`, `transaction_id`, `sequence`, `shortfall` đã chuẩn hóa.
7. Ghi bản ghi, cập nhật `last_sequence`, ghi nhật ký `transaction.created`.

Field của 409 theo loại gửi lên: rút tiền và phí thiếu tiền thì `amount`; mua thiếu tiền thì `quantity`; bán thiếu số lượng thì `quantity`; bán thiếu tiền (phí) thì `fee`.

Làm tròn: tiền làm tròn HALF_UP đúng hai chữ số một lần ở biên API. Số lượng bỏ số 0 cuối. Đơn giá tối thiểu hai chữ số.

Lịch: `services/calendar.py` dựng lịch từ 2015-01-01 đến ngày New York hiện tại theo đồng hồ tiêm vào, cộng 365 ngày. Lịch được cache. Khi ngày yêu cầu vượt biên của cache, lịch được dựng lại đúng một lần. Nếu vẫn vượt, service trả 422 `out_of_range`, không để `DateOutOfBounds` lọt ra thành 500. Trước phiên đầu của lịch (2015-01-02), mọi ngày được tính là không phải phiên (ví dụ 2015-01-01 là ngày lễ).

## 3. Số liệu kiểm tra

| Lệnh | Kết quả |
|---|---|
| `pytest` với `DATABASE_URL_TEST` (PostgreSQL 17) | **528 passed**, 20 cảnh báo, 174,8 s |
| `pytest` không có DB | **233 passed, 295 skipped**, 52,7 s |
| Ba file T08 và T09 (`test_transactions_pg.py`, `test_transactions_unit.py`, `test_accounting_engine.py`) | 155 ca thu thập: 67 PG, 64 không DB, 24 engine |
| `docs/hop-dong/kiem_tra_mau.py` | 24 thao tác, 122 ví dụ nhúng, 40 ví dụ trong `mau/`, **15 implemented**, 9 còn lại là `planned` (24 − 15). |
| Ca `test_mau_giao_dich_scenario_matches_the_real_app` | Chạy đúng kịch bản `mau/giao-dich.json` (9 ví dụ, có khóa gửi lại và phụ thuộc trạng thái) trên app thật. Pass. |
| `tests/test_log_hygiene.py` (PostgreSQL), 10 lần chạy | 9 lần pass. Một lần fail trong đợt đầu (5 lần, 4 pass, 1 fail, không lưu được tên ca fail). Đợt sau 5 lần đều pass. Không tái hiện được, chưa sửa. |

Kịch bản thử tay theo `thu-api-t08.md` (nắm giữ `as_of=2026-10-15`) kỳ vọng `cash = 498.00`, `DEMO` số lượng 5, `cost_basis = 502.00`, `average_cost = 100.40`. Các số này chưa có ca tự động nào khẳng định; TV1 cần đối chiếu khi chạy tay.

## 4. Sai lệch và điểm cần chủ hợp đồng

1. **Đã sửa (QA-T06).** Ví dụ "Lệnh mua thiếu tiền (field là quantity)" trong `mau/giao-dich.json` và `openapi.yaml` trước đây ghi `shortfall = 600.00`. Số đúng là `504.00`: nạp 1.000, mua 5 DEMO tốn 502, còn 498. Mua 10 DEMO cần 1.002, thiếu 504. Đã sửa cả hai, và mô tả ở mục `shortfall` của hợp đồng. Ca kiểm tra dùng đúng số trong mẫu, không còn cơ chế ghi đè.
2. **Quy tắc băm nội dung cho khóa gửi lại.** Thẻ QA-C08 ghi chuỗi số so sánh theo giá trị (`"1.0"` bằng `"1"`). Hợp đồng ghi chuỗi giữ nguyên (`"5"` khác `"5.00"`). Code theo hợp đồng. Cần chủ hợp đồng chốt nếu thẻ QA-C08 vẫn là yêu cầu chính thức.
3. **`transaction_id` trong mẫu là UUID cố định.** Ca kiểm tra thay bằng id thật của lệnh mua trong cùng kịch bản.

## 5. Engine T09 và phụ thuộc

- Engine T09 đã hợp nhất vào nhánh bằng merge commit từ `origin/tv3/t09-accounting-engine` tại `46cc73a` (không squash). Xung đột trong `backend/app/analytics/*` và `backend/tests/test_accounting_engine.py` được giải bằng bản của nhánh T09. `git diff origin/tv3/t09-accounting-engine -- backend/app/analytics backend/tests/fixtures docs/tv3` rỗng. Danh mục mã thử của T08 nằm ở `backend/tests/data/asset_catalog_t08.json`, ngoài thư mục fixture của TV3.
- Bộ test engine của T09 (`tests/test_accounting_engine.py`): 24 passed.
- Lịch XNYS cần `exchange_calendars==4.13.3` (đã ghim trong `pyproject.toml` và `uv.lock`). `tzdata` có sẵn qua pandas.
- Migration `0002` thuộc T08. Việc đánh số lại các migration của nhánh khác thuộc T11, không thuộc T08.

## 6. Việc chưa làm

- Chưa push nhánh, chưa mở PR, chưa merge. Theo brief, PR do người dùng mở.
- Kịch bản `mau/` đã có ca tự động chạy HTTP thật. TV1 vẫn cần chạy tay `thu-api-t08.md` để nghiệm thu.
- Chưa có kiểm tra kiểu (`mypy`/`ruff`). `pyproject.toml` chưa cấu hình.

## 7. Khóa gửi lại: so khớp theo chuỗi giữ nguyên

Nội dung yêu cầu được băm theo JSON chuẩn hóa, và các giá trị số giữ nguyên dạng chuỗi như client gửi. Vì vậy `"3"` khác `"3.0"` và `"5"` khác `"5.00"`, đúng hợp đồng. Không đổi mã cho việc này.

## 8. Lỗi QA vòng 1 và cách xử lý

| Mã | Lỗi | Cách xử lý | Kiểm chứng |
|---|---|---|---|
| QA-T01 | Nhánh chưa có engine T09 thật (chỉ có bản nhập sớm). | Merge `origin/tv3/t09-accounting-engine` (`46cc73a`) bằng merge commit. Giữ bản T09 cho `analytics/*` và `test_accounting_engine.py`. | Diff rỗng với T09 trên `analytics`, `docs/tv3`. Chỉ còn fixture riêng của T08. 24 ca engine pass. |
| QA-T02 | `\d` khớp chữ số Unicode, `Decimal` nhận chữ số Unicode. `date.fromisoformat` nhận `20261014` và `2026-W42-3`. | Dùng `[0-9]` với `re.ASCII` cho mọi regex số. `trade_date` và `as_of` kiểm `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` trước khi parse. | Ca mới trong `test_transactions_unit.py`: chuỗi không đúng định dạng, chữ số Unicode, khóa gửi lại toàn chữ rộng. |
| QA-T03 | `offset` không có trần. | `offset` tối đa `100000000`. Vượt thì 422 `validation_error`, `out_of_range`, field `offset`. Đã cập nhật `maximum` trong hợp đồng. | Ca `test_offset_upper_bound_is_100000000` với `10**20`, `10**8 + 1` (422) và `10**8` (200). |
| QA-T04 | Lịch dựng theo đồng hồ thật lúc import. `DateOutOfBounds` có thể thành 500. | Lịch dựng từ 2015-01-01 đến ngày New York theo đồng hồ tiêm vào cộng 365 ngày, cache, dựng lại đúng một lần khi vượt biên. Vẫn vượt thì 422 `out_of_range`. | Ca `test_calendar_rebuilds_when_clock_moves_forward...` (đồng hồ 2026-10-20 rồi 2028-03-01). Ca `test_buy_on_leap_day_after_clock_moves_forward` (mua 2028-02-29 cho 201). Ca `test_calendar_never_leaks_date_out_of_bounds`. |
| QA-T05 | `listAssets` và `listTransactions` thiếu 422 `ValidationError`. | Thêm 422 vào hai thao tác. Quét các route T08: `enforce_allowed_origin` trả 403 với mã `csrf_failed`, đã nằm trong `CsrfFailed`. Không còn mã HTTP nào chưa khai báo. | `kiem_tra_mau.py` pass. |
| QA-T06 | Số ví dụ mua thiếu tiền ghi 600.00, số đúng 504.00. | Sửa `mau/giao-dich.json`, ví dụ `insufficient_cash_buy` và mô tả `shortfall` trong `openapi.yaml`. Xóa cơ chế ghi đè trong test. Rà các ví dụ khác: rút tiền thiếu 2.00, nạp thứ Bảy 500 ở sequence 3 đều nhất quán. | Ca `test_mau_giao_dich_scenario_matches_the_real_app` pass với số trong mẫu. |
| QA-T07 | Cần ghi rõ quy tắc so khớp khóa gửi lại. | Không đổi mã. Xem mục 7. | Ghi trong tài liệu này. |
| QA-F01 | `/openapi.json` của app không khớp `openapi.yaml` ở bốn thao tác T08: `info.version` là `0.1.0` (hợp đồng `0.1.0-t02`), không khai báo 401, 403, 404, 409 và `422` trả `HTTPValidationError` thay vì `Error`, operationId tự sinh. | `info.version` lấy từ `API_VERSION`. Bốn thao tác có `operation_id` đúng hợp đồng và khai báo đúng mã. Schema `Error` và `ErrorDetail` (`app/schemas/errors.py`) đứng trong components. `shortfall` viết lại pattern không dùng lookahead, cùng ngôn ngữ. Hợp đồng không đổi. | `tests/test_openapi_runtime_t08.py`: 89 ca không cần DB, đối chiếu `/openapi.json` với `openapi.yaml`, gồm ca bỏ qua, hợp lệ và null cho từng trường tùy chọn của `Error` và `ErrorDetail`. 9 ca PostgreSQL gửi yêu cầu thật và đối chiếu thân phản hồi với `/openapi.json`. Trên commit nền 97 trên 98 ca đỏ. Ca còn lại chỉ đọc hợp đồng nên xanh. |

## 9. Cách chạy lại

```bash
cd backend
uv run --locked python -m app.cli seed-assets --file tests/data/asset_catalog_t08.json
DATABASE_URL_TEST="postgresql+psycopg://iprm:<mật-khẩu-dev>@127.0.0.1:5433/iprm_test" uv run --locked pytest -q
```

Kịch bản thử tay: xem [thu-api-t08.md](./thu-api-t08.md).

## 10. Trạng thái, phụ thuộc và SHA kiểm T07

Mục này chốt trạng thái khi bàn giao lần hai. Nguồn từng ý được ghi ngay trong câu.

**Phụ thuộc đã xác nhận**

- T05 (xác thực và danh mục): đã trên `main`.
- T09 (engine kế toán): TV2 nghiệm thu tại `21705bc` và đã bình luận trên PR `quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT#1`. Lượt bình luận này do người bàn giao báo, chưa được đối chiếu lại trên GitHub trong phiên ghép.
- Lớp lưu trữ giá T06: đã tích hợp trên nhánh T11. Phiên khác đã QA phần này.
- Adapter TwelveData của TV3 tại `44939be`: đã QA riêng và đạt. Đã gộp vào nhánh T11 bằng merge commit. Xung đột duy nhất ở `backend/app/market_data/catalog.py` được giải bằng bản của TV3.

**Phần còn chờ**

- TV1 thẩm định bộ nhập CSV của T06 do TV3 làm.
- Hợp nhất PR `quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT#1` (T03).
- Hợp nhất PR của T09 và T12 của TV3.
- Nghiệm thu T08 chính thức của TV1.

**Bằng chứng**

- Kết quả của TV1: 205 ca đạt. SHA mà TV1 đã chạy: chưa xác minh trong phiên ghép này. Chưa đối chiếu được ca nào tương ứng với phần mã T08 không đổi giữa SHA đó và SHA bàn giao, vì thiếu SHA của TV1. Cần TV1 cung cấp SHA để hoàn thành đối chiếu.
- Kết quả của TV2 trên SHA bàn giao: xem mục 9 và `docs/tv2/ban-giao-tv1/README.md`. Bộ test được chạy trên nhánh T11, nhánh này chứa mã T08 nguyên vẹn.

**SHA dùng để kiểm T07**

- SHA đã kiểm của `tv2/t11-api-phan-tich`: `71194b3`. Bộ test đầy đủ (không DB: 467 passed, 478 skipped; có PostgreSQL: 945 passed) và `kiem_tra_mau.py` đã chạy trên SHA này. Gói chạy lại từ bản sao sạch nằm ở `docs/tv2/ban-giao-tv1/README.md`.
- Commit đóng dấu SHA và các commit sau nó chỉ đổi `docs/`. Kiểm bằng `git diff --stat 71194b3 HEAD`, không có tệp nào ngoài `docs/` trong kết quả.
