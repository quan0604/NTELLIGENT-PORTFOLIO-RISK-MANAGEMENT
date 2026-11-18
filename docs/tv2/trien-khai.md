# Triển khai bản demo đóng gói (T17, giai đoạn 1, 1b và 2)

Tài liệu này mô tả bản demo chạy bằng Docker Compose: PostgreSQL 17, lệnh migrate, backend không chạy bằng root, dịch vụ dọn phiên, giao diện production (Vite build, phục vụ file tĩnh) và Nginx HTTPS tự ký. Phạm vi và cấu hình nằm trong [deploy/](../../deploy/). Môi trường phát triển hằng ngày vẫn theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md) và [compose.dev.yaml](../../compose.dev.yaml).

Lệnh dưới đây chạy trong **WSL Ubuntu** (Docker Compose v2) từ thư mục `deploy/`, hoặc trên Linux. Thay `<thư-mục-dự-án>` bằng đường dẫn WSL của worktree (ví dụ `/mnt/c/iprm-t17-impl2-937e499`). Đường dẫn không được chứa ký tự `&`.

Bản này gồm **giai đoạn 1** (đóng gói), **sửa 1b** (TLS lúc khởi động, bỏ HSTS mặc định, healthcheck frontend, 429 JSON từ Nginx) và **giai đoạn 2 / T17-IMP-2** (T08+T11 vào stack, trần phản hồi nhà cung cấp, IP audit qua proxy tin cậy, công tắc HSTS, worker, giới hạn tài nguyên, cảnh báo build, `.env`, sao lưu, kịch bản bảo mật, harness nguồn giá giả lập, cổng biên theo biến).

## 1. Cổng và thành phần

| Dịch vụ | Image | Mạng Compose | Publish ra máy host | Ghi chú |
|---|---|---|---|---|
| `edge` | `deploy/nginx` (Nginx 1.27, HTTPS tự ký tạo lúc khởi động) | `iprm_api`, `iprm_web` | **Có**: `127.0.0.1:${EDGE_HTTP_PORT:-8080}` (HTTP, chuyển hướng) và `127.0.0.1:${EDGE_HTTPS_PORT:-8443}` (HTTPS) | Cổng duy nhất ra ngoài; đọc cổng từ biến |
| `frontend` | `frontend/Dockerfile` (Node 22 build, Nginx không root phục vụ `dist`) | `iprm_web` | Không | Cổng 8080 trong mạng compose, có healthcheck |
| `backend` | `backend/Dockerfile` (Python 3.12, uid 10001) | `iprm_data`, `iprm_api` | Không | `uvicorn` cổng 8000, `WEB_CONCURRENCY` (mặc định 2), healthcheck kiểm tra DB |
| `migrate` | Cùng image backend | `iprm_data` | Không | Chạy `alembic upgrade head` một lần, thoát 0 |
| `maintenance` | Cùng image backend | `iprm_data` | Không | Dọn phiên hết hạn mỗi giờ (mục 5b) |
| `postgres` | `postgres:17` | `iprm_data` | Không | Volume `iprm-demo_iprm_demo_pgdata` |

Dịch vụ có tiến trình lâu dài (`postgres`, `backend`, `maintenance`, `frontend`, `edge`) là **5 dịch vụ**; mọi dịch vụ trong số này đều có healthcheck. `migrate` không lâu dài và thoát 0.

Chỉ `edge` có cổng publish, và chỉ trên `127.0.0.1`. PostgreSQL không mở cổng ra máy host. `iprm_api` là mạng **chỉ có edge và backend**, dùng để tin `X-Forwarded-For` (mục 8.2). `iprm_data` chứa PostgreSQL và các tiến trình backend. `iprm_web` chứa frontend và edge (edge publish cổng qua mạng này; tệp chồng T18 đặt `iprm_api`/`iprm_data` thành `internal`).

## 2. Chuẩn bị

