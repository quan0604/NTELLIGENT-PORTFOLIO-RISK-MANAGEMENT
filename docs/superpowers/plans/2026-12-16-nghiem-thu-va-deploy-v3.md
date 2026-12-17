# IPRM v3 · Nghiệm thu phần sản phẩm và triển khai — Implementation Plan

> **Bắt đầu nhanh** · Xem bảng tiến độ, sau đó sao chép khối giao việc và đúng mục task bên dưới.

**Goal:** Nghiệm thu phần Chủ dự án phụ trách, chạy được bản v3 từ mã nguồn trên môi trường sạch, có bằng chứng tích hợp, có thể triển khai và phục hồi an toàn. Phát hành riêng khi Chủ dự án duyệt.

**Architecture:** Dùng lại shell v3, API và stack hiện hữu. Kiểm trên môi trường cô lập trước website 9443, staging trước production. Bảo toàn v2. Chatbot do thành viên khác bàn giao sau.

**Tech Stack:** Windows PowerShell, React/TypeScript/Vite, Vitest, Playwright, FastAPI, uv, pytest, Alembic, PostgreSQL 17, Docker Compose, Nginx, GitHub Actions.

**Spec:** [Plan tổng](2026-12-12-giao-dien-v3.md), [Giai đoạn 9](2026-12-12-giai-doan-9-chi-tiet.md), [brief](../thiet-ke/2026-12-12-giao-dien-v3-brief.md), [prototype](../thiet-ke/iprm-v3-prototype.html), [kiểm kê](../thiet-ke/chuan/kiem-ke.json), [GĐ8](../nghiem-thu/giai-doan-8.md), [47–48](../nghiem-thu/giai-doan-9-task-47-48.md), [Google](../../v3/google-dang-nhap.md). Quyết định phạm vi ngày 16/12/2026 của Chủ dự án ưu tiên khi khác plan cũ.

## Bàn giao ngày 17/12/2026 · Bắt đầu ở F05

**Task cần giao ngay là F05, bước 1 – chốt chính sách và chuẩn bị môi trường.** Chưa có bằng chứng đăng nhập Google thật. Không giao lại F01–F04 trừ khi phát hiện hồi quy.

| Mã | Kết quả tại mốc kiểm | Còn phải làm |
|---|---|---|
| F00 | Đã qua kiểm ban đầu, không có commit riêng | Lặp G trước mỗi lần giao |
| F01 | Đã hoàn thành cấu hình và kiểm bản thử · `d65e12e` | Nâng website ở F10 |
| F02 | Đã hoàn thành diễn tập DB thử · `770a690`, `8e83d08` | Backup dữ liệu thật và kiểm phục hồi lại ở F10 |
| F03 | Đã hoàn thành kiểm tự động backend · `ed0e6ff` → `693958d` | Google bên ngoài và log runtime ở F05 |
| F04 | Đã hoàn thành kiểm giao diện với fixture · `1b26823` → `961a87d` → `0281436` | Xác nhận trình duyệt với Google thật ở F05 |
| F05 | **Tiếp theo** · đang chuẩn bị | Chọn chính sách, kiểm HTTPS, đăng nhập thật, lưu bằng chứng |
| F05A | Đã duyệt triển khai (Native) | Quên mật khẩu qua email một lần (`0021_password_reset_tokens`) |
| F06 | Chưa giao | Sửa tràn, kiểm 10 màn × 5 độ rộng và hai nền |
| F07 | Chưa giao | Tái hiện Ctrl+K, kiểm focus và 20 lần lặp |
| F08 | Chưa giao | Tách tài khoản, đối chiếu nghiệp vụ, PostgreSQL, SSE và Mailpit |
| F09 | Chưa giao | 37 mục ngoài chatbot, so ảnh hai nền, CI riêng cho v3 |
| F10 | Chưa giao, cần duyệt vận hành | Nâng đúng website 9443 và kiểm dữ liệu cũ |
| F11 | Chưa giao, cần duyệt hạ tầng | Staging, domain, TLS, email, giám sát và phục hồi |
| F12 | Chưa giao | README, ERD, demo, biên bản và Chủ dự án ký |
| F13 | Chờ quyết định phát hành | Production nếu duyệt, hoặc dừng sau F12 |

**Quy ước** [x] ghi nhận kết quả trong phạm vi đã nêu. [ ] là việc còn mở. F04-QA, F04-ENV và F04-SYNC là ba bước kiểm trung gian. F05A chỉ tính khi có quyết định bổ sung. Không cộng Task 49–50 vào tiến độ riêng. Chưa nghiệm thu toàn sản phẩm.

### Bằng chứng và giới hạn

