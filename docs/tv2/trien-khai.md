# Triển khai bản demo đóng gói (T17, giai đoạn 1, 1b và 2)

Tài liệu này mô tả bản demo chạy bằng Docker Compose: PostgreSQL 17, lệnh migrate, backend không chạy bằng root, dịch vụ dọn phiên, giao diện production (Vite build, phục vụ file tĩnh) và Nginx HTTPS tự ký. Phạm vi và cấu hình nằm trong [deploy/](../../deploy/). Môi trường phát triển hằng ngày vẫn theo [huong-dan-chay-dev.md](./huong-dan-chay-dev.md) và [compose.dev.yaml](../../compose.dev.yaml).

Lệnh dưới đây chạy trong **WSL Ubuntu** (Docker Compose v2) từ thư mục `deploy/`, hoặc trên Linux. Thay `<thư-mục-dự-án>` bằng đường dẫn WSL của worktree (ví dụ `/mnt/c/iprm-t17-impl3-d8d11e6`). Đường dẫn không được chứa ký tự `&`.

Bản này gồm **giai đoạn 1** (đóng gói), **sửa 1b** (TLS lúc khởi động, bỏ HSTS mặc định, healthcheck frontend, 429 JSON từ Nginx), **giai đoạn 2 / T17-IMP-2** (T08+T11 vào stack, trần phản hồi nhà cung cấp, IP audit qua proxy tin cậy, công tắc HSTS, worker, giới hạn tài nguyên, cảnh báo build, `.env`, sao lưu, kịch bản bảo mật, harness nguồn giá giả lập, cổng biên theo biến) và **giai đoạn 3 / T17-IMP-3** (T14 rủi ro + quản trị + giao diện giao dịch/dashboard vào stack, bộ đếm đăng nhập sai theo email cho mọi loại tài khoản, migration `0005`, dọn `login_attempts`).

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

### Kết quả đo hai vòng dựng sạch (T17-IMP-3)

Mỗi vòng chạy trong **một thư mục mới** (worktree riêng), `deploy/.env` mới, `down -v`, `build --no-cache`, `up -d`, đợi đủ 5 dịch vụ lâu dài `healthy`.

| Vòng | Thư mục | Thời gian build (s) | Thời gian đến 5/5 healthy (s) | Migrate |
|---|---|---|---|---|
| 1 | `C:\iprm-t17-impl3-d8d11e6` (worktree của lượt) | 59 | 22 | exited 0 |
| 2 | `C:\iprm-t17-impl3-b` | 65 | 18 | exited 0 |

Frontend của vòng 1 phục vụ đúng trang một trang: `https://localhost:8443/`, `/admin` và `/portfolios/<id>/dashboard` đều trả 200 cùng `index.html` (812 byte) với tài nguyên `/assets/index-*.js`; `GET /api/v1/admin/users` chưa đăng nhập trả 401.

### Cách đo chính thức thời gian tới healthy (T17-IMP-4)

`docker compose up -d --wait` chỉ trả về khi mọi dịch vụ có healthcheck đã `healthy` (và `migrate` thoát 0), nên đo bằng `time` quanh lệnh đó; hoặc dùng [deploy/wait-healthy.sh](../../deploy/wait-healthy.sh) (`sh wait-healthy.sh [tên-project]`) / [deploy/wait-healthy.ps1](../../deploy/wait-healthy.ps1) (`.\wait-healthy.ps1 [-ProjectName ...] [-TimeoutSeconds ...]`): script in số giây đã chờ và thoát khác 0 khi quá hạn (mặc định 300 giây). Script chỉ đọc trạng thái container của đúng project nên cộng thêm 1–3 giây phí gọi lệnh; con số chính thức là `time docker compose up -d --wait`.

Hai lần dựng sạch `--no-cache` từ **thư mục và volume mới** (mỗi lần một bản sao riêng của mã nguồn, `deploy/.env` mới, cổng và dải mạng riêng):

| Vòng | Thư mục | Project | Build `--no-cache` (s) | `up -d --wait` (s) | Kết quả |
|---|---|---|---|---|---|
| A | `C:\iprm-t17-impl4-f04a` | `iprm-impl4-a` (19180/19443) | 192,4 | 17,5 | 5/5 healthy, `migrate` exited 0 |
| B | `C:\iprm-t17-impl4-f04b` | `iprm-impl4-b` (19280/19243) | 77,8 | 21,2 | 5/5 healthy, `migrate` exited 0 |

Cả hai lần: log build `--no-cache` có **0** dòng chứa `warning`. Vòng A chạy khi máy còn stack khác đang bật nên chậm hơn; vòng B là số đo sạch hơn.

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
- **Ngoại lệ tải lên nhập sao kê (IMP-3):** chỉ `POST /api/v1/portfolios/{id}/imports` có trần **3 MB** (regex neo đầu cuối trong cùng tệp cấu hình), vì tệp nhập tối đa 2 MB cộng phần multipart. Ứng dụng vẫn kiểm 2 MB (`file_too_large`, tính quota). Nginx trả 413 `payload_too_large` với message 3 MB khi vượt trần. Đường `/commit` và mọi đường khác vẫn 64 KB.

### 5b. Dọn phiên hết hạn và bộ đếm đăng nhập

- Module [backend/app/maintenance.py](../../backend/app/maintenance.py). Lệnh `python -m app.maintenance purge-sessions` và `python -m app.maintenance purge-login-attempts`.
- `purge-sessions`: xóa phiên đã hết hạn, đã thu hồi, hoặc rảnh quá `SESSION_IDLE_MINUTES`; khớp điều kiện của `resolve_session`.
- `purge-login-attempts`: xóa dòng `login_attempts` đã hết khóa (`locked_until <= now`) hoặc không khóa và `updated_at` cũ hơn `LOGIN_LOCK_MINUTES`. Cả hai lệnh in số dòng đã xóa.
- Lịch: dịch vụ `maintenance` chạy cả hai lệnh rồi ngủ 3600 giây.

### 5c. Từ chối khởi động khi SECRET_KEY là giá trị mẫu

- Kiểm tra trong [backend/docker-entrypoint.sh](../../backend/docker-entrypoint.sh), chạy trước mọi lệnh của image. Từ chối (mã 78) khi thiếu, dưới 32 ký tự, bắt đầu bằng `dev-only`, hoặc chứa mẫu `change-me`, `replace`, `thay-bang`, `placeholder`, `example`, `your-secret`, `secret-key-here`.
- Kiểm thử: `test_entrypoint_refuses_missing_short_or_placeholder_secret` (8 tham số) và `test_entrypoint_starts_command_with_strong_secret`.