Tạo bí mật cho lần chạy đầu. Lệnh tạo `deploy/.env` với `SECRET_KEY` và `POSTGRES_PASSWORD` ngẫu nhiên, quyền 600, không in giá trị ra màn hình:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && sh gen-secrets.sh"
```

Trên Windows PowerShell có bản tương đương `deploy/gen-secrets.ps1` (chạy được với Windows PowerShell 5.1). `gen-secrets` **không ghi đè** `.env` có sẵn; chỉ ghi đè khi có `--force`/`-Force`. `SECRET_KEY` mẫu trong [.env.example](../../deploy/.env.example) bị từ chối khi khởi động (mục 5c).

`deploy/.env` không được commit (đã `.gitignore`), mỗi worktree có `.env` riêng. Nơi lưu, quyền truy cập, cách xoay khóa: mục 8.5.

## 3. Build và chạy

Dựng sạch (xóa volume dữ liệu demo, build không dùng cache, chạy):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v && docker compose -f compose.yaml build --no-cache && docker compose -f compose.yaml up -d"
```

Kiểm tra trạng thái (kỳ vọng: 5 dịch vụ lâu dài `healthy`; `migrate` `exited` mã 0):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
```

Mở `https://localhost:8443` và chấp nhận chứng chỉ tự ký.

**Lưu ý về `down -v --rmi local`.** Lệnh này xóa cả thẻ `:local` lẫn mọi thẻ khác trỏ tới cùng image. Khi cần giữ image đối chứng, dùng `down -v` (không `--rmi`) và gắn thẻ riêng trước khi dựng lại.

### Kết quả đo hai vòng dựng sạch (T17-IMP-2)

Mỗi vòng chạy trong **một thư mục mới** (worktree riêng), `deploy/.env` mới, `down -v`, `build --no-cache`, `up -d`, đợi đủ 5 dịch vụ lâu dài `healthy`.

| Vòng | Thư mục | Thời gian build (s) | Thời gian đến 5/5 healthy (s) | Migrate |
|---|---|---|---|---|
| 1 | `C:\iprm-final-a` | CLEAN_A_BUILD | CLEAN_A_UP | exited 0 |
| 2 | `C:\iprm-final-b` | CLEAN_B_BUILD | CLEAN_B_UP | exited 0 |

## 4. Healthcheck

Backend healthcheck kiểm tra PostgreSQL thật, không chỉ tiến trình: `python -m app.maintenance db-check` chạy `SELECT 1` qua `DATABASE_URL`, mỗi 10 giây. Endpoint `GET /api/v1/health` **không** đụng DB (theo hợp đồng D20), nên nó vẫn trả 200 khi DB dừng; vì vậy healthcheck của `edge` (gọi `/api/v1/health`) **không phản ánh trạng thái DB** — giữ nguyên, lý do: đổi healthcheck của edge sang kiểm DB sẽ là thay đổi ngoài hợp đồng hoặc phải thêm đường mới, mà lượt này không thêm route API. Đọc trạng thái DB từ `backend`/`maintenance`.

