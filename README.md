# Intelligent Portfolio & Risk Management

Đồ án quản lý danh mục đầu tư và phân tích rủi ro. Backend FastAPI + PostgreSQL 17, giao diện React/TypeScript được build tĩnh, đóng gói bằng Docker Compose sau một cổng Nginx HTTPS.

**Bản này (T17, T13/T16) có:** đăng ký/đăng nhập và quản lý phiên, danh mục, giao dịch và nắm giữ, dashboard hiệu suất, định giá – hiệu suất – phân bổ, rủi ro (`getRisk`: volatility, Sharpe, MDD, tập trung, tương quan), quản trị viên với trang quản trị (tài khoản, nhật ký, trạng thái giá), danh mục mã và đồng bộ giá Twelve Data. Giao diện giao dịch/dashboard và trang quản trị chạy trong cùng stack 5 dịch vụ.

**Bổ sung T13/T16:** trang Rủi ro danh mục cho nhà đầu tư tại `/portfolios/<id>/risk`, gồm heatmap tương quan, tập trung vốn và danh sách thiếu giá; bộ kiểm Playwright cho các luồng chính. Hướng dẫn thao tác và ảnh chụp: [docs/tv1/huong-dan-su-dung.md](docs/tv1/huong-dan-su-dung.md).

Dashboard mặc định đọc API thật. Chỉ khi chạy `npm run dev` hoặc build với `VITE_DASHBOARD_DATA_SOURCE=sample`, Dashboard mới dùng dữ liệu mẫu của frontend. API vẫn có thể trả `price_source=fixture` và `is_simulated=true` (ví dụ kho giá mẫu), nên nhãn **Dữ liệu mô phỏng** vẫn có thể xuất hiện khi Dashboard đang đọc API; nhãn này không đồng nghĩa với việc đang bật chế độ `sample`.

## 1. Thành phần

| Dịch vụ | Vai trò | Cổng ra máy host |
|---|---|---|
| `edge` | Nginx 1.27, HTTPS tự ký tạo lúc khởi động, chặn `/docs` | **127.0.0.1:8080** (chuyển hướng) và **127.0.0.1:8443** (HTTPS) |
| `frontend` | Nginx không root phục vụ file tĩnh (Vite build) | Không |
| `backend` | FastAPI/uvicorn, 2 worker mặc định, healthcheck kiểm tra PostgreSQL | Không |
| `migrate` | `alembic upgrade head`, chạy một lần rồi thoát 0 | Không |
| `maintenance` | Dọn phiên hết hạn và bộ đếm đăng nhập sai mỗi giờ | Không |
| `postgres` | PostgreSQL 17, volume `iprm-demo_iprm_demo_pgdata` | Không |

Chỉ `edge` publish cổng, và chỉ trên `127.0.0.1`. Mọi lệnh Docker dưới đây chạy trong **WSL Ubuntu** (Docker Compose v2). Đường dẫn dự án không được chứa ký tự `&`.

## 2. Chạy bản demo từ đầu

> **Trước khi chạy.** `<thư-mục-dự-án>` là thư mục gốc có `README.md` và `deploy/`. Với gói bản nộp, đó là thư mục `iprm-submission-<7 ký tự SHA>/` nằm bên trong thư mục bạn đã giải nén (đường dẫn không được chứa ký tự `&`). Các lệnh dưới đây dùng tên project mặc định `iprm-demo`. Nếu máy đã có stack khác chạy hoặc bạn muốn tên riêng, thêm `-p <tên-project>` vào **mọi** lệnh `docker compose` ở mục 2.2 và 3.1, và `-ProjectName <tên-project>` cho `demo-seed.ps1`, `wait-healthy.ps1`, `backup.ps1` (xem mục 3.2). Tên image `iprm-demo-*:local` đặt cứng, nên lệnh build luôn ghi đè image cùng tên của stack khác.