### 5d. Đăng nhập: cùng ngưỡng cho mọi email

Nginx giới hạn `POST /api/v1/auth/login` theo IP: **5 yêu cầu mỗi phút, `burst=5 nodelay`**. Yêu cầu bị chặn trả **429 JSON** cùng định dạng lỗi của ứng dụng, `Retry-After: 12`, `retry_after_seconds: 12`.

Từ T17-IMP-3, ba loại tài khoản có cùng hành vi: **5 lần `401 invalid_credentials` rồi `429 too_many_attempts`** với cùng `retry_after_seconds` và header `Retry-After`, kể cả email chưa đăng ký và tài khoản bị vô hiệu hóa.

- Tài khoản có thật đang hoạt động giữ `users.failed_login_count` / `users.locked_until`.
- Email chưa đăng ký và tài khoản bị vô hiệu hóa dùng bảng `login_attempts`, khóa chính là HMAC-SHA256(SECRET_KEY, email chuẩn hóa). Không lưu email dạng rõ; ghi bộ đếm bằng `INSERT ... ON CONFLICT DO NOTHING` rồi `SELECT ... FOR UPDATE`, nên yêu cầu song song không mất lần đếm.
- Hết thời gian khóa (`LOGIN_LOCK_MINUTES`), lần đăng nhập kế tiếp trả 401 và bộ đếm về 0.
- Dòng `login_attempts` được dọn bởi `purge-login-attempts` (mục 5b).
- Đổi `SECRET_KEY` làm `key_hash` cũ vô hiệu: bộ đếm của email lạ bắt đầu lại từ 0.

Kết quả đo T17-IMP-3: tài khoản tồn tại và email không tồn tại đều cho `401 × 5` rồi `429` với `retry_after_seconds` trong [899, 900] (dung sai 1 giây); ca (d) của `deploy/kiem-tra-bao-mat.ps1` khẳng định hai loại giống nhau.

T17-IMP-4 thêm giới hạn số lần băm chạy đồng thời (`LOGIN_HASH_CONCURRENCY`, mặc định 1 mỗi tiến trình) để tải đăng nhập sai không làm cạn kết nối cơ sở dữ liệu hay trần bộ nhớ; ngưỡng, thời gian khóa và thân lỗi giữ nguyên. Chi tiết và số đo: mục 8.12.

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

Đo lại ở T17-IMP-4 trên project `iprm-impl4-a` (`:19443`), sau khi sửa hướng dẫn trong README:

| Bước | Lệnh | Header `strict-transport-security` |
|---|---|---|
| Ban đầu (0) | — | không có |
| Đặt `EDGE_HSTS_MAX_AGE=31536000` | `docker compose restart` (không tạo lại container) | **không có** (lệnh này giữ nguyên biến môi trường của container cũ) |
| Vẫn giá trị đó | `docker compose up -d edge` | `max-age=31536000` |
| Đặt lại `0` | `docker compose up -d edge` | không có |

## 7. Bí mật và image

- `SECRET_KEY` và `POSTGRES_PASSWORD` lấy từ `deploy/.env` qua biến môi trường của compose. Không có `ARG`, `ENV` hay `COPY` nào đưa bí mật vào Dockerfile; [backend/.dockerignore](../../backend/.dockerignore) loại `.env`.
- Mật khẩu PostgreSQL và `SECRET_KEY` xuất hiện trong **môi trường lúc chạy** của container (`docker inspect`) — cách compose truyền biến; không nằm trong image.
- Kết quả quét layer (mục 9.1).

## 8. Vận hành (T17-IMP-2)

### 8.1. Worker và đồng bộ giá

- `WEB_CONCURRENCY` (mặc định **2**) truyền vào `uvicorn --workers`. Dùng chung image, cùng khóa tư vấn PostgreSQL của lượt đồng bộ giá.
- Luồng demo (có giao dịch, dashboard, rủi ro) chạy thành công với 2 worker: **67/67 bước PASS**.
- Hai `POST /api/v1/admin/price-sync` đồng thời (harness T18, `WEB_CONCURRENCY=2`): **10/10 lần** đúng một `202` và một `409 sync_already_running`.
- Supervisor của uvicorn giết worker không trả lời ping trong `UVICORN_TIMEOUT_WORKER_HEALTHCHECK` giây (mặc định **30**; uvicorn mặc định 5). Với 5 giây, một đoạn tính toán giữ GIL trên 5 giây làm worker bị giết (log `Child process [N] died`), các request đang chạy trên worker đó thành 502 ở edge. Đánh đổi: worker treo thật được phát hiện chậm hơn. Biên bản đo và hạn chế: [docs/tv2/qa/dot7-worker-healthcheck.md](qa/dot7-worker-healthcheck.md). Nếu thấy `Child process ... died` khi tải nặng, đo lại trước khi đổi giá trị.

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
| backend | 76,80% | 303,8 MiB | 1,50 | **1024M** |
| maintenance | 75,51% (lúc khởi động) | 52,5 MiB | 1,50 | 128M |
| postgres | 5,68% | 46,4 MiB | 0,50 | 256M |
| edge | 3,53% | 19,0 MiB | 0,25 | 64M |
| frontend | 2,32% | 14,9 MiB | 0,25 | 64M |
| migrate | dùng chung image backend | — | 1,00 | 512M |

> **Lưu ý về cột bộ nhớ:** các số đo trong bảng được ghi khi trần backend còn 512M; trần hiện hành là 1024M (mục 8.14). Dòng backend ghi trần hiện hành, không phải trần lúc đo.

Giá trị nằm ở `deploy.resources.limits` trong [deploy/compose.yaml](../../deploy/compose.yaml); đã kiểm `docker inspect` thấy `HostConfig.Memory`/`NanoCpus` đúng. Bộ nhớ làm tròn lên mốc 64/128/256/512 MiB để chừa chỗ cho lúc khởi động (PostgreSQL, migrate). So với T17-IMP-2, `maintenance` tăng CPU từ 1,00 lên 1,50 vì đỉnh đo được 75,51%; các giới hạn khác giữ nguyên và vẫn đủ (backend 303,8 MiB < 512M).

**Trần bộ nhớ backend đổi 512M → 768M ở T17-IMP-4.** Đo lại theo tải đăng nhập đồng thời (mục 8.12): đỉnh 450 MiB với `LOGIN_HASH_CONCURRENCY=1` và `WEB_CONCURRENCY=2` (bốn lần băm Argon2id 64 MiB chồng nhau là 512M không đủ chỗ). Quy tắc đỉnh ×1,5 làm tròn lên: 450 × 1,5 = 675 → **768M**. Các giới hạn khác không đổi. Trần này sau đó được nâng lên **1024M**, xem mục 8.14.