Các bước phục hồi khi PostgreSQL dừng (đã đo ở giai đoạn 1, không đổi):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml stop postgres"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml start postgres"
```

- Sau khoảng 30 giây: `backend` và `maintenance` chuyển `unhealthy`; `edge` vẫn `healthy`.
- `docker compose exec backend python -m app.maintenance db-check` trả mã 3 và in "Chưa kết nối được PostgreSQL." (không in chuỗi kết nối).
- Sau khoảng 10 giây kể từ khi PostgreSQL trả lời, `backend` trở lại `healthy`, không cần khởi động lại.

## 5. Bảo mật

### 5a. Giới hạn kích thước thân yêu cầu (413)

- Ngưỡng **64 KB** (`client_max_body_size 64k`, [deploy/nginx/default.conf.template](../../deploy/nginx/default.conf.template)).
- Lý do: thân JSON lớn nhất API hiện nhận là vài trăm byte. 64 KB dư nhiều cho mọi yêu cầu hợp lệ và chặn yêu cầu phình bộ nhớ.
- Phản hồi: JSON cùng dạng lỗi của ứng dụng, mã `payload_too_large`, HTTP 413.
- Kết quả T17-IMP-2 (ca (e) của `deploy/kiem-tra-bao-mat.ps1`): thân 65 KB trả **413** `payload_too_large`; thân 60 KB không bị 413 (tới ứng dụng, trả lỗi xác thực).

### 5b. Dọn phiên hết hạn

- Module [backend/app/maintenance.py](../../backend/app/maintenance.py). Lệnh `python -m app.maintenance purge-sessions`.
- Xóa phiên đã hết hạn, đã thu hồi, hoặc rảnh quá `SESSION_IDLE_MINUTES`; khớp điều kiện của `resolve_session`.
- Lịch: dịch vụ `maintenance`, chạy rồi ngủ 3600 giây.

### 5c. Từ chối khởi động khi SECRET_KEY là giá trị mẫu

- Kiểm tra trong [backend/docker-entrypoint.sh](../../backend/docker-entrypoint.sh), chạy trước mọi lệnh của image. Từ chối (mã 78) khi thiếu, dưới 32 ký tự, bắt đầu bằng `dev-only`, hoặc chứa mẫu `change-me`, `replace`, `thay-bang`, `placeholder`, `example`, `your-secret`, `secret-key-here`.
- Kiểm thử: `test_entrypoint_refuses_missing_short_or_placeholder_secret` (8 tham số) và `test_entrypoint_starts_command_with_strong_secret`.

### 5d. Đăng nhập: giới hạn theo IP và khác biệt 429 của ứng dụng

Nginx giới hạn `POST /api/v1/auth/login` theo IP: **5 yêu cầu mỗi phút, `burst=5 nodelay`**. Yêu cầu bị chặn trả **429 JSON** cùng định dạng lỗi của ứng dụng, `Retry-After: 12`, `retry_after_seconds: 12`.

Khác biệt đã biết (giữ nguyên, **thuộc T17-IMP-3**): ứng dụng vẫn trả 429 khác cho tài khoản tồn tại sau 5 lần sai (`Retry-After: 900`) so với email không tồn tại. Giới hạn IP làm chậm việc dò nhưng không xóa rò rỉ; sửa cần bộ đếm email lạ và migration 0005. Vì vậy `deploy/kiem-tra-bao-mat.ps1` chỉ khẳng định 429 **do Nginx** cho email không tồn tại; ca tài khoản tồn tại chỉ khẳng định có 429 JSON kèm `retry_after_seconds` (và ghi chú khi đó là 429 của ứng dụng).

Kết quả đo T17-IMP-2 (ca (d)): tài khoản tồn tại `401, 401, 401, 429`; email không tồn tại `401 × 6, 429` với `retry_after_seconds = 12`. Ghi chú trong đầu ra nêu rõ khác biệt còn lại.

### 5e. Trần kích thước phản hồi nhà cung cấp giá (T17-IMP-2, mục 2)

- Hằng số `MAX_RESPONSE_BYTES = 2 MiB` (2 097 152 byte) trong [backend/app/market_data/twelvedata.py](../../backend/app/market_data/twelvedata.py).
- Transport mặc định chỉ đọc **trần + 1 byte**; vượt trần thì dừng và ném `response_too_large` (không thử lại, thông điệp không chứa thân). Transport tiêm vào cũng bị kiểm `len(body)` trong `_request_series`.
- Lượt đồng bộ: `status = failed`, ghi **0 dòng giá**, `last_error` nêu mã lỗi nhưng không chứa thân phản hồi.
- Kiểm thử: [backend/tests/test_twelvedata_response_limit.py](../../backend/tests/test_twelvedata_response_limit.py) — đúng 2 MiB thành công; 2 MiB+1 lỗi, transport chỉ đọc trần+1, không thử lại; sync failed 0 dòng; phản hồi một năm 250 dòng thành công.

## 6. Chứng chỉ TLS và HSTS

### Chứng chỉ tự ký (S1)

- Script [deploy/nginx/40-generate-tls.sh](../../deploy/nginx/40-generate-tls.sh) chạy khi container `edge` khởi động, ghi vào volume `edge_tls`.
- Lần đầu: RSA 2048, SHA-256, hiệu lực **90 ngày**, SAN `DNS:localhost, IP:127.0.0.1`, CN `localhost`. Khởi động lại giữ nguyên nếu còn hạn/khớp khóa/đủ SAN; xóa volume thì tạo mới.
- Khóa riêng (`key.pem`, quyền 600) chỉ nằm trong volume trên máy chạy; không nằm trong layer image, Dockerfile hay git.

### HSTS (S2): mặc định tắt, có công tắc

- Bản demo **không** gửi `Strict-Transport-Security` (giữ quyết định cho localhost: HSTS gắn với tên máy, không gắn cổng; chứng chỉ tự ký khó gỡ).
- Công tắc `EDGE_HSTS_MAX_AGE` trong `deploy/.env` (0 là tắt). [deploy/nginx/45-hsts.sh](../../deploy/nginx/45-hsts.sh) ghi `hsts.inc` lúc khởi động; tệp này được include ở cấp server và ở hai khối lỗi 413/429.
- Kết quả đo:

| Project | `EDGE_HSTS_MAX_AGE` | Phản hồi `GET /api/v1/health` |
|---|---|---|
| mặc định (`:8443`) | không đặt (0) | `HTTP/2 200`, **không** có `strict-transport-security` |
| thử nghiệm (`:8543`) | `31536000` | `HTTP/2 200`, `strict-transport-security: max-age=31536000` |

## 7. Bí mật và image

- `SECRET_KEY` và `POSTGRES_PASSWORD` lấy từ `deploy/.env` qua biến môi trường của compose. Không có `ARG`, `ENV` hay `COPY` nào đưa bí mật vào Dockerfile; [backend/.dockerignore](../../backend/.dockerignore) loại `.env`.
- Mật khẩu PostgreSQL và `SECRET_KEY` xuất hiện trong **môi trường lúc chạy** của container (`docker inspect`) — cách compose truyền biến; không nằm trong image.
- Kết quả quét layer (mục 9.1).

## 8. Vận hành (T17-IMP-2)

### 8.1. Worker và đồng bộ giá

- `WEB_CONCURRENCY` (mặc định **2**) truyền vào `uvicorn --workers`. Dùng chung image, cùng khóa tư vấn PostgreSQL của lượt đồng bộ giá.
- Luồng demo chạy thành công với 2 worker: **50/50 bước PASS**.
- Hai `POST /api/v1/admin/price-sync` đồng thời (harness T18, `WEB_CONCURRENCY=2`): **10/10 lần** đúng một `202` và một `409 sync_already_running`.

### 8.2. IP người dùng trong audit qua proxy tin cậy

- Nginx đặt `X-Forwarded-For` bằng `$remote_addr` (ghi đè, không nối; kiểm bằng test tĩnh).
- Backend chạy `uvicorn --proxy-headers --forwarded-allow-ips "$FORWARDED_ALLOW_IPS"`. `FORWARDED_ALLOW_IPS` mặc định bằng dải của mạng **`iprm_api`** (`${IPRM_API_SUBNET:-10.88.0.0/24}`), mạng chỉ chứa **edge và backend**. Chọn dải cố định thay vì tin cả mạng Docker để container khác (frontend, maintenance, postgres) không giả được IP; dải đặt được để hai project chạy song song không trùng.
- Kết quả đo:
  - Đăng nhập qua edge: dòng `audit_logs` ghi `10.88.0.1/32` (cổng bridge của mạng `iprm_api`), **khác** địa chỉ container edge (`10.88.0.3`).
  - Kiểm âm: từ container `maintenance` (mạng `iprm_data`, `172.31.0.3`) gửi trực tiếp tới backend với header `X-Forwarded-For: 203.0.113.9`; dòng audit ghi **`172.31.0.3/32`**, không ghi `203.0.113.9`.
- **Giới hạn:** dưới Docker Desktop/WSL, địa chỉ client mà Nginx thấy là cổng bridge (10.88.0.1), không phải IP máy thật. Trên Linux hoặc khi publish qua proxy khác, giá trị này là IP thật của client.

### 8.3. Giới hạn tài nguyên

Đo bằng `docker stats` trong lúc chạy `deploy/demo-flow.ps1` (40 mẫu, 0,5 giây/mẫu), lấy đỉnh, nhân 1,5, làm tròn lên:

| Dịch vụ | Đỉnh CPU | Đỉnh bộ nhớ | CPU giới hạn | Bộ nhớ giới hạn |
|---|---|---|---|---|
| backend | 93,43% | 267,4 MiB | 1,50 | 512M |
| maintenance | 51,82% (lúc khởi động) | 57,3 MiB | 1,00 | 128M |
| postgres | 5,64% | 44,5 MiB | 0,50 | 256M |
| edge | 5,73% | 20,5 MiB | 0,25 | 64M |
| frontend | 2,24% | 14,9 MiB | 0,25 | 64M |
| migrate | dùng chung image backend | — | 1,00 | 512M |

Giá trị nằm ở `deploy.resources.limits` trong [deploy/compose.yaml](../../deploy/compose.yaml); đã kiểm `docker inspect` thấy `HostConfig.Memory`/`NanoCpus` đúng. Bộ nhớ làm tròn lên mốc 64/128/256/512 MiB để chừa chỗ cho lúc khởi động (PostgreSQL, migrate).

### 8.4. Cảnh báo build

Build `--no-cache` image backend tại giai đoạn 1 (trước sửa):

| Cảnh báo | Nguồn | Xử lý |
|---|---|---|
| `WARNING: Running pip as the 'root' user ...` | `pip install uv` chạy bằng root trong Dockerfile | Sửa: thêm `--root-user-action=ignore` |
| `useradd warning: app's uid 10001 is greater than SYS_UID_MAX 999` | `useradd --system` với UID 10001 | Sửa: dùng tài khoản thường (`useradd --uid 10001 ... --no-create-home`), bỏ `--system` |
| Sau sửa | — | **0 cảnh báo do Dockerfile của repo**; cảnh báo từ upstream (npm/pip resolve) được ghi nhận và giữ |