- Mã kiểm `0281436925894c34cddd9859242186d94a7ad406`, cha `961a87da2380abf3d5c47ab9c04185c572005e8f`. Mốc trước 10 commit là `d19c6c22913d9b692fe86d30bb5ae7a924f95349`. Commit cập nhật tài liệu này nối sau mã kiểm. Không hardcode SHA này làm HEAD cho các task kế tiếp.
- F04-ENV · Docker đã chạy, PG thử 5439 đã nhận kết nối. Bản xem thử riêng 19472 có DB `iprm_view` ở `0020_user_scripts`, feed mô phỏng và Google tắt. Đã thấy màn Tổng quan sau đăng nhập demo. Đây không phải bằng chứng cho bản 9443, đăng nhập Google hoặc TLS hợp lệ. Không chiếm cổng hay dừng preview 19472.
- F04-QA · Frontend 654/654, build v3 và v2, offline và typecheck E2E đạt. Playwright v3 với fixture trên HTTPS loopback 19481 đạt 110/110 sau khi đổi máy chủ thử. Sáu tệp backend (deploy, Google OAuth, Google login, drawings, user prefs, user scripts) đạt 150 ca, bỏ qua 11 ca thiếu `sh` trên Windows. Hợp đồng đạt 57/57 ca tự kiểm. Chưa chạy toàn bộ backend tại máy trong lượt này.
- F04-SYNC · Đối chiếu commit cha, file và diff. Xem [lịch sử CI của nhánh](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/workflows/ci.yml?query=branch%3Av3%2Fthi-truong) theo SHA thực sau push. Xác nhận CI trước khi giao tiếp. CI hiện có kiểm Playwright v1/v2. F09 bổ sung Playwright v3. Không lấy CI mốc cũ hoặc log local để thay CI mới.
- [Runbook F02](../../v3/van-hanh-va-khoi-phuc.md) ghi 31 ca đạt ở lượt diễn tập trước. [Tài liệu Google](../../v3/google-dang-nhap.md) ghi rõ chính sách email trùng. Nút Quên mật khẩu hiện hướng dẫn liên hệ quản trị viên.

### Cách giao đúng một task

Chủ dự án copy khối sau cùng **một mục Task** tương ứng bên dưới. Mỗi mục có nơi làm việc, phạm vi sửa và điều kiện bàn giao. Agent có quyền đọc repo phải mở đúng bản plan đã đồng bộ. Không cần copy toàn bộ tài liệu vào chat.

```text
Bạn là Agent thực hiện duy nhất task được đính kèm. Trả lời bằng tiếng Việt.
Nơi làm việc trên máy dự án là C:\iprm-w\v3, nhánh v3/thi-truong.
Đọc docs/superpowers/plans/2026-12-16-nghiem-thu-va-deploy-v3.md,
phần Global Constraints, bộ lệnh chuẩn và đúng mục được giao.
Chạy G, đối chiếu SHA với điều phối và đọc diff nếu mốc đã đổi.
Không sửa file ngoài phạm vi, không chạm V2, chatbot, dữ liệu thật hay stack đang dùng.
Không tự push, merge, tạo nhánh/worktree hoặc chuyển task.
Chỉ dùng môi trường thử riêng. Dừng trước thao tác cần quyền chưa được cấp.
Nếu sửa code, chứng minh RED → GREEN và kiểm hồi quy. Chỉ commit file được giao.
Báo SHA trước/cha/sau, diff, lệnh, số đạt/lỗi/bỏ qua, bằng chứng và phần chưa kiểm.
Dừng sau bàn giao để điều phối kiểm độc lập.
```


## Global Constraints

- Mốc mã sản phẩm ban đầu của kế hoạch 16/12 `9a55698c3cba841de66b44c23f45ff90cffd8250`, cha `c867ac6f4a96c541de5ad12b8d000b9fb70d82fb`. Commit chứa plan nối sau mốc này. Khi bắt đầu lấy HEAD thật và đọc log. Mỗi task sau lấy SHA đã kiểm của task trước. Không reset về mốc tham chiếu.
- Chỉ làm trong checkout v3 được giao, nhánh `v3/thi-truong`. Một agent triển khai tại một thời điểm. Điều phối đọc và kiểm độc lập. Không tạo nhánh/worktree, stash, rebase, merge, tag, force push, PR main hoặc dọn tệp của người khác. Không sửa main, tag v2.0, stack iprm-nghiemthu 8443 hay preview 19448 và 19472. Không đưa đường dẫn cá nhân vào Git.
- Ngoài phạm vi hoàn toàn từ F00 đến F13 gồm Task 49–50, API, giao diện, prompt, dữ liệu và logic chatbot. Không giao, sửa, nghiệm thu, tích hợp hay đánh dấu xong các phần này. AI giữ stub, không gọi dịch vụ trả phí. Nếu thành viên khác thay đổi file chung hoặc HEAD, dừng ghi, đối chiếu phần giao nhau và thống nhất mốc mới. Không vô hiệu hóa kiểm thử sẵn có.
- Mỗi task code dùng RED → GREEN → hồi quy. Test phải thể hiện hành vi sai, ưu tiên lỗi chức năng hơn lỗi thiếu module. Task vận hành dùng kiểm trước → diễn tập → xác minh → hoàn nguyên nếu lỗi. Ghi cả lần lỗi và lần chạy lại. Chỉ stage đúng tệp đã duyệt, một commit cục bộ cho task có diff, không commit rỗng. Không sửa plan để hợp thức hóa kết quả.
- Chỉ push đúng SHA khi Chủ dự án duyệt lượt đó. Quyền push plan không áp dụng mã triển khai. Xin duyệt riêng trước khi thay đổi website/DB 9443, dùng OAuth thật, gửi thư thật, tạo tài nguyên bên ngoài, đổi DNS, phát sinh phí hoặc phát hành. Duyệt phải chỉ rõ môi trường và phạm vi. Không yêu cầu mật khẩu, token hay bí mật trong chat. Không đọc bí mật của Chủ dự án. Dùng tài khoản thử, che thông tin trong log và ảnh.
- Không chạy lệnh thay đổi DB nếu chưa xác minh project, host, port, tên DB, volume và migration hiện tại. Không down stack hiện hữu, xóa volume, ghi đè DB, seed dữ liệu giả vào production, hoặc dùng dữ liệu người dùng làm fixture. Chạy việc nặng tuần tự.
- Mỗi task dưới đây là một lần giao. File ghi theo gốc repo. Danh sách là phạm vi sửa, tài liệu tham chiếu chỉ đọc. Nếu phát hiện phải đổi hợp đồng, schema, thiết kế hoặc thêm file ngoài phạm vi, báo trước. Sau hai lượt sửa vẫn đỏ, dừng và trình bằng chứng. Không tự bỏ test, hạ ngưỡng hoặc tăng timeout để qua cổng.

