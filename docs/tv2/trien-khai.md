# Triển khai bản demo đóng gói (T17, giai đoạn 1)

Tài liệu này mô tả bản demo chạy bằng Docker Compose: PostgreSQL 17, lệnh migrate, backend không chạy bằng root, dịch vụ dọn phiên, giao diện production (Vite build, phục vụ file tĩnh) và Nginx HTTPS tự ký. Phạm vi và cấu hình nằm trong [deploy/](../../deploy/). Môi trường phát triển hằng ngày vẫn theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md) và [compose.dev.yaml](../../compose.dev.yaml).

Lệnh dưới đây chạy trong **WSL Ubuntu** (Docker Compose v2) từ thư mục `deploy/`, hoặc trên Linux. Đường dẫn dự án không được chứa ký tự `&` khi chạy Docker qua WSL.

## 1. Cổng và thành phần

| Dịch vụ | Image | Publish ra máy host | Ghi chú |
|---|---|---|---|
| `edge` | `deploy/nginx` (Nginx 1.27, HTTPS tự ký) | **Có**: `127.0.0.1:8080` (HTTP, chuyển hướng) và `127.0.0.1:8443` (HTTPS) | Cổng duy nhất ra ngoài |
| `frontend` | `frontend/Dockerfile` (Node 22 build, Nginx không root phục vụ `dist`) | Không | Cổng 8080 trong mạng compose |
| `backend` | `backend/Dockerfile` (Python 3.12, uid 10001) | Không | `uvicorn` cổng 8000 |
| `migrate` | Cùng image backend | Không | Chạy `alembic upgrade head` một lần, thoát 0 |
| `maintenance` | Cùng image backend | Không | Dọn phiên hết hạn mỗi giờ (mục 5) |
| `postgres` | `postgres:17` | Không | Volume mới `iprm-demo_iprm_demo_pgdata` |

Chỉ `edge` có cổng publish, và chỉ trên `127.0.0.1`. PostgreSQL không mở cổng ra máy host. Cổng 5432 của máy (dịch vụ khác) và `compose.dev.yaml` không bị ảnh hưởng.

## 2. Chuẩn bị

Tạo bí mật cho lần chạy đầu. Lệnh tạo `deploy/.env` với `SECRET_KEY` và `POSTGRES_PASSWORD` ngẫu nhiên, quyền 600, không in giá trị ra màn hình, và không ghi đè file có sẵn:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && sh gen-secrets.sh"
```

Trên Windows PowerShell không dùng WSL, có thể dùng bản tương đương `deploy/gen-secrets.ps1`.

`SECRET_KEY` mẫu trong [.env.example](../../deploy/.env.example) bị từ chối khi khởi động (mục 5c). File `deploy/.env` không được commit (đã có trong `.gitignore`).

## 3. Build và chạy

Build và chạy, đo thời gian:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml build --no-cache && docker compose -f compose.yaml up -d"
```

Kiểm tra trạng thái (kỳ vọng: `postgres`, `backend`, `maintenance`, `edge` ở trạng thái `healthy`; `migrate` ở trạng thái `exited` với mã 0; `frontend` không có healthcheck):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml ps -a"
```

Mở `https://localhost:8443` và chấp nhận chứng chỉ tự ký. Trình duyệt sẽ cảnh báo vì chứng chỉ không do CA tin cậy ký.

**Dựng sạch lại** (xóa volume dữ liệu demo, dựng lại từ đầu): `docker compose -f compose.yaml down -v --rmi local`, rồi chạy lại mục này.

### Kết quả đo hai vòng dựng sạch

Mỗi vòng: `down -v --rmi local`, `build --no-cache`, `up -d`, đợi đủ 4 dịch vụ có healthcheck ở trạng thái `healthy`.

| Vòng | Thời gian build (s) | Thời gian đến khi 4/4 healthy (s) | Dịch vụ healthy | Migrate |
|---|---|---|---|---|
| 1 | 33 | 18 | 4 (postgres, backend, maintenance, edge) | exited 0 |
| 2 | 42 | 18 | 4 | exited 0 |

Build chạy trên WSL2 cùng máy, base image đã có sẵn trong cache của Docker (chỉ pull lần đầu). Mỗi vòng dùng cùng thư mục `deploy/` nhưng volume và image bị xóa trước khi build.

## 4. Healthcheck và phục hồi khi PostgreSQL dừng

Backend có healthcheck kiểm tra PostgreSQL thật, không chỉ tiến trình: `python -m app.maintenance db-check` chạy `SELECT 1` qua `DATABASE_URL`, mỗi 10 giây. Endpoint `GET /api/v1/health` không đổi và không đụng DB (theo hợp đồng D20), nên nó vẫn trả 200 khi DB dừng. Dùng trạng thái `healthy` của backend, không dùng `/api/v1/health`, để biết DB có sẵn sàng hay không.