Build backend/frontend/edge sau sửa: không còn hai cảnh báo trên. (Log build của hai vòng dựng sạch ở mục 3.)

### 8.5. Nơi lưu `deploy/.env`, quyền truy cập, xoay khóa

- Vị trí `deploy/.env` (đã `.gitignore`); không nằm trong image (`backend/.dockerignore`) và không nằm trong dump PostgreSQL (chỉ dữ liệu DB).
- Quyền: WSL/Linux `600`; trên Windows giới hạn ACL cho tài khoản đang chạy.
- Xoay `SECRET_KEY`: sửa `.env`, `docker compose up -d backend maintenance edge`; mọi phiên bị vô hiệu. Không chạy `gen-secrets --force` trên volume còn dữ liệu vì đổi cả `POSTGRES_PASSWORD`.
- Xoay mật khẩu PostgreSQL: `docker compose exec postgres psql -U iprm -d iprm` rồi `\password iprm`; cập nhật `.env` và `up -d`.
- `gen-secrets` chỉ ghi đè khi có `--force`/`-Force` (đã kiểm bằng test chạy script).

### 8.6. Sao lưu và khôi phục

`deploy/backup.ps1`/`backup.sh` chạy `pg_dump -Fc` trong container `postgres`, ghi `deploy/backups/iprm_<UTC>.dump` (thư mục đã `.gitignore`). Quy trình khôi phục ở README mục 3.5.