### 2.1. Tạo bí mật

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && sh gen-secrets.sh"
```

Lệnh tạo `deploy/.env` với `SECRET_KEY` và `POSTGRES_PASSWORD` ngẫu nhiên, quyền `600`, không in giá trị. Lệnh **không ghi đè** `.env` có sẵn; dùng `--force` (PowerShell: `-Force`) chỉ khi muốn tạo lại (xem mục 3.6). File `.env` đã nằm trong `.gitignore`.

### 2.2. Build và chạy

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml build && docker compose -f compose.yaml up -d --wait"
```

`--wait` trả về khi mọi dịch vụ có healthcheck đã `healthy` (và `migrate` thoát 0); đây là cách đo thời gian tới healthy chính thức:

```powershell
# Đo bằng --wait (một dòng, in số giây)
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && time docker compose -f compose.yaml up -d --wait"

# Hoặc dùng script có sẵn: in số giây đã chờ, thoát khác 0 khi quá hạn (mặc định 300 giây)
cd deploy
.\wait-healthy.ps1
```

Bản WSL: `sh wait-healthy.sh [tên-project]`. Script nhận tên project qua tham số hoặc biến `COMPOSE_PROJECT_NAME` (mặc định `iprm-demo`).

Lần build đầu cần Internet để tải base image và gói phụ thuộc. Kiểm tra trạng thái (kỳ vọng 5 dịch vụ lâu dài `healthy`, `migrate` `exited 0`):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
```

Mở `https://localhost:8443` và chấp nhận chứng chỉ tự ký.

### 2.3. Nạp dữ liệu mẫu và tạo quản trị viên

```powershell
cd deploy
.\demo-seed.ps1 -Email admin@example.com
```

Script hỏi mật khẩu quản trị (không hiển thị) nếu biến môi trường `ADMIN_PASSWORD` chưa có. Nó nạp 4 mã trong `asset_catalog.json`, 20 dòng giá mẫu từ `price_history_demo.csv` (đánh dấu `--simulated`) và tạo tài khoản quản trị. Chạy lần hai **không lỗi và không nhân đôi dữ liệu**. Nếu chạy lại với **cùng email**, tài khoản quản trị được giữ nguyên và **mật khẩu cũ không đổi**; `create-admin` chỉ tạo tài khoản khi email chưa tồn tại.

Bản WSL/Linux: `wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && ADMIN_PASSWORD='...' sh demo-seed.sh admin@example.com"`.

### 2.4. Chạy luồng demo

```powershell
.\demo-flow.ps1
```

Qua `https://localhost:8443`, script đăng ký một người dùng mới, đăng nhập **một lần**, tạo danh mục, gửi giao dịch nạp tiền và mua AAPL (có `Idempotency-Key`), đọc `/holdings`, `/valuation`, `/performance`, `/allocation`, `/risk`, gửi lại giao dịch để thấy replay và đăng xuất. Mỗi bước in `PASS`/`FAIL`; thoát khác 0 nếu có bước FAIL. Nếu đã đổi `EDGE_HTTPS_PORT`, truyền địa chỉ tương ứng, ví dụ `.\demo-flow.ps1 -BaseUrl https://localhost:9443`; `kiem-tra-bao-mat.ps1` có cùng tham số `-BaseUrl`.

Số kỳ vọng (giá mẫu 13–19/10/2026, lấy từ [thu-api-t11.md](docs/tv2/thu-api-t11.md)):

