# Triển khai bản demo đóng gói (T17, giai đoạn 1 và sửa 1b)

Tài liệu này mô tả bản demo chạy bằng Docker Compose: PostgreSQL 17, lệnh migrate, backend không chạy bằng root, dịch vụ dọn phiên, giao diện production (Vite build, phục vụ file tĩnh) và Nginx HTTPS tự ký. Phạm vi và cấu hình nằm trong [deploy/](../../deploy/). Môi trường phát triển hằng ngày vẫn theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md) và [compose.dev.yaml](../../compose.dev.yaml).

Lệnh dưới đây chạy trong **WSL Ubuntu** (Docker Compose v2) từ thư mục `deploy/`, hoặc trên Linux. Thay `<thư-mục-dự-án>` bằng đường dẫn WSL của worktree (ví dụ `/mnt/c/iprm-t17-impl-17fd9c3`). Đường dẫn không được chứa ký tự `&` khi chạy Docker qua WSL.

## 1. Cổng và thành phần

| Dịch vụ | Image | Publish ra máy host | Ghi chú |
|---|---|---|---|
| `edge` | `deploy/nginx` (Nginx 1.27, HTTPS tự ký tạo lúc khởi động) | **Có**: `127.0.0.1:8080` (HTTP, chuyển hướng) và `127.0.0.1:8443` (HTTPS) | Cổng duy nhất ra ngoài |
| `frontend` | `frontend/Dockerfile` (Node 22 build, Nginx không root phục vụ `dist`) | Không | Cổng 8080 trong mạng compose, có healthcheck |
| `backend` | `backend/Dockerfile` (Python 3.12, uid 10001) | Không | `uvicorn` cổng 8000, healthcheck kiểm tra DB |
| `migrate` | Cùng image backend | Không | Chạy `alembic upgrade head` một lần, thoát 0 |
| `maintenance` | Cùng image backend | Không | Dọn phiên hết hạn mỗi giờ (mục 5b) |
| `postgres` | `postgres:17` | Không | Volume `iprm-demo_iprm_demo_pgdata` |

Dịch vụ có tiến trình lâu dài (`postgres`, `backend`, `maintenance`, `frontend`, `edge`) là **5 dịch vụ**. Mọi dịch vụ trong số này đều có healthcheck. `migrate` không lâu dài và thoát 0.

Chỉ `edge` có cổng publish, và chỉ trên `127.0.0.1`. PostgreSQL không mở cổng ra máy host. Cổng 5432 của máy (dịch vụ khác) và `compose.dev.yaml` không bị ảnh hưởng.

## 2. Chuẩn bị

Tạo bí mật cho lần chạy đầu. Lệnh tạo `deploy/.env` với `SECRET_KEY` và `POSTGRES_PASSWORD` ngẫu nhiên, quyền 600, không in giá trị ra màn hình, và không ghi đè file có sẵn:

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && sh gen-secrets.sh"
```

Trên Windows PowerShell không dùng WSL, có thể dùng bản tương đương `deploy/gen-secrets.ps1`.

`SECRET_KEY` mẫu trong [.env.example](../../deploy/.env.example) bị từ chối khi khởi động (mục 5c). File `deploy/.env` không được commit (đã có trong `.gitignore`). Mỗi worktree có `deploy/.env` riêng.

## 3. Build và chạy

Dựng sạch (xóa volume dữ liệu demo, build không dùng cache, chạy):

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v && docker compose -f compose.yaml build --no-cache && docker compose -f compose.yaml up -d"
```

Kiểm tra trạng thái (kỳ vọng: `postgres`, `backend`, `maintenance`, `frontend`, `edge` ở trạng thái `healthy`; `migrate` ở trạng thái `exited` với mã 0):

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
```

Mở `https://localhost:8443` và chấp nhận chứng chỉ tự ký. Trình duyệt sẽ cảnh báo vì chứng chỉ không do CA tin cậy ký.