Kết quả đo (T17-IMP-2):

| Số dòng | Trước sao lưu | Sau `down -v` + `up` + khôi phục |
|---|---|---|
| users | 10 | 10 |
| portfolios | 7 | 7 |
| transactions | 6 | 6 |
| price_history | 20 | 20 |
| assets | 4 | 4 |
| audit_logs | 55 | 55 |

Tệp dump 34 590 byte; tìm giá trị `SECRET_KEY`/`POSTGRES_PASSWORD` trong dump: 0.

### 8.7. Cổng biên theo biến và hai project song song

- `EDGE_HTTP_PORT`/`EDGE_HTTPS_PORT` (mặc định 8080/8443) dùng trong `ports`; `ALLOWED_ORIGINS` mặc định `https://localhost:<EDGE_HTTPS_PORT>`; chuyển hướng 301 dùng cùng cổng.
- Kết quả đo: project A (`iprm-demo`, `:8080`/`:8443`, mạng 10.88, volume `iprm-demo_*`) và project B (`iprm-t18`, `:8180`/`:8543`, mạng 10.91, volume `iprm-t18_*`) cùng 5/5 healthy, đăng nhập được, không dùng chung volume. Project B cần `IPRM_API_SUBNET` khác (`10.91.0.0/24`) và `ALLOWED_ORIGINS=https://localhost:8543`.

### 8.8. Harness nguồn giá giả lập (chỉ kiểm thử)