## Review Focus

1. Health xanh nhưng image khởi động nhầm V2 → F01, F09, F10 xác nhận bundle và DOM.
2. DB sai đích hoặc restore mất báo cáo → F02, F10, F12 kiểm phục hồi thật, số liệu đối chiếu và rollback.
3. Google trùng email, token sai, lỗi callback lộ thông tin → F03–F05 và F11.
4. Tác vụ muộn ghi nhầm tài khoản, dữ liệu replay trộn live → F07–F08 kiểm cả transport bỏ qua abort và stack thật.
5. CI xanh thiếu V3, giao diện hẹp bị che, shortcut chập chờn → F06, F09, F12 không dùng lượt chạy lại để xóa lỗi.

## Cách điều phối và bộ lệnh chuẩn

Ghi tiến độ trong chat và nhật ký ngoài repo theo chuỗi CHƯA GIAO → ĐANG LÀM → CHỜ QA → ĐẠT / CẦN SỬA / BỊ CHẶN. Mỗi dòng có mã, SHA cha, SHA kiểm, môi trường, bằng chứng, lỗi, người duyệt và việc kế tiếp. ĐẠT kỹ thuật khác nghiệm thu của Chủ dự án. Không cập nhật phần trăm bằng ước lượng.

**G · Git** chạy trước giao, sau bàn giao và sau kiểm. Nếu khác nhánh thì dừng. Với commit mới kiểm cả `git diff --check <base> HEAD`, `git diff --name-status <base> HEAD` và đọc diff. Giữ nguyên mọi tệp chưa theo dõi ban đầu, gồm hai tệp kiểm kê và thu gọn nhánh nếu còn.

```powershell
git branch --show-current
git rev-parse HEAD HEAD^
git log -4 --oneline
git diff --cached --name-status
git status --short --untracked-files=all
git ls-remote origin refs/heads/main refs/heads/v3/thi-truong
```

**B · Backend** chạy từ `backend/`. Chọn file test trong task trước, khi chốt chạy cả suite. DB test duy nhất cho pytest PG là `iprm-v3-pgtest` tại 127.0.0.1:5439 với schema riêng từng test. Xác nhận URL bằng kiểm host/port không in thông tin xác thực. Cấp DATABASE_URL_TEST, DATABASE_URL cùng trỏ DB thử và SECRET_KEY dùng một lần trong tiến trình thử khi suite cần. Không nạp cấu hình website. Kiểm mã thoát từng lệnh, không tái dùng basetemp.

```powershell
uv run --locked --offline alembic heads
uv run --locked --offline python ../docs/hop-dong/kiem_tra_mau.py
$base = Join-Path $env:TEMP ("iprm-final-" + [guid]::NewGuid())
uv run --locked --offline pytest -r sxfE --tb=short --basetemp $base
```

**F · Frontend** từ `frontend/` trong phiên PowerShell riêng. Chạy unit có mục tiêu trước, sau đó hồi quy. Dùng build v2 trong thư mục đầu ra riêng của repo, không deploy v2.

```powershell
npm.cmd test -- --run
$env:VITE_UI = 'v3'
npm.cmd run build
Remove-Item Env:VITE_UI
npm.cmd run build:v2
npm.cmd run check:offline
npm.cmd run test:e2e:typecheck
```

**E · Trình duyệt** dùng origin HTTPS loopback thử đã xác minh không trùng, ví dụ dưới đây chỉ khi 19441 đang phục vụ đúng bundle thử. Đặt biến trước cả --list. Không dùng mặc định 8443. Dừng tiến trình do task tạo trong finally, kiểm không còn listener. Fixture, PG thử, HTTP thực, staging và CI là năm loại bằng chứng riêng.

```powershell
$env:IPRM_E2E_BASE_URL = 'https://127.0.0.1:19441'
$env:IPRM_E2E_V3 = 'on'
$env:IPRM_E2E_V2 = 'off'
npm.cmd run test:e2e -- --list
npm.cmd run test:e2e -- --workers=1
```

Khi thay bộ lọc, kiểm --list riêng cho v1, v2, v3 với đúng biến. Playwright hiện bỏ qua lỗi TLS và chỉ nhận loopback. Kiểm TLS riêng không bỏ qua xác minh. Kiểm staging/production bằng trình duyệt và phép thử được duyệt, không mở khóa cấu hình này để trỏ suite ghi dữ liệu vào website.

---

### Task F00: Chốt mốc và điều kiện kiểm

**Đã kiểm ban đầu** · QA_TESTER · gốc repo và kiểm chỉ đọc dịch vụ. Lặp kiểm trước mỗi lượt.

**Files:** Chỉ đọc repo, nhật ký riêng ngoài Git. Không commit.

- [x] Đã xác định baseline và phạm vi ngoài chatbot. Chạy lại G khi tiếp quản checkout chung.
- [x] Đọc biên bản và kiểm kê. Chốt tập 37 khóa ngoài bốn khóa `tro-ly-trong`, `tro-ly-tra-loi`, `tro-ly-chua-bat`, `tro-ly-loi`. Nếu số lượng khác, liệt kê chênh lệch để xét.
- [ ] F10 · Kiểm lại chỉ đọc 9443 gồm health, auth/providers, entry JS thực và alembic_version. Bằng chứng ngày 16/12 là mountV2, 0017_google_login, google=false và máy kiểm chưa tin cậy TLS. Đối chiếu lại trước khi kết luận. Kiểm F và xác nhận có môi trường PG thử.
- [x] Đạt khi xác định SHA, khoảng trống, tài nguyên thử và phương án cô lập. Không lấy số test cũ làm bằng chứng mới.

