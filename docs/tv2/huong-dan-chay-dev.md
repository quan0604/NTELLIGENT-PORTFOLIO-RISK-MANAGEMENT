# Hướng dẫn chạy môi trường phát triển (T02, cập nhật T05)

Dành cho cả nhóm. Từ T05, API cần PostgreSQL và hai biến `SECRET_KEY`, `DATABASE_URL` trong `backend/.env`. Endpoint `GET /api/v1/health` vẫn chạy không cần cấu hình nào.

Thử API từng bước với hai tài khoản: xem [thu-api-t05.md](./thu-api-t05.md).

## 1. Yêu cầu

Node.js 22.12+ (dòng 22) hoặc 24, npm, Python 3.12+, uv. Docker cần khi chạy PostgreSQL ở mục 4.

## 2. Chạy backend và frontend

Theo [README](../../README.md), mở hai terminal từ thư mục dự án.

```powershell
cd backend
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Vite chạy cổng 5173 và chuyển `/api` sang `http://127.0.0.1:8000`. Khi backend sẵn sàng và chưa có phiên đăng nhập, mở `http://127.0.0.1:5173` sẽ thấy trang đăng nhập; giao diện không có chỉ báo kết nối API riêng.

Xác nhận backend độc lập:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Kết quả đúng là `status : ok`.

> Đường dẫn của dự án có ký tự `&`. Nếu `npm` trong thư mục này báo lỗi lạ, chạy npm từ một đường dẫn không có `&` (ví dụ một junction trỏ vào thư mục dự án).

## 3. Migration

Migration `0001` đến `0005` tạo 10 bảng: `users`, `sessions`, `risk_profiles`, `portfolios`, `audit_logs`, `assets`, `transactions`, `price_history`, `price_sync_runs`, `login_attempts`; head là `0005_login_attempts`. Chạy từ thư mục `backend/`:

```powershell
cd backend
uv run --locked alembic upgrade head
```

`downgrade base` đưa schema về trạng thái chưa có migration nào, tức xóa cả 10 bảng ở trên (cẩn thận khi dữ liệu thật):

```powershell
uv run --locked alembic downgrade base
```

Xem phiên bản hiện tại:

```powershell
uv run --locked alembic current
```

## 4. PostgreSQL cho phát triển

Tệp [compose.dev.yaml](../../compose.dev.yaml) khai báo một dịch vụ PostgreSQL 17, chỉ mở trên `127.0.0.1`.

```powershell
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps
```

**Cổng.** Mặc định cổng là 5432. Nếu máy đã có dịch vụ khác dùng 5432, đặt `IPRM_PG_PORT` trước khi chạy compose:

```powershell
$env:IPRM_PG_PORT = "5433"
docker compose -f compose.dev.yaml up -d
```

Khi đó `DATABASE_URL` trong `backend/.env` phải dùng cùng cổng.

**Cấu hình.** Sao chép [backend/.env.example](../../backend/.env.example) thành `backend/.env`, rồi đặt:

- `SECRET_KEY`: chuỗi dài bất kỳ. Tạo nhanh: `uv run --locked python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `DATABASE_URL`: ví dụ `postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm`.
- `COOKIE_SECURE=false` khi chạy trên `http://127.0.0.1`.
- `TWELVE_DATA_API_KEY` (tùy chọn): khóa Twelve Data, chỉ đọc từ phía server. Để trống thì `POST /api/v1/admin/price-sync` trả 503 `price_provider_not_configured`, còn mọi chức năng khác vẫn chạy. Khởi động không yêu cầu khóa này. Không đưa khóa thật vào tài liệu, log hay commit.

File `backend/.env` không được commit. Không đưa `SECRET_KEY` thật vào tài liệu, log hay commit.

**Cơ sở dữ liệu kiểm thử.** Tạo một lần:

```powershell
docker compose -f compose.dev.yaml exec postgres createdb -U iprm iprm_test
```

**Tạo quản trị viên.** Mật khẩu đọc từ biến `ADMIN_PASSWORD`, hoặc nhắc nhập nếu không đặt. Không có mật khẩu mặc định:

```powershell
cd backend
uv run --locked python -m app.cli create-admin --email quan.tri@example.com
```

Lệnh từ chối email đã tồn tại và mật khẩu không đạt chính sách (tối thiểu 10 ký tự, tối đa 128, không trùng email).