- Mô-đun [backend/app/testing/](../../backend/app/testing/); điểm vào `app.testing.stub_app:app`; sản phẩm `app.main:app` không import mô-đun này.
- Chỉ bật bằng [deploy/compose.t18-stub.yaml](../../deploy/compose.t18-stub.yaml). Stack thường không có `IPRM_PROVIDER_STUB`, nên `import app.testing.stub_app` từ chối khởi động (mã 2).
- `stub_app` từ chối khi thiếu `IPRM_PROVIDER_STUB=t18` hoặc `TWELVE_DATA_API_KEY` không bắt đầu bằng `stub-`; thông báo không in khóa.
- Ba kịch bản P-01/P-02/P-03 trả đúng từng ký tự; đọc `/stub/scenario` ở mỗi lời gọi; thiếu/kịch bản lạ trả 500 `stub_no_scenario`; yêu cầu sai trả 500 `stub_unexpected_request`.
- Nhật ký `/stub/requests.jsonl` (đổi bằng `IPRM_PROVIDER_STUB_LOG`): mỗi lời gọi một dòng JSON có số thứ tự, thời điểm UTC, URL đã che khóa, symbol, ngày, kịch bản, trạng thái.
- `/stub` là volume `stub_state` (image tạo thư mục, chủ uid 10001) để `docker compose cp backend:/stub/requests.jsonl` đọc được; xóa bằng `down -v`.
- Tệp chồng đặt `iprm_api` và `iprm_data` thành `internal: true`; backend chỉ nằm trên hai mạng này nên **không phân giải được tên miền ngoài**.
- Kết quả đo:
  - P-01: `partial`, ghi 2 giá, thiếu đúng `AAPL/2026-10-05`.
  - P-02: `failed`, ghi 0 giá, `last_error` không chứa thân phản hồi.
  - P-03: `success`, tổng 3 dòng giá, `AAPL/2026-10-05 = 120.33`.
  - `requests.jsonl`: 3 dòng cho 3 lượt (số thứ tự 1–3, đúng kịch bản); khóa không xuất hiện trong nhật ký, log container hay phản hồi.
  - Kiểm âm mạng: `urllib.request.urlopen("https://api.twelvedata.com")` trong backend stack chồng lỗi `URLError: Temporary failure in name resolution`; đối chứng dương trong stack thường phân giải được (HTTP 404 từ máy chủ, tức DNS hoạt động).
- Stub giữ 250 ms mỗi lời gọi để lượt đồng bộ đủ dài cho ca hai POST đồng thời; không ảnh hưởng nội dung phản hồi/nhật ký.

### 8.9. Kịch bản kiểm bảo mật

`deploy/kiem-tra-bao-mat.ps1` chạy 5 ca, mỗi ca có kiểm âm: (a) cookie sau đăng xuất, (b) B đọc danh mục A, (c) thiếu CSRF, (d) đăng nhập sai liên tiếp, (e) thân 65 KB. Kết quả: **23/23 bước PASS**, thoát 0.

Kiểm âm của kịch bản (cố ý phá ca a bằng cách dùng phiên khác cho bước kiểm âm): in `FAIL` và thoát **1**.

### 8.10. Dữ liệu demo

`deploy/demo-seed.ps1`/`demo-seed.sh`: nạp 4 mã trong `asset_catalog.json`, 20 dòng giá mẫu `--simulated`, tạo quản trị viên. Chạy hai lần: lần hai `inserted=0 unchanged=20`, `assets` vẫn 4, `price_history` vẫn 20, tài khoản giữ nguyên (idempotent).

`deploy/demo-flow.ps1`: 50/50 bước PASS; số liệu khớp [thu-api-t11.md](./thu-api-t11.md) (nav `1003.00`, cash `498.00`, positions `505.00`, TWR `0.30%`, phân bổ `50.35%`/`49.65%`, replay `Idempotent-Replayed: true`).

## 9. Kiểm chứng

### 9.1. Quét bí mật theo layer (đối chứng dương)

Docker 29 lưu image dạng OCI (`blobs/sha256/*`, layer nén gzip). Cách quét: `docker save`, giải nén, với mỗi blob: nếu là gzip thì `gzip -dc` rồi `grep -a`, tìm `BEGIN PRIVATE KEY` và hai giá trị bí mật thật trong `deploy/.env`.

| Image | `BEGIN PRIVATE KEY` | `SECRET_KEY` | `POSTGRES_PASSWORD` | Ghi chú |
|---|---|---|---|---|
| `iprm-demo-backend:local` | 3 | 0 | 0 | 3 khớp trong `libgnutls.so` của Debian |
| `iprm-demo-frontend:local` | 0 | 0 | 0 | |
| `iprm-demo-edge:local` | 0 | 0 | 0 | Chứng chỉ tạo lúc khởi động |
| `iprm-demo-edge:17fd9c3` (đối chứng dương) | **1** | 0 | 0 | Image cũ có khóa riêng trong layer; phép quét bắt được |
| `python:3.12-slim-bookworm` (base) | 3 | 0 | 0 | Cùng blob layer `dd051e1b…`; 3 khớp là của base image |