Các bước đã thực hiện (kết quả đo):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml stop postgres"
```

- Sau khoảng 30 giây: `backend` và `maintenance` chuyển sang `unhealthy`. `edge` vẫn `healthy` vì healthcheck của edge chỉ gọi `/api/v1/health`.
- `docker compose exec backend python -m app.maintenance db-check` trả mã 3 và in: "Chưa kết nối được PostgreSQL." (không in chuỗi kết nối).

Phục hồi:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml start postgres"
```

- Sau khoảng 10 giây sau khi PostgreSQL trả lời: `backend` trở lại `healthy`, không cần khởi động lại backend.

## 5. Bảo mật và các điểm 5a–5d

### 5a. Giới hạn kích thước thân yêu cầu (413)

- Ngưỡng: **64 KB** (`client_max_body_size 64k`, [deploy/nginx/default.conf](../../deploy/nginx/default.conf)).
- Lý do: thân JSON lớn nhất API hiện nhận là vài trăm byte (tên và ghi chú danh mục tối đa 500 ký tự, mật khẩu tối đa 128 ký tự). 64 KB dư nhiều cho mọi yêu cầu hợp lệ và chặn yêu cầu phình bộ nhớ.
- Phản hồi: JSON cùng dạng với hợp đồng lỗi, mã `payload_too_large`, HTTP 413.
- Kết quả đo: thân 70 000 byte gửi tới `POST /api/v1/auth/login` và `POST /api/v1/portfolios` (đã đăng nhập, có CSRF) đều trả **413** `payload_too_large`. Thân 60 000 byte vượt qua Nginx và tới ứng dụng (trả 401 hoặc 422 theo nội dung).

### 5b. Dọn phiên hết hạn

- Module: [backend/app/maintenance.py](../../backend/app/maintenance.py). Lệnh: `python -m app.maintenance purge-sessions`.
- Xóa các phiên mà `resolve_session` đã coi là không dùng được: `expires_at` đã qua, đã bị thu hồi (`revoked_at`), hoặc rảnh quá `SESSION_IDLE_MINUTES` (điều kiện `last_seen_at <= now - idle`, khớp với `idle_limit <= now` trong `services/auth.py`). Không đổi hành vi đăng nhập.
- Lịch: dịch vụ `maintenance` trong compose, chạy lệnh rồi ngủ 3600 giây, lặp mãi.
- Kiểm thử: [backend/tests/test_maintenance_pg.py](../../backend/tests/test_maintenance_pg.py) (2 ca PostgreSQL gồm ranh giới rảnh đúng 30 phút, và một ca idempotent; 4 ca không cần DB).

### 5c. Từ chối khởi động khi SECRET_KEY là giá trị mẫu

- Kiểm tra trong [backend/docker-entrypoint.sh](../../backend/docker-entrypoint.sh), chạy trước mọi lệnh của image (api, migrate, maintenance). Không đặt trong `config.py`.
- Từ chối (mã thoát 78, thông báo tiếng Việt, không in giá trị) khi: thiếu, dưới 32 ký tự, bắt đầu bằng `dev-only`, hoặc chứa một trong các mẫu `change-me`, `replace`, `thay-bang`, `placeholder`, `example`, `your-secret`, `secret-key-here`.
- Kiểm thử: `test_entrypoint_refuses_missing_short_or_placeholder_secret` (8 tham số) và `test_entrypoint_starts_command_with_strong_secret` trong [backend/tests/test_deploy_config.py](../../backend/tests/test_deploy_config.py).

### 5d. Đăng nhập: tái hiện và giới hạn theo IP

**Tái hiện (trước khi thêm giới hạn Nginx, trên stack đã build).** Tài khoản tồn tại và email không tồn tại, mỗi bên sáu lần sai mật khẩu qua HTTPS:

| Lần sai | Tài khoản tồn tại | Email không tồn tại |
|---|---|---|
| 1–5 | 401 `invalid_credentials` | 401 `invalid_credentials` |
| 6 | **429 `too_many_attempts`**, `Retry-After: 900` | 401 `invalid_credentials` |

Kết luận: với cùng một chuỗi thử, phản hồi 429 của ứng dụng **phân biệt được** tài khoản có tồn tại (đã khóa sau 5 lần sai) với email không tồn tại (không bao giờ 429). Đây là rò rỉ khả năng liệt kê tài khoản. Ứng dụng không bị sửa, theo yêu cầu.

