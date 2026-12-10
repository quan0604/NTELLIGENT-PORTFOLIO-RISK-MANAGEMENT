# Hướng dẫn sử dụng IPRM v2 từng bước (gói nộp)

**Đối tượng:** người chưa biết dự án. Làm theo đúng thứ tự từ mục 1 đến mục 4 trên một máy Windows 11 (hoặc Linux) là có thể dựng bản demo, nạp dữ liệu mẫu và dùng các chức năng v2.

**Phạm vi:** tài liệu này mô tả cách tạo gói nộp, dựng stack Docker, nạp dữ liệu mô phỏng và dùng từng chức năng của giao diện v2. Tài liệu không mô tả kiến trúc hay mã nguồn. Chi tiết triển khai nằm trong [README](../../../README.md) và [triển khai](../../tv2/trien-khai.md).

**Cách đọc các nhãn kết quả:**

- **Đã kiểm trong mã hoặc test:** số lấy từ ca e2e hoặc tài liệu kỳ vọng, kèm nguồn.
- **Tính từ mã seed:** số suy ra từ mã nạp dữ liệu mẫu (`backend/app/cli.py`, `backend/app/services/demo_benchmark_seed.py`). Chưa chạy thật trên máy của bạn.
- **Đã kiểm trên stack thật (2026-12-10):** số đã đo trên màn hình hoặc trong phản hồi máy chủ, có ghi chú "Đã kiểm". Mục nào chưa chạy được có nhãn "Chưa chạy" kèm lý do (mục 7).

**Dữ liệu trong bản demo là dữ liệu mô phỏng.** Giá, chỉ số, tỷ giá, tin và lịch trong bộ seed không phải số liệu thị trường thật. Trợ lý AI luôn là `stub`: không gọi nhà cung cấp AI thật và không cần khóa.

**Giao diện mặc định là v1.** Giao diện v2 chỉ xuất hiện khi build frontend với `VITE_UI_V2=true` (mục 2.5). Nếu bạn thấy giao diện khác với mô tả ở mục 4, kiểm tra lại bước build.

**Bí mật:** tài liệu không chứa mật khẩu thật. Bạn tự chọn mật khẩu quản trị và mật khẩu tài khoản thử. `SECRET_KEY` và `POSTGRES_PASSWORD` do `gen-secrets` tạo trong `deploy/.env`. Không đưa `.env`, mật khẩu hay cookie vào tài liệu, ảnh chụp màn hình hay báo cáo.

**Mục lục**

1. Điều kiện môi trường
2. Tạo và chạy gói nộp
3. Nạp dữ liệu mẫu mô phỏng
4. Dùng từng chức năng v2
5. Tắt, xóa dữ liệu
6. Xử lý sự cố thường gặp
7. Giới hạn và phần chưa chạy thật

---

## 1. Điều kiện môi trường

| Thành phần | Yêu cầu | Ghi chú |
|---|---|---|
| Hệ điều hành | Windows 11 (đường đã dùng trong repo) hoặc Linux | Trên Windows, Docker chạy trong **WSL Ubuntu**. Các script gọi đúng tên distro `Ubuntu`. |
| Docker | Docker Engine và Docker Compose v2 trong WSL Ubuntu | Kiểm tra: `wsl -d Ubuntu -e sh -c "docker compose version"`. Nếu lệnh báo không có distro `Ubuntu`, xem mục 6. **Đã kiểm 2026-12-10:** `docker compose version` chạy được trong Ubuntu (Compose v2.40.3), nhưng Ubuntu không có daemon (`/var/run/docker.sock` không có). Engine là Docker Desktop trên Windows (Engine 29.9.3). Trên máy như vậy, chạy lệnh `docker compose` trực tiếp trong PowerShell (xem các ghi chú trong mục 2.5, 2.7, 3.1). |
| PowerShell | Windows PowerShell 5.1 (có sẵn trên Windows 11) hoặc pwsh 7 | `make-package.ps1`, `gen-secrets.ps1`, `wait-healthy.ps1`, `demo-seed.ps1` viết cho 5.1. `demo-flow-v2.ps1` xem giới hạn ở mục 7. |
| sh | WSL hoặc Git Bash | Chỉ cần nếu dùng `make-package.sh`, `demo-seed.sh` hoặc `wait-healthy.sh`. |
| Git | Chỉ cần khi tạo gói từ repo | Gói ZIP đã giải nén không có `.git`, nên các lệnh `git` không chạy trong đó. |
| Python 3 | Tùy chọn | Chỉ cho bộ kiểm bảo mật `deploy/qa/security-v2.py` (README mục 6.4). |
| RAM | Trước khi dựng, còn trống tối thiểu **3 GB** | Đo bằng PowerShell: `(Get-Counter '\Memory\Available MBytes').CounterSamples.CookedValue`. Giới hạn bộ nhớ khai báo trong `compose.yaml` cho các dịch vụ chạy lâu dài là: postgres 256 MB, backend 1024 MB, worker 512 MB, maintenance 128 MB, frontend 64 MB, edge 64 MB, tổng khoảng 2 GB. Dịch vụ `migrate` (512 MB) chỉ chạy một lần. Build cần thêm bộ nhớ. |
| Đĩa | Đủ chỗ cho image Docker và volume | Chưa đo dung lượng (chưa chạy: không đo trên máy kiểm). |
| Cổng trống trên máy | `127.0.0.1:8080` và `127.0.0.1:8443`. Thêm `127.0.0.1:8025` nếu bật Mailpit. | Kiểm tra: `Get-NetTCPConnection -LocalPort 8443 -ErrorAction SilentlyContinue`. Có kết quả nghĩa là cổng đang bị chiếm. |
| Mạng | Internet ở lần build đầu tiên | Build tải image nền (Node 22, Python, PostgreSQL 17, Nginx). |
| Đường dẫn | Không chứa ký tự `&` | Lệnh trong script lỗi khi đường dẫn có `&`. Ví dụ dùng `C:\iprm-submission\`. |
| Trình duyệt | Chrome hoặc Edge | Cần tin cậy chứng chỉ tự ký (mục 2.7). |

**Lưu ý về RAM:** nếu RAM trống dưới 3 GB, không dựng stack. Đóng bớt ứng dụng trước, rồi đo lại. Không tắt ứng dụng của người khác để lấy chỗ.

---

## 2. Tạo và chạy gói nộp

Gói nộp là một tệp ZIP tạo từ một commit của `main` bằng `git archive`. Gói không chứa lịch sử Git, `deploy/.env`, `node_modules` hay bản sao lưu. Chi tiết xem [gói bản nộp](../../tv2/goi-nop.md).

### 2.1. Tạo gói

Chạy trong một clone của repo (không phải trong gói đã giải nén). Thư mục đầu ra phải nằm **ngoài repo**.

```powershell
cd <thư-mục-repo>\deploy
git fetch origin
.\make-package.ps1 -OutDir C:\ban-nop
```

Trên Linux hoặc trong WSL:

```sh
git fetch origin
sh deploy/make-package.sh -o /mnt/c/ban-nop
```

**Kết quả mong đợi:** lệnh in sáu dòng `Commit: <SHA 40 ký tự>`, `Gói: ...\<tên>.zip`, `Kích thước: ... byte`, `SHA-256 gói: <64 ký tự>`, `Số tệp: <số>` và `SHA256SUMS: ...`. Mặc định tên gói là `iprm-submission-<7 ký tự đầu của SHA>`. Trong thư mục `C:\ban-nop` có ba tệp: `<tên>.zip`, `MANIFEST.txt`, `SHA256SUMS`.

**Đã kiểm 2026-12-10 (đạt):** `make-package.ps1 -OutDir C:\iprm-c2-ban-nop` từ `origin/main` = `98d72a81d5352a3230a0cff4ef636fc37bd74150`. Gói `iprm-submission-98d72a8.zip`, 14 988 030 byte, SHA-256 `a07815bae23f2fe24b30a1afe3b340d7a4644266b43075285c16802a16b6bba3`, 1131 tệp. Sáu dòng in ra đúng như mô tả. Ba tệp có trong thư mục đầu ra.

Mỗi gói nên dùng một thư mục đầu ra riêng, vì `MANIFEST.txt` và `SHA256SUMS` bị ghi đè mỗi lần chạy.

### 2.2. Kiểm SHA-256

```powershell
Get-FileHash C:\ban-nop\iprm-submission-<sha7>.zip -Algorithm SHA256
Get-Content C:\ban-nop\SHA256SUMS
```

**Kết quả mong đợi:** hash của `Get-FileHash` trùng với dòng `SHA-256 gói` mà lệnh tạo gói đã in, và trùng với dòng đầu của `SHA256SUMS`. Nếu không trùng, không dùng gói đó.

### 2.3. Giải nén

```powershell
Expand-Archive -Path C:\ban-nop\iprm-submission-<sha7>.zip -DestinationPath C:\iprm-submission
```

**Kết quả mong đợi:** thư mục gốc dự án là `C:\iprm-submission\iprm-submission-<sha7>\`, trong đó có `deploy\compose.yaml`. Đặt `<sha7>` đúng với tên thư mục thực tế.

### 2.4. Tạo bí mật trong `deploy\.env`

```powershell
cd C:\iprm-submission\iprm-submission-<sha7>\deploy
.\gen-secrets.ps1
```

**Kết quả mong đợi:** lệnh in `Đã tạo ...\deploy\.env. Giá trị bí mật không được hiển thị.` Script tạo `SECRET_KEY` (ít nhất 32 ký tự) và `POSTGRES_PASSWORD` ngẫu nhiên.

Lưu ý:

- Không chạy lại với `-Force` khi volume còn dữ liệu. Lệnh này đổi `POSTGRES_PASSWORD` và không khớp với dữ liệu PostgreSQL cũ (README mục 6.6).
- `.env` không được đưa vào gói, ảnh chụp màn hình hay báo cáo.
- Nếu cần, xem thêm các biến tùy chọn trong `deploy\.env.example` (ví dụ `EDGE_HTTPS_PORT`, `IPRM_AI_PROVIDER`). Đặt giá trị của bạn trong `deploy\.env`, không đặt trong tài liệu này.

### 2.5. Bật giao diện v2 khi build

Mặc định `VITE_UI_V2` là `false`, tức là giao diện v1. Để bật v2 phải build lại frontend với `VITE_UI_V2=true`. Biến này đi vào lúc build (build-arg), không đổi được khi container đang chạy.

Cách khuyến nghị, đặt ngay trong lệnh build trong WSL:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-submission/iprm-submission-<sha7>/deploy && VITE_UI_V2=true docker compose -f compose.yaml build"
```