Xác nhận 3 khớp trong `libgnutls.so` không phải khóa của repo: chúng nằm trong blob layer của **base image** (`python:3.12-slim-bookworm`, blob `dd051e1b…`) mà image backend kế thừa; trong `libgnutls.so.30.34.3` chúng nằm cạnh ký hiệu `gnutls_pk_self_test` và là bộ test vector của thư viện. Các layer do Dockerfile của repo thêm vào không chứa khớp nào. `docker history --no-trunc` ba image `:local`: 0 khớp cho cả hai bí mật. Log `docker compose logs` của stack: 0 khớp.

### 9.2. Tiêu chí chấp nhận T17-IMP-2

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Hợp nhất `80dc6d1` bằng merge commit, `merge-base --is-ancestor` thoát 0, không xung đột | Đạt: merge commit `175df02`; lệnh thoát 0 |
| 2 | Toàn suite backend trên PostgreSQL riêng: 0 failed, 0 skipped, ≥ 945 + test mới | Đạt: **1019 passed, 0 failed, 0 skipped** (316,82 s), DB `t17_impl2_175df02` trên PostgreSQL 17 cổng 5433 |
| 3 | Hai lần dựng sạch từ thư mục/volume mới, 5/5 healthy | Đạt: mục 3 (CLEAN_A_BUILD/CLEAN_A_UP và CLEAN_B_BUILD/CLEAN_B_UP) |
| 4 | `demo-seed` hai lần idempotent; `demo-flow` 0, đủ PASS, số khớp tài liệu | Đạt: mục 8.10 |
| 5 | IP audit khác IP container edge; kiểm âm XFF giả không được ghi | Đạt: mục 8.2 |
| 6 | Trần 2 MiB+1 → failed, 0 dòng, không lộ thân; 250 dòng thành công | Đạt: test tự động (mục 5e) |
| 7 | `WEB_CONCURRENCY=2` demo thành công; 10/10 lần một 202 một 409 | Đạt: mục 8.1 |
| 8 | Mặc định không HSTS; `EDGE_HSTS_MAX_AGE=31536000` có header | Đạt: mục 6 |
| 9 | Harness: stack thường từ chối stub; P-01/P-02/P-03 đúng; nhật ký đúng, không lộ khóa; chặn mạng có kiểm âm/đối chứng | Đạt: mục 8.8 |
| 10 | Hai project cùng lúc, cổng/ALLOWED_ORIGINS riêng, không chung volume | Đạt: mục 8.7 |
| 11 | `kiem-tra-bao-mat.ps1` 5/5 ca, thoát 0; cố ý phá một ca thoát khác 0 | Đạt: mục 8.9 |
| 12 | Sao lưu/khôi phục, số dòng khớp; `.env` không trong dump/image/git | Đạt: mục 8.6, 9.1 |
| 13 | Không bí mật trong image/log, có đối chứng dương; 3 khớp gnutls không phải khóa repo | Đạt: mục 9.1 |
| 14 | Cảnh báo build trước/sau; cảnh báo do Dockerfile của repo còn lại 0 | Đạt: mục 8.4 |
| 15 | `git diff --stat` đúng phạm vi, không có tệp CẤM | Đạt: báo cáo bàn giao |

## 10. Việc còn lại (T17-IMP-3)

1. **429 của ứng dụng** vẫn phân biệt tài khoản tồn tại và email không tồn tại (bộ đếm email lạ, migration 0005). Chưa sửa ở lượt này.
2. **T14 runtime (rủi ro)** và **UI giao dịch/dashboard** chưa có trong bản này.
3. Healthcheck `edge` phản ánh DB nếu hợp đồng cho phép thêm đường kiểm tra dành riêng cho biên.
4. Chứng chỉ tin cậy và HSTS cho tên miền thật (công tắc đã có).

## 11. Lệnh vận hành thường dùng

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml logs --tail 50 edge"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v"
```

`down` giữ volume dữ liệu và volume chứng chỉ. `down -v` xóa dữ liệu demo, chứng chỉ và volume `stub_state` của harness.