**Giới hạn đã thêm ở Nginx** (chỉ đường `POST /api/v1/auth/login`): `limit_req_zone` theo IP, 5 yêu cầu mỗi phút, `burst=5 nodelay`, từ chối bằng **429 của Nginx** (thân HTML mặc định). Nginx không thay đổi thân 429 JSON của ứng dụng.

**Đo lại sau khi thêm giới hạn (cùng IP, đợi bộ đếm về 0):**

| Lần thử | Tài khoản tồn tại | Email không tồn tại |
|---|---|---|
| 1–5 | 401 JSON `invalid_credentials` | 401 JSON `invalid_credentials` |
| 6 | 429 JSON `too_many_attempts` | 429 HTML của Nginx |
| 7–8 | 429 HTML của Nginx | 429 HTML của Nginx |

**Kết luận cho DO (quyết định cần chốt):**
- Giới hạn IP làm giảm số lần thử mà một IP có thể thực hiện, nhưng **không** xóa rò rỉ. Lần thử thứ sáu vẫn cho hai phản hồi khác nhau: tài khoản tồn tại nhận JSON `too_many_attempts`, email không tồn tại nhận HTML 429 của Nginx. Kẻ tấn công kiên nhẫn (một IP chậm, hoặc nhiều IP) vẫn phân biệt được.
- Khóa theo tài khoản 15 phút cũng cho phép ai đó **khóa tạm** một tài khoản đã biết email bằng cách nhập sai 5 lần. Giới hạn IP không ngăn việc này khi kẻ tấn công dùng nhiều IP.
- Sửa triệt để cần thay đổi hành vi ứng dụng (ví dụ trả cùng một phản hồi cho tài khoản tồn tại đang khóa và email không tồn tại, hoặc không trả 429 cho người chưa xác thực). Việc này nằm ngoài giai đoạn đóng gói và phải do DO quyết định. Không thay đổi trong T17.

### Các biện pháp khác ở biên

- `/docs`, `/redoc` và `/openapi.json` trả **404** tại Nginx. Ứng dụng vẫn phục vụ các đường này nội bộ trong mạng compose (không đổi `app/main.py`). Nếu cần chặn ở ứng dụng, phải đổi `app/main.py`: việc này cần DO đồng ý.
- HTTP (`:8080`) chuyển hướng `301` sang HTTPS (`:8443`).
- Header bảo mật: HSTS, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`. Chỉ TLS 1.2 và 1.3.
- Nginx dùng `resolver` của Docker, nên khởi động được khi backend chưa sẵn sàng.

### Chứng chỉ tự ký

- Chứng chỉ được tạo **lúc build** (yêu cầu của T17) trong [deploy/nginx/Dockerfile](../../deploy/nginx/Dockerfile), có hiệu lực 90 ngày, khóa RSA 2048.
- **Khóa riêng nằm trong layer của image `iprm-demo-edge`.** Việc quét layer xác nhận đây là khóa duy nhất của loại này (mục 7). Đây là ngoại lệ có chủ đích cho bản demo cục bộ. Không dùng image này cho môi trường thật. Giai đoạn 2 nên chuyển sang tạo chứng chỉ khi khởi động, vào volume không nằm trong image.

## 6. Bí mật và image

- `SECRET_KEY` và `POSTGRES_PASSWORD` lấy từ `deploy/.env` qua biến môi trường của compose. Không có `ARG`, `ENV` hay `COPY` nào đưa bí mật vào Dockerfile, và [backend/.dockerignore](../../backend/.dockerignore) loại `.env`.
- Mật khẩu PostgreSQL và `SECRET_KEY` xuất hiện trong **môi trường lúc chạy** của container (`docker inspect`), đây là cách compose truyền biến. Không nằm trong image.
- Kết quả quét: xem mục 7.

## 7. Kiểm chứng

### Tiêu chí chấp nhận

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Hai lần build sạch từ volume mới, có thời gian và số dịch vụ healthy | Đạt. Vòng 1: 33 s build, 18 s đến 4/4 healthy. Vòng 2: 42 s, 18 s, 4/4 |
| 2 | Healthcheck: dừng PostgreSQL thì backend không sẵn sàng, khởi động lại thì phục hồi, có hướng dẫn | Đạt (mục 4) |
| 3(i) | Cookie cũ sau đăng xuất bị từ chối tại `/auth/me` | Đạt: `me before logout` 200, `logout` 204, `me with OLD cookie` **401 `session_expired`** |
| 3(ii) | Người khác nhận 404 khi đọc danh mục của người khác | Đạt: `GET /api/v1/portfolios/{id}` của B trả **404 `not_found`** |
| 3(iii) | POST danh mục không CSRF trả 403 | Đạt: thiếu token và token sai đều **403 `csrf_failed`** |
| 3(iv) | 5 lần sai rồi bị giới hạn | Đạt: lần sai 1–5 là 401, lần 6 là **429 `too_many_attempts`** (ứng dụng) |
| 3(v) | Thân vượt ngưỡng trả 413 | Đạt: **413 `payload_too_large`** trên tuyến đã đăng nhập |
| 4 | Không lộ `/docs` và `/openapi.json`, HTTP chuyển HTTPS | Đạt: 404 và 404; `:8080` trả 301 sang `https://…:8443` |
| 5 | Bí mật không có trong image (lịch sử, layer) và trong log | Đạt với ngoại lệ chứng chỉ (dưới đây) |
| 6 | Backend suite 0 failed trên PostgreSQL riêng | Đạt: **404 passed, 0 failed, 0 skipped** (PostgreSQL 17 riêng, cổng 127.0.0.1:55517, cơ sở dữ liệu tạm theo lần chạy) |
| 7 | `npm` build và test | Đạt: `build` (tsc và vite) thành công, `test` **7 passed** |
| 8 | `git diff --name-only` không chứa tệp bảo vệ | Đạt: chỉ có tệp mới, không sửa tệp đã theo dõi |

