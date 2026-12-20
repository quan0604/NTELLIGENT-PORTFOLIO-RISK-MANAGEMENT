# F12 · Hồ sơ nghiệm thu riêng ngoài chatbot

**ĐÃ MỞ HỒ SƠ · CHƯA ĐỦ ĐIỀU KIỆN KÝ.** Chủ dự án quyết định ký. Task 49–50 và toàn bộ Giai đoạn 9 tiếp tục theo luồng riêng.

| Mục | Mốc / kết quả | Trạng thái và giới hạn |
|---|---|---|
| SHA sản phẩm | `16e84af509d506f093730775b3f519d166fee617` (gồm bản vá SMTP `364fd67`, nút Google tab Đăng ký `09e2629`, và bản vá `clock_skew_in_seconds=30` + log lỗi an toàn Google OAuth `16e84af`) | Mốc lịch sử: `33ab6b1` (CI [50477716798](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50477716798) 10/10), `0fc206b` sau `364fd67` (CI [50603082088](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50603082088) 10/10), `09e2629` (CI [50616691490](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50616691490) 10/10). CI cho `16e84af` và SHA hồ sơ cuối **CHỜ PUSH / CHƯA CÓ RUN**. |
| F09 parity | Chủ dự án nghiệm thu ngày 18/12 tại `50a5212f64b98d69e5e1cd4bacb91947e9239f4b` | Phạm vi 37 mục × 2 nền, gồm 28 live và 9 fixture. 17 mục dùng chung ảnh chuẩn tối cho nền sáng. Một số cặp khác dữ liệu hoặc trạng thái. Quyết định và phạm vi ảnh được ghi bên dưới. |
| F14 | QA PASS kỹ thuật tại `09838a7f6574bc27c41e0ae7f6dc9fe6efd34a9a` | Phục hồi worker bị ngắt sau khi report job chuyển running và kiểm đồng thời. Chủ dự án nghiệm thu cùng F15–F16 tại mốc tích hợp `53b28ce`. Kiểm runtime trên đích ứng viên **CHỜ BẰNG CHỨNG**. |
| F15 | QA tại `53b28ce6ff97ca20e990b6445ad5c5a9d7420d18`, Security V2 20/20, Demo 93/93 | CI tích hợp [50455576937](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50455576937) thành công attempt 2, attempt 1 Docker Hub 502. Chủ dự án nghiệm thu tại `53b28ce`. |
| F16 | QA mục tiêu tại `53da518d32ec7e5666d9ab4eb5c7ecced6171dc7`, 8/8 mục tiêu trên `53b28ce` | Chủ dự án nghiệm thu tại `53b28ce`. CI sản phẩm có Playwright V3 266 PASS. Ctrl+K trên đích ứng viên **CHỜ BẰNG CHỨNG**. Ảnh F09 lịch sử có phạm vi riêng. |
| F17 | QA 53 ca PG mục tiêu PASS; 2 stored-news SKIP khi thiếu DB và PASS khi có PG; CI `33ab6b1` thành công | Chủ dự án nghiệm thu tại `33ab6b1`. Lần QA không PG đầu FAIL do biến QA, lần sau 1.803 PASS / 12 SKIP / 1 XFAIL. Reset trên đích ứng viên **CHỜ BẰNG CHỨNG**. |
| F02 diễn tập | Candidate `d65e12e7b2ffcc896fb13bdca21b91108407afdc`, ứng dụng rollback `5fd0a1dc95a843db3854119260b40ad99b360223` | Dữ liệu giả trên PG17. Nguồn và rollback `0017_google_login`, restore nâng qua 0018/0019 lên `0020_user_scripts`. Lượt cuối PASS kỹ thuật, ứng dụng cũ trả HTTP 200 cho health, login, danh mục và tải báo cáo, hash báo cáo khớp. |
| F10 website cục bộ | SHA `50a5212f64b98d69e5e1cd4bacb91947e9239f4b`, [CI 50256984378](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50256984378) thành công | Website V3 cục bộ đã nâng từ `0017_google_login` lên `0021_password_reset_tokens`. Backup dump và reports tar được kiểm hash, restore cô lập về `0017` đạt. Chủ dự án nghiệm thu F10. Rollback website chưa kích hoạt. |

## Nguồn quyết định của Chủ dự án

Nguồn quyết định là hội thoại điều phối **Kiểm tra tiến độ triển khai plan**, mã hội thoại `01a284a3-2f87-7c02-962d-dc88a3c092b2`. Thời gian dưới đây theo UTC+7. Chưa có bản quyết định ký riêng được đối chiếu trong hồ sơ này. Cần lưu bản trích quyết định, phạm vi và các giới hạn cùng hồ sơ trình ký. Không suy ra chữ ký hoặc phê duyệt riêng cho từng ảnh.