Lưu ý:

- Đặt `$env:VITE_UI_V2` trong PowerShell **không có tác dụng** với lệnh `wsl`, vì biến Windows không tự sang WSL. Cách trên đặt biến ngay trong chuỗi lệnh `sh`.
- Có thể ghi `VITE_UI_V2=true` vào `deploy\.env` (Compose đọc tệp này khi nội suy biến). Khi đó mọi lần build sau đó cũng là v2, nên cách trên dễ kiểm soát hơn.
- Image frontend có tên chung `iprm-demo-frontend:local`. Build v1 sau v2 sẽ ghi đè image. Muốn quay lại v1, build lại không có biến (mục 6).
- Cờ này chỉ đổi giao diện. Backend và các dịch vụ khác không đổi.
- `AI` luôn là `stub` (`IPRM_AI_PROVIDER` mặc định `stub`). Không đặt `IPRM_AI_PROVIDER=anthropic` trong bản demo này.

**Đã kiểm 2026-12-10 trên máy có Docker Desktop (không có daemon trong Ubuntu):** lệnh `wsl -d Ubuntu ... docker compose build` báo `failed to connect to the docker API at unix:///var/run/docker.sock`. Chạy trực tiếp trong PowerShell (cùng biến build):

```powershell
cd C:\iprm-submission\iprm-submission-<sha7>\deploy
$env:VITE_UI_V2 = 'true'
docker compose -f compose.yaml build
```

Build xong, biến có thể bỏ. Build v2 đã kiểm: image `frontend` 74,8 MB (v1 là 74,2 MB). Trang đăng nhập đã hiện giao diện v2 (mục 2.9).

**Đặt tên image riêng (khi nhiều stack cùng máy):** image có tên cố định `iprm-demo-*:local`, nên build lại sẽ ghi đè image của stack khác. Cách đã dùng: một tệp ghi đè nằm ngoài gói, đổi tên image, ví dụ `services: backend: image: iprm-c2-goi-backend:local` (tương tự cho `migrate`, `worker`, `maintenance`, `frontend`, `edge`), rồi thêm `-f <tệp ghi đè>` vào mọi lệnh compose và đặt `-p <tên project>`. Đã kiểm: `docker compose -p iprm-c2-goi -f compose.yaml -f compose.mail.yaml -f <tệp ghi đè> config --images` liệt kê đúng các tag riêng.

### 2.6. Bật Mailpit (khuyến nghị)

Mailpit là hộp thư thử, nhận thư cảnh báo email trong mạng compose và không gửi ra internet. Cần khi muốn xem thư cảnh báo (mục 4.11) hoặc chạy đầy đủ `demo-flow-v2.ps1` (script này luôn thêm `compose.mail.yaml`).

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-submission/iprm-submission-<sha7>/deploy && docker compose -p iprm-demo -f compose.yaml -f compose.mail.yaml up -d --wait"
```

Nếu stack đã chạy với `compose.yaml` và frontend đã build với đúng cờ, lệnh này chỉ thêm dịch vụ Mailpit. Biến build không cần truyền ở bước `up`.

Mở `http://127.0.0.1:8025` để xem hộp thư. Khi đã bật Mailpit, mọi lệnh `docker compose` của project phải có thêm `-f compose.mail.yaml`. Nếu bạn không bật, bỏ qua mục này.

**Đã kiểm 2026-12-10:** `up -d --wait` có `compose.mail.yaml` chạy được; Mailpit healthy, API `http://127.0.0.1:8025/api/v1/messages` trả 200. Khi `demo-seed.ps1` dùng `IPRM_COMPOSE_EXTRA` mà không liệt kê `compose.mail.yaml`, mỗi lệnh nạp in cảnh báo `Found orphan containers (...mailpit...)`. Cảnh báo này vô hại, nhưng nên liệt kê cả hai tệp (hoặc một tệp ghi đè gộp) trong `IPRM_COMPOSE_EXTRA`.

### 2.7. Build, chạy và chờ healthy

Chạy lệnh build từ mục 2.5, rồi chạy:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-submission/iprm-submission-<sha7>/deploy && VITE_UI_V2=true docker compose -f compose.yaml build && docker compose -f compose.yaml up -d --wait"
```

Sau đó kiểm tra:

```powershell
cd C:\iprm-submission\iprm-submission-<sha7>\deploy
.\wait-healthy.ps1
```

**Kết quả mong đợi:** `wait-healthy.ps1` in số giây đã chờ và thoát 0. Sáu dịch vụ `postgres`, `backend`, `maintenance`, `worker`, `frontend`, `edge` ở trạng thái `healthy`. Dịch vụ `migrate` ở trạng thái `exited 0`.

Nếu lệnh thoát khác 0 sau thời gian chờ (mặc định 300 giây), xem mục 6.

**Đã kiểm 2026-12-10 (SAI trên máy này):** `wait-healthy.ps1` gọi `wsl -d Ubuntu` nên thoát lỗi ngay: `failed to connect to the docker API at unix:///var/run/docker.sock`. Thay bằng kiểm trực tiếp trong PowerShell:

```powershell
docker compose -p iprm-demo -f compose.yaml ps -a --format "{{.Service}} {{.State}} {{.Health}} {{.ExitCode}}"
```

Kết quả đạt: `backend`, `edge`, `frontend`, `postgres`, `maintenance`, `worker` ở `running healthy`; `mailpit` (khi bật) `healthy`; `migrate` ở `exited 0`. Lần tạo lại stack sau `down -v`, khi image đã có sẵn, `up -d --wait` mất khoảng 25 giây (đo bằng đồng hồ; không đo thời gian build).

Xem trạng thái chi tiết:

```powershell
wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-submission/iprm-submission-<sha7>/deploy && docker compose -f compose.yaml ps -a"
```

### 2.8. Tin cậy chứng chỉ tự ký

Chứng chỉ của cổng HTTPS là tự ký, hiệu lực 90 ngày. Nếu không tin cậy, trình duyệt sẽ cảnh báo. Làm theo README mục 2.6. Tóm tắt:

**Đã kiểm 2026-12-10:** chứng chỉ có hiệu lực từ 10/12/2026 đến 10/03/2027 (90 ngày, đúng như trên). Trên máy này, lệnh `docker compose cp` trong bước 1 dùng đường dẫn Windows, không dùng `/mnt/c/...`: `docker compose -p iprm-demo -f compose.yaml cp edge:/etc/nginx/tls/cert.pem C:\iprm-cert\iprm-edge-cert.pem`. Lệnh cp in dòng tiến trình có vẻ như lỗi trong PowerShell nhưng tệp đã được chép. Bước 2 (`certutil -user -addstore Root`) **chưa chạy** khi kiểm: đó là thay đổi kho tin cậy của người dùng, cần người dùng tự quyết định. Khi kiểm, trình duyệt tự động bỏ qua lỗi chứng chỉ, không thêm chứng chỉ vào kho.

1. Tạo thư mục **ngoài gói và ngoài repo** để chứa chứng chỉ, rồi xuất chứng chỉ ra đó:

   ```powershell
   New-Item -ItemType Directory -Force -Path C:\iprm-cert | Out-Null
   wsl -d Ubuntu -e sh -c "cd /mnt/c/iprm-submission/iprm-submission-<sha7>/deploy && docker compose -f compose.yaml cp edge:/etc/nginx/tls/cert.pem /mnt/c/iprm-cert/iprm-edge-cert.pem"
   ```

2. Thêm vào kho tin cậy của người dùng hiện tại:

   ```powershell
   certutil -user -addstore Root C:\iprm-cert\iprm-edge-cert.pem
   ```

Gỡ bằng `certmgr.msc` (Trusted Root Certification Authorities). Chứng chỉ đổi khi volume `edge_tls` bị xóa (`down -v`) hoặc khi hết hạn; khi đó làm lại.

### 2.9. Mở ứng dụng

Mở `https://localhost:8443` và chấp nhận chứng chỉ (nếu chưa tin cậy).

**Kết quả mong đợi:** trang đăng nhập v2 với thương hiệu "IPRM · Không gian đầu tư", tiêu đề "Chào mừng trở lại" và dòng "Đăng nhập để tiếp tục quản lý danh mục của bạn." Nếu thấy giao diện khác, kiểm tra lại mục 2.5.

**Đã kiểm 2026-12-10 (đạt, có lệch nhỏ):** trang hiện đúng "Chào mừng trở lại" và dòng "Đăng nhập để tiếp tục quản lý danh mục của bạn.". Thương hiệu hiển thị là "IPRM" và "Không gian đầu tư" trên hai dòng, không có chuỗi "IPRM · Không gian đầu tư" trong chữ trang. Sau đăng nhập, trang mở là "Khung và trạng thái".

---

## 3. Nạp dữ liệu mẫu mô phỏng

### 3.1. Lệnh nạp dữ liệu

Chạy khi stack đã healthy. Chọn email quản trị bạn muốn dùng (ví dụ `admin@example.com`). Mật khẩu quản trị **không** đặt trong `.env`:

- Cách 1: để script hỏi (nhập không hiển thị).
- Cách 2: đặt trong phiên PowerShell hiện tại, không lưu vào tệp: `$env:ADMIN_PASSWORD = "<mật khẩu tự chọn>"`. Mật khẩu này phải đủ mạnh và được bạn tự quản lý.

```powershell
cd C:\iprm-submission\iprm-submission-<sha7>\deploy
.\demo-seed.ps1 -Email admin@example.com
```

Nếu đã bật Mailpit ở mục 2.6, đặt trước khi chạy: `$env:IPRM_COMPOSE_EXTRA = "compose.mail.yaml"`.

**Kết quả mong đợi:** script in năm bước lần lượt:

```text
== Bước 1/5: nạp danh mục tài sản (project iprm-demo) ==
== Bước 2/5: nạp giá mẫu (--simulated) ==
== Bước 3/5: nạp lịch và biểu phí demo (seed-markets; ...) ==
== Bước 4/5: tạo tài khoản quản trị viên ==
== Bước 5/5: seed bộ v2 (...; idempotent) ==
Đã nạp dữ liệu demo.
```

Nếu tài khoản quản trị đã có, bước 4 in `Tài khoản quản trị đã tồn tại; giữ nguyên (idempotent).` Đây không phải lỗi. Lưu ý: chạy lại với cùng email giữ **mật khẩu cũ**; mật khẩu mới không có tác dụng (README mục 2.4).

Các bước đều an toàn khi chạy lại: không nhân đôi dữ liệu.

Trên Linux: `sh demo-seed.sh admin@example.com` trong thư mục `deploy`.

**Đã kiểm 2026-12-10:** trên máy có Docker Desktop, dùng `.\demo-seed.ps1 -Email admin@example.com -Engine windows` (không qua WSL). Lần chạy đầu in đủ năm bước và `Đã nạp dữ liệu demo.`, thoát 0. Lần chạy lại in `Email này đã có tài khoản. Không thay đổi tài khoản hiện có.`, `Tài khoản quản trị đã tồn tại; giữ nguyên (idempotent).`, và các bước vẫn thoát 0. Ghi chú: trong dòng JSON của bước 5, trường `created.news_items` in `-3` ở cả hai lần chạy (không rõ nghĩa; ghi nhận, không ảnh hưởng dữ liệu đã kiểm). Mật khẩu đã dùng khi kiểm được tạo ngẫu nhiên và chỉ giữ trong phiên kiểm, không ghi ở đây.

### 3.2. Các danh mục mẫu và số kỳ vọng

Dữ liệu sau đây do `seed-demo-v2` tạo cho tài khoản quản trị. Ngày trong dữ liệu là ngày cố định, không phụ thuộc ngày chạy. Riêng nhóm giấy có cửa sổ ngày theo ngày chạy.

**Danh mục VN mẫu 2026** (tiền cơ sở VND)

| Giao dịch seed | Số liệu | Nguồn |
|---|---|---|
| Nạp tiền 2026-10-12 | 500.000.000 VND | `cli.py` |
| Mua 1.000 MSA ngày 2026-10-13 | giá 66.820 VND (giá đóng cửa MSA phiên 2026-10-13); phí 0 trong seed | `cli.py`, `vn_prices_demo.json` |

Số kỳ vọng:

- Tiền mặt VND: **433.180.000 VND** (đã kiểm trên màn hình, 2026-12-10).
- Giá trị vị thế MSA tại 2026-10-13: **66.820.000 VND** (tính từ seed).
- NAV tại 2026-10-13: **500.000.000 VND**. Tại 2026-10-23 (giá MSA 66.610 VND trong `vn_prices_demo.json`): **499.790.000 VND** (đã kiểm trên màn hình). Giá 66.610 VND đã kiểm trong ca e2e danh sách theo dõi và trên màn hình.

**Danh mục đa tiền mẫu 2026** (tiền cơ sở VND)

| Giao dịch seed | Số liệu | Nguồn |
|---|---|---|
| Nạp tiền 2026-10-12 | 300.000.000 VND | `cli.py` |
| Đổi ngoại tệ 2026-10-13 | 25.400.000 VND đổi lấy 1.000 USD, tỷ giá 25.400 | `cli.py` |
| Mua 5 AAPL ngày 2026-10-13 | giá 100 USD mỗi cổ phiếu | `cli.py`, `price_history_demo.csv` |

Số kỳ vọng tại ngày chốt 2026-10-13 (đã kiểm trên màn hình; "Tiền mặt quy đổi" và NAV khớp):

- Tiền mặt VND: **274.600.000 VND**; tiền mặt USD: **500,00 USD**.
- Tiền mặt quy đổi: **287.300.000 VND** (274.600.000 + 500 × 25.400).
- Giá trị AAPL: **500,00 USD** (tương đương 12.700.000 VND).
- NAV: **300.000.000 VND** (không có phí).

**Danh mục so sánh chỉ số mẫu 2026** (tiền cơ sở VND)

- Nạp 100.000.000 VND ngày 2026-09-21.
- Mua 1.000 MSA ngày 2026-09-21 với giá 63.720 VND (giá đóng cửa MSA đầu kỳ theo `demo_benchmark_seed.py`).
- Tiền mặt sau mua: **36.280.000 VND** (đã kiểm trên màn hình tại 2026-10-23). NAV tại 2026-09-21 chưa đọc riêng; màn hình hiện NAV đầu kỳ 2026-09-23 là 100.820.000 VND và NAV 2026-10-23 là 102.890.000 VND.

**Nhóm lớp V2B5 2026** (nhóm giấy do quản trị làm chủ)

- Tiền khởi điểm 100.000.000 VND. Danh mục giấy của chủ nhóm có một dòng nạp 100.000.000 VND.
- Mã tham gia tính từ tên nhóm (SHA-256 của tên, lấy 8 ký tự hex đầu): **799A6AE7** (tính từ `cli.py`). Trang nhóm hiển thị mã thật. Nếu khác, lấy mã trên màn hình.
- Cửa sổ ngày: từ 30 ngày trước đến 90 ngày sau ngày chạy seed.

**Cảnh báo cho MSA** (hai quy tắc, do seed tạo)

- Biến động giá, ngưỡng 5 (%), cửa sổ 1 ngày, kênh trong ứng dụng.
- Biến động giá, ngưỡng 5 (%), cửa sổ 1 ngày, kênh email, chờ 24 giờ.
- Biến động lớn nhất của MSA trong dữ liệu mẫu là 1,36% một phiên, nên quy tắc sẽ **không** kích hoạt với dữ liệu seed. Xem mục 4.11.

**Tin mô phỏng:** ba tin trong `news_demo_v2.json` về MSA và AAPL, đánh dấu `[Mô phỏng]`. Thời điểm tin tính từ ngày chạy seed, nên có thể không hiện với một ngày chốt cố định. **Đã kiểm:** với ngày chốt 2026-10-23, tab Tin tức trống.

**Tỷ giá USD/VND:** 25.400 mỗi ngày. **Đã kiểm 2026-12-10:** trang Quản trị hiện 33 mức tỷ giá, từ 21/09/2026 đến 23/10/2026 (không phải từ 12/10). Sau khi bấm "Đồng bộ tỷ giá" có 38 mức.

**Đã kiểm số liệu mục 3.2 trên stack vừa nạp (2026-12-10):**

- Danh mục VN mẫu 2026: NAV **500.000.000 VND** và tiền mặt quy đổi **433.180.000 VND** tại 2026-10-13; NAV **499.790.000 VND** tại 2026-10-23. Khớp.
- Danh mục đa tiền mẫu 2026: tiền mặt quy đổi **287.300.000 VND** tại 2026-10-13 (gồm 500,00 USD = 12.700.000 VND và 274.600.000 VND). Khớp.
- Danh mục so sánh chỉ số mẫu 2026: NAV **102.890.000 VND** và tiền mặt **36.280.000 VND** tại 2026-10-23 (MSA 66.610.000 VND, 64,74 %). Mục này không nêu số ngày 2026-10-23 trong guide; ghi nhận số thực tế.
- Nhóm lớp V2B5 2026: mã tham gia **799A6AE7** vào được nhóm, tiêu đề "Nhóm lớp V2B5 2026 · Mô phỏng".
- Hai quy tắc cảnh báo seed hiện với ngưỡng `5.00` (không phải `5`).
- Tin mô phỏng: không có tin với ngày chốt 2026-10-23 (tab Tin tức trống, đúng như mục 4.14).

**Mã ABC (XSTC, lô 100):** được thêm vào danh mục mã, nhưng **không** có chuỗi giá trong bộ seed. Các mục liên quan đến ABC (lệnh giấy) cần giá thêm. Xem mục 4.12 và mục 6.

### 3.3. Tệp mẫu để nhập sao kê

Tệp `docs/tv3/v2/fixtures/fx4_import.csv` có 30 dòng dữ liệu, gồm 25 dòng hợp lệ và 5 dòng lỗi. Tệp nằm trong gói nộp, không cần tải thêm.

### 3.4. Kiểm tự động (tùy chọn)

Script `demo-flow-v2.ps1` tự tạo tài khoản thử, chạy các bước E1–E9 và in `PASS` hoặc `FAIL`. Đáp án và cách tính nằm trong [kỳ vọng luồng demo v2](../../tv2/demo-flow-v2-ky-vong.md). Số đối chiếu với tài liệu này. Chạy trên stack thử, không chạy trên stack có dữ liệu thật.

```powershell
$env:ADMIN_PASSWORD = "<mật khẩu quản trị đã dùng khi seed>"
cd C:\iprm-submission\iprm-submission-<sha7>\deploy
.\demo-flow-v2.ps1 -BaseUrl https://localhost:8443
```

**Điều kiện và giới hạn:**

- Script gọi lệnh `docker` trực tiếp trên PATH của Windows (không qua WSL). Nếu máy chỉ có Docker trong WSL, script không chạy trên Windows PowerShell. Khi đó chạy bằng pwsh trên Linux (như CI), ví dụ `pwsh -File ./demo-flow-v2.ps1`.
- Script luôn thêm `compose.mail.yaml`, và kiểm thư cảnh báo tại `http://127.0.0.1:8025`. Cần bật Mailpit (mục 2.6), nếu không bước E5 sẽ thất bại.
- Script cần tin cậy chứng chỉ (mục 2.8).
- Tài khoản thử dùng mật khẩu công khai trong tệp script. Chỉ chạy trên stack thử.
- Trên Windows PowerShell 5.1, script **chưa chạy trọn luồng** (xem mục 7).

---

## 4. Dùng từng chức năng v2

Tất cả thao tác trong mục này thực hiện trên `https://localhost:8443`, sau khi đã đăng nhập bằng tài khoản quản trị. Tên nút và nhãn là chữ đúng như giao diện trong `frontend/src/v2`.

**Điều hướng chung.** Thanh bên có mục "Điều hướng chính" gồm 14 mục. Tài khoản quản trị thấy đủ 14, tài khoản thường không thấy "Quản trị". Thanh trên có ô chọn danh mục (`Chọn danh mục`), nút "Thông báo", menu "Chủ đề" và nút "Đăng xuất". Ô "Tìm mã nhanh" và nút "Tài khoản" ở thanh trên **chưa có chức năng** trong bản này.