### 8.4. Cảnh báo build

Build `--no-cache` image backend tại giai đoạn 1 (trước sửa):

| Cảnh báo | Nguồn | Xử lý |
|---|---|---|
| `WARNING: Running pip as the 'root' user ...` | `pip install uv` chạy bằng root trong Dockerfile | Sửa: thêm `--root-user-action=ignore` |
| `useradd warning: app's uid 10001 is greater than SYS_UID_MAX 999` | `useradd --system` với UID 10001 | Sửa: dùng tài khoản thường (`useradd --uid 10001 ... --no-create-home`), bỏ `--system` |
| Sau sửa | — | **0 cảnh báo** trong log build `--no-cache` (đếm `warning` = 0) |

Build backend/frontend/edge sau sửa: không còn hai cảnh báo trên. (Log build của hai vòng dựng sạch ở mục 3.)

### 8.5. Nơi lưu `deploy/.env`, quyền truy cập, xoay khóa

- Vị trí `deploy/.env` (đã `.gitignore`); không nằm trong image (`backend/.dockerignore`) và không nằm trong dump PostgreSQL (chỉ dữ liệu DB).
- Quyền: WSL/Linux `600`; trên Windows giới hạn ACL cho tài khoản đang chạy.
- Xoay `SECRET_KEY`: sửa `.env`, `docker compose up -d backend maintenance edge`; mọi phiên bị vô hiệu và bộ đếm `login_attempts` bắt đầu lại từ 0 (khóa HMAC đổi). Không chạy `gen-secrets --force` trên volume còn dữ liệu vì đổi cả `POSTGRES_PASSWORD`.
- Xoay mật khẩu PostgreSQL: `docker compose exec postgres psql -U iprm -d iprm` rồi `\password iprm`; cập nhật `.env` và `up -d`.
- `gen-secrets` chỉ ghi đè khi có `--force`/`-Force` (đã kiểm bằng test chạy script).

### 8.6. Sao lưu và khôi phục

`deploy/backup.ps1`/`backup.sh` chạy `pg_dump -Fc` trong container `postgres`, ghi `deploy/backups/iprm_<UTC>.dump` (thư mục đã `.gitignore`). Quy trình khôi phục ở README mục 3.5.

Kết quả đo (T17-IMP-2):

| Số dòng | Trước sao lưu | Sau `down -v` + `up` + khôi phục (maintenance dừng) |
|---|---|---|
| users | 17 | 17 |
| portfolios | 9 | 9 |
| transactions | 2 | 2 |
| price_history | 20 | 20 |
| assets | 4 | 4 |
| audit_logs | 112 | 112 |
| login_attempts | 5 | 5 |

Tệp dump 39 287 byte; tìm giá trị `SECRET_KEY`/`POSTGRES_PASSWORD` trong dump: 0. Sau khi khôi phục xong và cho `maintenance` chạy một vòng, `login_attempts` còn 4 vì một dòng đã hết khóa bị `purge-login-attempts` xóa — đúng hành vi dọn, không phải mất dữ liệu khôi phục.

### 8.7. Cổng biên theo biến và hai project song song

- `EDGE_HTTP_PORT`/`EDGE_HTTPS_PORT` (mặc định 8080/8443) dùng trong `ports`; `ALLOWED_ORIGINS` mặc định `https://localhost:<EDGE_HTTPS_PORT>`; chuyển hướng 301 dùng cùng cổng.
- Kết quả đo: project A (`iprm-demo`, `:8080`/`:8443`, mạng 10.88, volume `iprm-demo_*`) và project B (`iprm-t18`, `:8180`/`:8543`, mạng 10.91, volume `iprm-t18_*`) cùng 5/5 healthy, đăng nhập được, không dùng chung volume. Project B cần `IPRM_API_SUBNET` khác (`10.91.0.0/24`) và `ALLOWED_ORIGINS=https://localhost:8543`.
- T17-IMP-4: các script vận hành nhận tên project và truyền `-p` cho mọi lệnh compose (`-ProjectName` cho `.ps1`, `-p` cho `.sh`, hoặc biến `COMPOSE_PROJECT_NAME`; mặc định `iprm-demo`). Đo trên hai project thật (`iprm-impl4-a` và `iprm-impl4-b`, hai thư mục `deploy/` và `.env` riêng):

| Bước | Project A | Project B |
|---|---|---|
| Trước khi seed B | `assets=4 price_history=20 users=1` | `assets=0 price_history=0 users=0` |
| Sau `demo-seed.ps1 -ProjectName iprm-impl4-b` | **không đổi** `4 / 20 / 1` | `4 / 20 / 1` (quản trị `admin-b@example.com`) |
| `backup.ps1 -ProjectName iprm-impl4-b` | không đổi | tệp `backups/iprm_20261119T052834Z.dump` (30 616 byte), nội dung có `admin-b@example.com`, **không** có `admin@example.com` |
| `sh backup.sh` **không** tham số | — | in "project iprm-demo" rồi báo không có dịch vụ `postgres` (đúng là project mặc định, không phải B) |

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

`deploy/kiem-tra-bao-mat.ps1` chạy 7 ca, mỗi ca có kiểm âm: (a) cookie sau đăng xuất, (b) B đọc danh mục A, (c) thiếu CSRF, (d) đăng nhập sai liên tiếp, (e) thân 65 KB, (f) người khác gọi `/risk` của danh mục, (g) quyền `/admin/users`. Kết quả T17-IMP-3: **34/34 bước PASS**, thoát 0.

Ca (d) so sánh 429 của ứng dụng giữa tài khoản có thật và email không tồn tại: cả hai đều `401 × 5` rồi `429 too_many_attempts`, `retry_after_seconds` trong [899, 900] và lệch tối đa 1 giây. Ca (g) cần `ADMIN_PASSWORD` của tài khoản do `demo-seed` tạo.

Kiểm âm của kịch bản: bản sao cố ý đổi kỳ vọng ca (f) thành 200 → in `FAIL` và thoát **1** (33/34 bước PASS).

### 8.10. Dữ liệu demo

`deploy/demo-seed.ps1`/`demo-seed.sh`: nạp 4 mã trong `asset_catalog.json`, 20 dòng giá mẫu `--simulated`, tạo quản trị viên. Chạy hai lần: lần hai `inserted=0 unchanged=20`, `assets` vẫn 4, `price_history` vẫn 20, tài khoản giữ nguyên (idempotent).