| Quyết định | Ngày và mốc | Nguồn hội thoại và phạm vi |
|---|---|---|
| F09 | 18/12/2026 17:01, `50a5212f64b98d69e5e1cd4bacb91947e9239f4b` | Lượt `01a28899-82d6-7710-84bb-88f1ea2a4a3c` ghi “nghiem thu f09 ngay”. Phản hồi ghi nhận nghiệm thu F09 và giữ giới hạn 17 mục thiếu ảnh chuẩn sáng riêng, một số cặp khác dữ liệu hoặc trạng thái. CI [50256984378](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50256984378) thành công. |
| F10 | 18/12/2026 20:33, `50a5212f64b98d69e5e1cd4bacb91947e9239f4b` | Lượt `01a2895b-36cd-7382-820d-b5dc20a867c5` ghi “nghiệm thu F10”. Phản hồi ghi nhận nghiệm thu website V3 cục bộ, TLS tự ký, Google/SMTP thật chưa kiểm, còn dữ liệu thử và image backend/feed có ID khác nhau. |
| F14–F16 | 19/12/2026 14:08, `53b28ce6ff97ca20e990b6445ad5c5a9d7420d18` | Lượt `01a28d21-47ba-7fb3-87e8-e194901fbf8d` ghi “Tôi nghiệm thu F14–F16”. Phản hồi ghi nhận mốc tích hợp và CI thành công ở attempt 2. Phạm vi từng kiểm kỹ thuật theo các báo cáo QA và bảng trên. |
| F17 | 19/12/2026 18:11, `33ab6b1ff646f9c26ae8f8a019d709dca033aff3` | Lượt `01a28e00-441f-72c1-a03d-52abd3f0ea57` ghi “t quyết định nghiệm thu f17”. Phản hồi ghi nhận tại SHA sản phẩm, kèm QA và CI đúng SHA. |

Nguồn kiểm kỹ thuật gồm [commit F14](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/commit/09838a7f6574bc27c41e0ae7f6dc9fe6efd34a9a), [báo cáo QA F15](C:/iprm-f15fix2-qa-53b28ce-20261219-01/F15-FIX2-QA-FULL.md), [báo cáo QA F16](C:/iprm-f16fix1-qa-53da518-20261219-01/F16-FIX1-QA.md) và [báo cáo QA F17](C:/iprm-f17-qa-evidence-33ab6b1/REPORT.md). Báo cáo F15 có kết quả hồi quy F16 trên SHA tích hợp. Nguồn quyết định nghiệm thu được ghi riêng trong bảng hội thoại trên.

### Phạm vi ảnh F09

[Ma trận F09](C:/iprm-f09-qa-5bb4fbf-20261218-01/parity-matrix.md) và báo cáo QA lịch sử tại `5bb4fbfcd27bf6019806f9caf8bf01c9730f5d14` lưu ảnh, ảnh ghép và JSON theo từng khóa. Có 74 cặp mục/nền và 148 PNG đọc được. Ma trận dùng 17 ảnh chuẩn tối làm tham chiếu cho nền sáng, 20 mục còn lại có ảnh chuẩn sáng riêng. Danh sách 17 khóa dùng chung gồm

- `cong-cu-ve-fib`, `cong-cu-ve-lines`, `cong-cu-ve-shape`, `replay-chay`, `replay-chon`
- `script-kiem-thu`, `script-loi`, `script-soan`
- `trang-thai-empty-bieu-do`, `trang-thai-empty-danh-muc`, `trang-thai-empty-tong-quan`
- `trang-thai-error-bieu-do`, `trang-thai-error-danh-muc`, `trang-thai-error-tong-quan`
- `trang-thai-loading-bieu-do`, `trang-thai-loading-danh-muc`, `trang-thai-loading-tong-quan`

Ma trận ghi tỷ lệ lệch và các gợi ý tự động. Một số cặp khác dữ liệu hoặc trạng thái, nên cần xem ảnh từng cặp khi đánh giá chi tiết. Quyết định trong hội thoại ghi nhận F09 với các giới hạn trên. Chưa có bản duyệt bằng mắt riêng cho từng ảnh được đối chiếu. Các thay đổi giao diện sau `50a5212` được kiểm theo mốc F16 và CI sản phẩm, bộ ảnh lịch sử không bao phủ mọi trạng thái ở SHA sản phẩm.