**Lưu ý về `down -v --rmi local`.** Lệnh này xóa cả thẻ `:local` lẫn mọi thẻ khác trỏ tới cùng image. Lần kiểm chứng 1b đã làm mất các thẻ đối chứng `:17fd9c3` theo cách này và phải dựng lại từ đúng SHA. Khi cần giữ image đối chứng, dùng `down -v` (không `--rmi`) và gắn thẻ riêng trước khi dựng lại.

### Kết quả đo hai vòng dựng sạch (sửa 1b)

Mỗi vòng: `down -v`, `build --no-cache`, `up -d`, đợi đủ 5 dịch vụ lâu dài ở trạng thái `healthy`.

| Vòng | Thời gian build (s) | Thời gian đến khi 5/5 healthy (s) | Dịch vụ lâu dài healthy | Migrate |
|---|---|---|---|---|
| 1 | 42 | 18 | 5/5 | exited 0 |
| 2 | 46 | 20 | 5/5 | exited 0 |

Build chạy trên WSL2 cùng máy, base image đã có sẵn trong cache của Docker (chỉ pull lần đầu). Mỗi vòng dùng thư mục `deploy/` và volume mới.

## 4. Healthcheck và phục hồi khi PostgreSQL dừng

Backend có healthcheck kiểm tra PostgreSQL thật, không chỉ tiến trình: `python -m app.maintenance db-check` chạy `SELECT 1` qua `DATABASE_URL`, mỗi 10 giây. Endpoint `GET /api/v1/health` không đổi và không đụng DB (theo hợp đồng D20), nên nó vẫn trả 200 khi DB dừng. Dùng trạng thái `healthy` của backend, không dùng `/api/v1/health`, để biết DB có sẵn sàng hay không.

Các bước đã thực hiện (kết quả đo ở vòng 1 giai đoạn 1, chưa đo lại ở 1b vì không đổi phần này):

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml stop postgres"
```

- Sau khoảng 30 giây: `backend` và `maintenance` chuyển sang `unhealthy`. `edge` vẫn `healthy` vì healthcheck của edge chỉ gọi `/api/v1/health`.
- `docker compose exec backend python -m app.maintenance db-check` trả mã 3 và in: "Chưa kết nối được PostgreSQL." (không in chuỗi kết nối).

Phục hồi:

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml start postgres"
```

- Sau khoảng 10 giây sau khi PostgreSQL trả lời: `backend` trở lại `healthy`, không cần khởi động lại backend.

## 5. Bảo mật và các điểm 5a–5d

### 5a. Giới hạn kích thước thân yêu cầu (413)

- Ngưỡng: **64 KB** (`client_max_body_size 64k`, [deploy/nginx/default.conf](../../deploy/nginx/default.conf)).
- Lý do: thân JSON lớn nhất API hiện nhận là vài trăm byte (tên và ghi chú danh mục tối đa 500 ký tự, mật khẩu tối đa 128 ký tự). 64 KB dư nhiều cho mọi yêu cầu hợp lệ và chặn yêu cầu phình bộ nhớ.
- Phản hồi: JSON cùng dạng với hợp đồng lỗi, mã `payload_too_large`, HTTP 413.
- Kết quả đo (giai đoạn 1): thân 70 000 byte gửi tới `POST /api/v1/auth/login` và `POST /api/v1/portfolios` (đã đăng nhập, có CSRF) đều trả **413** `payload_too_large`. Thân 60 000 byte vượt qua Nginx và tới ứng dụng (trả 401).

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

**Tái hiện (giai đoạn 1, trước khi thêm giới hạn Nginx).** Tài khoản tồn tại và email không tồn tại, mỗi bên sáu lần sai mật khẩu qua HTTPS:

| Lần sai | Tài khoản tồn tại | Email không tồn tại |
|---|---|---|
| 1–5 | 401 `invalid_credentials` | 401 `invalid_credentials` |
| 6 | **429 `too_many_attempts`**, `Retry-After: 900` | 401 `invalid_credentials` |