Số ca kiểm thử mới: **31** (6 trong `test_maintenance_pg.py`, 25 trong `test_deploy_config.py`, gồm 9 ca entrypoint).

### Quét bí mật (mục 5 và 6)

Quét từng layer của image (giải nén, gunzip khi cần), có đối chứng dương (chuỗi `limit_req_zone` được tìm thấy trong image edge):

| Image | SECRET_KEY | POSTGRES_PASSWORD | Khối "BEGIN PRIVATE KEY" | Ghi chú |
|---|---|---|---|---|
| `iprm-demo-backend` | 0 | 0 | 3 | Trong `libgnutls.so` (chuỗi hằng của thư viện, không phải khóa) |
| `iprm-demo-frontend` | 0 | 0 | 0 | |
| `iprm-demo-edge` | 0 | 0 | 1 | **Khóa tự ký của bản demo** (có chủ đích, mục 5) |

- Lịch sử lệnh (`docker history --no-trunc`) của cả ba image: 0 khớp cho cả hai bí mật.
- Log `docker compose logs` của toàn stack: 0 khớp cho cả hai bí mật.

### Các lệnh đã chạy trên máy

| Lệnh | Kết quả |
|---|---|
| `uv run --locked pytest` (backend, PostgreSQL 17 riêng) | 404 passed, 0 failed, 0 skipped, 153 s |
| `npm --prefix frontend ci` | Thành công (69 gói) |
| `npm --prefix frontend run build` | Thành công |
| `npm --prefix frontend test` | 7 passed |
| `docker compose -f compose.yaml config --quiet` | Thành công |
| Kiểm tra bảo mật (i)–(v), `/docs`, HTTP 301 | Đạt (mục 7) |

Ghi chú về môi trường: cổng 5433 đang do một container khác (`t05-backend-auth-portfolio-d5c823-postgres-1`) dùng, nên PostgreSQL kiểm thử chạy ở **127.0.0.1:55517**. Container `tj_postgres` trên cổng 5432 không bị chạm tới.

## 8. Giai đoạn 2 (T17-IMP-2), chưa làm trong bản này

1. Giới hạn kích thước theo từng nhà cung cấp dữ liệu giá (5e), theo yêu cầu của DO.
2. Quyết định DO về rò rỉ 429 của ứng dụng (mục 5d). Nếu DO chọn sửa ứng dụng, đó là một việc riêng.
3. Tạo chứng chỉ TLS khi khởi động, vào volume (không nằm trong image).
4. Địa chỉ IP trong audit: hiện là IP của Nginx (`request.client.host`). Cần cấu hình proxy đáng tin cậy trước khi audit theo IP có ý nghĩa.
5. Healthcheck của `edge` chưa phản ánh DB. Cân nhắc gộp trạng thái backend vào điều kiện sẵn sàng của biên.
6. Image chạy `uvicorn` trực tiếp; chưa có cấu hình workers, chưa có giới hạn tài nguyên trong compose.
7. Xem xét bỏ cảnh báo `useradd`/`pip` lúc build (không ảnh hưởng chức năng).
8. Quyết định về nơi lưu `deploy/.env` và sao lưu volume PostgreSQL.

## 9. Lệnh vận hành thường dùng

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml ps -a"
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml logs --tail 50 backend"
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml down"
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-t17-impl-ce72222/deploy && docker compose -f compose.yaml down -v --rmi local"
```

`down` giữ volume dữ liệu. `down -v` xóa dữ liệu demo.