### Sao lưu và phục hồi

| Nguồn và mốc | Kết quả và giới hạn |
|---|---|
| F02, 16/12, [runbook](../../v3/van-hanh-va-khoi-phuc.md) tại `d65e12e7b2ffcc896fb13bdca21b91108407afdc` | Ba lượt đầu dừng do trùng subnet, thiếu mật khẩu PG thử và kiểm sai tiền tố container ID. Lượt cuối tạo dump/tar dữ liệu giả tại 0017, restore hai đích, nâng bản restore lên 0020 và giữ bản rollback ở 0017 với ứng dụng `5fd0a1d`. Backup 0,73 s, restore 1,43 s, upgrade 1,51 s, kiểm ứng dụng rollback 6,07 s. Đây là thời gian dữ liệu giả. 31 test PG PASS. |
| F10, 18/12, `50a5212f64b98d69e5e1cd4bacb91947e9239f4b` | Website cục bộ đã nâng 0017 → 0021. Báo cáo vận hành trong hội thoại ghi dump và tar khớp SHA-256 2/2, restore cô lập ở 0017 khớp snapshot trước nâng, trạng thái `RESTORE_VERIFIED` lúc 19:40:21 UTC+7. Lượt restore 10,06 s. Mở truy cập Chặng 3 lúc 20:15:58, khoảng từ dừng ghi 19:39:31 là 36 phút 27 giây, gồm thời gian chờ duyệt. Rollback website chưa kích hoạt. Bản gốc thuộc thư mục vận hành hạn chế quyền theo báo cáo F10, QA cần đối chiếu qua kênh được phép. |
| CI Demo V2, [run sản phẩm 50477716798](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50477716798) | Stack CI V2 chạy Demo 93/93 hai vòng, đối chứng FailOnPurpose 92/93 với exit 1 đúng dự kiến. Workflow sao lưu và khôi phục PostgreSQL cùng volume báo cáo, đối chiếu hash và tải báo cáo. Đây là bằng chứng CI V2, phạm vi riêng với F02 và F10. |

Nguồn F10 là báo cáo vận hành được dán ở lượt `01a28959-b74f-7512-857e-7c34e04c5096` trong hội thoại nêu trên. Bản hồ sơ này dùng kết quả được bàn giao, chưa đối chiếu lại byte dump/tar gốc. [Workflow CI](../../../.github/workflows/ci.yml) và run CI lưu riêng kết quả của stack V2. [Báo cáo QA F12](C:/iprm-f12-qa-evidence-4d40622/QA-REPORT.md) ghi phạm vi kiểm tĩnh và giới hạn của lượt QA trước.

## Hai cổng bắt buộc còn mở

| Cổng | Trạng thái | Phụ trách | Bằng chứng cần nộp |
|---|---|---|---|
| Website 9443 đúng SHA ứng viên | **CHỜ BẰNG CHỨNG** | DEVOPS theo phê duyệt riêng, QA độc lập xác minh | Website đã nâng tại F10 lên mốc `50a5212`. Lượt kiểm F12 lịch sử ghi 9443 phục vụ bản cũ hơn `33ab6b1` (và cũ hơn `364fd67`). Ghi URL, SHA/digest image, bundle V3, revision DB và CI đúng SHA ứng viên; kiểm phục hồi report, Ctrl+K, reset và SMTP cảnh báo nếu đích này được đề cử. F12 tài liệu không thay đổi website. |
| Staging thực F11 | **CHỜ BẰNG CHỨNG** — Mailpit cục bộ PASS cho luồng quên mật khẩu; SMTP sandbox thật, TLS tin cậy, Google OAuth thật, backup/restore/rollback **CHƯA KIỂM** | DEVOPS cung cấp hồ sơ triển khai, QA độc lập xác minh | URL, SHA/digest ứng viên, chứng chỉ TLS tin cậy, 8 kịch bản Google OAuth thật, SMTP sandbox, backup/restore/rollback và giám sát theo plan. Ghi từng ca PASS / FAIL / CHƯA KIỂM. |

TLS tự ký tại 9443 chưa có trust trong lượt kiểm đã lưu. Google OAuth thật, SMTP sandbox và TLS staging thực vẫn **CHƯA KIỂM**. Mailpit, mock, fixture và CI không chứng minh các ca staging thật. Mọi ngoại lệ cần quyết định rõ phạm vi và giới hạn của Chủ dự án.

## F12-FIX2 · sửa guard dựng sạch