Kết luận: với cùng một chuỗi thử, phản hồi 429 của ứng dụng **phân biệt được** tài khoản có tồn tại (đã khóa sau 5 lần sai) với email không tồn tại (không bao giờ 429). Đây là rò rỉ khả năng liệt kê tài khoản. Ứng dụng không bị sửa, theo yêu cầu.

**Giới hạn ở Nginx (S4, chỉ đường `POST /api/v1/auth/login`).** `limit_req_zone` theo IP, **5 yêu cầu mỗi phút, `burst=5 nodelay`**, không đổi so với giai đoạn 1. Yêu cầu bị từ chối trả **429 với thân JSON cùng định dạng lỗi của ứng dụng** và tiêu đề `Retry-After`:

```json
{"error":{"code":"too_many_attempts","message":"Đăng nhập sai quá nhiều lần. Thử lại sau.","details":[],"request_id":"<id>","retry_after_seconds":12}}
```

Tiêu đề: `Content-Type: application/json`, `Retry-After: 12` (thời gian để bucket nạp lại một yêu cầu, 60/5 giây), `Cache-Control: no-store`. Thân khớp định dạng lỗi của ứng dụng; khác ở `retry_after_seconds` (12 ở Nginx, 900 ở ứng dụng khi tài khoản đang khóa).

**Đo lại (sửa 1b).** Hai lượt, mỗi lượt 8 lần sai liên tiếp từ cùng IP (`127.0.0.1`), cách nhau 65 giây để bucket đầy lại. Lượt A dùng tài khoản có thật, lượt B dùng email không tồn tại:

| Lần | Lượt A (tài khoản tồn tại) | Lượt B (email không tồn tại) |
|---|---|---|
| 1–5 | 401 JSON `invalid_credentials` | 401 JSON `invalid_credentials` |
| 6 | **429 JSON `too_many_attempts`**, `Retry-After: 900` (ứng dụng) | **429 JSON `too_many_attempts`**, `Retry-After: 12` (Nginx) |
| 7–8 | 429 JSON `too_many_attempts`, `Retry-After: 12` (Nginx) | 429 JSON `too_many_attempts`, `Retry-After: 12` (Nginx) |

- Phản hồi 429 do Nginx chặn (lượt A lần 7–8 và lượt B lần 6–8) **giống hệt nhau** về mã, `Content-Type`, `Retry-After`, `Cache-Control` và thân, chỉ khác `request_id`.
- Hai lượt **không** giống nhau ở lần 6. Lượt A đã đếm 5 lần sai của tài khoản thật, nên lần 6 là 429 của ứng dụng với `Retry-After: 900`. Lượt B bị Nginx chặn ở lần 6 vì bucket chỉ nạp lại được 5 yêu cầu trong 65 giây, còn lượt A bắt đầu với bucket đầy (6 yêu cầu được qua). Đây là chênh lệch đã biết (mục 8, giới hạn 1–2), không phải lỗi của S4.

**Kết luận cho DO (quyết định cần chốt, giữ nguyên từ giai đoạn 1):**
- Giới hạn IP làm giảm số lần thử, nhưng **không** xóa rò rỉ. Ứng dụng vẫn trả 429 khác (thân và `Retry-After`) cho tài khoản tồn tại. Kẻ tấn công kiên nhẫn (một IP chậm, hoặc nhiều IP) vẫn phân biệt được.
- Sửa triệt để cần thay đổi hành vi ứng dụng. Việc này thuộc T17-IMP-2 và do DO quyết định.

### Các biện pháp khác ở biên