### Task F01: Docker phải khởi chạy đúng giao diện v3

**Đã hoàn thành trên bản thử** · IMPLEMENT · deploy/ và backend/tests/. Kiểm trên project Compose riêng.

**Files:** `deploy/compose.v3.yaml`, `backend/tests/test_deploy_config.py`. Đọc `deploy/compose.yaml`, `frontend/Dockerfile`, `frontend/src/main.tsx`. Commit `fix(deploy): chọn đúng giao diện v3 trong compose`.

- [x] Đã thêm `test_v3_compose_selects_v3_without_legacy_override`. Kiểm cấu hình hợp nhất kể cả khi biến cũ true. Mặc định compose gốc truyền VITE_UI_V2=true và Dockerfile ưu tiên biến cũ. Không in secrets khi đọc config.
- [x] Đặt build.args riêng ở services.frontend của overlay v3, `VITE_UI: v3` và `VITE_UI_V2: ""`. Giữ nguyên cấu hình gốc v2. Kiểm cả cấu hình có và không có hai overlay mail.
- [x] Kiểm cấu hình hợp nhất và shell trên bản thử riêng. Khi dựng lại phải tách cả image, cổng, network và volume. Giữ nguyên 8443.

### Task F02: Diễn tập backup, restore và migration

**Đã diễn tập trên DB thử** · DEVOPS · docs/v3/ và PostgreSQL thử mới. Giữ bản sao ngoài repo.

**Files:** `docs/v3/van-hanh-va-khoi-phuc.md` mới. Đọc `deploy/backup.ps1`, `deploy/backup.sh`, `backend/migrations/versions/`. Commit `docs(v3): quy trình sao lưu và phục hồi đã diễn tập`.

- [x] Dựng PostgreSQL thử mới, tạo dữ liệu giả ở 0017. Lập bảng đối chiếu tài khoản thử, danh mục, giao dịch, số dư và tệp báo cáo. Kiểm script mặc định dùng iprm-demo, không gọi với mặc định.
- [x] Tạo pg_dump -Fc và bản sao volume báo cáo, SHA256, kiểm pg_restore --list. Khôi phục vào DB và volume thử mới, đối chiếu số dòng, tổng kiểm và khả năng mở báo cáo. Không đưa dump vào Git.
- [x] Trên bản phục hồi thử chạy `uv run --locked --offline alembic upgrade head` sau kiểm đích. Xác nhận `0018_chart_drawings` → `0019_user_prefs` → `0020_user_scripts` → `0021_password_reset_tokens` (F05A), chỉ một head. Nếu repo có migration mới, rà soát riêng. Chạy B mục tiêu `tests/test_v3_drawings_pg.py`, `tests/test_v3_user_prefs_pg.py`, `tests/test_v3_user_scripts_pg.py`, `tests/test_v3_password_reset_pg.py` trên PG thử 5439.
- [ ] F10 · Đã diễn tập phục hồi DB thử. Còn diễn tập quay lại phiên bản cũ bằng ảnh ứng dụng tương thích và DB phục hồi riêng. Ghi thời gian, điểm dừng ghi, nguy cơ mất dữ liệu sau backup, cách chuyển lại. Chưa nâng website thật.

### Task F03: Hoàn thiện callback và xác minh danh tính Google

**Đã đạt kiểm tự động** · IMPLEMENT · backend/ và docs/hop-dong/. Dùng khóa ký thử và PG 5439.

**Files:** `backend/app/services/google_oauth.py`, `backend/app/services/auth.py`, `backend/app/api/v1/auth.py`, `backend/tests/test_v3_google_oauth.py`, `backend/tests/test_v3_google_login_pg.py`, `backend/pyproject.toml`, `backend/uv.lock` nếu cần. Nếu thay response đã công bố, đồng bộ `docs/hop-dong/openapi.yaml` và `docs/hop-dong/mau/v3.json`. Commit `fix(v3): xác minh đăng nhập Google và điều hướng đúng ứng dụng`.