| Chỉ tiêu | Giá trị |
|---|---|
| `holdings.cash` | `498.00` |
| `holdings.positions[0]` | `AAPL`, số lượng `5`, `average_cost = 100.40`, `cost_basis = 502.00` |
| `valuation.nav` | `1003.00` |
| `valuation.cash` / `positions_value` / `unrealized_pnl` | `498.00` / `505.00` / `3.00` |
| Giá AAPL ngày 15/10 | `101.00`, `price_source = fixture`, `is_simulated = true` |
| `performance.twr` | `0.30` (`percent`), 2 quan sát |
| `performance.net_cash_flow_total` | `1000.00` |
| `allocation` AAPL / tiền mặt | `505.00` (50,35%) / `498.00` (49,65%) |
| `risk` (cùng `as_of=2026-10-15`) | Volatility và Sharpe `insufficient_data` / `insufficient_observations` / 2 quan sát; MDD `0.50` với 3 điểm; tập trung AAPL 50,35%, tiền mặt 49,65% |

## 3. Vận hành

### 3.1. Lệnh thường dùng

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml ps -a"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml logs --tail 100 edge"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml down -v"
```

`down` giữ volume dữ liệu và chứng chỉ. `down -v` xóa cả hai.

### 3.2. Hai project chạy song song

Mỗi project dùng một thư mục `deploy/` (và `.env`) riêng. Project B đặt cổng và dải mạng riêng trong `deploy/.env`:

```dotenv
EDGE_HTTP_PORT=8081
EDGE_HTTPS_PORT=8444
IPRM_API_SUBNET=10.91.0.0/24
ALLOWED_ORIGINS=https://localhost:8444
```

Rồi chạy `docker compose -p iprm-demo-b -f compose.yaml up -d` (thêm `-p` cho mọi lệnh sau). `ALLOWED_ORIGINS` bỏ trống thì mặc định `https://localhost:<EDGE_HTTPS_PORT>`. Hai project không dùng chung volume vì tên project khác nhau.
Hai commit khác nhau không chạy cạnh nhau được, vì tên image đặt cứng `iprm-demo-*:local`: lệnh build cho project này ghi đè image của project kia.

Các script vận hành nhận tên project để không tác động nhầm project mặc định:

```powershell
.\demo-seed.ps1 -ProjectName iprm-demo-b -Email admin@example.com
.\backup.ps1 -ProjectName iprm-demo-b
.\wait-healthy.ps1 -ProjectName iprm-demo-b
```

Bản WSL tương đương: `sh demo-seed.sh -p iprm-demo-b admin@example.com`, `sh backup.sh -p iprm-demo-b`, `sh wait-healthy.sh iprm-demo-b`. Bỏ tham số thì mặc định `iprm-demo`; đặt biến `COMPOSE_PROJECT_NAME` để đổi mặc định cho mọi script.

### 3.3. Số worker và số lần băm đồng thời

`WEB_CONCURRENCY` (mặc định `2`) là số tiến trình uvicorn. Hai worker dùng chung khóa tư vấn PostgreSQL của lượt đồng bộ giá, nên hai yêu cầu đồng thời vẫn cho đúng một `202` và một `409 sync_already_running`.

`LOGIN_HASH_CONCURRENCY` (mặc định `1`) là số lần băm mật khẩu chạy đồng thời **trong một tiến trình**; cả container là `WEB_CONCURRENCY` × giá trị này. Mỗi lần băm Argon2id giữ khoảng 64 MiB và đốt CPU, nên giới hạn này chặn đỉnh bộ nhớ khi nhiều người đăng nhập sai cùng lúc. Yêu cầu đang chờ giữ chỗ băm trước khi mở kết nối cơ sở dữ liệu. Số đo và cách chọn: [trien-khai.md](docs/tv2/trien-khai.md) mục 8.
Giữ `LOGIN_HASH_CONCURRENCY=1` với trần 1024M ([trien-khai.md](docs/tv2/trien-khai.md) mục 8.14). Muốn tăng thì đo lại đỉnh bộ nhớ và nâng trần theo quy tắc ở mục đó. Giá trị lớn (ví dụ 64) làm một worker bị thay khi tải đăng nhập sai đồng thời.