`deploy/demo-flow.ps1`: **67/67 bước PASS** (trước T17-IMP-3 là 50; thêm 17 bước rủi ro); số liệu khớp [thu-api-t11.md](./thu-api-t11.md) (nav `1003.00`, cash `498.00`, positions `505.00`, TWR `0.30%`, phân bổ `50.35%`/`49.65%`, replay `Idempotent-Replayed: true`). Bước rủi ro gọi `/risk?period=ALL&as_of=2026-10-15`: Volatility và Sharpe `insufficient_data`/`insufficient_observations` với 2 quan sát, MDD `0.50` với 3 điểm, tập trung AAPL 50,35% và tiền mặt 49,65% (khớp chéo bước phân bổ).

### 8.11. Rủi ro còn lại của bộ đếm đăng nhập

- Bảng `login_attempts` tăng theo số email lạ được thử giữa hai lần dọn. `purge-login-attempts` xóa dòng hết khóa hoặc không khóa đã cũ, chạy mỗi giờ cùng `maintenance`; Nginx giới hạn 5 yêu cầu đăng nhập mỗi phút mỗi IP nên tốc độ tăng bị chặn.
- Bộ đếm của email lạ là theo email, không theo IP: kẻ tấn công đổi email liên tục thì mỗi email có bộ đếm riêng; giới hạn IP của Nginx mới là lớp chặn tốc độ.
- Đổi `SECRET_KEY` làm toàn bộ bộ đếm email lạ cũ vô hiệu (khóa HMAC mới), đây là chủ ý.

### 8.12. Tải đồng thời của đăng nhập (T17-IMP-4)

**Hiện tượng.** 100 yêu cầu `POST /api/v1/auth/login` sai mật khẩu cho **một** email, gửi đồng thời, gọi thẳng backend trong mạng Compose (bỏ qua giới hạn 5 yêu cầu/phút của Nginx), trên nền `7626d69`: có lần trả 500 và có lần một tiến trình uvicorn bị thay thế giữa lúc đang phục vụ.

**Cách đo.** Client chạy trong container riêng cùng mạng (`python3`, `ThreadPoolExecutor` + `threading.Barrier` để 100 hoặc 300 yêu cầu cùng xuất phát), không dùng chung container backend nên không làm sai lệch số đo CPU/bộ nhớ. Mỗi lần: xóa bộ đếm trước khi bắt đầu, lấy `docker inspect` (RestartCount, OOMKilled, StartedAt, PID), danh sách PID của tiến trình cha + worker đọc từ `/proc`, `docker stats` mỗi 0,5 giây, và đếm `OperationalError`/`TimeoutError`/`internal_error` trong nhật ký backend.

Kết quả trên `7626d69`, 100 yêu cầu đồng thời, 5 lần cho mỗi loại tài khoản:

| Loại tài khoản | Lần | 401 | 429 | 5xx | Lỗi tầng vận chuyển | PID worker trước → sau | Đỉnh bộ nhớ | Thời gian |
|---|---|---|---|---|---|---|---|---|
| email chưa đăng ký | 1 | 4 | 14 | 9 | 73 | `15 16` → `15 2476` | 511,9 MiB | 22,3 s |
| | 2 | 5 | 56 | 14 | 25 | `15 2476` → `15 4487` | 512,0 MiB | 33,1 s |
| | 3 | 5 | 52 | 43 | 0 | không đổi | 511,9 MiB | 32,4 s |
| | 4 | 5 | 73 | 22 | 0 | không đổi | 512,0 MiB | 24,3 s |
| | 5 | 5 | 92 | 3 | 0 | không đổi | 494,4 MiB | 25,1 s |
| tài khoản vô hiệu hóa | 1 | 5 | 92 | 3 | 0 | không đổi | 511,9 MiB | 32,6 s |
| | 2 | 5 | 82 | 13 | 0 | không đổi | 512,0 MiB | 24,4 s |
| | 3 | 5 | 85 | 10 | 0 | không đổi | 512,0 MiB | 25,5 s |
| | 4 | 4 | 15 | 11 | 70 | `15 4487` → `15 3039` | 512,0 MiB | 18,4 s |
| | 5 | 5 | 59 | 3 | 33 | `15 3039` → `15 4468` | 512,0 MiB | 33,8 s |
| tài khoản có thật, đang hoạt động | 1–5 | 5 | 95 | **0** | 0 | không đổi | 72,6–265,0 MiB | 3,2–5,8 s |

Trong 15 lần: `RestartCount = 0`, `OOMKilled = false` (container không chết), nhưng **4 lần worker bị thay** — chỉ ở hai loại mà mọi yêu cầu đều phải băm. Mọi 500 đều là `TimeoutError` của SQLAlchemy, và số 500 bằng đúng số `TimeoutError` trong nhật ký.

Cùng phép đo trên `d8d11e6` (trước T17-IMP-3, chưa có bảng `login_attempts`):

| Loại | Lần | 401 | 429 | 5xx | PID | Đỉnh bộ nhớ |
|---|---|---|---|---|---|---|
| tài khoản có thật | 1–5 | 5 | 95 | 0 | không đổi | 247,9–292,2 MiB |
| email chưa đăng ký (bổ sung) | 1 | 100 | 0 | 0 | không đổi | 511,9 MiB |
| | 2 | 89 | 0 | 11 | không đổi | 511,8 MiB |
| | 3 | 100 | 0 | 0 | không đổi | 512,0 MiB |

**Nguyên nhân (chứng minh bằng số đo, không phải suy đoán).** Hai nguyên nhân cùng xảy ra trên cùng một đường mã:

1. **Giữ kết nối cơ sở dữ liệu trong lúc băm.** `login()` tìm người dùng (mở kết nối) rồi mới gọi `burn_password_check`/`verify_password`; phiên giữ kết nối tới lúc commit, nên mỗi kết nối bị chiếm suốt 0,1–1 giây băm khi CPU bão hòa. Mỗi worker có pool 5 + 10 kết nối tràn với `pool_timeout` 10 giây; mỗi worker chạy tới 40 yêu cầu song song trong threadpool, nên các yêu cầu sau chờ kết nối quá 10 giây → `TimeoutError` → 500 `internal_error`. Bằng chứng: số 500 bằng đúng số `TimeoutError`; loại tài khoản đang hoạt động (sau 5 lần đầu bị khóa thì **không băm** nữa) không có 500 nào và bộ nhớ chỉ 72–265 MiB.
2. **Băm đồng thời làm cạn bộ nhớ và làm worker mất nhịp kiểm tra.** Mỗi lần băm giữ khoảng 64 MiB. Khi cả 100 yêu cầu đều băm, đỉnh bộ nhớ chạm trần 512 MiB của container (đo được 511,9–512,0 MiB ở mọi lần của hai loại phải băm; lần 5 của email chưa đăng ký là 494,4 MiB), CPU chạm trần 1,50 (đo 156–196 %). Cgroup `memory.max` bị chạm 20 718 lần (`memory.events`) nhưng `oom_kill = 0`, tức **không phải** kernel giết vì OOM. Uvicorn 0.54 kiểm tra sức khỏe worker mỗi 0,5 giây qua pipe với hạn 5 giây (`timeout_worker_healthcheck = 5`); worker bận băm, thiếu CPU và bộ nhớ, không kịp trả lời nhịp đó nên tiến trình cha `SIGKILL` rồi dựng worker mới — nhật ký chỉ ghi `Child process [16] died`, không có traceback. Đó là các lần client nhận `RemoteDisconnected` và PID worker đổi.
3. **Không phải lỗi mới của T17-IMP-3.** Trên `d8d11e6` tài khoản có thật cũng sạch (248–292 MiB) vì đường mã đó không băm khi đã khóa; email chưa đăng ký trên nền cũ vẫn chạm trần 512 MiB và có lần 11 × 500. Đường băm giữ kết nối có từ trước; T17-IMP-3 làm nó lộ ra ở cả ba loại vì email lạ và tài khoản vô hiệu hóa cũng băm rồi mới ghi bộ đếm.

**Cách sửa.**

- Thêm `LOGIN_HASH_CONCURRENCY` (mặc định **1**) là số lần băm chạy đồng thời **trong một tiến trình**; cả container là `WEB_CONCURRENCY × LOGIN_HASH_CONCURRENCY`. Semaphore và context manager `login_slot` nằm ở [backend/app/api/deps.py](../../backend/app/api/deps.py), được lấy **ngay đầu thân endpoint** `POST /auth/login` — trước khi phiên chạm kết nối đầu tiên — nên yêu cầu đang chờ không giữ kết nối và không lấp hàng đợi kết nối.
- Lấy chỗ băm trong cùng luồng xử lý yêu cầu, không qua dependency riêng. Đã thử cách đặt nó thành một dependency đồng bộ: cách đó làm cạn threadpool (40 luồng mỗi tiến trình) và **treo cả 100 yêu cầu** (đo được 100 lỗi hết thời gian, 0 phản hồi, bộ nhớ chỉ 290 MiB) — ghi lại để người sau không lặp lại.
- Trần bộ nhớ backend **512M → 768M**: đỉnh đo được với cấu hình mới là 450 MiB, theo quy tắc đỉnh × 1,5 rồi làm tròn lên (450 × 1,5 = 675 → 768M). Không đổi `pool_size`/`max_overflow`: số kết nối đồng thời của đăng nhập giờ bị chặn bởi số chỗ băm (≤ 2 cho cả container) nên pool 5 + 10 mỗi worker là dư.
- Không đổi ngưỡng 5 lần, thời gian khóa 15 phút, mã lỗi hay thân lỗi; `burn_password_check` vẫn chạy cho cả ba loại.

**Sau khi sửa** (cùng harness, mỗi mức 10 lần, `LOGIN_HASH_CONCURRENCY=1`, trần 768M):

| Loại tài khoản | Mức | 401 | 429 | 5xx | Lỗi vận chuyển | PID worker | Đỉnh bộ nhớ | Thời gian |
|---|---|---|---|---|---|---|---|---|
| email chưa đăng ký | 100 | 5 | 95 | 0 | 0 | không đổi ở cả 10 lần | 364,7–435,5 MiB | 14,7–18,4 s |
| | 300 | 5 | 295 | 0 | 0 | không đổi ở cả 10 lần | 410,0–444,0 MiB | 44,4–53,1 s |
| tài khoản vô hiệu hóa | 100 | 5 | 95 | 0 | 0 | không đổi ở cả 10 lần | 379,3–410,6 MiB | 15,5–17,3 s |
| | 300 | 5 | 295 | 0 | 0 | không đổi ở cả 10 lần | 422,2–444,6 MiB | 46,3–51,8 s |
| tài khoản có thật | 100 | 5 | 95 | 0 | 0 | không đổi ở cả 10 lần | 258,7–309,7 MiB | 3,4–4,8 s |
| | 300 | 5 | 295 | 0 | 0 | không đổi ở cả 10 lần | 259,8–338,8 MiB | 7,8–10,3 s |

60 lần đo: `RestartCount = 0`, `OOMKilled = false`, PID tiến trình cha và hai worker giữ nguyên, đỉnh bộ nhớ lớn nhất **444,6 MiB** (58 % trần 768M), không có `TimeoutError`, `OperationalError` hay `internal_error` trong nhật ký.

**Kiểm âm.** Bỏ tạm giới hạn (đặt `LOGIN_HASH_CONCURRENCY=80`, tức mỗi tiến trình nhận gần như mọi yêu cầu) trên stack đã sửa với trần 768M, 100 yêu cầu cho email chưa đăng ký: **15 × 500** (toàn bộ là `TimeoutError`), 70 lỗi `RemoteDisconnected`, một worker bị thay (`16` → `1107`), đỉnh bộ nhớ 767,9 MiB. Đặt lại `LOGIN_HASH_CONCURRENCY=1` rồi đo lại: 5 × 401 + 95 × 429, 0 5xx, đỉnh 430,0 MiB. Như vậy chính giới hạn băm chặn lỗi, không phải việc nâng trần bộ nhớ.

Kiểm âm ở mức test: thay `with login_slot(settings):` trong `backend/app/api/v1/auth.py` bằng `if True:` rồi chạy `tests/test_login_concurrency_pg.py` → **2 failed, 3 passed**: `test_connection_pool_smaller_than_burst_returns_only_401_and_429[unknown]` (một yêu cầu trả 500 do hết thời gian chờ kết nối) và `test_hash_slots_limit_concurrent_password_hashes` (số lần băm chồng nhau đạt 15, giới hạn là 2). Hai ca `[active]` và `[inactive]` vẫn xanh. Với tài khoản có thật, yêu cầu được xếp hàng ở khóa hàng người dùng (`FOR UPDATE`) trước khi băm nên không chồng nhau; ca `[inactive]` cũng không bắt được trong lần kiểm này và nguyên nhân chưa được xác minh. Giả thuyết: nhánh này không khác về logic với nhánh email chưa đăng ký; lỗi 500 chỉ xuất hiện khi một yêu cầu chờ kết nối quá 1,0 s, nên phụ thuộc tốc độ băm trên máy. Cách xác nhận: chạy lặp mutant nhiều lần và đo thời gian băm. Không sửa test. Khôi phục bằng `git checkout` → 5 passed.