- [x] Kiểm token giả chữ ký bị từ chối, sai iss/aud/exp/nonce, thiếu sub, email chưa xác minh, state sai/hết hạn, hủy, timeout, cấu hình thiếu và callback có slash. Mock khóa và token endpoint, không gửi bí mật qua mạng trong unit. Đọc [hướng dẫn Google](https://developers.google.com/identity/openid-connect/openid-connect).
- [x] Dùng thư viện OIDC được duy trì để kiểm chữ ký với khóa công khai Google, issuer, audience, hạn và nonce. Giữ PKCE, state, cookie Secure/HttpOnly, thời hạn, kiểm email và định danh sub. Lỗi xác minh phải từ chối, không tạo phiên. Không tự liên kết email đã có chủ.
- [x] Callback thành công về `/#/tong-quan` khi flow đã xác thực thuộc v3. Giữ `/v2/#/bieu-do` cho v2. Từ chối đích tùy ý, kiểm cookie và mã lỗi được phép.
- [x] Chạy B mục tiêu hai file Google và hợp đồng. Xác nhận session cookie, logout, cùng sub không tạo trùng, tài khoản mật khẩu giữ nguyên khi email trùng.

### Task F04: Hoàn thiện nút Google và trải nghiệm đăng nhập

**Đã đạt kiểm với fixture** · IMPLEMENT · frontend/ và docs/v3/. Chạy F và E cô lập.

**Files:** `frontend/src/v3/pages/LoginPage.tsx`, `frontend/src/v3/pages/login.test.tsx`, `frontend/e2e/v3-ho-so.e2e.ts`, `docs/v3/google-dang-nhap.md`. Commit `feat(v3-ui): hoàn thiện đăng nhập Google và xử lý hủy`.

- [x] Kiểm GET /api/v1/auth/providers trả true, false, lỗi, phản hồi muộn sau unmount. Nút Tiếp tục với Google chỉ có ở chế độ đăng nhập khi bật, đi đúng /api/v1/auth/google/start?ui=v3 một lần, dùng được bằng bàn phím. Không đưa client secret vào frontend.
- [x] Hiển thị lỗi tiếng Việt an toàn cho hủy, trùng email, hết phiên, nhà cung cấp lỗi. Không suy ra hoặc hiển thị dữ liệu tài khoản khác. Đăng nhập mật khẩu, đăng ký, đăng xuất và quên mật khẩu vẫn có đường dùng. Kiểm chức năng thực của quên mật khẩu, ghi lỗi nếu chỉ là nút, không báo đạt khi chưa hoạt động.
- [x] F và E mục tiêu `v3-ho-so.e2e.ts` và parity đăng nhập hai nền. Ghi cách cấu hình OAuth Web client, IPRM_GOOGLE_CLIENT_ID, IPRM_GOOGLE_CLIENT_SECRET, IPRM_PUBLIC_BASE_URL và URI ví dụ cho website 9443 `https://localhost:9443/api/v1/auth/google/callback`. Cấu hình staging và production tách riêng. Không đưa giá trị bí mật vào tài liệu.

### Task F05: Quyết định liên kết tài khoản và kiểm Google thật

**Tiếp theo** · QA_TESTER · C:\iprm-w\v3 trên v3/thi-truong. Đọc docs/v3/google-dang-nhap.md và mã auth.

**Files:** Cập nhật `docs/v3/google-dang-nhap.md`. Nếu duyệt liên kết, lập phạm vi con cho `ProfilePage.tsx`, `profile-api.ts`, auth service/router/schema, hợp đồng, test PG và `v3-ho-so.e2e.ts` trước khi code. Commit tài liệu `docs(v3): ghi nhận chính sách và kiểm thử Google`.

- [ ] **Bước 1 · giao ngay, chỉ đọc.** Chạy G. Kiểm cấu hình provider bật/tắt, xác định origin HTTPS tin cậy, callback khớp origin, người quản lý OAuth client thử và cách kiểm log Nginx/Uvicorn bằng dấu giả. Không in cấu hình nhạy cảm. Báo điều kiện thiếu và dừng để Chủ dự án chốt chính sách, môi trường và người đăng nhập.
- [ ] **Bước 2 · chính sách.** Mặc định giữ từ chối tự liên kết. Xin quyết định riêng nếu cần liên kết trong Hồ sơ. Nếu chưa duyệt, ghi rõ giới hạn, vẫn kiểm đăng nhập Google mới và tài khoản đã liên kết. Không tự mở rộng schema.
- [ ] Nếu được duyệt, kiểm RED → GREEN xác thực lại bằng mật khẩu, CSRF, flow buộc đúng phiên, sub duy nhất, chống callback muộn sau đổi người dùng, hủy liên kết chỉ khi còn phương thức khác. Kiểm lưu lại sau đăng xuất. Chốt commit chức năng riêng trước kiểm thật.
- [ ] **Bước 3 · kiểm thật.** Sau duyệt môi trường thử HTTPS đáng tin cậy và kiểm log sạch, Chủ dự án tự nhập thông tin Google. Kiểm lần đầu, lần hai, hủy, trùng email, hết hạn, đăng xuất, đổi tài khoản và quay về v3. Kiểm không lộ code, state, cookie, token trong log, trace hoặc ảnh. Thiếu cấu hình hoặc người đăng nhập thì đánh dấu BỊ CHẶN cho kiểm thật, không dùng mock thay bằng chứng. Có thể kiểm thật lần đầu trên staging F11 nếu Chủ dự án duyệt chuyển thứ tự. Không ký nghiệm thu trước khi kiểm thật đạt.
- [ ] Ghi SHA, môi trường, từng kết quả, điều hướng, kiểm log và lỗi đã khử bí mật vào tài liệu Google. Dừng sau F05. Chỉ giao F06 sau QA hoặc quyết định đổi thứ tự bằng văn bản.

### Task F05A · Quên mật khẩu

**Đã duyệt · triển khai Native (`executing-plans`).** Làm tại `backend/`, `frontend/src/v3/pages/`, `frontend/e2e/` và `docs/hop-dong/` trên checkout chung.

- [x] Chốt chính sách: tài khoản chỉ có Google (`!google`) trả thông báo chung `200` nhưng không tạo token và không gửi thư; hạn token 15 phút dùng một lần; tối đa 3 yêu cầu / 15 phút mỗi email; gửi qua `mailer.send_mail` (kiểm Mailpit thử). Đã kiểm migration head (`0020_user_scripts`) trước khi cấp `0021_password_reset_tokens`.
- [x] Trả thông báo chung cho email có hoặc không có tài khoản. Chỉ lưu mã băm SHA-256 token một lần, xử lý hết hạn, thu hồi toàn bộ phiên đang hoạt động khi đặt lại thành công và tránh ghi token vào log/URL HTTP.
- [x] Kiểm PG (`test_v3_password_reset_pg.py`), E2E (`v3-ho-so.e2e.ts`) từ yêu cầu đến đăng nhập lại, gồm dùng lại link, hết hạn và hai lần đặt đồng thời. Kiểm tích hợp Mailpit thật tại F08 trên stack thử. Đã cập nhật phạm vi F02, F08–F10 và F12.

### Task F06: Task 51 · Responsive, nền sáng và giảm chuyển động

**Chưa giao** · IMPLEMENT · frontend/. Chạy F và E theo ma trận dưới đây, lưu ảnh ngoài repo.

**Files:** Tạo `frontend/e2e/v3-dap-ung.e2e.ts`, sửa `frontend/src/v3/design/additions.css`. Giữ prototype.css nguyên bản. Commit `fix(v3-ui): hoàn thiện bố cục và khả năng tiếp cận`.

- [ ] RED đo 10 màn đăng nhập, tổng quan, biểu đồ, phân tích, danh mục, giao dịch, rủi ro, cảnh báo, báo cáo, hồ sơ tại 1440/1180/900/640/375 px, cao 875 px. Kiểm tải đầu và resize, hai nền. Ghi scrollWidth/clientWidth của document, vùng nội dung và vị trí nút. Đối chiếu lỗi cũ 375 px ở biểu đồ +55, hồ sơ +55, giao dịch +162, cảnh báo +225, báo cáo +294 và báo cáo 640 px +29.
- [ ] Sửa tràn bố cục, giữ bảng cuộn cục bộ có thể thao tác. Không che lỗi bằng overflow toàn trang. 375 px phải thấy điều hướng đáy, biểu đồ và thao tác đặt cảnh báo. Kiểm nút này ở cả 640/900/1180, dùng được bằng chạm và bàn phím.
- [ ] Kiểm tương phản chữ thường ít nhất 4,5:1, focus, zoom 200%, reduced motion không còn animation đang chạy trên .page. Kiểm thiết bị thật khi có, ghi rõ nếu chỉ mô phỏng. Không thêm axe khi chưa duyệt. Chạy F, E mục tiêu và lưu ảnh trước/sau ngoài Git.

### Task F07: Tính ổn định Ctrl+K và trạng thái bất đồng bộ

**Chưa giao** · QA_TESTER · frontend/. Đo trước khi sửa, ghi cả lần lỗi và lần chạy lại.

**Files:** `frontend/e2e/v3-khung.e2e.ts`, `frontend/e2e/v3-ke-thua.e2e.ts`, `frontend/src/v3/shell/CommandPalette.tsx`, `frontend/src/v3/App.tsx`, `frontend/src/v3/shell/shell.test.tsx`. Commit `test(v3-ui): kiểm ổn định bảng lệnh và chuyển trang` hoặc fix khi tái hiện.

- [ ] Đo focus, inert, modal, listener và thời điểm mount khi mở/đóng Ctrl+K, đổi route, đóng drawer, đăng xuất và đổi tài khoản. Giữ đúng ca timeout cũ. Lưu dấu vết đã che dữ liệu. Không sửa suy đoán nếu chưa tái hiện.
- [ ] Nếu tái hiện, viết ca xác định trước khi sửa, dọn listener/timer/abort khi unmount. Kiểm Esc trả focus và không nhân đôi handler. Chạy `npm.cmd run test:e2e -- v3-khung v3-ke-thua -g "Ctrl" --repeat-each=20 --workers=1` sau khi --list xác nhận đúng ca, thay bộ lọc bằng tên thật nếu cần. Báo số ca thực tế. Không nhận 0 ca là đạt.
- [ ] Chạy E toàn bộ cùng bundle. Nếu chưa xác định gốc dù 20 vòng xanh, ghi rủi ro và xin Chủ dự án chấp nhận riêng trước nghiệm thu. Không ghi đã sửa nếu chỉ thêm test.

### Task F08: Cô lập tài khoản, xác minh dữ liệu và kiểm tích hợp

**Chưa giao** · QA_TESTER · frontend/e2e/, backend/tests/ và stack thử riêng. Tách kết quả fixture với tích hợp.

**Files:** Tạo `frontend/e2e/v3-chot.e2e.ts` cho luồng fixture. Kiểm thật bằng kịch bản riêng `docs/v3/kiem-tra-tich-hop.md` mới. Đọc test backend hiện có. Lỗi sản phẩm tách FIX đúng phạm vi. Commit `test(v3): kiểm luồng nghiệp vụ và cô lập tài khoản`.

- [ ] Dùng hai tài khoản thử A/B và hai danh mục có dữ liệu khác nhau. Kiểm không đọc/ghi chéo bằng UI và API, thiếu CSRF, hết phiên, đăng xuất, sửa cùng lúc. Giữ phản hồi A đến khi B đã mở, kiểm không ghi đè dữ liệu, toast hay lựa chọn. Kiểm cả transport bỏ qua abort.
- [ ] Chạy trên stack thử đúng image, PostgreSQL và feed simulated thật. Đăng ký → đăng nhập → danh mục → giao dịch → nắm giữ → rủi ro → báo cáo. Dùng ví dụ có kết quả tính tay và đối chiếu API, UI, DB. Kiểm What-if không ghi sổ, giá trị 0 khác null. Kiểm quên mật khẩu xuyên suốt qua Mailpit thử (yêu cầu → nhận thư → đặt lại → thu hồi phiên cũ → đăng nhập lại).
- [ ] Kiểm bốn tab phân tích mã, nguồn nến thực tế, quote hết hạn 20 giây, đổi mã A/B/A và SSE reconnect. Trên biểu đồ kiểm 10 chỉ báo, tối đa hai pane, nét vẽ các nhóm, lưu lại sau reload, xung đột 409, script và chiến lược, replay không lộ nến tương lai, thoát về giá live. Kiểm dữ liệu khi mất mạng, rỗng và thử lại.
- [ ] Tạo cảnh báo sát giá qua UI → feed vượt mức → API triggered → nhật ký → đúng một toast và một thư trong Mailpit sau ít nhất một chu kỳ polling tiếp theo. Không mock server trong lượt thật. Kiểm tắt nhận thư và lỗi SMTP. Chạy F, B liên quan và E. Ghi riêng bằng chứng fixture, runtime, tính đúng và phần chưa kiểm.

### Task F09: Task 52A · Parity ngoài chatbot và CI v3

**Chưa giao** · IMPLEMENT · frontend/ và .github/workflows/. Chỉ điều phối push sau duyệt.

**Files:** `frontend/e2e/v3-parity.e2e.ts`, `frontend/playwright.config.ts` nếu cần, `.github/workflows/ci.yml`, tạo `frontend/e2e/serve-v3-https.mjs` nếu chưa có helper tương đương. Commit `ci(v3): kiểm 37 trạng thái và chạy Playwright v3`.

- [ ] RED bỏ thử một setup trong môi trường test, xác nhận thiếu khóa ngoài bốn khóa loại trừ làm test thất bại. Khôi phục setup. Tính tập khóa từ JSON, kiểm đúng tập, không chỉ đếm. Không báo 41/41. Dựng 9 trạng thái loading/empty/error bằng fixture xác định được. Kiểm 28 mục còn lại trên ứng dụng thật, dùng dữ liệu thử. Chụp 37 mục ở hai nền, ghép cạnh ảnh chuẩn, ghi sai lệch từng mục và lấy duyệt bằng mắt.
- [ ] Thêm job Playwright v3 với build VITE_UI=v3, HTTPS loopback riêng, chờ ready có timeout, E --list kiểm đúng suite (bao gồm ca quên mật khẩu/đặt lại mật khẩu trong `v3-ho-so.e2e.ts`) và chạy một worker. Dừng origin kể cả khi lỗi. Không đưa cookies, trace chưa khử dữ liệu, khóa hoặc dump lên artifact. Không thay suite v1/v2. Thêm smoke Docker kiểm mountV3 của F01. Kiểm migration thử sạch và nâng cấp từ 0017 (lên `0021_password_reset_tokens`) trong CI hoặc ghi rõ bằng chứng riêng.
- [ ] Chạy B và F, E toàn bộ. Báo cả skip/xfail, không mặc định số test hoặc job. Sau khi được phép push, kiểm `gh run list --commit <SHA>` và `gh run view <RUN_ID>`. Phải có job v3 chạy thật. Nếu chưa duyệt push thì trạng thái CI là CHỜ, không tuyên bố đã chốt.

### Task F10: Nâng website v3 cục bộ và kiểm lại

**Chờ duyệt** · DEVOPS · deploy/ và máy chạy iprm-v3. Chỉ đọc đến khi duyệt đích và cửa sổ thao tác.

**Files:** Nhật ký vận hành ngoài Git. Không tạo commit nếu không đổi tài liệu. Điều kiện F01–F09 đạt, ngoại lệ kiểm Google thật chỉ theo F05.

- [ ] Xin duyệt cụ thể cho iprm-v3 9443/9080 và Mailpit 9025. Đọc state thật, image ID, compose overlays và DB. Kiểm mạng API 10.98.0.0/24, data 10.98.1.0/24, web 10.98.2.0/24. Xác minh tách 8443. Kiểm dung lượng và khoảng dừng ghi. Không thay biến dùng chung của v2.
- [ ] Áp dụng runbook F02 trên bản sao mới nhất trước thay đổi thật. Xác nhận restore thử, giữ image cũ. Lưu ý compose up có thể tự chạy migrate. Chỉ khi đủ quyền mới nâng DB và dịch vụ theo đúng một quy trình, tránh migration chạy trùng. Overlay mail cho v3 gồm cả compose.mail.yaml và compose.v3.mail.yaml khi dùng Mailpit.
- [ ] Kiểm health, revision (`0021_password_reset_tokens`), mountV3, đăng nhập, lưu tùy chọn, bản vẽ, script, reload và báo cáo bằng tài khoản thử được duyệt. Kiểm dữ liệu cũ bằng số tổng đã che. Không chạy suite E ghi dữ liệu trên website. Nếu lỗi đối chiếu, dừng ghi và thực hiện phương án phục hồi được duyệt. Giữ bằng chứng v2 không đổi.

### Task F11: Chuẩn bị phát hành và triển khai staging

**Chờ duyệt** · DEVOPS · deploy/, docs/v3/ và môi trường staging riêng được duyệt.

**Files:** `docs/v3/trien-khai.md` mới, `deploy/compose.v3.staging.yaml` mới khi cần, `backend/tests/test_deploy_config.py`. Commit `docs(v3): chuẩn hóa staging và kiểm tra vận hành`. Mọi thay đổi hạ tầng thực tế cần duyệt riêng.

- [ ] Chốt nhà cung cấp, ngân sách, tên miền, DNS, vị trí dữ liệu, lưu trữ, thời hạn backup, người vận hành, ngưỡng giám sát và mục tiêu phục hồi. Nếu chưa có quyết định, hoàn thiện cấu hình mẫu và kiểm local, dừng trước cấp phát. Không suy đoán tên miền hay phí.
- [ ] Dùng SHA đã kiểm, image bất biến ghi digest, DB và secrets riêng, chỉ công khai endpoint web cần thiết. TLS hợp lệ, HTTPS, CORS, cookie, callback Google khớp hostname. Kiểm chứng chỉ không dùng -k. Không công khai DB hay Mailpit. Cấu hình log che bí mật, cảnh báo dung lượng và health cho API, worker, feed, DB. Kiểm phát hiện feed stale thay vì chỉ dựa vào container healthy.
- [ ] Duyệt trước khi deploy staging. Dùng dữ liệu thử, OAuth client thử, SMTP sandbox. Kiểm Google thật nếu còn chờ, kiểm trạng thái nguồn live/simulated, email đúng người nhận và tình huống gián đoạn. Không hiển thị mô phỏng như giá thật. Kiểm restart, lưu bền, backup định kỳ, phục hồi và rollback. Ghi URL, SHA, digest, revision, số ca và bằng chứng ngoài Git.

### Task F12: Hồ sơ báo cáo và ký nghiệm thu riêng

**Chưa giao** · QA_TESTER · gốc repo, docs/v3/ và docs/superpowers/nghiem-thu/. Đối chiếu đúng SHA staging.

**Files:** `README.md`, `docs/v3/kich-ban-demo.md`, `docs/v3/erd-v3.md` mới, `docs/superpowers/nghiem-thu/giai-doan-9-ngoai-chatbot.md` mới. Commit `docs(v3): bàn giao và nghiệm thu phạm vi ngoài chatbot`.

- [ ] Cập nhật cách dựng v3 từ checkout sạch, biến mẫu không có bí mật, cổng, seed dữ liệu chỉ cho môi trường demo, phân biệt v2/v3 và hướng dẫn chẩn đoán build sai. Đồng bộ ERD với schema PostgreSQL đã nâng (`0021_password_reset_tokens`, bổ sung bảng `password_reset_tokens`), nêu bảng, PK/FK, nguồn migration và SQL chỉ đọc để trình bày, không xuất dữ liệu người dùng.
- [ ] Chuẩn bị demo 5 và 10 phút với tài khoản thử, số liệu có thể tính lại, kịch bản mất Internet, dữ liệu mô phỏng ghi nhãn, phương án dự phòng. Diễn tập từ đầu, lưu thời gian đo thật và lỗi. Không đưa thông tin đăng nhập vào repo.
- [ ] Biên bản phải có SHA sản phẩm, SHA kiểm, URL CI, từng lệnh, pass/fail/skip/xfail, lần lỗi/chạy lại, ảnh, ma trận 37 mục, DB trước/sau, Google thật, SMTP, backup/restore, rollback, giới hạn và người duyệt. Kiểm lại F09 trên SHA cuối khi được phép push. Dùng nhật ký ngoài repo ghi SHA commit biên bản và CI của chính commit đó.
- [ ] Chỉ đề nghị Chủ dự án ký khi không còn lỗi chặn, dữ liệu đúng, không rò tài khoản, kiểm thật đủ và ngoại lệ đã được ghi nhận. Đánh dấu rõ nghiệm thu riêng, không đóng toàn bộ Giai đoạn 9. Không tự cấp quyền phát hành.

### Task F13: Phát hành production riêng khi được duyệt

**Chờ duyệt** · DEVOPS · môi trường production được duyệt. Dừng nếu chưa có quyết định phát hành.

**Files:** Nhật ký phát hành ngoài Git, dùng runbook F02/F11. Không mặc định sửa code hay tạo tag.

- [ ] Chủ dự án quyết định phát hành phạm vi ngoài chatbot ngay hoặc chờ nhóm. Nếu chờ, kết thúc tại F12 và ghi CHƯA PHÁT HÀNH. Nếu phát hành riêng, xác nhận bản build không hứa hẹn tính năng chưa sẵn sàng, không gọi AI trả phí. Không tự sửa chatbot.
- [ ] Đóng băng SHA/digest đã nghiệm thu, kiểm CI và diff từ staging. Duyệt đích production, TLS, DNS, SMTP thật, OAuth client riêng, giới hạn chi phí, người trực và điều kiện rollback. Kiểm backup phục hồi được, không seed, không mở cổng nội bộ. Nếu đổi mã, kiểm lại phạm vi bị tác động trước triển khai.
- [ ] Triển khai theo cửa sổ đã duyệt. Kiểm health, mountV3, đăng nhập, dữ liệu, nguồn giá, cảnh báo, tác vụ nền bằng tài khoản được phép. Chỉ gửi thư đến người nhận thử được duyệt. Theo dõi theo thời gian đã thống nhất. Nếu sai phiên bản, sai dữ liệu, lỗi đăng nhập hàng loạt hoặc rò thông tin, dừng phát hành và kích hoạt phương án phục hồi đã chốt. Ghi quyết định giữ bản mới hay rollback.

## Điểm dừng và bàn giao

Không có task tích hợp chatbot trong file này. Khi thành viên bàn giao, Chủ dự án mở đợt riêng với SHA nguồn và đích mới, danh sách file giao nhau, hợp đồng, migration, quyền tích hợp và kiểm hồi quy. Không tự merge. Việc nghiệm thu chung 41 mục thuộc đợt đó.

Mẫu báo cáo từng task, ghi rõ mục không áp dụng.

```text
Mã task / trạng thái / môi trường
Nhánh / HEAD trước / cha / SHA bàn giao / index / status
File và lý do đổi / ngoài phạm vi
RED và GREEN hoặc diễn tập trước và sau
Lệnh / pass / fail / skip / xfail / lần lỗi và lần chạy lại
Fixture / PG thử / runtime / staging / CI đúng SHA
Bằng chứng đã khử thông tin nhạy cảm / dọn tài nguyên
Lỗi còn mở / rủi ro / quyền hoặc quyết định cần thêm
Kết luận QA độc lập / bước được phép tiếp theo
```