**Nạp danh mục mã demo (DEV-SEED-01).** Dùng [catalog demo](../../backend/app/market_data/data/asset_catalog.json) cho luồng nạp giá bên dưới. Đây là tệp mà [demo-seed.ps1](../../deploy/demo-seed.ps1) và [demo-seed.sh](../../deploy/demo-seed.sh) cùng nạp, gồm bốn mã AAPL, MSFT, SPY và GLD. Chạy lại lệnh giữ nguyên các mã đã nạp.

```powershell
cd backend
uv run --locked python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json
```

[Test catalog T08](../../backend/tests/data/asset_catalog_t08.json) dành cho ca kiểm thử T08. Tệp đó có sáu mã AAA, BBB, DEMO, AAPL, SPY và GLD. Dùng tệp này khi ca kiểm gọi đích danh fixture T08. CSV demo có năm phiên giá MSFT nên cần catalog demo. Trên hai cơ sở PostgreSQL 17 sạch, catalog demo nạp đủ 20 dòng (thoát 0). Dùng riêng catalog T08 với CSV này thì CLI trả AmbiguousSymbolError (thoát 3) và không ghi dòng giá.

**Nạp giá mẫu (T06, dùng để thử T11).** Tệp CSV trong `app/market_data/data/` chứa giá mô phỏng. Từ thư mục `backend`, sau khi nạp catalog demo, chạy:

```powershell
$env:PYTHONUTF8 = "1"
uv run --locked python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated
```

Kết quả đúng: `status=success inserted=20 updated=0 unchanged=0 rejected_lines=0 missing=0`. Chạy lại thì `inserted=0 unchanged=20`. `PYTHONUTF8` tránh lỗi mã hóa khi console Windows không dùng UTF-8. Kịch bản thử API định giá, hiệu suất và phân bổ: xem [thu-api-t11.md](./thu-api-t11.md).

> **Đã kiểm chứng (2026-11-16).** Chạy trên WSL Ubuntu với Docker Compose v2.40.3 và image `postgres:17`. Cổng 5433 dùng cho dự án vì 5432 đang có container khác.

## 5. Kiểm thử

Chạy kiểm thử không cần PostgreSQL. Các kiểm thử cần DB tự bỏ qua với lý do rõ ràng:

```powershell
cd backend
uv run --locked pytest
```

Chạy đầy đủ, kể cả kiểm thử PostgreSQL. Cần `DATABASE_URL_TEST` trỏ tới cơ sở `iprm_test`. Mỗi kiểm thử tự tạo schema riêng và xóa sau khi chạy xong:

```powershell
cd backend
$env:DATABASE_URL_TEST = "postgresql+psycopg://iprm:iprm_dev_password@127.0.0.1:5433/iprm_test"
uv run --locked pytest
```

Thêm `-m postgres` chỉ để chạy các ca đánh dấu PostgreSQL.

Kiểm tra hợp đồng API và JSON mẫu:

```powershell
cd backend
$env:PYTHONUTF8 = "1"
uv run --locked python ../docs/hop-dong/kiem_tra_mau.py
```

Lệnh kiểm tra:

1. `openapi.yaml` hợp lệ theo OpenAPI 3.1.
2. Mọi ví dụ nhúng và mọi file trong `docs/hop-dong/mau/` khớp schema.
3. `dashboard-mau.json` chỉ dùng trường có trong schema `Valuation`.
4. Endpoint đánh dấu `x-status: implemented` khớp đúng route đang chạy.

Chạy lại lệnh này sau mỗi lần sửa hợp đồng hoặc thêm endpoint thật.

## 6. Dữ liệu mẫu cho TV1

Dựng giao diện trước khi API thật sẵn sàng bằng các tệp trong [docs/hop-dong/mau/](../hop-dong/mau/):

| Tệp | Nội dung |
|---|---|
| `tai-khoan.json` | Đăng ký, đăng nhập, `/auth/me`, đăng xuất. Có lỗi nhập liệu, sai thông tin, khóa tạm, chưa đăng nhập, hết phiên, thiếu CSRF. |
| `ho-so-rui-ro.json` | Chưa thiết lập, lưu thành công, lỗi nhập liệu, đọc lại. |
| `danh-muc.json` | Danh sách rỗng, tạo, trùng tên, thiếu tên, chi tiết, đổi tên, và danh mục của người khác trả `404`. |

Mỗi ví dụ có `operationId`, mã HTTP, thân yêu cầu và thân phản hồi. Thân phản hồi có thể dùng trực tiếp làm dữ liệu giả.