**Độ trễ một lần đăng nhập** (20 lần tuần tự, mỗi lần một email khác nhau để không bị khóa): trung vị trước sửa **106,3 ms** (email chưa đăng ký) và **107,2 ms** (tài khoản thật); sau sửa **108,2 ms** (+1,8 %) và **111,1 ms** (+3,6 %) — dưới mức 20 %.

**Cách đổi và hướng dẫn khi tải cao.** Giữ `LOGIN_HASH_CONCURRENCY=1` với trần 1024M (mục 8.14). Muốn tăng thì đo lại đỉnh bộ nhớ trước rồi nâng trần theo quy tắc ×1,5 (mỗi chỗ băm thêm khoảng 64 MiB cho mỗi tiến trình). Giới hạn 5 yêu cầu/phút mỗi IP của Nginx vẫn là lớp chặn tốc độ chính; khi tải đến từ nhiều IP, tăng `WEB_CONCURRENCY` (mỗi tiến trình có giới hạn băm riêng) rồi đo lại, thay vì nâng số chỗ băm của một tiến trình. Đăng ký (`POST /api/v1/auth/register`) cũng băm nhưng chưa đi qua giới hạn này — xem mục 10.

### 8.13. CPU của dịch vụ `maintenance` (T17-IMP-4)

`docker stats` trên container `maintenance` của stack A (`iprm-impl4-a`, trần 1,50 CPU / 128M), lấy mẫu mỗi 0,5 giây (mỗi lần `docker stats --no-stream` mất khoảng 1 giây, nên mỗi mẫu là một cửa sổ ~1 giây):

| Bối cảnh | Số mẫu | Đỉnh CPU | CPU trung bình | Bộ nhớ |
|---|---|---|---|---|
| Nhàn rỗi 5 phút (300 giây) | 150 | 100,54 % | 11,96 % | 6,3 MiB khi rảnh, đỉnh 61,8 MiB |
| Trong lúc chạy `demo-flow` (90 giây, có tạo lại container ở giữa) | 46 | 100,15 % | 14,83 % | 1,9 MiB khi rảnh, đỉnh 45,6 MiB |

Nguyên nhân, đối chiếu với nhật ký và chu kỳ:

1. **Nhịp kiểm tra sức khỏe của image.** `maintenance` không khai báo healthcheck riêng nên dùng `HEALTHCHECK` của image backend: `python -m app.maintenance db-check` mỗi **10 giây**. Mỗi lần là một tiến trình Python mới: nạp mô-đun, mở kết nối PostgreSQL, thoát — khoảng 0,5–1 giây một lõi CPU và RSS tới ~50 MiB. Đúng với số đo: 26/150 mẫu vượt 20 %, khoảng cách giữa các đỉnh chủ yếu **10–12 giây**, giữa các đỉnh CPU là **0,00 %**.
2. **Đầu mỗi chu kỳ giờ.** Lệnh `while true; do purge-sessions; purge-login-attempts; sleep 3600; done` khởi động **hai** tiến trình Python liên tiếp. Nhật ký container (giờ UTC) ghi hai dòng cách nhau 1,5 giây: `05:35:21 Đã xóa 1 phiên…`, `05:35:22 Đã xóa 0 bộ đếm…`; hai mẫu liền nhau quanh mốc đó đều 100,1 % rồi trở về 0.
3. Vì container vừa `up -d` là vừa bắt đầu chu kỳ, đo CPU ngay sau khi dựng stack **trong lúc** chạy `demo-flow` sẽ thấy ~99 % — nhưng đó là chi phí khởi động của hai tiến trình dọn, không phải do luồng demo: `demo-flow` không gọi `maintenance`, và giữa các đỉnh CPU bằng 0.

**Kết luận:** đây là chi phí khởi động lặp lại, mỗi lần dưới 1 giây (riêng đầu chu kỳ 2–3 giây), không phải lỗi tiêu tốn CPU liên tục, nên **không đổi cấu hình**. Muốn giảm nền CPU thì thay healthcheck của `maintenance` bằng phép kiểm nhẹ hơn (xem mục 10).

### 8.14. Trần bộ nhớ backend 1024M và thử `MALLOC_ARENA_MAX`

Trần bộ nhớ backend nâng từ 768M lên **1024M** trong `deploy/compose.yaml`. Với 300 lần đăng nhập sai đồng thời, đỉnh đo trước đó trên trần 768M đã đạt 742,9 MiB, chỉ còn khoảng 25 MiB dự phòng; trần 1024M giữ dự phòng rộng hơn.

**Thử `MALLOC_ARENA_MAX=2`.** Cùng trần 1024M, 300 email chưa đăng ký (mỗi lần một email mới), 5 lần mỗi cấu hình, xen kẽ:

| Cấu hình | Đỉnh bộ nhớ (5 lần) | Trung vị đỉnh | Thời gian trung vị |
|---|---|---|---|
| không đặt biến | 499,8 – 599,5 MiB | 513,4 MiB | 57,9 s |
| `MALLOC_ARENA_MAX=2` | 561,6 – 637,2 MiB | 570,9 MiB | 71,5 s |

Trung vị đỉnh với biến cao hơn 11 %, thời gian chạy dài hơn 23 %. Tiêu chí giữ biến là giảm trung vị đỉnh ít nhất 25 % và thời gian không tăng quá 10 %. Cả hai điều kiện đều không đạt, nên biến **không** được đưa vào `compose.yaml`.

**Kiểm cuối trên cấu hình giữ lại** (trần 1024M, không biến). Mỗi mức 3 lần, email hoặc tài khoản mới mỗi lần:

| Loại tài khoản | Số yêu cầu | Đỉnh bộ nhớ (3 lần) | Trung vị đỉnh | Thời gian trung vị |
|---|---|---|---|---|
| email chưa đăng ký | 100 | 449,2 – 487,6 MiB | 481,3 MiB | 20,4 s |
| email chưa đăng ký | 300 | 506,4 – 523,5 MiB | 516,0 MiB | 49,8 s |
| tài khoản đang hoạt động | 100 | 315,4 – 399,5 MiB | 396,5 MiB | 9,3 s |
| tài khoản đang hoạt động | 300 | 381,7 – 399,6 MiB | 396,6 MiB | 9,7 s |
| tài khoản vô hiệu hóa | 100 | 436,8 – 523,6 MiB | 465,8 MiB | 20,5 s |
| tài khoản vô hiệu hóa | 300 | 493,1 – 527,5 MiB | 506,7 MiB | 51,3 s |