IMPLEMENT bổ sung đối chiếu subnet của toàn bộ mạng Docker, route máy thực thi và snapshot route của host daemon. Guard đối chiếu bằng chứng máy và storage riêng với endpoint, ID daemon và Docker root, đồng thời kiểm cấu trúc Compose hiệu lực trước build/up. Kết quả kiểm ngoại tuyến và stub của IMPLEMENT chờ QA độc lập xác minh. Không có lượt build/up hoặc diễn tập runtime trong F12-FIX2.

## F12-FIX4 · ngoại lệ iprm-f12 có phạm vi giới hạn và hoàn thiện guard

Chủ dự án cho phép đề xuất dùng `iprm-f12` trên máy hiện hữu cho lượt dựng sạch F12, thay cho yêu cầu máy và ổ vật lý độc lập, với phạm vi và giới hạn:
- Daemon (`8190974b-ab7b-486c-af24-c81dfd1895d3`), socket (`unix:///var/run/docker.sock`), Docker root (`/var/lib/docker-f12`), distro (`iprm-f12`) và VHDX (`C:\iprm-f12\wsl\ext4.vhdx`) phải được xác minh tách biệt với Docker Desktop (`desktop-linux`, `npipe:////./pipe/dockerDesktopLinuxEngine`, `63e8405b-9714-47cc-b03b-a2c662fe878b`, `/var/lib/docker`).
- Chấp nhận dùng chung Windows host (`f3188b00-87b1-41e2-b043-58f74e78b1f9`), ổ `C:`, tài nguyên WSL2 và đường localhost; phải kiểm soát cổng, subnet, route, dung lượng và quyền truy cập trước build/up.
- Ngoại lệ không cho phép tác động website/DB hiện hữu, không mở staging công khai và không thay thế bằng chứng QA hoặc quyết định nghiệm thu F12.
- Không áp dụng ngoại lệ cho Docker Desktop hiện hữu hay môi trường khác chỉ vì daemon ID khác nhau.
- `C:\iprm-f12\wsl\ext4.vhdx` là đĩa động (~2,45 GiB), chưa có giới hạn cứng 20 GB; ngưỡng bắt đầu `30 GiB` và ngưỡng dừng `20 GiB` là kiểm soát preflight và điều kiện dừng, không phải quota cứng. F12-FIX4 không resize, compact, di chuyển hay xóa VHDX.

Guard đã được cập nhật cho hai chế độ `Strict` (`schemaVersion = 1`) và `IprmF12WslException` (`schemaVersion = 2`), chỉ nhận đường dẫn tuyệt đối, kiểm hardlink qua `GetFileInformationByHandle` (`NumberOfLinks = 1`), quét đủ `-f`/`-f<val>`/`--file`/`--file=` cùng cờ Compose ngoài phạm vi, từ chối biến `COMPOSE_*` kế thừa trước `Set-F12Environment`, kiểm live route/listener WSL (`ip -4 route show`, `ss -lntH`) và kiểm dung lượng trống ổ chứa VHDX. Chưa build/up hoặc diễn tập runtime trong F12-FIX4; không thay đổi kết quả QA cũ hay chuyển `SKIP` thành `PASS`.

Các quyết định nghiệm thu F09, F10, F14–F17 giữ nguyên. Website 9443 đúng SHA ứng viên, staging thực F11, demo và trình ký tiếp tục **CHỜ BẰNG CHỨNG**.

## F12-ISOLATION-PREP3 · dựng thử trên `iprm-f12`

Môi trường kiểm: Windows 11, WSL 2.6.3, distro `iprm-f12` (Ubuntu 24.04.5 LTS), Docker 29.1.3. Daemon `iprm-f12` `8190974b-ab7b-486c-af24-c81dfd1895d3`, root `/var/lib/docker-f12`, socket `unix:///var/run/docker.sock`; tách khỏi Docker Desktop `63e8405b-9714-47cc-b03b-a2c662fe878b`, root `/var/lib/docker`, `npipe:////./pipe/dockerDesktopLinuxEngine`.

