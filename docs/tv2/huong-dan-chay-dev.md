# Hướng dẫn chạy môi trường phát triển (T02)

Dành cho cả nhóm. Sườn hiện chạy được **không cần PostgreSQL**. Cơ sở dữ liệu chỉ cần từ T05.

## 1. Yêu cầu

Node.js 22.12+ (dòng 22) hoặc 24, npm, Python 3.12+, uv. Docker chỉ cần khi chạy PostgreSQL ở mục 4.

## 2. Chạy backend và frontend

Theo [README](../../README.md), mở hai terminal từ thư mục dự án.

```powershell
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Vite chạy cổng 5173 và chuyển `/api` sang `http://127.0.0.1:8000`. Giao diện hiển thị **Đã kết nối API** khi backend sẵn sàng.

Xác nhận backend độc lập:

```powershell
curl http://127.0.0.1:8000/api/v1/health
```

Kết quả đúng là `{"status":"ok"}`.

> Đường dẫn của dự án có ký tự `&`. Nếu `npm` trong thư mục này báo lỗi lạ, chạy npm từ một đường dẫn không có `&` (ví dụ một junction trỏ vào thư mục dự án).

## 3. Kiểm thử

```powershell
cd backend
uv run --locked pytest
```

Kiểm tra hợp đồng API và JSON mẫu (không đổi `pyproject.toml`, thư viện kiểm tra được thêm tạm bằng `--with`):

```powershell
cd backend
$env:PYTHONUTF8 = "1"
uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py
```

Lệnh kiểm tra:

1. `openapi.yaml` hợp lệ theo OpenAPI 3.1.
2. Mọi ví dụ nhúng và mọi file trong `docs/hop-dong/mau/` khớp schema.
3. `dashboard-mau.json` chỉ dùng trường có trong schema `Valuation`.
4. Endpoint đánh dấu `x-status: implemented` khớp đúng route đang chạy.

Chạy lại lệnh này sau mỗi lần sửa hợp đồng hoặc thêm endpoint thật.

## 4. PostgreSQL cho phát triển (từ T05)

Tệp [compose.dev.yaml](../../compose.dev.yaml) khai báo một dịch vụ PostgreSQL 17 chỉ mở trên `127.0.0.1:5432`.

```powershell
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps
```

Sao chép [backend/.env.example](../../backend/.env.example) thành `backend/.env`. `DATABASE_URL` trong mẫu đã khớp compose. Lệnh migration sẽ được thêm cùng Alembic ở T05.

> **Chưa kiểm chứng.** Tệp compose và biến `DATABASE_URL` được viết ở T02 nhưng chưa chạy thử vì máy soạn không có Docker daemon hoạt động. TV nào chạy được Docker hãy xác nhận giúp và ghi vào pull request. Tên driver (`psycopg`) chỉ là đề xuất, sẽ chốt khi thêm thư viện ở T05.

## 5. Dữ liệu mẫu cho TV1

Dựng giao diện trước khi API thật sẵn sàng bằng các tệp trong [docs/hop-dong/mau/](../hop-dong/mau/):

| Tệp | Nội dung |
|---|---|
| `tai-khoan.json` | Đăng ký, đăng nhập, `/auth/me`, đăng xuất. Có lỗi nhập liệu, sai thông tin, khóa tạm, chưa đăng nhập, hết phiên, thiếu CSRF. |
| `ho-so-rui-ro.json` | Chưa thiết lập, lưu thành công, lỗi nhập liệu, đọc lại. |
| `danh-muc.json` | Danh sách rỗng, tạo, trùng tên, thiếu tên, chi tiết, đổi tên, và danh mục của người khác trả `404`. |

Mỗi ví dụ có `operationId`, mã HTTP, thân yêu cầu và thân phản hồi. Thân phản hồi có thể dùng trực tiếp làm dữ liệu giả.