- `/docs`, `/redoc` và `/openapi.json` trả **404** tại Nginx. Ứng dụng vẫn phục vụ các đường này nội bộ trong mạng compose (không đổi `app/main.py`).
- HTTP (`:8080`) chuyển hướng `301` sang HTTPS (`:8443`).
- Header bảo mật: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`. **Không có HSTS** (S2, xem mục 6). Chỉ TLS 1.2 và 1.3.
- Nginx dùng `resolver` của Docker, nên khởi động được khi backend chưa sẵn sàng.

## 6. Chứng chỉ TLS và HSTS

### Chứng chỉ tự ký (S1)

- Chứng chỉ **không** được tạo lúc build. Script [deploy/nginx/40-generate-tls.sh](../../deploy/nginx/40-generate-tls.sh) chạy khi container `edge` khởi động (qua `/docker-entrypoint.d`, trước khi Nginx bắt đầu) và ghi vào volume `edge_tls`, gắn ở `/etc/nginx/tls`.
- Lần khởi động đầu (volume rỗng): tạo chứng chỉ mới, RSA 2048, SHA-256, **hiệu lực 90 ngày**, SAN `DNS:localhost, IP:127.0.0.1`, CN `localhost`.
- Khởi động lại: giữ nguyên chứng chỉ nếu còn hạn, khớp khóa riêng, và có đủ SAN. Dấu vân tay không đổi.
- Xóa volume `edge_tls` (ví dụ `docker volume rm iprm-demo_edge_tls` sau khi dừng `edge`): lần khởi động sau tạo chứng chỉ mới.
- Khóa riêng (`key.pem`, quyền 600) chỉ tồn tại trong volume trên máy chạy. Không nằm trong bất kỳ layer image nào, không nằm trong Dockerfile, không nằm trong git.

Kết quả kiểm tra (sửa 1b):

| Mục | Kết quả |
|---|---|
| Subject | `CN=localhost` |
| SAN | `DNS:localhost, IP Address:127.0.0.1` |
| Hiệu lực | 90 ngày (notBefore → notAfter, 2026-11-18 → 2027-02-16) |
| Dấu vân tay SHA-256 sau dựng sạch | `02:35:FC:9F:…:C6:FF:74` |
| Sau `restart edge` | Dấu vân tay giữ nguyên; log: "giữ chứng chỉ hiện có trong volume" |
| Sau xóa volume `edge_tls` và khởi động lại | Dấu vân tay mới `C3:7A:70:DC:…:A1:24:85`; log: "tạo chứng chỉ tự ký mới" |
| Quyền khóa riêng trong container | `-rw-------` (600), chủ sở hữu root |

### HSTS (S2): không gửi

- Bản demo **không** gửi `Strict-Transport-Security`. Lý do ghi trong [deploy/nginx/default.conf](../../deploy/nginx/default.conf): HSTS gắn với tên máy (`localhost`), không gắn với cổng, nên trình duyệt sẽ ép mọi dịch vụ khác trên `localhost` sang HTTPS trong suốt `max-age`. Chứng chỉ tự ký cũng khiến HSTS khó gỡ.
- Kiểm tra: phản hồi HTTPS (`/api/v1/health`) có `HTTP/2 200` và `x-content-type-options: nosniff`, không có dòng `strict-transport-security`.
- Môi trường thật phải đặt HSTS khi có tên miền và chứng chỉ được tin cậy. Việc đó không thuộc bản demo.

## 7. Bí mật và image

- `SECRET_KEY` và `POSTGRES_PASSWORD` lấy từ `deploy/.env` qua biến môi trường của compose. Không có `ARG`, `ENV` hay `COPY` nào đưa bí mật vào Dockerfile, và [backend/.dockerignore](../../backend/.dockerignore) loại `.env`.
- Mật khẩu PostgreSQL và `SECRET_KEY` xuất hiện trong **môi trường lúc chạy** của container (`docker inspect`). Đây là cách compose truyền biến. Không nằm trong image.
- Kết quả quét: mục 9.

## 8. Giới hạn đã biết

1. **Khóa tạm tài khoản đã biết email.** Năm lần sai liên tiếp khóa tài khoản 15 phút (`LOGIN_LOCK_MINUTES`) cho mọi IP. Kẻ tấn công biết email có thể khóa tạm tài khoản đó, và giới hạn IP không ngăn được việc này khi họ dùng nhiều IP.
2. **429 của ứng dụng vẫn phân biệt tài khoản tồn tại.** Lần sai thứ sáu của tài khoản thật nhận 429 với `Retry-After: 900`, còn email không tồn tại nhận 401 (mục 5d). Giới hạn IP của Nginx làm chậm việc dò, nhưng không đổi kết quả. Sửa ở T17-IMP-2 cùng migration 0005 (bộ đếm email lạ), theo quyết định của DO.
3. **Chứng chỉ tự ký** không được tin cậy bởi trình duyệt. Mỗi lần dựng sạch (volume `edge_tls` mới) sẽ có chứng chỉ mới với dấu vân tay mới, nên trình duyệt sẽ cảnh báo lại.
4. **Healthcheck của `edge`** chỉ gọi `/api/v1/health` và không phản ánh DB. Trạng thái DB được đọc từ `backend`.
5. **Địa chỉ IP trong audit** là IP của Nginx (`request.client.host`). Giới hạn IP của Nginx dùng IP thật (`$binary_remote_addr`), nhưng audit thì chưa.
6. **Thẻ image** có thể bị xóa khi chạy `down -v --rmi local` (mục 3).

## 9. Kiểm chứng

### Tiêu chí chấp nhận (T17-IMP-1b)

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Quét layer ba image: 0 khối `BEGIN PRIVATE KEY`, 0 khớp `SECRET_KEY` và `POSTGRES_PASSWORD`; có đối chứng dương | Đạt với ghi chú: xem bảng dưới |
| 2 | Hai lần dựng từ thư mục và volume mới; chứng chỉ SAN đúng, hiệu lực ≤ 90 ngày; khởi động lại giữ dấu vân tay; xóa volume thì tạo mới | Đạt (mục 6) |
| 3 | Phản hồi HTTPS không có HSTS | Đạt: không có `strict-transport-security` |
| 4 | Frontend healthy; số dịch vụ healthy trên tổng dịch vụ lâu dài | Đạt: **5/5** (postgres, backend, maintenance, frontend, edge) |
| 5 | 6 lần sai từ cùng IP, hai lượt; 429 của Nginx đúng định dạng, có `Retry-After`; hai lượt giống nhau | Đạt cho phản hồi do Nginx chặn (giống nhau). Lần 6 của lượt A là 429 của ứng dụng, xem mục 5d |
| 6 | Backend trên PostgreSQL riêng: ≥404 passed, 0 failed, 0 skipped; npm build và test đạt | Đạt: **406 passed, 0 failed, 0 skipped**; `build` thành công; `test` **7 passed** |
| 7 | `git diff --stat` chỉ chạm tệp của phạm vi | Xem báo cáo bàn giao (diff so với `17fd9c3`) |
| 8 | `git ls-remote` đầu nhánh = SHA bàn giao | Xem báo cáo bàn giao |

Số ca kiểm thử của cấu hình đóng gói tăng từ 25 lên 27 (thay 2 ca, thêm 4 ca cho S1, S2, S3, S4). Số ca của `test_maintenance_pg.py` giữ nguyên là 6.

### Quét bí mật theo layer (đối chứng dương)

Quét từng layer của image (giải nén, gunzip khi cần). Đối chứng dương: image `:17fd9c3` (build từ đúng SHA `17fd9c3`, Dockerfile giai đoạn 1 có khóa trong layer) phải có khối khóa riêng.

| Image | SECRET_KEY | POSTGRES_PASSWORD | `BEGIN PRIVATE KEY` | Ghi chú |
|---|---|---|---|---|
| `iprm-demo-edge:17fd9c3` (đối chứng) | 0 | 0 | **1** | Khóa tự ký giai đoạn 1 nằm trong layer, quét bắt được |
| `iprm-demo-edge:local` (sau sửa 1b) | 0 | 0 | **0** | Khóa được tạo lúc khởi động, không nằm trong image |
| `iprm-demo-backend:local` | 0 | 0 | 3 | Cả 3 khớp trong `libgnutls.so` của hệ điều hành (chuỗi hằng của thư viện, không phải khóa) |
| `iprm-demo-frontend:local` | 0 | 0 | 0 | |

- Thẻ `:17fd9c3` được dựng lại từ đúng SHA `17fd9c3` sau khi thẻ gốc bị xóa do lệnh `down --rmi` (mục 3). Dockerfile và nội dung giống hệt, nên đối chứng vẫn có giá trị.
- Lịch sử lệnh (`docker history --no-trunc`) của ba image `:local`: 0 khớp cho cả hai bí mật.
- Log `docker compose logs` của toàn stack: 0 khớp cho cả hai bí mật.
- Đối chứng cho `SECRET_KEY` và `POSTGRES_PASSWORD` không có vì không có bí mật nào trong image để bắt được. Phép quét đã được kiểm bằng đối chứng `limit_req_zone` (có trong `edge`).

### Các lệnh đã chạy (sửa 1b)

| Lệnh | Kết quả |
|---|---|
| `uv run --locked pytest` (backend, PostgreSQL 17 riêng, DB `iprm_t17_1b_<timestamp>`) | **406 passed, 0 failed, 0 skipped**, 136 s |
| `npm --prefix frontend ci` | Thành công (69 gói) |
| `npm --prefix frontend run build` | Thành công |
| `npm --prefix frontend test` | **7 passed** |
| `docker compose -f compose.yaml build --no-cache` (hai vòng) | Thành công, 42 s và 46 s |
| `docker compose -f compose.yaml up -d` (hai vòng) | 5/5 healthy sau 18 s và 20 s; migrate thoát 0 |
| Kiểm tra chứng chỉ, restart, xóa volume | Đạt (mục 6) |
| Đăng nhập sai 2 lượt × 8 lần | Đạt (mục 5d) |

Ghi chú về môi trường: cổng 5433 đang do một container khác (`t05-backend-auth-portfolio-d5c823-postgres-1`) dùng, nên PostgreSQL kiểm thử chạy ở **127.0.0.1:55518** (container `iprm-t17-1b-pgtest`, đã xóa sau khi chạy). Container `tj_postgres` trên cổng 5432 không bị chạm tới.

## 10. Giai đoạn 2 (T17-IMP-2), chưa làm trong bản này

1. Giới hạn kích thước theo từng nhà cung cấp dữ liệu giá (5e), theo yêu cầu của DO.
2. Quyết định DO và sửa 429 của ứng dụng (mục 5d, mục 8.2). Gồm bộ đếm email lạ, cần migration 0005 sau khi T11 vào main.
3. Địa chỉ IP trong audit: cấu hình proxy đáng tin cậy để audit ghi IP người dùng (mục 8.5).
4. HSTS cho môi trường thật có tên miền và chứng chỉ được tin cậy.
5. Healthcheck `edge` phản ánh trạng thái DB, hoặc gộp vào điều kiện sẵn sàng của biên.
6. Image chạy `uvicorn` trực tiếp. Chưa có cấu hình workers, chưa có giới hạn tài nguyên trong compose.
7. Xem xét bỏ cảnh báo `useradd` và `pip` lúc build (không ảnh hưởng chức năng).
8. Quyết định về nơi lưu `deploy/.env` và sao lưu volume PostgreSQL.

## 11. Lệnh vận hành thường dùng

```powershell
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml logs --tail 50 edge"
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml down"
wsl -d Ubuntu -e sh -c "cd <thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v"
```

`down` giữ volume dữ liệu và volume chứng chỉ. `down -v` xóa dữ liệu demo và chứng chỉ. Thêm `--rmi local` chỉ khi không cần giữ thẻ image nào khác (mục 3).