Mọi lần chạy đều có đúng 5 × 401 rồi toàn 429, 0 mã 5xx, 0 lỗi vận chuyển, `RestartCount` 0, `OOMKilled` false, PID tiến trình cha và các worker không đổi, và 0 dòng `Traceback`, `TimeoutError`, `OperationalError` hay `internal_error` trong nhật ký backend. Đỉnh cao nhất trong 18 lần là 527,5 MiB, khoảng 51 % trần 1024M.

Tài khoản đang hoạt động và tài khoản vô hiệu hóa được tạo bằng `POST /api/v1/auth/register` (201) trước đợt tải. Tài khoản vô hiệu hóa được đặt `is_active = false` bằng một câu `UPDATE` trực tiếp trên cơ sở dữ liệu của stack đo; kiểm riêng trước khi đo chính thức cho thấy giá trị đổi từ `true` sang `false`.

Phép đo: `docker stats` dạng luồng (khoảng 2 mẫu mỗi giây) trên container backend. Client chạy trong container backend, gửi thẳng tới cổng 8000 của backend (bỏ qua Nginx), timeout 180 giây.

### 8.15. Hạn chế đã biết

Số đo lấy từ lượt đo T17-IMP-5; tệp đo không nằm trong repo.

- **Độ trễ `/api/v1/health`.** Dưới tải hỗn hợp 200 đăng nhập sai, `/health` trả chậm tới 18,1 s (4 mẫu, trung vị 3,3 s). Một lần healthcheck của Docker quá hạn 8 s (ExitCode -1) rồi tự khỏi; trạng thái cuối healthy, FailingStreak 0 (cần 3 lần liên tiếp mới thành unhealthy). Lần đo trước là 2,6 s. Nguyên nhân dự kiến: luồng chờ bộ giới hạn đăng nhập chiếm threadpool, cùng loại với hạn chế về `login_slot` đã nêu ở mục 8.12.
- **`/api/v1/auth/me`.** Chưa có số đo riêng.
- **`POST /api/v1/auth/register`.** Chưa đi qua `login_slot`. Xem mục 8.12 và mục 10 điểm 4; không lặp lại ở đây.
- **Hướng cải thiện.** Kiểm sức khỏe không đi qua threadpool. Không sửa mã ở lượt này.
- **Giới hạn đăng nhập của Nginx.** Phản hồi 429 tổng hợp của `limit_req` (5 yêu cầu mỗi phút theo IP) mang `retry_after_seconds: 12` gán cứng trong `deploy/nginx/default.conf.template`; giá trị không tự tính lại nếu đổi giới hạn, và giới hạn theo IP áp cho mọi email từ cùng IP.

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
| 2 | Toàn suite backend trên PostgreSQL riêng: 0 failed, 0 skipped, ≥ 945 + test mới | Đạt: **1019 passed, 0 failed, 0 skipped** (293,45 s), DB `t17_impl2_d3ea34f` trên PostgreSQL 17 cổng 5433 |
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

### 9.3. Tiêu chí chấp nhận T17-IMP-3

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Hợp nhất T14 `d11e2b9` bằng merge commit; ancestor thoát 0 | Đạt: merge commit `34d869c`, không xung đột |
| 2 | Ba loại tài khoản cùng chuỗi 401×5 rồi 429, cùng thân, retry trong [lock−1, lock], reset sau khóa | Đạt: `test_login_attempts_pg.py::test_three_account_kinds_lock_with_identical_responses`, không dùng sleep |
| 3 | 40 yêu cầu đồng thời cho email không tồn tại: 5×401 + 35×429, lặp 5 lần | Đạt: `test_parallel_unknown_email_counts_exactly` (5 tham số) |
| 4 | Không lộ email trong `login_attempts`/`audit_logs`; HMAC chuẩn hóa, khác email/khác khóa | Đạt: `test_email_never_appears_in_login_attempts_or_audit_logs`, `test_login_attempt_key.py` |
| 5 | Migration tạo/xóa bảng, một head `0005`, downgrade/upgrade | Đạt: `test_login_attempts_migration_single_head_and_downgrade` |
| 6 | Dọn đúng 4 loại dòng, in đúng số; kiểm âm sửa điều kiện thì fail | Đạt: `test_purge_login_attempts_keeps_locked_and_recent_rows`, `test_run_purge_login_attempts_prints_deleted_count`; kiểm âm 1 failed, khôi phục 8 passed |
| 7 | Toàn suite backend PostgreSQL, không đặt `PYTHONUTF8`, 0 failed, 0 skipped, ≥ 1083 | Đạt: **1096 passed, 0 failed, 0 skipped**, 346,58 s (DB `t17_impl3_bf6d6fb`) |
| 8 | `git grep "6 mã" -- README.md docs/tv2` không còn dòng về số mã nạp của demo | Đạt cho README (4 mã). Các dòng còn lại trong `docs/tv2` là bàn giao lịch sử của T08/T11 nói về `tests/data/asset_catalog_t08.json` (6 tài sản), không phải `asset_catalog.json` của demo |
| 9 | Hai vòng dựng sạch, 5/5 healthy, trang SPA và API 401 đúng | Đạt: vòng 1 build 59 s/22 s; vòng 2 65 s/18 s; `/`, `/admin`, `/portfolios/<id>/dashboard` trả 200 cùng `index.html`; `/api/v1/admin/users` 401 |
| 10 | `demo-seed` hai lần; `demo-flow` 0 và đủ PASS; `kiem-tra-bao-mat` 0; kiểm âm ca mới fail | Đạt: 4 mã/20 dòng không đổi; **67/67** bước demo; **34/34** bước bảo mật; bản đột biến 33/34, exit 1 |
| 11 | Hồi quy T17-IMP-2: harness, mạng, HSTS, hai project, sao lưu | Đạt: P-01/02/03 đúng; DNS backend chồng lỗi, stack thường phân giải được; không HSTS mặc định; hai project 5/5 healthy; số dòng sao lưu khớp (mục 8.6) |
| 12 | Quét bí mật ba image có đối chứng dương; 0 cảnh báo do Dockerfile repo | Đạt: backend 3 khớp gnutls (base image), frontend/edge 0; đối chứng `iprm-demo-edge:17fd9c3` = 1; build `warning` = 0 |
| 13 | `git diff --stat` đúng phạm vi | Đạt: báo cáo bàn giao |
| 14 | Dòng thêm của TV2 không có nhãn nội bộ | Đạt: báo cáo bàn giao |