**Đã hoàn thành và có bằng chứng:**
- Guard gọi Docker **bên trong** `iprm-f12` qua `wsl.exe` (adapter tại `deploy/qa/f12/preflight.ps1`); preflight pha Build và Up đều PASS trên daemon thật. Khối README vẫn cần được cập nhật sang chế độ này.
- Overlay `deploy/qa/f12/compose.f12-overlay.yaml` (SHA-256 `e13b2ad1…0a68`) chuyển ba subnet sang `10.200.0.0/24`–`10.200.2.0/24` vì `10.98.1.0/24`/`10.98.2.0/24` đang bị `iprm-v3_iprm_data`/`iprm-v3_iprm_web` trên Docker Desktop dùng; kèm `IPRM_API_SUBNET` và `FORWARDED_ALLOW_IPS` cùng dải.
- Checkout sạch riêng tại `33ab6b1`; build exit 0; `up -d --wait --no-build` exit 0; 8 dịch vụ healthy, `migrate` exit 0.
- Health `https://localhost:19492/api/v1/health` trả 200; bundle `/assets/index-DVnLXcr_.js` có `mountV3`, không có `mountV2`; DB head `0021_password_reset_tokens` (chỉ DB thử).
- Quên/đặt lại mật khẩu qua Mailpit: 8/8 PASS (yêu cầu, nhận token, xác nhận, đăng nhập mật khẩu mới, mật khẩu cũ bị từ chối, phiên cũ bị thu hồi).

**Kiểm thêm ngày 20/12/2026:**
- **Report job: PASS.** Tạo báo cáo bình thường 11/11; tệp tải về khớp `file_sha256` và kích thước. Ngắt worker khi job đã `running` (running_left=1) rồi khởi động lại: 24/24 PASS, mọi job về `done`, 15 tệp khớp hash ghi trong DB.
- **PowerShell 7: PASS** tại `C:\iprm-v2b1-qa\tools\pwsh\pwsh.exe` (7.7.0); ma trận guard 121 PASS / 0 FAIL / 1 SKIP (symlink thiếu quyền), giống PowerShell 5.1.
- **Ctrl+K: PASS** qua Playwright với `ignoreHTTPSErrors` chỉ trong context thử (Chủ dự án duyệt 20/12/2026; không đổi Windows Root store). Từ Tổng quan và Bàn biểu đồ: mở palette (`role=dialog`, `aria-modal`), focus ban đầu, Tab/Shift+Tab giữ trong palette, Esc trả focus, Enter mở trình soạn script. 16/16 kiểm UI PASS; offline vẫn tương tác và phục hồi khi online (1 lỗi console). TLS staging tin cậy vẫn **CHƯA KIỂM**.
- **Diễn tập demo:** chỉ đo được chuỗi điều hướng tự động (kịch bản 5 phút 2,11 giây; 10 phút 3,40 giây) — **không phải** buổi diễn tập 5/10 phút do người trình bày. Kịch bản đầy đủ (giao dịch, số rủi ro, bản vẽ, đặt lại mật khẩu trên UI) **CHƯA KIỂM**. Feed đã xác minh `simulated` (badge "Mô phỏng"), không phụ thuộc Binance.
- **F11:** Mailpit cục bộ **PASS** cho luồng quên mật khẩu; **SMTP sandbox thật CHƯA KIỂM**; TLS tin cậy, Google OAuth thật và backup/restore/rollback staging **CHƯA KIỂM**.
- Giới hạn cứng 20 GB của VHDX vẫn **chưa chứng minh** (không có module Hyper-V để đọc).

Không thay đổi website 9443 hay stack hiện hữu; không push; không tự nghiệm thu F12. Đích nghiệm thu đề xuất: staging riêng `https://localhost:19492` cho F12, còn 9443 tiếp tục bản cũ cho đến khi có quyết định nâng bản riêng.

## Danh mục cần hoàn thiện trước trình ký

- QA kiểm README dựng sạch, ERD tại revision 0021, kịch bản 5/10 phút và dự phòng. Ghi thời gian đo, lỗi và phần chưa chạy.
- QA đối chiếu parity theo khóa và nền, các cặp khác dữ liệu/trạng thái, cùng giới hạn của ảnh chuẩn. Không đánh dấu 41/41 ngoài chatbot.
- Với mỗi nhóm kiểm, ghi lệnh, SHA, môi trường, PASS / FAIL / SKIP / XFAIL, lần lỗi và chạy lại, đường dẫn bằng chứng đã che.
- Xác minh CI cho chính SHA hồ sơ sau khi được phép push. Ghi SHA sản phẩm, SHA QA kiểm, SHA commit hồ sơ và URL CI riêng. Chưa có chữ ký hoặc ngày ký.
- DEVOPS cung cấp bản sao đã che của hồ sơ F10 backup/restore, bằng chứng runtime ứng viên và staging. QA đối chiếu độc lập. Lưu bản trích các quyết định hội thoại nêu trên cùng hồ sơ trình ký.

Điều kiện trình ký gồm CI đạt trên SHA ứng viên, QA độc lập xác minh đúng bản chạy trên đích nghiệm thu, các kiểm bắt buộc đạt và mọi ngoại lệ được Chủ dự án ghi nhận. F13 là quyết định phát hành riêng.