`POST /api/v1/auth/register` cũng băm Argon2id nhưng **chưa** đi qua `login_slot`/`LOGIN_HASH_CONCURRENCY`; giới hạn hiện tại chỉ bảo vệ đường đăng nhập. Một đợt đăng ký đồng thời rất lớn vẫn có thể chạm trần bộ nhớ, nên giữ tải đăng ký trong giới hạn và đo lại nếu tăng.

### 3.4. HSTS

Mặc định **không** gửi `Strict-Transport-Security` (bản demo `localhost`). Khi có tên miền và chứng chỉ tin cậy, đặt `EDGE_HSTS_MAX_AGE=31536000` trong `deploy/.env` rồi **tạo lại** container: `docker compose -f compose.yaml up -d edge`. Không dùng `docker compose restart`: lệnh đó giữ nguyên biến môi trường của container cũ nên header không đổi. Kiểm bằng `curl -kI https://localhost:8443/api/v1/health`. `0` là tắt.

### 3.5. Sao lưu và khôi phục

```powershell
cd deploy
.\backup.ps1
# Project thứ hai: .\backup.ps1 -ProjectName iprm-demo-b
```

Tệp `deploy/backups/iprm_<UTC>.dump` được tạo bằng `pg_dump -Fc` trong container `postgres` của đúng project được chọn. Thư mục `deploy/backups/` đã nằm trong `.gitignore`, không nằm trong image.

Khôi phục (thêm `-p <tên-project>` khi không dùng project mặc định):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml stop backend maintenance"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml exec -T postgres pg_restore -U iprm -d iprm --clean --if-exists < backups/iprm_<UTC>.dump"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -f compose.yaml start backend maintenance"
```

### 3.6. Nơi lưu `deploy/.env`, quyền truy cập, xoay khóa

- Vị trí: `deploy/.env`, đã `.gitignore`, mỗi worktree một file. Không nằm trong image (xem `backend/.dockerignore`) và không nằm trong dump (dump chỉ chứa dữ liệu PostgreSQL).
- Quyền: trên WSL/Linux `600` (chỉ chủ sở hữu đọc/ghi). Trên Windows, kiểm ACL của `deploy\.env` bằng `icacls deploy\.env`; chỉ giữ tài khoản đang chạy (và nhóm quản trị cần thiết), bỏ `Users`/`Everyone` nếu có. `icacls` không hiển thị quyền POSIX. Khi dùng WSL trên NTFS (`/mnt/c/...`), `chmod 600` không tự thay ACL Windows; quyền truy cập thực tế vẫn do ACL Windows quyết định, còn WSL có thể hiển thị quyền tổng hợp. Kiểm cả `icacls deploy\.env` trên Windows và `stat -c '%a %U:%G' deploy/.env` trong WSL từ gốc repo; đừng coi `600` trong WSL là đủ nếu ACL Windows còn mở.
- Xoay `SECRET_KEY`: sửa `deploy/.env`, rồi `docker compose -f compose.yaml up -d backend maintenance edge`. Mọi phiên đang đăng nhập bị vô hiệu. **Không** chạy `gen-secrets --force` trên volume còn dữ liệu vì lệnh này đổi cả `POSTGRES_PASSWORD`.
- Xoay mật khẩu PostgreSQL: `docker compose exec postgres psql -U iprm -d iprm` rồi `\password iprm`; cập nhật `POSTGRES_PASSWORD` trong `.env` và `docker compose up -d`. Không dùng `\password` trong lịch sử lệnh nếu máy có người khác.
- `gen-secrets` chỉ ghi đè khi có `--force`/`-Force`.

## 4. Khi gặp lỗi

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| **Một dịch vụ chết** (ví dụ `frontend` hoặc `edge`) | `docker compose ps` thấy `restarting`/`unhealthy`; `https://localhost:8443` lỗi 502 hoặc không kết nối | `docker compose logs --tail 100 <dịch vụ>`; sửa nguyên nhân rồi `docker compose up -d <dịch vụ>`. `edge` phụ thuộc `backend` và `frontend`, nên sửa dịch vụ gốc trước. |
| **PostgreSQL chết** | `backend` và `maintenance` chuyển `unhealthy` sau ~30 giây; `docker compose exec backend python -m app.maintenance db-check` trả mã 3 và in "Chưa kết nối được PostgreSQL." | `docker compose start postgres`; sau ~10 giây `backend` tự `healthy` trở lại. Nếu volume hỏng: sao lưu/khôi phục (mục 3.5). `GET /api/v1/health` vẫn trả 200 khi DB chết (hợp đồng D20), nên **dùng trạng thái `healthy` của `backend`**, không dùng `/api/v1/health`. |
| **Nguồn giá lỗi** | `POST /api/v1/admin/price-sync` trả **503 `price_provider_not_configured`** khi thiếu `TWELVE_DATA_API_KEY`; lượt đồng bộ có `status = failed` (không ghi giá nào) hoặc `partial` (một phần giá ghi được), `last_error` mô tả lỗi nhưng không chứa thân phản hồi nhà cung cấp | Đặt khóa thật trong `deploy/.env` (`TWELVE_DATA_API_KEY=...`) và `docker compose up -d backend`; kiểm lịch sử bằng `GET /api/v1/admin/price-sync-runs`. Với dữ liệu mẫu, giá chỉ đến 19/10/2026 nên trạng thái giá báo "cũ" là bình thường. |