### 9.4. Tiêu chí chấp nhận T17-IMP-4

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Báo cáo tái hiện trên `7626d69` (3 loại × 5 lần) và cùng phép đo trên `d8d11e6` (tài khoản thật), kết luận nguyên nhân kèm bằng chứng | Đạt: mục 8.12. Số 500 mỗi lần: email chưa đăng ký 9/14/43/22/3, tài khoản vô hiệu hóa 3/13/10/11/3, tài khoản thật 0; 4 lần worker bị thay; đỉnh 494,4–512,0 MiB; `RestartCount 0`, `OOMKilled false`, `oom_kill 0`; số 500 = đúng số `TimeoutError`. Nền `d8d11e6`: tài khoản thật 0 5xx (247,9–292,2 MiB); email chưa đăng ký vẫn chạm 512 MiB và có lần 11 × 500 |
| 2 | Sau sửa: 100 và 300 yêu cầu đồng thời, 10 lần mỗi mức cho mỗi loại: đúng 5 × 401 rồi toàn 429, 0 5xx, 0 worker mất, `OOMKilled false`, đỉnh dưới trần; kiểm âm phải tái hiện lỗi hoặc làm test fail | Đạt: mục 8.12. 60 lần đều đúng chuỗi 401/429, 0 5xx, PID không đổi, `RestartCount 0`, đỉnh lớn nhất 444,6 MiB (58 % trần 768M). Kiểm âm ở container (giới hạn 80): 15 × 500, 70 `RemoteDisconnected`, một worker bị thay, đỉnh 767,9 MiB; ở mức test: 2 failed, 3 passed rồi khôi phục 5 passed |
| 3 | Trung vị một lần đăng nhập không tăng quá 20 % so với `7626d69` | Đạt: 106,3 → **108,2 ms** (+1,8 %) cho email chưa đăng ký; 107,2 → **111,1 ms** (+3,6 %) cho tài khoản thật |
| 4 | Toàn suite backend PostgreSQL, không đặt `PYTHONUTF8`, 0 failed, 0 skipped | Đạt: **1104 passed, 0 failed, 0 skipped** (388,45 s), DB `t17_impl4_85e7f39` trên PostgreSQL 17 cổng 5433; `PYTHONUTF8` rỗng; có `sh` trong PATH nên không ca nào bị bỏ qua |
| 5 | HSTS: đặt `31536000` rồi `up -d edge` có header; đặt lại 0 thì mất; không còn câu hướng dẫn dùng `restart` để áp dụng biến môi trường | Đạt: mục 6 (bảng 4 bước, kèm chứng minh `restart` **không** áp dụng biến mới); grep toàn bộ `README.md` và `docs/tv2` không còn câu hướng dẫn dùng `restart` cho `edge` |
| 6 | Hai project song song: seed và backup đúng project đích; mặc định vẫn là `iprm-demo` | Đạt: mục 8.7 (A không đổi 4/20/1; B 0/0/0 → 4/20/1; dump B có `admin-b@example.com`, không có `admin@example.com`; `sh backup.sh` không tham số nhắm `iprm-demo`) |
| 7 | Thời gian tới healthy của hai lần dựng sạch `--no-cache`, đo bằng cách chính thức | Đạt: mục 3 — A: build 192,4 s + `up --wait` 17,5 s; B: build 77,8 s + 21,2 s; 5/5 healthy, 0 dòng `warning` |
| 8 | Bảng CPU/bộ nhớ của `maintenance` khi nhàn rỗi và khi chạy `demo-flow`, kèm nguyên nhân | Đạt: mục 8.13 — rảnh 5 phút: đỉnh 100,54 %, trung bình 11,96 %; trong `demo-flow`: đỉnh 100,15 %, trung bình 14,83 %; nguyên nhân: healthcheck `db-check` mỗi 10 giây + hai tiến trình dọn ở đầu chu kỳ, giữa các đỉnh CPU 0 % |
| 9 | Hồi quy trên stack mới: `demo-seed` hai lần idempotent, `demo-flow` 0 và đủ PASS, kiểm bảo mật 0 và đủ PASS, build `--no-cache` 0 cảnh báo, 5/5 healthy | Đạt: seed lần 2 `inserted=0 unchanged=20`, tài khoản giữ nguyên; **67/67** bước demo; **34/34** bước bảo mật; 0 dòng `warning`; 5/5 healthy |
| 10 | `git diff --stat` chỉ gồm tệp được phép; dòng thêm không có nhãn nội bộ | Đạt: báo cáo bàn giao |

## 10. Việc còn lại sau T17-IMP-3 và T17-IMP-4

1. Healthcheck `edge` phản ánh DB nếu hợp đồng cho phép thêm đường kiểm tra dành riêng cho biên.
2. Chứng chỉ tin cậy và HSTS cho tên miền thật (công tắc đã có).
3. Giao diện rủi ro cho người dùng thường (T13 của TV1) và bộ kiểm Playwright (T16); không thuộc phạm vi T17.

Sau T17-IMP-4, thêm hai điểm mở:

4. `POST /api/v1/auth/register` cũng băm mật khẩu nhưng chưa đi qua giới hạn băm; một đợt đăng ký đồng thời rất lớn vẫn có thể chạm trần bộ nhớ. Muốn chặn thì áp cùng cơ chế cho endpoint đăng ký (và tính lại trần theo mục 8.3).
5. Nếu tải đăng nhập đến từ nhiều IP (Nginx chỉ chặn 5 yêu cầu/phút mỗi IP), cách tăng năng lực là tăng `WEB_CONCURRENCY` (mỗi tiến trình có giới hạn băm riêng) và đo lại bộ nhớ, không phải tăng `LOGIN_HASH_CONCURRENCY` cho một tiến trình.
6. Nền CPU của `maintenance` đến từ healthcheck `db-check` mỗi 10 giây và hai tiến trình dọn ở đầu mỗi chu kỳ (mục 8.13). Nếu cần giảm, thay healthcheck của `maintenance` bằng phép kiểm nhẹ hơn (ví dụ chỉ mở kết nối TCP tới `postgres:5432`), giữ nguyên healthcheck kiểm DB thật cho `backend`.

## 11. Lệnh vận hành thường dùng

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml logs --tail 50 edge"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v"
```

`down` giữ volume dữ liệu và volume chứng chỉ. `down -v` xóa dữ liệu demo, chứng chỉ và volume `stub_state` của harness.