## Đối chiếu cuối F12 — chưa đủ điều kiện trình ký

Mục này ghi hiện trạng sau các lượt lịch sử ở trên; các câu mô tả phần việc chưa kiểm trong từng lượt là giới hạn tại thời điểm của lượt đó, không phải kết quả mới nhất. **SHA sản phẩm hiện hành là `364fd674798343b23f5fed7038bbe23c77d708d6`** (bản tích hợp gồm sửa `evaluate_alerts` truyền `username`/`password`/`STARTTLS`). **SHA hồ sơ cuối** là commit tài liệu/guard nằm trên `364fd67` và tách biệt với SHA sản phẩm. Bằng chứng runtime tại `https://localhost:19492`, kết quả QA cuối đọc `228a021e99984423ed2ab8428d0636f3b8f0e54a` và CI `50477716798` đều gắn với mốc lịch sử **`33ab6b1ff646f9c26ae8f8a019d709dca033aff3`** — **giữ làm bằng chứng lịch sử, không tính là runtime của `364fd67`**. Website 9443 đang ở bản cũ hơn SHA sản phẩm; chưa được chọn làm đích nghiệm thu và không nâng trong lượt này.

- Chủ dự án duyệt ngoại lệ dùng `iprm-f12` cho lượt dựng sạch trên cùng host Windows, ổ vật lý và localhost; daemon, Docker root và VHDX riêng. Không coi đây là máy hay storage vật lý độc lập.
- Overlay `10.200.x` chỉ được chấp nhận cho stack thử F12, có kiểm subnet, route và listener trước thao tác; không repin subnet mặc định sản phẩm. Bằng chứng dùng thực tế và khác biệt CRLF/LF được ghi tại `deploy/qa/f12/README.md`.
- Chủ dự án duyệt `ignoreHTTPSErrors` trong context Playwright cô lập cho UI cục bộ. Đây là bypass kiểm thử, không chứng minh TLS staging tin cậy.
- Chủ dự án quyết định bỏ qua diễn tập 5/10 phút theo nhịp người trình bày. Trạng thái **BỎ QUA**, không ghi PASS hoặc bịa thời lượng; automated walk là bằng chứng kỹ thuật riêng.
- QA độc lập trên stack thử lịch sử (`33ab6b1`) báo PASS phục hồi report job, Ctrl+K/focus, reset mật khẩu qua Mailpit, bản vẽ lưu bền, tạo/tải báo cáo UI và offline/feed. Do mã runtime đã đổi sang `364fd67` (luồng gửi SMTP trong `evaluate_alerts`, `worker`, endpoint admin), **bằng chứng runtime `33ab6b1` không chứng minh runtime `364fd67`**, phải kiểm lại luồng cảnh báo/runtime trên image build từ `364fd67`.

| Cổng còn mở | Trạng thái | Người phụ trách và bằng chứng cần có |
|---|---|---|
| Hồi quy rộng & CI đúng SHA cuối (`364fd67` / SHA hồ sơ) | CHƯA KIỂM / CHƯA CÓ RUN | QA chạy hồi quy rộng trên checkout đầy đủ (PostgreSQL thử, `sh`, `DATABASE_URL`, `DATABASE_URL_TEST`, `SECRET_KEY` giả theo CI); OWNER theo dõi workflow sau khi Chủ dự án duyệt push. |
| Runtime `364fd67` (gồm `evaluate_alerts`, worker, endpoint admin) | CHƯA KIỂM | DEVOPS + QA: rebuild image từ `364fd67` và kiểm lại runtime trên đích cô lập được duyệt (bằng chứng `33ab6b1` chỉ là lịch sử). |
| TLS staging tin cậy | CHƯA KIỂM | DEVOPS + QA: URL staging và kiểm xác thực CA/hostname trên đích được duyệt. |
| Google OAuth thật | CHƯA KIỂM | Chủ dự án cấp client/test users; DEVOPS + QA kiểm tám kịch bản F11 trên callback thật. Plan hiện yêu cầu kiểm thật trước khi ký. |
| SMTP sandbox thật (Mailtrap) | CHƯA KIỂM | Chủ dự án duyệt nhà cung cấp/người nhận; DEVOPS + QA lưu bằng chứng gửi/nhận STARTTLS cho quên mật khẩu, cảnh báo giá V3 và `evaluate_alerts`. Mailpit chỉ là cục bộ. |
| Backup/restore/rollback staging | CHƯA KIỂM | DEVOPS + QA: đích riêng, kiểm phục hồi, diễn tập rollback và đối chiếu dữ liệu, thời gian thực. |