### 4.1. Đăng nhập

**Thao tác**

1. Mở `https://localhost:8443`.
2. Trong ô "Email", nhập `admin@example.com` (hoặc email bạn dùng khi seed).
3. Trong ô "Mật khẩu", nhập mật khẩu quản trị.
4. Bấm **Đăng nhập**.

**Kết quả mong đợi**

- Tiêu đề "Chào mừng trở lại" và dòng "Đăng nhập để tiếp tục quản lý danh mục của bạn." hiện trước khi đăng nhập.
- Sau khi đăng nhập, thanh bên và thanh trên hiện ra. Trang mở đầu là "Khung và trạng thái" (trang khung của giao diện, bạn có thể bỏ qua).
- Thanh trên hiện nút "Đăng xuất".

### 4.2. Đăng ký tài khoản mới

**Thao tác**

1. Ở màn hình đăng nhập, bấm **Đăng ký** (nằm sau dòng "Chưa có tài khoản?").
2. Nhập "Email", "Tên hiển thị" (không bắt buộc), "Mật khẩu" và "Xác nhận mật khẩu". Mật khẩu từ 10 đến 128 ký tự.
3. Bấm **Tạo tài khoản**.
4. Sau khi thấy thông báo, đăng nhập bằng cùng email và mật khẩu.

**Kết quả mong đợi**

- Thông báo "Tạo tài khoản thành công. Đăng nhập để tiếp tục."
- Tài khoản mới không có danh mục. Trang Danh mục hiện "Chưa có danh mục" và form "Tạo danh mục mới".
- Tài khoản mới không thấy mục "Quản trị".

**Đã kiểm 2026-12-10:** tạo tài khoản thử (email kiểu `example.com`, mật khẩu tự tạo, không ghi ở đây) có đúng thông báo; danh mục rỗng; thanh điều hướng có 13 mục, không có "Quản trị"; mở trang Quản trị hiện "Không có quyền truy cập".

### 4.3. Đăng xuất và đăng nhập sai nhiều lần

- Bấm **Đăng xuất** ở thanh trên. Phiên bị đóng và màn hình đăng nhập hiện ra. Nút "Đang đăng xuất…" hiện trong lúc chờ.
- Đăng nhập sai nhiều lần từ cùng một IP sẽ bị khóa tạm. Thông báo có dạng "Đăng nhập sai quá nhiều lần. Thử lại sau N phút." Đợi rồi thử lại. Giới hạn tính theo IP mà Nginx thấy.

**Đã kiểm 2026-12-10:** sáu lần đăng nhập sai liên tiếp (mật khẩu sai giả) thì hiện "Đăng nhập sai quá nhiều lần. Thử lại sau 15 phút.". Khởi động lại container `edge` **không** xóa khóa; phải đợi hết thời gian (mục 7 ghi lại). Dưới Docker Desktop hoặc WSL, IP đó là cổng bridge, nên nhiều người dùng trên cùng máy có thể chung một bộ đếm (README mục 9).

### 4.4. Danh mục

**Thao tác**

1. Mở mục **Danh mục** ở thanh bên.
2. Chọn danh mục bằng ô **Chọn danh mục** ở thanh trên (ví dụ "Danh mục VN mẫu 2026").
3. Đặt **Ngày chốt** (ô ngày) rồi bấm **Áp dụng**. Chọn 2026-10-13 hoặc 2026-10-23 để có số đối chiếu với mục 3.2.
4. Chọn **Kỳ hiệu suất**: "Ngày", "1 tháng" (mặc định), "3 tháng", "6 tháng", "Từ đầu năm", "1 năm", "Tất cả".
5. Chọn **Chiều phân bổ**: "Mã", "Loại", "Ngành", "Sàn", "Tiền tệ".
6. Để tạo danh mục mới: mở **Tạo danh mục mới** (phần mở rộng), nhập "Tên danh mục", chọn "Tiền cơ sở" (VND hoặc USD), nhập "Mô tả" nếu muốn, rồi bấm **Tạo danh mục**.

**Kết quả mong đợi**

- Tiêu đề danh mục và dòng "Danh mục · VND" (hoặc USD). Dòng dưới tiêu đề hiện số giao dịch: "Danh mục VN mẫu 2026" có 2 giao dịch, "Danh mục đa tiền mẫu 2026" có 3, "Danh mục so sánh chỉ số mẫu 2026" có 2 (tính từ seed).
- Mục **Tổng quan** có "Chốt phiên", "Nguồn giá định giá", "Giá trị tài sản ròng (NAV)", "Tiền mặt quy đổi", "Lãi/lỗ đã thực hiện". Số lấy từ mục 3.2 khi chọn đúng ngày chốt.
- Danh mục mới tạo ra có tiêu đề đúng tên và dòng "Danh mục · VND" (nếu chọn VND).
- Mục **Nắm giữ** hiện các mã đang giữ, và có "Tiền mặt quy đổi". Với danh mục đa tiền, có thêm "Lãi do giá" và "Lãi do tỷ giá".
- Số dư theo đồng tiền hiện trong danh sách "Số dư theo đồng tiền". Ví dụ danh mục đa tiền có "274.600.000 VND" và "500,00 USD".
- Nút **Xem rủi ro** đưa sang mục Rủi ro, giữ nguyên danh mục và kỳ đang chọn.

Nếu ngày chốt không có giá, mục "Giá thiếu tại ngày chốt" hoặc "Giá phiên trước" hiện ra. Đây là cảnh báo, không phải lỗi.

**Đã kiểm 2026-12-10:** khi mở Danh mục, ô "Chọn danh mục" đang chọn danh mục đầu tiên là "Danh mục so sánh chỉ số mẫu 2026", không phải danh mục VN. Chọn "Danh mục VN mẫu 2026" trước. Với "Danh mục VN mẫu 2026" và ngày chốt 2026-10-13, các số ở trên khớp (NAV 500.000.000 VND, tiền mặt 433.180.000 VND). Với ngày chốt 2026-10-23, NAV là 499.790.000 VND. Ô "Tạo danh mục mới" có "Tiền cơ sở" mặc định là USD; đã kiểm tạo danh mục VND thành công.

### 4.5. Giao dịch (nạp, mua, đổi ngoại tệ)

**Thao tác: nạp tiền VND**

1. Chọn danh mục VND ở thanh trên, rồi mở mục **Giao dịch**.
2. Bấm **＋ Thêm giao dịch**.
3. Ở "Loại giao dịch", chọn **Nạp tiền**. Ở "Ngày giao dịch", nhập `2026-10-13`. Ở "Số tiền (VND)", nhập `30000000`.
4. Bấm **Lưu giao dịch**.

**Kết quả mong đợi:** thông báo "Giao dịch đã được ghi". Dòng mới xuất hiện trong bảng "Lịch sử giao dịch", số dư tiền mặt tăng đúng số đã nạp.

**Thao tác: đổi ngoại tệ (VND sang USD)**

1. Bấm **＋ Thêm giao dịch**.
2. Chọn "Loại giao dịch" là **Đổi ngoại tệ**. Ngày là `2026-10-13`.
3. Ở "Số tiền nguồn (VND)", nhập `25400000`. Ở "Phí đổi (VND)", nhập `0`.
4. Kiểm tra "Tỷ giá VND cho 1 USD": nếu trống, nhập `25400`.
5. Bấm **Lưu giao dịch**.

**Kết quả mong đợi:** dòng "Đổi ngoại tệ" trong bảng lịch sử hiện "25.400.000 VND" và "1.000,00 USD". Mục Nắm giữ hiện "Tiền mặt quy đổi" và "1.000,00 USD" (đã kiểm trong ca e2e `v2-da-tien-te`).

**Đã kiểm 2026-12-10 (lệch về ngày chốt):** với ngày chốt mặc định (hôm nay, 2026-12-10), mục Nắm giữ hiện "Tiền mặt quy đổi" là "—" kèm "Thiếu tỷ giá để quy đổi tiền mặt", vì seed chỉ có tỷ giá đến 2026-10-23. Đặt **Ngày chốt 2026-10-13** trong mục Danh mục thì hiện "1.000,00 USD · 25.400.000 VND quy đổi". Đã kiểm thêm: nạp 30.000.000 VND và nạp 100.000.000 VND ghi được (thông báo "Giao dịch đã được ghi"); mua 1.000 MSA sàn XSTC giá 66.820 VND ghi được với phí **100.230 VND** (0,15 %) trong cột Phí của lịch sử. Form hiện dòng xem trước "Phí dự kiến" khi đã nhập số lượng và đơn giá; phí thực tế hiện trong cột Phí sau khi ghi.

**Thao tác: mua cổ phiếu sàn VN**

Trước khi mua, danh mục phải có tiền mặt vào ngày mua. Nạp tiền trước (thao tác "nạp tiền VND" ở trên) với ngày không sau ngày mua. Nếu mua trước khi có khoản nạp, hệ thống từ chối với "Không đủ tiền mặt vào ngày …". Dòng nạp của sao kê (mục 4.7) có ngày 2026-11-02, nên không cấp tiền cho giao dịch trước ngày đó.

1. Bấm **＋ Thêm giao dịch**, chọn "Loại giao dịch" là **Mua**.
2. Chọn "Sàn giao dịch" là `XSTC`.
3. Ở "Mã tài sản", gõ "MSA" ở ô tìm rồi chọn mã.
4. Ở "Ngày giao dịch", nhập ngày là phiên giao dịch sau hoặc bằng ngày của khoản nạp. Ví dụ đã nạp 30.000.000 VND ngày `2026-10-13` thì mua ngày `2026-10-13`.
5. Nhập "Số lượng cổ phần" (ví dụ `100`) và "Đơn giá (VND/cổ phần)" (ví dụ `66820`). Với 100 cổ phần, tổng tiền kèm phí là 6.692.023 VND, nên khoản nạp 30.000.000 VND là đủ.
6. Để trống ô "Phí mua/bán" để máy chủ tính theo biểu phí. Form hiện dòng "Phí dự kiến …" bên dưới ô này. Với XSTC, phí mua theo biểu phí demo là 0,15%; sau khi ghi, phí hiện trong cột Phí.
7. Bấm **Lưu giao dịch**.