### 4.1. Giới hạn đã biết

- **`/api/v1/health` dưới tải.** Endpoint không kiểm tra DB (hợp đồng D20) và vẫn trả 200 khi PostgreSQL dừng. Trong lượt đo tải hỗn hợp 200 yêu cầu đăng nhập sai, thời gian phản hồi lên tới 18,1 giây (4 mẫu, trung vị 3,3 giây; lần đo trước 2,6 giây); một healthcheck Docker quá hạn 8 giây rồi tự khỏi, trạng thái cuối `healthy`, `FailingStreak` 0. Nguyên nhân dự kiến: luồng chờ giới hạn đăng nhập chiếm threadpool. Không dùng độ trễ `/api/v1/health` làm chỉ báo sức khỏe DB; đọc trạng thái `healthy` của `backend`.
- **`/api/v1/auth/me` dưới tải.** Chưa có số đo riêng; không suy ra từ `/api/v1/health`.
- **Đăng ký đồng thời.** `POST /api/v1/auth/register` băm mật khẩu nhưng chưa qua `login_slot`; đợt đăng ký lớn có thể chạm trần bộ nhớ. Giữ tải đăng ký trong giới hạn và đo lại nếu tăng (xem mục 3.3).
- **Ca âm `[inactive]`.** Khi tạm bỏ `login_slot` để kiểm thử tải, hai ca `[active]` và `[inactive]` vẫn xanh; ca `[inactive]` không bắt được mutant trong lần kiểm đó và nguyên nhân chưa xác minh. Test được giữ nguyên; đây là giới hạn của phép kiểm, không phải kết luận luồng `[inactive]` an toàn.

## 5. Nguồn giá giả lập (chỉ để kiểm thử)

Harness T18 chạy backend bằng `app.testing.stub_app:app` và trả ba kịch bản cố định, **không mở kết nối mạng**. Chỉ bật bằng tệp chồng; stack thường không bị ảnh hưởng. Stack chồng dùng chung tên image `iprm-demo-*:local` với stack thường, nên không build/chạy đồng thời hai bản khác commit.