Chủ dự án chưa phê duyệt ngoại lệ cho các cổng staging còn mở. Quyết định về đích staging, DNS/TLS, quyền OAuth/SMTP và vận hành được trình gộp; không tự nâng 9443, mở tunnel công khai hay push. **F12 CHƯA ĐỦ ĐIỀU KIỆN TRÌNH KÝ.** SEC-01 chỉ bắt đầu sau khi F12 hoàn tất theo phân công hiện hành.

## Cập nhật cuối ngày 20/12/2026 — ứng viên `16e84af`, runtime `iprm-f12-ngrok-oauth` & các cổng F11

Mục này cập nhật hiện trạng mới nhất sau các lượt kiểm ngày 20/12/2026; các mục phía trên giữ nguyên theo mốc lịch sử.

- **Quyết định đích kiểm & vai trò `9443`:** Chủ dự án chốt dùng daemon WSL `iprm-f12` (`8190974b-ab7b-486c-af24-c81dfd1895d3|/var/lib/docker-f12`) cho project cô lập `iprm-f12-ngrok-oauth` (dải `10.201.0–2.0/24`, cổng loopback `19502`), đối chiếu chéo peer Docker Desktop (`63e8405b-9714-47cc-b03b-a2c662fe878b|/var/lib/docker`). Website `9443` giữ nguyên ở bản `50a5212` (không nâng trong F12).
- **Lỗi thật phát hiện khi thử Google OAuth trên `09e2629`:** `verify_oauth2_token()` dùng mặc định `clock_skew_in_seconds=0`; do đồng hồ WSL2 dao động (`+53,5s` → `-2s` → `+21,4s`), ID Token hợp lệ bị từ chối (`InvalidValue: Token used too early, 1797777964 < 1797777966`) và lỗi bị nuốt không ghi log. Đã sửa bằng TDD RED → GREEN tại commit **`16e84af509d506f093730775b3f519d166fee617`** (truyền `ID_TOKEN_CLOCK_SKEW_SECONDS = 30`, chỉ ghi log `exception_type` an toàn). Kiểm thử cục bộ: `test_v3_google_oauth.py` 30/30 PASS, `test_alert_evaluation_smtp.py` 9 PASS / 3 SKIP (thiếu `DATABASE_URL_TEST`), `kiem_tra_mau.py` 57/57 PASS.
- **Image digest đã triển khai trên `iprm-f12-ngrok-oauth`:**
  - `backend`/`worker`/`maintenance`/`feed`/`migrate` (`16e84af`): `iprm-stg-f12-backend@sha256:a4080e0123e81ed470e2648d85b1b47de483abfb1cca29fa5e3f94656eed0e50` (trước đó `09e2629` là `sha256:1d32a0e75bc99cc67b90738f67e6bff19b9efa089fe553c924d965f6765affed`; bản rollback `364fd67` là `sha256:f50c29dbf93c33c527699a8b4b93964cee4eedc675335627290978c0bea3f007`)
  - `frontend` (`09e2629`, `VITE_UI=v3`, `VITE_UI_V2=""`): `iprm-stg-f12-frontend@sha256:8ba375c838e9456d649c0f2f8ba381af2b1bc93da1fb445a4fb8c0bd19d72a62`
  - `edge` (`09e2629`): `iprm-stg-f12-edge@sha256:2945729b49caefa0606ebaef89c90f031ed1d2690d0936bcfa7cb95d10720d8d`
  - `postgres`: `postgres@sha256:1b1eb5b6a5814539681da4115da7c68dba070af277f94e0a771b05d3b2ff4b3a`