**Kết quả mong đợi:** sau khi ghi, giao dịch mua có phí theo biểu phí (đã kiểm: 1.000 MSA giá 66.820 VND, phí 100.230 VND). Lưu ý: giao dịch mua do seed tạo có phí 0, nên số của seed khác số của giao dịch bạn tự nhập. Đây là hành vi của dữ liệu mẫu, không phải lỗi.

**Lưu ý về ghi lại giao dịch:** nếu hệ thống không chắc giao dịch trước đó đã ghi hay chưa (ví dụ mạng bị ngắt), nút **Tải lại lịch sử và số dư trước khi gửi lại** hiện ra. Bấm để tải lại sổ rồi mới gửi lại. Không bấm nút gửi lặp lại khi chưa tải lại.

**Lịch sử:** bảng "Lịch sử giao dịch" có nút **Trang sau** và phân trang. Giao dịch đã ghi được giữ nguyên trong sổ chỉ thêm (giao diện ghi rõ điều này), nên không sửa hay xóa giao dịch cũ từ màn hình này.

### 4.6. Đa tiền tệ

**Thao tác**

1. Chọn danh mục "Danh mục đa tiền mẫu 2026" ở thanh trên.
2. Mở **Danh mục**, xem mục Tổng quan và Nắm giữ.
3. Trong mục Phân bổ, bấm **Sàn**, rồi **Tiền tệ**.

**Kết quả mong đợi**

- Tổng quan hiện "Tiền mặt quy đổi" và các dòng số dư theo từng đồng tiền. Số kỳ vọng ở mục 3.2 (287.300.000 VND tại 2026-10-13).
- Nắm giữ có "Lãi do giá" và "Lãi do tỷ giá", và có đồng USD.
- Sau khi bấm **Sàn**, trang hiện chữ "Theo sàn". Sau khi bấm **Tiền tệ**, trang hiện chữ "Theo tiền tệ" (đã kiểm trong e2e).

Danh mục USD: tạo khi chọn "Tiền cơ sở" là USD. NAV và lãi/lỗ hiện theo USD.

### 4.7. Nhập sao kê (CSV)

**Thao tác**

1. Tạo một danh mục VND mới để thử (mục 4.4). Không nhập vào danh mục đang dùng thật.
2. Mở mục **Nhập sao kê** và chọn danh mục vừa tạo.
3. Ở "Mẫu ánh xạ", chọn mẫu có sẵn (định dạng CSV).
4. Ở "Tệp sao kê", chọn `docs/tv3/v2/fixtures/fx4_import.csv` trong gói nộp. Tệp tối đa 2 MB.
5. Bấm **Xem trước tệp**.
6. Kiểm tra mục **Xem trước lô nhập**.
7. Ở "Chế độ ghi", chọn **Chỉ ghi dòng hợp lệ**.
8. Bấm **Xác nhận ghi**.
9. Bấm **Xem trước tệp** lần nữa với cùng tệp, rồi **Xác nhận ghi**.

**Kết quả mong đợi (đã kiểm trong ca e2e `v2-sao-ke-theo-doi`, FX-4)**

- Xem trước: "Tổng số dòng" 30, "Dòng hợp lệ" 25, "Dòng lỗi" 5.
- Bảng "Dòng lỗi của lô nhập" có 5 dòng:
  - Dòng 26, mã E026, lý do `non_trading_session` (ngày không phải phiên giao dịch).
  - Dòng 27, mã E027, lý do `unknown_symbol` (mã không có).
  - Dòng 28, mã E028, lý do `insufficient_quantity` (bán quá số lượng).
  - Dòng 29, mã E029, lý do `invalid_quantity` (số lượng âm).
  - Dòng 30, mã D001, lý do `duplicate_external_id` (mã trùng).
- Sau khi ghi "Chỉ ghi dòng hợp lệ": thông báo "Đã ghi" với 25 dòng. Số dư tiền VND sau ghi kỳ vọng **500.068.580 VND** (theo e2e). **Đã kiểm 2026-12-10:** số dư tiền VND sau ghi tại ngày chốt 2026-12-10 là **500.068.580 VND** (khớp kỳ vọng). Lưu ý: các dòng sao kê có ngày từ 2026-11-02, nên với ngày chốt 2026-10-23 số dư là 0. Chọn ngày chốt đủ mới khi kiểm số dư sau nhập. Vì vậy, giao dịch mua hoặc bán có ngày trước 2026-11-02 trong cùng danh mục không có tiền từ sao kê: nạp tiền riêng với ngày trước hoặc bằng ngày mua (mục 4.5) trước khi mua.
- Lần ghi lại cùng tệp: "0 dòng mới" và "25 dòng đã có". Bảng "Lịch sử nhập sao kê" có hai dòng.
- Trạng thái lô: "Chờ xác nhận" (trước khi ghi), "Đã ghi" (sau khi ghi), "Ghi thất bại" (nếu lỗi).