```powershell
# Dựng stack chồng (project riêng, cổng riêng nếu cần)
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -p iprm-t18 -f compose.yaml -f compose.t18-stub.yaml up -d"

# Chọn kịch bản: P-01 (thiếu một phiên), P-02 (nhà cung cấp lỗi), P-03 (đủ ba phiên)
wsl -d Ubuntu -e sh -c "docker compose -p iprm-t18 -f /mnt/c/<thư-mục-dự-án>/deploy/compose.yaml -f /mnt/c/<thư-mục-dự-án>/deploy/compose.t18-stub.yaml exec -T backend sh -c 'printf P-01 > /stub/scenario'"

# Lấy nhật ký lời gọi
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -p iprm-t18 -f compose.yaml -f compose.t18-stub.yaml cp backend:/stub/requests.jsonl ."
```

**Dùng cùng tệp chồng cho mọi lệnh.** Tệp chồng đổi mạng `iprm_api` và `iprm_data` thành `internal`, nên mọi lệnh `docker compose` trên project đã dựng với tệp chồng phải truyền đủ `-f compose.yaml -f compose.t18-stub.yaml`. `demo-seed.ps1` và `demo-seed.sh` chỉ dùng `compose.yaml` nên không chạy được trên stack này (lỗi `container <project>-edge-1 is not connected to network <project>_iprm_data`). Nạp dữ liệu mẫu bằng ba lệnh sau (cùng thư mục `deploy/`, cùng tên project):

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -p iprm-t18 -f compose.yaml -f compose.t18-stub.yaml run --rm --no-deps -T backend python -m app.cli seed-assets --file app/market_data/data/asset_catalog.json"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && docker compose -p iprm-t18 -f compose.yaml -f compose.t18-stub.yaml run --rm --no-deps -T backend python -m app.cli import-prices --file app/market_data/data/price_history_demo.csv --simulated"
wsl -d Ubuntu -e sh -c "cd /mnt/c/<thư-mục-dự-án>/deploy && ADMIN_PASSWORD='...' docker compose -p iprm-t18 -f compose.yaml -f compose.t18-stub.yaml run --rm --no-deps -T -e ADMIN_PASSWORD backend python -m app.cli create-admin --email <email>"
```

Với `create-admin`, `...` là chỗ đặt mật khẩu quản trị. `ADMIN_PASSWORD` được truyền vào lệnh qua `-e ADMIN_PASSWORD`, như `demo-seed.sh` và `demo-seed.ps1` làm; đừng ghi mật khẩu thật vào tệp hay lịch sử lệnh.

**Hai POST đồng thời.** Lượt đồng bộ được commit ở trạng thái `running` trước khi gọi nhà cung cấp; khóa tư vấn PostgreSQL chỉ giữ lúc kiểm tra và ghi lượt mới. Vì vậy hai POST chồng lấp cho đúng một `202` và một `409 sync_already_running`. Stub giữ 0,25 giây mỗi lời gọi, nên hai POST cách nhau lâu hơn một lượt thì cả hai nhận `202`. Muốn kiểm khóa, gửi hai POST gần như cùng lúc.

- Mỗi lời gọi ghi một dòng JSON vào `/stub/requests.jsonl` (đổi bằng `IPRM_PROVIDER_STUB_LOG`): số thứ tự, thời điểm UTC, URL đã che khóa, symbol, `start_date`, `end_date`, kịch bản, trạng thái trả. Với 429, 500, 502, 503 và 504, adapter gọi tối đa **3 lần cho mỗi mã** (lần đầu + tối đa 2 lần thử lại), tính riêng cho từng symbol; `stub_no_scenario` và `stub_unexpected_request` đều là HTTP 500 nên một symbol lỗi có thể ghi 3 dòng. Lỗi 4xx (trừ 429) và 5xx khác chỉ gọi một lần.
- Thiếu tệp hoặc kịch bản lạ: HTTP 500 `stub_no_scenario`. Yêu cầu sai đường dẫn/tham số/khóa: HTTP 500 `stub_unexpected_request`.
- Backend trong stack chồng chỉ nằm trên mạng `internal`, nên không phân giải được tên miền ngoài. `/stub` là volume tên riêng (`stub_state`) để `docker compose cp` đọc được; xóa bằng `down -v` khi muốn nhật ký sạch.
- Kịch bản được đọc lại ở **mỗi** lời gọi; đổi tệp rồi gọi lại `POST /api/v1/admin/price-sync` là đủ.
- **Không bật trên môi trường thật.** Khóa trong tệp chồng là khóa giả bắt đầu bằng `stub-`; `stub_app` từ chối khởi động nếu thiếu `IPRM_PROVIDER_STUB=t18` hoặc khóa không bắt đầu bằng `stub-`.
- P-02 trả HTTP 200 với thân `{"status":"error","code":400,…}` (cách Twelve Data báo lỗi), nên `requests.jsonl` ghi `status` 200. Mã 400 không được thử lại, nên mỗi symbol chỉ có một dòng; lượt đồng bộ báo `failed` khi không ghi được giá nào, và `last_error` chỉ ghi tên symbol, số lần thử và mã lỗi (ví dụ `AAPL: nhà cung cấp lỗi sau 1 lần thử (400)`), không ghi thân phản hồi.

## 6. Kiểm thử

```powershell
# Backend: cần PostgreSQL 17 và DATABASE_URL_TEST trỏ database riêng
cd backend
uv sync --locked --group dev
$env:DATABASE_URL_TEST = "postgresql+psycopg://iprm:<mật-khẩu>@127.0.0.1:5433/<db-riêng>"
uv run --locked pytest