| Cổng / Hạng mục (20/12/2026) | Trạng thái | Bằng chứng đã xác minh |
|---|---|---|
| Preflight & cách ly chéo 2 daemon | **PASS** | `isolation_checks.py` (`INVENTORY_CHECKS=PASS`), `REPO_STAGING_PREFLIGHT=PASS`, `F12_COMPOSE_PREFLIGHT=PASS`, unit test công cụ preflight 13/13 PASS. 4 stack cũ (`9443`, `8443`, `19472`, `19492`) giữ nguyên HTTP `200`. |
| Bundle V3 & UI nút Google (`09e2629`) | **PASS** | `/assets/index-DsIE0KYc.js` (221.408 byte, SHA-256 `E40DB6F97C2B2B25486892CED293679A4186105C009A9D33AB24FF9C2C6121F1`), `mountV3=True`, `mountV2=False`. `#gLogin` hiện ở Đăng nhập và Đăng ký, ẩn ở Quên mật khẩu. |
| DB & ERD `0021_password_reset_tokens` | **PASS** | Đã đối chiếu trực tiếp PostgreSQL đích: `alembic_version = 0021_password_reset_tokens`, 42/42 bảng khớp tuyệt đối [erd-v3.md](../../v3/erd-v3.md), `password_reset_tokens` đủ PK/FK. |
| SMTP Sandbox thật (Mailtrap STARTTLS) | **PASS (3/3)** | `sandbox.smtp.mailtrap.io:587` xác thực CA + STARTTLS từ cả `backend`/`worker`/`feed`. (1) Quên mật khẩu HTTP `201`/`200`, 1 token trong DB, không lỗi mail; (2) `worker` gửi thư `evaluate_alerts` (`364fd67`) `attempts=1`, `starttls=True`; (3) `feed` `price_alert_mail.send_pending` chuyển `email_status=sent` (`attempts=1`). |
| TLS công khai & ingress ngrok | **PASS (phạm vi ngrok)** | Tunnel `https://sincere-circle-subtype.ngrok-free.dev` với `--inspect=false --upstream-tls-verify --upstream-tls-verify-cas`. `openssl s_client` xác nhận `Let's Encrypt (YE1)`, `Verify return code: 0 (ok)`. `health=200` không `-k`, `Origin` lạ `403`, upload >3 MB trả `413` JSON `payload_too_large`, `/api/requests/http` trả `requests: []`, callback giả `401` không lộ dấu trong log `edge`/`backend`. |
| Backup / restore / rollback trên `iprm-f12-ngrok-oauth` | **PASS** | Backup `1,89 s` (`dump` 133.453 byte, SHA-256 `C216EDBA9155B0F7A85A0457074C6A6ABCF3FEDDCA94E29050015A30918E0BD5`, 303 mục `pg_restore --list`; `tar` 206 byte, SHA-256 `C3674CD37F50AE0DAFE30B6A2AFC806A51108B831DCE473C8C447232E213B9DA`). Restore cô lập `4,66 s` khớp 43 bảng (gồm `alembic_version`), số dòng và SHA file sentinel. Kiểm nạp schema ảnh rollback `364fd67` đạt `3,37 s`. |
| Google OAuth thật (`16e84af`) | **PASS (xác nhận DB + log)** | Sau bản vá `16e84af` (`LIVE_CLOCK_SKEW=30`), DB ghi nhận 2 tài khoản `google_sub IS NOT NULL` (`users=3|google_linked=2|password_only=1`), 2 phiên đều đã thu hồi (`sessions=2|revoked=2|active=0`), `audit_logs`: `auth.login_succeeded=2`, `auth.logout=2`, `auth.login_failed=2`. Log `edge`/`backend` sạch (`leaked_markers=[]`, `exchange_warns=[]`). Ghi chú: chưa tách bằng chứng chụp màn hình riêng từng ca biên (`cancelled`, `email_conflict`, hết hạn flow) ngoài xác nhận tổng của Chủ dự án. |
| CI sản phẩm `16e84af` & CI hồ sơ cuối | **CHỜ PUSH / CHƯA CÓ RUN** | `0fc206b` (CI [50603082088](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50603082088)) và `09e2629` (CI [50616691490](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/50616691490)) đều 10/10 xanh. `16e84af` và commit hồ sơ cuối chưa push nên chưa có run CI riêng. |
| SSE có phiên qua ngrok (600s) & upload 2 MB | **CHƯA KIỂM** | Mới kiểm `/api/v1/stream` unauth trả `401` và upload >3 MB trả `413`. |
| QA độc lập kiểm cuối (Bước 5) & chữ ký Chủ dự án (Bước 6) | **CHƯA KIỂM / CHƯA KÝ** | Đủ dữ liệu chuẩn bị trình QA độc lập kiểm cuối sau khi push `16e84af` + hồ sơ và có CI xanh. |

**Giới hạn còn giữ:** diễn tập 5/10 phút theo nhịp người trình bày **BỎ QUA** theo quyết định Chủ dự án; `iprm-f12` dùng chung Windows host/ổ `C:`/localhost (chưa chứng minh quota cứng VHDX 20 GB); nhánh lỗi UI báo cáo, XLSX, AI summary bật (provider stub), xung đột vẽ nhiều tab (409), và phạm vi chatbot (Task 49–50) tiếp tục nằm ngoài phạm vi nghiệm thu này. **Chưa tự ký F12.**