**Chế độ "Tất cả hoặc không gì":** còn dòng lỗi thì không ghi dòng nào. **Đã kiểm 2026-12-10 trên gói 98d72a8 (có PR #93):** chọn "Tất cả hoặc không gì" và "Xác nhận ghi" thì hiện "Không ghi dòng nào. Chế độ tất cả hoặc không gì gặp dòng lỗi.", trạng thái lô `failed`, số dòng ghi `created` là 0. Trong danh sách lô, `rows_ok` là **25** và `rows_error` là 5. Đây là đúng theo hợp đồng sau PR #93 (`docs/hop-dong/openapi.yaml`): `rows_ok` là số dòng hợp lệ theo lần kiểm gần nhất, kể cả khi lô `failed`; số dòng thực sự ghi nằm ở `created`.
**Danh mục giấy:** nhập sao kê vào danh mục giấy của nhóm bị từ chối với "403 forbidden" (kỳ vọng của ca e2e). Đây là hành vi đúng.

### 4.8. Danh sách theo dõi và bộ lọc mã

**Danh sách theo dõi: thao tác**

1. Mở mục **Danh sách theo dõi**.
2. Nhập "Tên danh sách mới" (ví dụ "Thử nghiệm"), bấm **Tạo danh sách**.
3. Ở "Sàn", chọn `XSTC`. Ở "Mã tài sản", chọn `MSA`. Bấm **Thêm mã**.
4. Đổi tên bằng "Đổi tên danh sách" rồi bấm **Lưu tên**.
5. Xóa một mã bằng nút **Bỏ MSA khỏi danh sách**.
6. Xóa cả danh sách: bấm **Xóa danh sách**, rồi **Xác nhận xóa**.

**Kết quả mong đợi (đã kiểm trong e2e `v2-sao-ke-theo-doi`)**

- "Đã tạo danh sách “<tên>”", sau đó danh sách có tiêu đề đúng tên.
- Sau khi thêm MSA: "Đã thêm MSA". Bảng "Giá theo danh sách" có dòng MSA với ngày `2026-10-23`, giá `66.610 VND`, sàn `XSTC`.
- Mã không có giá hiện "Thiếu giá".
- Sau khi xóa: "Đã xóa danh sách “<tên>”".

**Bộ lọc mã: thao tác**

1. Mở mục **Bộ lọc mã**.
2. Chọn "Sàn" là `XSTC`, "Loại tài sản" là cổ phiếu, rồi bấm **Áp dụng bộ lọc**.
3. Có thể nhập "Giá từ", "Giá đến", "Ngành", "Số phiên tính thay đổi", "Thay đổi từ (%)", "Thay đổi đến (%)".
4. Bấm **Trang sau** để xem trang kế tiếp. Bấm **Xóa bộ lọc** để đặt lại.

**Kết quả mong đợi:** bảng dưới tiêu đề "Kết quả" chỉ có mã thuộc sàn XSTC (theo kỳ vọng E7). Số dòng và số trang phụ thuộc bộ lọc. Hiện có dòng "N mã · trang x / y". **Đã kiểm 2026-12-10:** với sàn XSTC và loại Cổ phiếu, có 10 mã trên một trang ("10 mã phù hợp; trang 1 trên 1"); mọi dòng thuộc XSTC. Khi chỉ có một trang, nút "Trang sau" bị vô hiệu. Trong danh sách theo dõi (đã kiểm): tạo danh sách, thêm MSA ("Đã thêm MSA", giá 66.610 VND ngày 2026-10-23), đổi tên, bỏ mã ("Đã bỏ MSA khỏi danh sách."), xóa danh sách ("Đã xóa danh sách"), đều đạt.

### 4.9. So sánh chỉ số

**Thao tác**

1. Chọn danh mục "Danh mục so sánh chỉ số mẫu 2026" ở thanh trên.
2. Mở mục **So sánh chỉ số**.
3. Ở "Chỉ số tham chiếu", chọn một trong: **VN-Index · VND**, **VN30 · VND**, **S&P 500 · USD**.
4. Ở "Kỳ", chọn **1 tháng**.
5. Ở "Ngày chốt tùy chọn", chọn `2026-10-23`, bấm **Áp dụng ngày chốt**.

**Kết quả mong đợi (kỳ vọng E4 trong [kỳ vọng demo v2](../../tv2/demo-flow-v2-ky-vong.md))**

- Trạng thái "ok" và số quan sát từ 20 trở lên cho cả ba chỉ số, kỳ 1 tháng đến 2026-10-23.
- Các thẻ số liệu: "Beta", "Alpha (năm hóa)", "Sai số theo dõi", "Tỷ lệ thông tin", "Lợi suất vượt kỳ", "Lợi suất tích lũy danh mục", "Lợi suất tích lũy chỉ số". Giá trị cụ thể đã kiểm (ví dụ VN-Index, kỳ 1 tháng, ngày chốt 2026-10-23: Beta -0,08; Alpha 23,70 %; Sai số theo dõi 9,08 %; Tỷ lệ thông tin 2,55).
- Biểu đồ "Hai chuỗi trên cùng trục thời gian" hiện hai đường trên cùng trục.
- Chỉ số mặc định phụ thuộc tiền cơ sở của danh mục: VN-Index cho danh mục VND, S&P 500 cho danh mục USD.

**Đã kiểm 2026-12-10:** ô chọn chỉ số là một ô chọn (`VN-Index · VND`, `VN30 · VND`, `S&P 500 · USD`). Với "Danh mục so sánh chỉ số mẫu 2026", kỳ 1 tháng, ngày chốt 2026-10-23: mỗi chỉ số hiện **22 cặp quan sát** (guide ghi "từ 20 trở lên", đạt), trạng thái không báo lỗi. Ví dụ VN-Index: Beta -0,08; Alpha (năm hóa) 23,70 %; Sai số theo dõi 9,08 %; Tỷ lệ thông tin 2,55. Mặc định khi mở trang là kỳ "1 năm", nên phải chọn "1 tháng" như bước 4.

### 4.10. Rủi ro danh mục

**Thao tác**

1. Mở mục **Rủi ro** ở thanh bên, hoặc bấm **Xem rủi ro** trong mục Danh mục.
2. Chọn **Kỳ tính** (Tất cả, 1 tháng, 3 tháng, ...).
3. Đặt "Ngày chốt tùy chọn" và bấm **Áp dụng ngày chốt**.

**Kết quả mong đợi**

- Tiêu đề "Rủi ro danh mục". Khối tóm tắt có "Dữ liệu mô phỏng" (đã kiểm trong e2e `v2-rui-ro-l5`).
- Các thẻ: "Volatility", "Sharpe", "Mức sụt giảm tối đa (MDD)". Mỗi thẻ có "Đơn vị", "Số quan sát", "Phiên chốt", "Kỳ tính".
- Với dữ liệu seed, MSA chỉ có 10 phiên giá (từ 2026-10-12 đến 2026-10-23), dưới ngưỡng 20 quan sát. Vì vậy các thẻ rủi ro thường hiện "—" kèm lý do "Chưa đủ 20 quan sát hợp lệ." Đây là hành vi đúng của hệ thống, không phải lỗi.

**Đã kiểm 2026-12-10:** với "Danh mục VN mẫu 2026", kỳ "Tất cả", phiên chốt 2026-10-23: Volatility, Sharpe và MDD đều hiện "—" với "Chưa đủ 20 quan sát hợp lệ."; số quan sát là 9 (kỳ 2026-10-12 đến 2026-10-23). Tập trung vốn (MSA 64,74 %) và Tương quan Pearson hiện. Danh mục "so sánh chỉ số" (cùng mã MSA nhưng dữ liệu khác) lại hiện số liệu với 24 quan sát, nên không nên suy ra "MSA chỉ có 10 phiên" cho mọi danh mục. Nút "Xem rủi ro" trong Danh mục đưa sang mục Rủi ro và giữ danh mục đã chọn (đã kiểm).
- Mục "Tập trung vốn" và "Tương quan Pearson" hiện theo vị thế và dữ liệu có sẵn.

Các lý do khác có thể gặp (theo `frontend/e2e/risk.ts`): "Thiếu giá đóng cửa để tính kết quả.", "Chưa có NAV gốc dương để tính kết quả.", "Chưa có vị thế để tính tỷ trọng hoặc tương quan.", "Chưa có giao dịch tính đến ngày chốt."

### 4.11. Cảnh báo

**Thao tác: tạo quy tắc**

1. Mở mục **Cảnh báo**.
2. Trong phần "Tạo quy tắc", chọn "Loại" (ví dụ "Biến động giá"), nhập "Ngưỡng" (ví dụ `5`), chọn "Tài sản" (ví dụ `MSA · XSTC`).
3. Đánh dấu "Trong ứng dụng" và/hoặc "Email".
4. Bấm **Lưu**.

**Thao tác: sửa, bật, tắt, xem lịch sử**

- **Sửa** mở quy tắc để chỉnh ngưỡng và kênh.
- **Tắt** hoặc **Bật** đổi trạng thái quy tắc.
- **Lịch sử** hiện các sự kiện đã kích hoạt của quy tắc.

**Kết quả mong đợi**

- Quy tắc seed hiện dạng "Biến động giá · 5 · in_app · Đang bật" và "Biến động giá · 5 · email · Đang bật" (đã kiểm: trên màn hình ngưỡng hiện `5.00`).
- Với dữ liệu seed, lịch sử quy tắc hiện "Chưa có sự kiện", vì biến động lớn nhất của MSA là 1,36%, dưới ngưỡng 5%.

**Đã kiểm 2026-12-10:** hai quy tắc seed hiện đúng (ngưỡng hiển thị `5.00`). Lịch sử hiện "Chưa có sự kiện". Tạo quy tắc mới (Biến động giá, ngưỡng 5, MSA · XSTC, trong ứng dụng) được; Tắt hiện "Đã tắt", bấm Bật lại; Sửa mở quy tắc với ngưỡng `5.00`. Chạy worker tay `evaluate-alerts --as-of 2026-10-23` thoát 0: `evaluated: 3`, `fired: 0`, Mailpit có 0 thư. **Chưa chạy:** kịch bản có sự kiện và thư (cần giá biến động lớn, E5 trong `demo-flow-v2.ps1`), vì không chạy được script đó trên stack này (xem mục 7).

**Kiểm sự kiện và email (tùy chọn, cần Mailpit)**

Để có sự kiện, cần giá biến động đủ lớn. Cách kiểm đầy đủ là chạy `demo-flow-v2.ps1` (bước E5): script tự thêm giá mô phỏng biến động +6% rồi chạy worker. Thư cảnh báo hiển thị tại `http://127.0.0.1:8025` khi đã bật Mailpit.

Chạy đánh giá cảnh báo bằng tay (trong WSL, thư mục `deploy`):

```sh
docker compose -f compose.yaml run --rm --no-deps -T worker python -m app.worker --once --job evaluate-alerts --as-of <ngày>
```

Mã thoát 0 là thành công. Chạy lại cùng `--as-of` không gửi thêm thư (khóa chống trùng).

**Thông báo trong ứng dụng.** Nút chuông ở thanh trên hiện "Thông báo, N chưa đọc". Bấm mở danh sách, bấm **Đánh dấu đã đọc** để đánh dấu.

### 4.12. Nhóm giấy và lệnh giấy (mô phỏng)

Lệnh giấy là giao dịch mô phỏng trong nhóm lớp. Không phải lệnh thật và không ảnh hưởng sổ thật.

**Tham gia nhóm**

1. Mở mục **Nhóm giấy**.
2. Ở phần "Tham gia nhóm", nhập "Mã tham gia" (ví dụ `799A6AE7` cho nhóm seed) và bấm **Tham gia**.

**Kết quả mong đợi:** nhóm hiện trong trang, tiêu đề "<tên nhóm> · Mô phỏng" và dòng "Mã tham gia: …". Mã hiển thị trên màn hình là mã đúng; nếu khác `799A6AE7`, dùng mã trên màn hình.

**Tạo nhóm:** điền "Tên nhóm", "Tiền ban đầu", "Tiền tệ" (VND hoặc USD), "Ngày bắt đầu", "Ngày kết thúc", rồi bấm **Tạo nhóm**.

**Đặt lệnh giấy**

1. Mở mục **Lệnh giấy** (tiêu đề "Lệnh giấy · Mô phỏng").
2. Chọn "Tài sản", "Loại lệnh" (Mua hoặc Bán), nhập "Số lượng". "Giá giả định để ước tính" chỉ dùng để ước tính phí, không gửi theo lệnh.
3. Bấm **Đặt lệnh giấy**.
4. Xem danh sách "Lệnh đã đặt". Bấm **Cập nhật trạng thái** để tải lại.

**Kết quả mong đợi**

- Lệnh vào danh sách "Lệnh đã đặt" ở trạng thái chờ.
- Lệnh chờ có thể bị từ chối khi kiểm giá khớp. Lệnh bị từ chối không tạo giao dịch.
- Khớp lệnh chạy bằng worker `match-paper-orders` (README mục 4: job chạy mỗi 300 giây, hoặc chạy tay). Lệnh chạy tay trong WSL, `--as-of` là một phiên giao dịch đã có giá:

  ```sh
  docker compose -f compose.yaml run --rm --no-deps -T worker python -m app.worker --once --job match-paper-orders --as-of <ngày phiên>
  ```

- Theo kỳ vọng E8, khi mã có giá mô phỏng 11.000 VND, hai lệnh mua chờ được khớp ở giá 11.000 và có trạng thái khớp. Mã ABC **không có giá trong bộ seed**. Muốn thấy khớp lệnh, dùng kiểm tự động E8 trong `demo-flow-v2.ps1`, hoặc để lệnh chờ và xem kết quả khi chạy thử.

**Đã kiểm 2026-12-10:**

- Sau mỗi lần mở lại trang (tải lại hoặc đăng nhập mới), phải bấm lại "Tham gia" với mã nhóm trước khi vào "Lệnh giấy". Không làm vậy, trang chỉ báo "Hãy tạo hoặc tham gia nhóm giấy trước." Với đúng mã `799A6AE7`, nhóm vào được.
- Đặt hai lệnh mua (100 MSA, giá giả định 66.610; 100 ABC không có giá): cả hai vào "Lệnh đã đặt" với trạng thái **Chờ khớp**. Ô "Phiên dự kiến" hiện `2026-12-10`.
- Worker `match-paper-orders --as-of 2026-10-23` **thoát mã 1**, thông báo `as_of phải là một phiên trong lịch.`: ngày chốt không được trước ngày đặt lệnh. Chạy với `--as-of 2026-12-10` thoát 0, kết quả `pending_seen: 2, filled: 0, still_pending: 2`. Seed không có giá sau 2026-10-23, nên hai lệnh vẫn chờ. Không kiểm được khớp lệnh ở giá 11.000 trên stack này: kịch bản E8 nằm trong `demo-flow-v2.ps1`, script này gắn image mặc định `iprm-demo-*` và `compose.mail.yaml` nên chưa chạy (xem mục 7). Bảng xếp hạng đã kiểm (xem gạch đầu dòng dưới). Chưa kiểm 404 cho người ngoài nhóm.
- Mục "Bảng xếp hạng" (dưới "Bảng xếp hạng", chọn nhóm đã tham gia): có cột Hạng, Tên, TWR, MDD, Giao dịch; ngày chốt mặc định là 2026-12-10 (đã kiểm, một thành viên, TWR 0,00).

**Bảng xếp hạng:** mục "Bảng xếp hạng" có cột "Hạng", "Tên", "TWR", "MDD", "Giao dịch". Bỏ trống "Ngày chốt bảng xếp hạng" để chốt theo phiên mới nhất của máy chủ. Theo kỳ vọng E8, người ngoài nhóm nhận lỗi 404; chưa kiểm trên stack này.

### 4.13. Báo cáo định kỳ

**Thao tác**

1. Chọn danh mục "Danh mục VN mẫu 2026" ở thanh trên.
2. Mở mục **Báo cáo**.
3. Ở "Kỳ báo cáo", chọn **Tùy chọn**. Nhập "Ngày bắt đầu" `2026-10-01` và "Ngày kết thúc" `2026-10-15`.
4. Ở "Định dạng", chọn **XLSX** (hoặc PDF).
5. Bỏ chọn "Kèm tóm tắt AI" nếu không cần.
6. Bấm **Tạo báo cáo**.
7. Chờ báo cáo chuyển sang "Hoàn tất" (worker chạy mỗi khoảng 300 giây), hoặc chạy worker tay bằng lệnh dưới đây. Khi đã "Hoàn tất", bấm **Tải tệp**.

**Kết quả mong đợi**

- Báo cáo mới hiện trong "Báo cáo đã tạo", tiêu đề dạng "2026-10-01 — 2026-10-15 · XLSX".
- Trạng thái theo thứ tự: "Đang chờ" → "Đang tạo" → "Hoàn tất". Nếu lỗi, trạng thái là "Thất bại" kèm lý do.
- Bấm **Tải tệp** tải về tệp XLSX.
- Nếu nút **Tạo báo cáo** hiện "Đang chờ hạn mức", hệ thống yêu cầu chờ trước khi gửi yêu cầu tiếp theo. Chờ rồi thử lại.

Chạy worker tay để dựng báo cáo ngay (trong WSL):

```sh
docker compose -f compose.yaml run --rm --no-deps -T worker python -m app.worker --once --job build-reports
```

Mã thoát 0 là thành công. Nếu job ghi `failed`, thoát mã 1 (README mục 4).

Báo cáo không kèm tóm tắt AI vẫn tạo được khi trợ lý đang tắt.

**Đã kiểm 2026-12-10:** "Kỳ báo cáo" và "Định dạng" là hai ô chọn (không phải nút chọn). Với "Tùy chọn", ngày 2026-10-01 đến 2026-10-15, định dạng XLSX, bỏ "Kèm tóm tắt AI", báo cáo xuất hiện là "2026-10-01 — 2026-10-15 · XLSX" với "Đang chờ". Sau `build-reports` của worker, trạng thái là "Hoàn tất", bấm **Tải tệp** được tệp `bao-cao-2026-10-01-2026-10-15.xlsx`, 8 957 byte, có 6 trang (Tổng quan, Phân bổ theo mã, ngành, sàn, tiền tệ, Giao dịch trong kỳ). Một báo cáo PDF kỳ tháng 12/2026 (tạo nhầm khi thử) lúc đầu cũng chạy; nó ghi "Thất bại" với thông báo chung "Báo cáo thất bại. Vui lòng thử lại sau.", không có lý do cụ thể. Vì một lô thất bại, `build-reports` thoát mã 1 (đúng như mục này mô tả).

### 4.14. Trợ lý AI

Trợ lý là `stub`: nội dung tạo từ số liệu của chính danh mục và tin tổng hợp, và chỉ nhằm mô tả. Không phải khuyến nghị đầu tư.

**Bước 1: bật trợ lý**

1. Mở mục **Hồ sơ rủi ro**.
2. Trong phần "Quyền riêng tư", mục "Trợ lý AI", chọn **Bật trợ lý AI**.
3. Bấm **Lưu lựa chọn**.

**Kết quả mong đợi:** dòng thông báo "Máy chủ xác nhận đã lưu: trợ lý AI đang bật." Trang Hồ sơ rủi ro gồm cả phần hồ sơ đầu tư (mục tiêu, thời hạn, mức chịu biến động, mức tổn thất tối đa, nhu cầu thanh khoản, phong cách). Phần này chỉ để mô tả hồ sơ của bạn, không phải khuyến nghị đầu tư. Nhóm rủi ro hiển thị do hệ thống tính và chỉ mang tính tham khảo.

**Bước 2: tạo tóm tắt**

1. Mở mục **Danh mục**, chọn "Danh mục VN mẫu 2026".
2. Đặt **Ngày chốt** `2026-10-23`, bấm **Áp dụng**.
3. Trong khối **Tóm tắt AI**, bấm **Tạo tóm tắt**.

**Kết quả mong đợi**

- Khối hiện dòng "Ngày chốt 2026-10-23 · Kỳ <kỳ>" (kỳ hiển thị theo mã kỳ của danh mục). Khi chưa chọn ngày chốt, khối hiện "Chọn ngày chốt ở trên để tạo tóm tắt."
- Tóm tắt xuất hiện kèm đoạn miễn trừ, nguyên văn theo kỳ vọng E9: "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định."
- Hai nút phản hồi tóm tắt là biểu tượng 👍 và 👎 (không có chữ trên màn hình).

**Tab Tin tức:** bấm tab "Tin tức" để xem tin mô phỏng theo danh mục. Tin hiển thị theo ngày chốt, nên có thể trống với một ngày chốt không có tin (đã kiểm: trống với 2026-10-23). Kịch bản E9 của `demo-flow-v2` nạp tin mẫu về MSA ngày 2026-11-27 (`deploy/qa/e9-news-fixture.sql`).

**Giới hạn:** mỗi người dùng có tối đa 20 lượt mỗi ngày (`IPRM_AI_DAILY_LIMIT`). Vượt quá, máy chủ trả "429 ai_quota_exceeded" (README mục 3). Đã kiểm: sau một lần tạo tóm tắt, bộ đếm hiện "Lượt còn lại: 19/20 hôm nay." Chưa kiểm việc vượt 20 lượt và khi trợ lý tắt (chưa chạy).

**Phần Dữ liệu còn thiếu (sửa theo PR #93):** mỗi khoảng trống hiện một lần và không có mã kỹ thuật `alloc_0_weight`. **Đã kiểm 2026-12-10 trên gói 98d72a8:** tóm tắt của "Danh mục VN mẫu 2026" ngày chốt 2026-10-23 có ba dòng khác nhau ("Chưa có số liệu Biến động…", "Chưa có số liệu Sharpe…", "Chưa có số liệu Chênh lệch lợi suất…"), không dòng lặp, không có `alloc_`. Xem mục 7.

**Đã kiểm thêm:** dòng "Ngày chốt 2026-10-23 · Kỳ 1M" và đoạn miễn trừ đúng nguyên văn. Sau khi tạo một tóm tắt, bộ đếm hiện "Lượt còn lại: 19/20 hôm nay." Tab "Tin tức" trống với ngày chốt 2026-10-23 (đúng như ghi chú). Hai nút phản hồi là biểu tượng 👍 và 👎, không có chữ "Hữu ích" / "Chưa hữu ích" trên màn hình.

### 4.15. Quản trị (chỉ tài khoản quản trị)

Mục **Quản trị** chỉ hiện với quản trị viên. Tài khoản khác nhận "Không có quyền truy cập".

**Các khối:** "Tài khoản", "Nhật ký vận hành", "Trạng thái đồng bộ" (có "Lịch sử đồng bộ giá"), "Tỷ giá", "Thao tác đồng bộ".

**Thao tác đồng bộ**

- **Đồng bộ giá:** gọi nguồn giá thật. Nếu chưa đặt `TWELVE_DATA_API_KEY`, thao tác báo lỗi `price_provider_not_configured` (README mục 8). Đây là hành vi đúng trong bản demo. **Đã kiểm 2026-12-10:** giao diện hiện thông báo tiếng Việt "Chưa cấu hình nhà cung cấp giá. Liên hệ quản trị hệ thống." (mã `price_provider_not_configured` không hiện trên màn hình).
- **Đồng bộ tỷ giá:** cập nhật tỷ giá. Kết quả hiện dạng "Đồng bộ tỷ giá: <trạng thái> · thêm …, cập nhật …, giữ nguyên …, từ chối ….". **Đã kiểm 2026-12-10:** "Đồng bộ tỷ giá: success · thêm 5, cập nhật 17, giữ nguyên 0, từ chối 0." Số mức tỷ giá tăng từ 33 lên 38. Tài khoản thường mở được trang Quản trị và thấy "Không có quyền truy cập" (đã kiểm).

Nút **Thử lại** tải lại các khối khi lỗi.

### 4.16. Chủ đề và thông báo

- **Chủ đề:** bấm biểu tượng ở thanh trên, chọn sáng, tối hoặc theo hệ thống. Nút "Đổi vòng tiếp theo" đổi lần lượt. Nếu trình duyệt không lưu được lựa chọn, có thông báo tương ứng. **Đã kiểm 2026-12-10:** mục "Chủ đề" trên thanh trên là một khối mở ra, có ba lựa chọn "Theo hệ điều hành", "sáng", "tối"; nút "Đổi vòng tiếp theo" có trên thanh trên; chọn "tối" đổi giao diện sang nền tối.
- **Thông báo:** xem mục 4.11.

---

## 5. Tắt, xóa dữ liệu

Các lệnh dưới đây chạy trong WSL, trong thư mục `deploy` của gói.

**Tạm dừng, giữ dữ liệu:**

```sh
docker compose -f compose.yaml stop
```

Bật lại: `docker compose -f compose.yaml up -d --wait`.

**Gỡ container, giữ dữ liệu, báo cáo và chứng chỉ:**

```sh
docker compose -f compose.yaml down
```

**Xóa toàn bộ dữ liệu, không hoàn tác được:**

```sh
docker compose -f compose.yaml down -v
```

Lệnh này xóa volume PostgreSQL, volume báo cáo và volume chứng chỉ của project `iprm-demo`. Sau đó phải dựng lại, nạp lại dữ liệu và tin cậy lại chứng chỉ. Chỉ chạy khi chắc chắn không cần dữ liệu. Không chạy trên project khác, không chạy `docker system prune`.

**Dọn máy:**

- Gỡ chứng chỉ khỏi kho tin cậy bằng `certmgr.msc` (Trusted Root Certification Authorities).
- `deploy\.env` chứa bí mật. Xóa thư mục gói khi không dùng nữa, và không sao chép `.env` đi nơi khác.
- Sao lưu bằng `backup.ps1` ghi vào `deploy\backups\`. Lớp WSL của `backup.ps1` chưa chạy thật trên Windows PowerShell 5.1 (xem mục 7). Sao lưu có ý nghĩa khi bạn sẽ khôi phục dữ liệu.

---

## 6. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Xử lý |
|---|---|---|
| `wsl` báo không có distro `Ubuntu` | Distro có tên khác | Chạy `wsl -l -v` để xem tên. Các script hardcode `Ubuntu`, nên đổi tên distro hoặc cài lại Ubuntu. |
| `docker` không có trong WSL | Docker chưa cài trong WSL | Cài Docker Engine và Compose v2 trong WSL Ubuntu, kiểm tra bằng `docker compose version`. |
| Cổng 8443 hoặc 8080 bị chiếm | Dịch vụ khác đang chạy | Chạy `Get-NetTCPConnection -LocalPort 8443`. Đổi `EDGE_HTTPS_PORT` (và `EDGE_HTTP_PORT`) trong `deploy\.env`, rồi đặt `ALLOWED_ORIGINS=https://localhost:<cổng mới>`. Chạy lại `up -d --wait`. |
| Build chậm hoặc treo, máy đứng | RAM trống thấp | Đóng ứng dụng khác, đo lại RAM (mục 1), build lại. |
| `wait-healthy.ps1` hết giờ | Một dịch vụ không khỏe | Chạy `docker compose -f compose.yaml ps -a`, rồi `logs --tail 100 <dịch vụ>`. Sửa nguyên nhân rồi `up -d <dịch vụ>`. Dịch vụ `edge` phụ thuộc `backend` và `frontend`. |
| `backend` thoát ngay | `SECRET_KEY` là giá trị mẫu, hoặc `.env` thiếu | Chạy `gen-secrets.ps1` (không `-Force` nếu volume có dữ liệu). |
| Trang hiện giao diện v1, không có thanh bên "Điều hướng chính" theo mục 4 | Build không có `VITE_UI_V2=true` | Build lại frontend với biến (mục 2.5), rồi `up -d --wait`. |
| Quay lại v1 | Muốn tắt v2 | Build lại không đặt biến: `docker compose -f compose.yaml build frontend`, rồi `up -d --wait`. Nếu `VITE_UI_V2=true` còn trong `.env`, xóa dòng đó trước. |
| Trình duyệt báo lỗi chứng chỉ | Chưa tin cậy chứng chỉ tự ký | Làm mục 2.8. |
| `demo-flow-v2.ps1` báo lỗi TLS | Chứng chỉ chưa tin cậy | Làm mục 2.8 hoặc truyền `SSL_CERT_FILE`. |
| `demo-seed` báo "Không tìm thấy người dùng" ở bước 5 | Email ở bước 5 khác email đã tạo ở bước 4 | Chạy lại `demo-seed.ps1` với đúng một email, và dùng email đó khi đăng nhập (README mục 2.4). |
| Đăng nhập báo sai quá nhiều lần | Giới hạn theo IP | Chờ theo thời gian trong thông báo rồi thử lại. |
| Ô chọn danh mục trống | Chưa có danh mục hoặc chưa nạp seed | Chạy `demo-seed` hoặc tạo danh mục mới (mục 4.4). |
| Mục Nhập sao kê báo "Chưa có mẫu" | Chưa có mẫu ánh xạ | Chạy lại `demo-seed` (idempotent), rồi tải lại trang. |
| Tệp sao kê bị từ chối | Quá 2 MB hoặc sai định dạng | Dùng tệp CSV đúng mẫu, nhỏ hơn 2 MB. |
| Nhập sao kê vào danh mục giấy báo "403 forbidden" | Danh mục giấy không nhận sao kê | Đúng hành vi. Nhập vào danh mục thường. |
| Lô "Tất cả hoặc không gì" hiện `rows_ok` 25 | Đúng theo hợp đồng sau PR #93: lô `failed` không ghi dòng nào (`created` 0). Không phải lỗi. | Xem mục 4.7. |
| Worker `match-paper-orders` báo `as_of phải là một phiên trong lịch.` | `as_of` trước ngày đặt lệnh, hoặc không có phiên trong lịch | Dùng ngày không trước ngày đặt lệnh (mục 4.12). |
| `wsl -d Ubuntu` báo `failed to connect to the docker API` (mục 1, 2.5, 2.7) | Docker Desktop là engine, Ubuntu không có daemon | Chạy `docker compose` trực tiếp trong PowerShell (mục 2.5, 2.7). |
| Log `Found orphan containers (...mailpit...)` khi nạp dữ liệu | `IPRM_COMPOSE_EXTRA` không liệt kê `compose.mail.yaml` | Vô hại. Xem mục 2.6. |
| Báo cáo mãi ở "Đang chờ" | Worker chưa chạy tới | Chờ tối đa 300 giây, hoặc chạy `build-reports` bằng tay (mục 4.13). |
| Báo cáo "Thất bại" | Job lỗi | Xem lý do trong thẻ báo cáo và log: `logs --tail 100 worker`. |
| Đồng bộ giá báo `price_provider_not_configured` | Chưa có khóa nguồn giá | Đúng hành vi trong bản demo (mục 4.15). |
| Không có thư trong Mailpit | Chưa bật Mailpit, hoặc không có sự kiện | Bật `compose.mail.yaml` (mục 2.6). Với seed, không có sự kiện nên không có thư (mục 4.11). |
| Lệnh giấy không khớp | Mã chưa có giá, hoặc worker chưa chạy | Chạy `match-paper-orders` (mục 4.12). ABC không có giá trong seed. |
| Mục "Dữ liệu còn thiếu" lặp dòng hoặc hiện `alloc_0_weight` | Đã sửa theo PR #93; kiểm trên gói 98d72a8 không thấy lặp dòng | Nếu còn thấy, báo kèm SHA của gói. Xem mục 4.14. |

---

## 7. Giới hạn và phần chưa chạy thật

Các giới hạn này lấy từ README mục 9 và bàn giao T37. Đọc trước khi kết luận.

- **`backup.ps1` trên Windows PowerShell 5.1:** lớp bọc WSL chỉ được kiểm cú pháp, **chưa chạy thật**. `backup.sh` đã chạy trong CI. Chạy thử trên project riêng trước khi cần khôi phục thật.
- **`demo-flow-v2.ps1` và `demo-seed.ps1` trên Windows PowerShell 5.1:** `demo-flow-v2.ps1` **chưa chạy trọn trên Windows PowerShell 5.1**. CI chạy trên Linux với pwsh. Script gọi `docker` trực tiếp trên PATH Windows (mục 3.4). `demo-seed.ps1` mặc định gọi qua WSL, và cũng chưa được xác nhận trên máy này.
- **Dữ liệu mô phỏng.** Giá, chỉ số, tỷ giá, lịch, biểu phí và tin đều là dữ liệu mô phỏng. Không dùng để ra quyết định đầu tư.
- **Trợ lý AI là `stub`.** Không gọi nhà cung cấp thật. Bật `anthropic` cần khóa do chủ dự án cấp và chưa thuộc phạm vi bản demo này.
- **Lệnh giấy** chưa kiểm bước giá và biên độ giá (README mục 9).
- **Đã sửa theo PR #93, kiểm trên gói 98d72a8:** phần Dữ liệu còn thiếu (mục 4.14) và chế độ "Tất cả hoặc không gì" (mục 4.7). Theo hợp đồng sau PR #93, `rows_ok` là số dòng hợp lệ, kể cả lô `failed`.
- **Chưa chạy trên stack này (2026-12-10):** `demo-flow-v2.ps1` (E1–E9) và `demo-seed.ps1` trên Windows PowerShell 5.1 qua WSL; kịch bản có sự kiện và thư cảnh báo (E5); khớp lệnh ở giá mô phỏng và 404 cho người ngoài nhóm (E8). Lý do: `demo-flow-v2.ps1` gắn `compose.mail.yaml` và dùng image mặc định `iprm-demo-*`, nên không chạy an toàn trên stack có image tag riêng; các script cũng gọi `docker` theo cách khác với máy này.
- **Chưa làm:** bước 2 của mục 2.8 (`certutil -user -addstore Root`), vì là thay đổi kho tin cậy của người dùng; cần người dùng tự quyết. `backup.ps1`, `Tải lại lịch sử` (khi mạng gián đoạn), và các lệnh sự cố ở mục 6 chưa được gây lỗi để kiểm.
- **Đăng ký** (`POST /api/v1/auth/register`) chưa đi qua giới hạn băm mật khẩu đồng thời (README mục 6.5).
- **Giới hạn đăng nhập:** guide cũ ghi chờ cố định 12 giây theo IP (README mục 9). **Đã đo 2026-12-10:** sau sáu lần sai, thông báo là "Thử lại sau 15 phút."; khởi động lại container `edge` không xóa khóa.
- **Ô "Tìm mã nhanh" và nút "Tài khoản"** ở thanh trên chưa có chức năng trong bản này.
- **Chưa đo** dung lượng đĩa và thời gian build. **Đã đo 2026-12-10 (RAM):** trống 3830 MB trước khi dựng; sau khi đóng ChatGPT và codex (không tắt ứng dụng khác) còn 4492 MB; sau khi build còn 2909 MB, dưới ngưỡng 3072 MB; giải phóng bằng `drop_caches` của Docker Desktop lên 3946 MB, rồi dựng. Dựng stack từ image có sẵn mất khoảng 25 giây.

Các mục ghi "Đã kiểm 2026-12-10" đã đo trên một stack thật cùng ngày (gói 98d72a8, Docker Desktop, project `iprm-c2-goi`); các mục "Chưa chạy" nêu ở trên chưa được kiểm. Khi gặp khác biệt, ưu tiên số trên màn hình, rồi cập nhật lại tài liệu. Biên bản chi tiết: `docs/tv1/t37/bien-ban-chay-thu-goi-nop.md`.