# Giao diện
npm --prefix frontend ci
npm --prefix frontend run build
npm --prefix frontend test
```

Trên Windows, các test chạy tiến trình con đã chỉ định `encoding="utf-8"` nên không cần `PYTHONUTF8`. Cờ `PYTHONUTF8=1` chỉ là dự phòng khi console hoặc môi trường dùng bảng mã khác.

Kịch bản kiểm bảo mật qua biên (7 ca, có kiểm âm):

```powershell
cd deploy
$env:ADMIN_PASSWORD = "<mật khẩu quản trị đã dùng cho demo-seed>"
.\kiem-tra-bao-mat.ps1
```

Playwright dùng bộ kiểm trong `frontend/e2e/`; xem mục **Chạy Playwright** trong [hướng dẫn sử dụng](docs/tv1/huong-dan-su-dung.md). Bộ kiểm cần một project Compose và volume thử nghiệm riêng đã seed dữ liệu mẫu.

### 6.1. Kiểm build sạch gói G5

Khi có ZIP G5, giải nén sạch vào thư mục riêng. Trong WSL Ubuntu, mở `deploy/` và chạy:

```sh
docker compose -p iprm-g5-buildcheck -f compose.yaml build --no-cache
```

Ghi lại SHA nguồn của gói, SHA-256 ZIP, phiên bản Docker/Compose, thời lượng và mã thoát. Nếu PyPI timeout, dừng ở bước lỗi, lưu log đã che thông tin nhạy cảm và ghi cách thử lại (mạng ổn định, tăng timeout, chạy lại một lần). **Trạng thái hiện tại: chờ ứng viên G5** — chưa có ZIP G5 để chạy.

## 7. Tài liệu

- [Hướng dẫn sử dụng bản demo (T13/T16)](docs/tv1/huong-dan-su-dung.md)
- [Triển khai chi tiết, giới hạn đã biết và số đo](docs/tv2/trien-khai.md)
- [Gói bản nộp (git archive, SHA256SUMS, MANIFEST)](docs/tv2/goi-nop.md)
- [Hướng dẫn chạy dev](docs/tv2/huong-dan-chay-dev.md)
- [Hợp đồng API](docs/hop-dong/openapi.yaml), [thử API T08](docs/tv2/thu-api-t08.md), [thử API T11](docs/tv2/thu-api-t11.md)
- [Cách làm việc trên GitHub](Ke_hoach_phan_cong/08_Workflow_GitHub.md)
