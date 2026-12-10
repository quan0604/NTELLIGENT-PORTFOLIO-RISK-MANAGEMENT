# Biên bản chạy thử gói nộp IPRM v2 (T37)

**Người kiểm:** C2 (kiểm độc lập, không phải tác giả). **Ngày:** 2026-12-10. **Nhánh tài liệu:** `tv1/t37-ho-so` (commit tài liệu và gói kiểm mức file: xem mục 8).
**Tài liệu kiểm:** `docs/tv1/t37/huong-dan-su-dung-v2.md` (đã sửa theo kết quả thật, xem mục 5).

## 1. Phiên bản gói

| Mục | Giá trị |
|---|---|
| Ref | `origin/main` = `98d72a81d5352a3230a0cff4ef636fc37bd74150` (commit đầy đủ) |
| Tên tệp | `iprm-submission-98d72a8.zip` (thư mục đầu ra `C:\iprm-c2-ban-nop\`) |
| SHA-256 gói | `a07815bae23f2fe24b30a1afe3b340d7a4644266b43075285c16802a16b6bba3` (trùng `Get-FileHash` và dòng đầu `SHA256SUMS`) |
| Kích thước / số tệp | 14 988 030 byte / 1131 tệp |
| Giải nén | `C:\iprm-c2-goi\iprm-submission-98d72a8\` (chạy từ gói, không chạy từ repo) |

## 2. Môi trường

- Windows 11 Home; Docker Desktop, Engine 29.9.3, Compose v5.7.0 chạy trong PowerShell. WSL Ubuntu có Compose v2.40.3 nhưng **không có daemon** (xem bước 1.1).
- RAM (Get-Counter): 3830 MB trước khi dựng; 2592 MB sau khi WSL khởi động; đóng ChatGPT và codex (theo cho phép), còn 4492 MB; sau build còn 2909 MB (dưới 3072), giải phóng bằng `drop_caches` (theo yêu cầu) lên 3946 MB, rồi dựng. Không tắt Claude, Defender, WARP; không đụng container khác (không có container nào đang chạy trước khi dựng).
- Project `iprm-c2-goi`; image tag riêng `iprm-c2-goi-{backend,frontend,edge}:local` qua tệp ghi đè ngoài gói (`C:\iprm-c2-evidence\compose.c2-tag.yaml`); Mailpit v1.34.1 bật; AI `stub`.
- Trình duyệt tự động: Playwright 1.65 (Chromium) lấy từ `C:\iprm-c1-qa\frontend\node_modules`, một worker, chạy tuần tự, bỏ qua lỗi chứng chỉ (không thêm chứng chỉ vào kho tin cậy). Ảnh và kết quả thô ở `C:\iprm-c2-evidence\` (không đưa vào Git).
- Dữ liệu là dữ liệu mô phỏng; admin và tài khoản thử dùng mật khẩu tạo ngẫu nhiên, không ghi ở đây.
- CI: không chạy trong phiên này. Kết quả Playwright ở cột riêng.

## 3. Bảng từng bước

Ký hiệu: **ĐẠT**; **SAI** (thực tế khác, đã sửa tài liệu); **KHÔNG CHẠY ĐƯỢC** (lý do); **CHƯA CHẠY** (lý do).

### Mục 1 và 2 (môi trường, gói, dựng)

| Bước | Kết quả | Thực tế |
|---|---|---|
| 1 Docker trong WSL Ubuntu | SAI | `docker compose version` có, nhưng không có daemon (`docker.sock`). Dùng Docker Desktop trong PowerShell. |
| 1 RAM và cổng | ĐẠT | Đo bằng Get-Counter; cổng 8080/8443/8025 trống. |
| 2.1 Tạo gói `make-package.ps1` | ĐẠT | 6 dòng đúng; 3 tệp đầu ra. |
| 2.2 SHA-256 | ĐẠT | Khớp. |
| 2.3 Giải nén | ĐẠT | Vào `C:\iprm-c2-goi\` (không có `&`). |
| 2.4 `gen-secrets.ps1` | ĐẠT | Thông báo đúng, không in giá trị. |
| 2.5 Build v2 (`VITE_UI_V2=true`) | SAI (lệnh) / ĐẠT (kết quả) | Lệnh WSL không chạy được; build bằng `docker compose build` trong PowerShell với `$env:VITE_UI_V2='true'`. Giao diện hiện v2. |
| 2.6 Mailpit | ĐẠT | Healthy; API 200; 0 thư. Cảnh báo "orphan" khi `IPRM_COMPOSE_EXTRA` không có mail (ghi trong tài liệu). |
| 2.7 Build, up, healthy | ĐẠT (kết quả) / SAI (`wait-healthy.ps1`) | `wait-healthy.ps1` thoát lỗi `failed to connect to the docker API` (WSL). Kiểm bằng `docker compose ps -a`: sáu dịch vụ healthy, `migrate` exit 0. |
| 2.8 Chứng chỉ tự ký | ĐẠT (xuất) / CHƯA CHẠY (tin cậy) | Xuất cert bằng `docker compose cp` (đường dẫn Windows). Hiệu lực 10/12/2026–10/03/2027. `certutil -addstore Root` **chưa chạy**: đổi kho tin cậy của người dùng, cần người dùng quyết định. |
| 2.9 Mở `https://localhost:8443` | ĐẠT (có lệch nhỏ) | Có "Chào mừng trở lại"; thương hiệu là "IPRM" và "Không gian đầu tư" trên hai dòng. |

### Mục 3 (nạp dữ liệu)

| Bước | Kết quả | Thực tế |
|---|---|---|
| 3.1 `demo-seed.ps1` (lần 1, DB mới) | ĐẠT | 5 bước; `Đã nạp dữ liệu demo.`; thoát 0. Dùng `-Engine windows`. |
| 3.1 chạy lại (idempotent) | ĐẠT | `Tài khoản quản trị đã tồn tại; giữ nguyên (idempotent).`; thoát 0. Ghi nhận: `created.news_items` = -3 ở cả hai lần. |
| 3.1 mật khẩu mới không có tác dụng khi chạy lại | CHƯA CHẠY | Không thử đổi mật khẩu khi chạy lại. |
| 3.2 Số danh mục VN (NAV, tiền mặt) | ĐẠT | 500.000.000 / 433.180.000 (13-10); 499.790.000 (23-10). |
| 3.2 Số danh mục đa tiền | ĐẠT | 287.300.000 VND tại 13-10. |
| 3.2 Số danh mục so sánh chỉ số | ĐẠT (ghi nhận) | 102.890.000 / 36.280.000 tại 23-10. |
| 3.2 Tỷ giá | SAI | 33 mức từ 21/09 đến 23/10 (tài liệu ghi từ 12/10). Sửa tài liệu. |
| 3.2 Tin, nhóm, quy tắc | ĐẠT | Nhóm 799A6AE7 vào được; quy tắc hiện `5.00`; không có tin ngày 23-10. |
| 3.4 `demo-flow-v2.ps1` (tùy chọn) | CHƯA CHẠY | Script gắn `compose.mail.yaml` và image mặc định `iprm-demo-*`; chạy có thể dùng image của project khác. Không chạy. |

### Mục 4 (chức năng UI, Playwright)

| Mục | Kết quả | Thực tế |
|---|---|---|
| 4.1 Đăng nhập | ĐẠT (lệch nhỏ) | Tiêu đề đúng; thương hiệu là hai phần tử, không có "IPRM · Không gian đầu tư". Sau đăng nhập mở "Khung và trạng thái". |
| 4.2 Đăng ký | ĐẠT | Thông báo đúng; tài khoản mới: "Chưa có danh mục"; không có "Quản trị". |
| 4.3 Đăng xuất / khóa đăng nhập | ĐẠT (khóa khác guide) | Đăng xuất về màn hình đăng nhập. Sáu lần sai → "Thử lại sau 15 phút." (guide ghi 12 giây). Khởi động lại `edge` không xóa khóa. |
| 4.4 Danh mục | ĐẠT | NAV, tiền mặt, chốt phiên đúng; mở mặc định là danh mục đầu tiên ("so sánh chỉ số"); tạo danh mục VND được. |
| 4.5 Giao dịch | ĐẠT (sửa tài liệu) | Nạp, đổi ngoại tệ 25.400.000 → 1.000,00 USD, mua 1000 MSA: phí 100.230 VND. Nắm giữ với ngày chốt mặc định (hôm nay) hiện "—" do thiếu tỷ giá; với 13-10 hiện đúng. Không thấy nhãn "Phí dự kiến" ở lượt này (đính chính sau: mã `TransactionForm.tsx:597` có hiện nhãn khi đủ số lượng và đơn giá). |
| 4.6 Đa tiền | ĐẠT | 287.300.000 tại 13-10; "Theo sàn" và "Theo tiền tệ" hiện đúng. |
| 4.7 Nhập sao kê | ĐẠT (sửa tài liệu D2) | Xem trước 30/25/5; bảng 5 dòng lỗi đúng mã lý do. "Chỉ ghi dòng hợp lệ": "Đã ghi", 25 dòng. Ghi lại: "0 dòng mới", "25 dòng đã có". "Tất cả hoặc không gì": "Không ghi dòng nào", `created` 0, `rows_ok` 25 (đúng theo hợp đồng sau PR #93). |
| 4.7 Số dư sau ghi (500.068.580 theo guide) | ĐẠT | 500.068.580 VND tại ngày chốt 2026-12-10 (0 tại 2026-10-23, vì dòng sao kê có ngày từ 2026-11-02). |
| 4.8 Danh sách theo dõi | ĐẠT | Tạo, thêm MSA (66.610 VND, 23-10, XSTC), đổi tên, bỏ mã, xóa danh sách: đúng thông báo. |
| 4.8 Bộ lọc mã | ĐẠT (ghi nhận) | XSTC + cổ phiếu: 10 mã, một trang; "Trang sau" vô hiệu. |
| 4.9 So sánh chỉ số | ĐẠT | Ba chỉ số, kỳ 1 tháng, ngày chốt 23-10: 22 cặp quan sát mỗi chỉ số (≥ 20); số liệu khác nhau theo chỉ số. Guide ghi "Xác nhận khi chạy thử": đã thay bằng số đo. |
| 4.10 Rủi ro | ĐẠT (sửa tài liệu) | VN: "—" với "Chưa đủ 20 quan sát hợp lệ" (9 quan sát), đúng guide. Danh mục so sánh có 24 quan sát, nên guide không nên khái quát. |
| 4.11 Cảnh báo | ĐẠT (ngưỡng `5.00`) | Quy tắc seed đúng; lịch sử "Chưa có sự kiện"; tạo, tắt, bật, sửa được. Sự kiện và thư: CHƯA CHẠY (xem 4.11 bên dưới). |
| 4.12 Nhóm giấy | ĐẠT (tham gia, bảng xếp hạng) / SAI (cần tham gia lại) / CHƯA CHẠY (khớp lệnh ở giá, xem dưới) | Tham gia 799A6AE7 đúng; sau tải lại phải tham gia lại mới vào "Lệnh giấy". Hai lệnh vào "Chờ khớp". "Bảng xếp hạng" hiện với cột Hạng, Tên, TWR, MDD, Giao dịch (một thành viên A, 0,00). |
| 4.13 Báo cáo | ĐẠT (sửa tài liệu) | Ô "Kỳ báo cáo" và "Định dạng" là ô chọn. XLSX tạo, `build-reports` đưa sang "Hoàn tất", tải được 8 957 byte, 6 trang. Báo cáo PDF tháng 12/2026 (tạo nhầm) "Thất bại", thông báo chung. |
| 4.14 Trợ lý AI | ĐẠT (D1 đã sửa); SAI nhãn nút | Bật được, thông báo đúng. Tóm tắt "Ngày chốt 2026-10-23 · Kỳ 1M", đoạn miễn trừ đúng nguyên văn. Không có dòng lặp và không có `alloc_`. Quota 20 → 19. Hai nút phản hồi chỉ là biểu tượng 👍 👎, không có chữ "Hữu ích" / "Chưa hữu ích" (guide sai; đã sửa tài liệu). |
| 4.15 Quản trị | ĐẠT (sửa tài liệu) | Năm khối hiện; tài khoản thường "Không có quyền truy cập". Đồng bộ giá: "Chưa cấu hình nhà cung cấp giá. Liên hệ quản trị hệ thống." (không có mã). Đồng bộ tỷ giá: `success · thêm 5, cập nhật 17, giữ nguyên 0, từ chối 0`. |
| 4.16 Chủ đề | ĐẠT | Ba lựa chọn; nền tối; nút "Đổi vòng tiếp theo" có. |

### Mục 5 (tắt, xóa)

| Bước | Kết quả | Thực tế |
|---|---|---|
| `stop` rồi `up -d --wait` | ĐẠT | Dừng: tất cả exited. Bật lại: healthy trong khoảng 22 giây. |
| `down -v` | ĐẠT | Thực hiện ở cuối, chỉ project `iprm-c2-goi`. |

### Mục 6 và 7 (sự cố, giới hạn)

Mục 6: bảng đã được cập nhật theo lỗi thật (WSL/docker.sock, `as_of`, orphan, D1/D2). Các triệu chứng khác chưa gây lỗi để kiểm (CHƯA CHẠY: cổng bị chiếm, `wait-healthy` thật sự hết giờ, `backup.ps1`, mất mạng).

## 4. Các mục chưa chạy đầy đủ (kèm lý do)

- **4.11 sự kiện và thư:** cần giá biến động lớn (E5 của `demo-flow-v2`). Chạy tay `evaluate-alerts --as-of 2026-10-23` thoát 0: `evaluated 3, fired 0`; Mailpit 0 thư. Không tạo sự kiện.
- **4.12 khớp lệnh và bảng xếp hạng:** `match-paper-orders --as-of 2026-10-23` thoát 1 (`as_of phải là một phiên trong lịch`, vì lệnh đặt ngày 2026-12-10); `--as-of 2026-12-10` thoát 0: `pending_seen 2, filled 0, still_pending 2`. Không có giá sau 23-10, nên không khớp ở 11.000 (E8). Bảng xếp hạng hiện đúng cột (đã kiểm). Chưa kiểm 404 cho người ngoài nhóm (cần gọi API bằng tài khoản không thuộc nhóm; không làm trong phiên này).
- **2.8 tin cậy chứng chỉ:** `certutil` chưa chạy (cần người dùng quyết định).
- **3.4 `demo-flow-v2.ps1` (E1–E9):** chưa chạy (lý do ở mục 3).
- **3.1 mật khẩu mới khi chạy lại; 4.14 khi vượt 20 lượt và khi trợ lý tắt; 5 `backup.ps1`; mất mạng cho "Tải lại lịch sử"; 6 các sự cố cố ý:** chưa chạy.
- **Ảnh:** có ảnh màn hình ở `C:\iprm-c2-evidence\anh\` (dữ liệu mô phỏng, không đưa vào Git).

## 5. Sửa tài liệu đã làm (`huong-dan-su-dung-v2.md`)

Thêm ghi chú "Đã kiểm 2026-12-10" và số đo ở các mục 1, 2.1, 2.5, 2.6, 2.7, 2.8, 2.9, 3.1, 3.2, 4.2, 4.3, 4.4, 4.5, 4.7 (D2), 4.8, 4.9, 4.10, 4.11, 4.12, 4.13, 4.14 (D1), 4.15, 4.16, 6, 7. Thay "Xác nhận khi chạy thử" bằng số đo. Sửa: đường dẫn WSL cho docker, tỷ giá 33 mức, D2 không còn là lỗi, hướng dẫn đọc tóm tắt AI và báo cáo, thông báo lỗi đồng bộ giá.

## 6. Lỗi sản phẩm phát hiện

- Không có lỗi chức năng mới được xác định là lỗi sản phẩm trong phạm vi kiểm này. Các điểm sau cần người phụ trách xem (không sửa mã):
  1. `created.news_items` = -3 trong JSON của seed (cả lần chạy đầu và lần chạy lại): không rõ nghĩa.
  2. Thông báo `as_of phải là một phiên trong lịch.` của `match-paper-orders` không nói rõ lý do (as_of trước ngày đặt lệnh).
  3. Báo cáo PDF thất bại chỉ hiện "Báo cáo thất bại. Vui lòng thử lại sau." không có lý do; log worker không ghi chi tiết.
  4. Log worker có một dòng `Worker lỗi: ApiError: validation_error` (một lần, lúc khởi động, nguyên nhân chưa xác định).
  5. Trang đăng nhập: thương hiệu hiển thị hai phần tử, không phải một chuỗi.
- Đã sửa theo PR #93 và đã xác nhận: D1 (không lặp, không `alloc_`), D2 (lô `failed` không ghi dòng; `rows_ok` 25 theo hợp đồng).

## 7. Tổng kết

ĐẠT: đa số mục 1–2, 3.1–3.2, 4.1–4.16 (chi tiết ở mục 3). SAI tài liệu đã sửa: WSL docker, tỷ giá, D2, nhãn "Phí dự kiến", bộ lọc ngày chốt, quota, nhãn nút phản hồi, khóa đăng nhập. CHƯA CHẠY: certutil, demo-flow-v2, E5, E8, bảng xếp hạng (nếu chưa xong), các sự cố cố ý.

Stack đã `down -v` (project `iprm-c2-goi`), không đụng project khác.

## 8. Gói kiểm mức file sau khi rà hồ sơ T37 (không Docker)

Gói chạy thử ở mục 1 là `98d72a8`, chưa chứa sáu tài liệu này. Gói mới dưới đây dùng để kiểm tệp, chưa chạy lại stack.

| Mục | Giá trị |
|---|---|
| Commit tài liệu (nhánh `tv1/t37-ho-so`) | `c728cede6285a61b9b7032be396949b6fc7533df` (tree `c1b2404cae138f66a1f537df99b85dbf354a0b5f`) |
| Tạo gói | `deploy/make-package.ps1 -OutDir C:\iprm-c2-ban-nop-moi -Ref c728cede6285a61b9b7032be396949b6fc7533df` |
| Tên tệp | `iprm-submission-c728ced.zip`, 15 108 246 byte, 1137 tệp |
| SHA-256 gói | `e443612d068051168e5267e68d1819226ac6515fab37f8fda121ca2a2b99adbd` (khớp `Get-FileHash` và dòng đầu `SHA256SUMS`) |
| Giải nén | `C:\iprm-c2-goi-moi\iprm-submission-c728ced\` |

- Sáu tệp (`huong-dan-su-dung-v2.md`, `bien-ban-chay-thu-goi-nop.md`, `so-lieu-bao-ve.md`, `bao-cao-bao-ve.md`, `kich-ban-demo.md`, `slide-bao-ve.pptx`) có trong gói và trùng từng byte với bản trong commit `c728ced`.
- `slide-bao-ve.pptx` trong gói mở được bằng PowerPoint COM: 14 slide; xuất lại 14 ảnh trùng từng điểm ảnh với bản render từ repo. Đã xem từng ảnh, không tràn hay chồng chữ.
- Tác giả và người sửa cuối của pptx: "TV1". Quét tệp văn bản và XML của pptx (kể cả ghi chú người trình bày): không có đường dẫn cá nhân, email thật hay bí mật.
- Gói thuộc commit `c728ced`. Hai commit sau đó chỉ sửa tài liệu và không nằm trong gói: `2036e46` (mục 8 của biên bản) và commit sửa một dòng ở hướng dẫn mục 4.14 (nút phản hồi AI là biểu tượng). Đóng gói lại từ commit đã merge trước khi dùng làm bản nộp.
- Chưa chạy: dựng stack từ gói mới, `demo-flow-v2.ps1`, `certutil`, `backup.ps1` theo WSL, diễn tập kịch bản đủ 15 phút (kịch bản ở trạng thái "Chờ diễn tập").

## 9. QA độc lập trên gói 0d6ad54

- QA độc lập C2 (không phải tác giả) đã chạy gói từ commit `0d6ad54` (SHA-256 `c24ec3214b2e37cd9e9977575f9bc5e0bf43553b6157610b5385c9c0417acead`).
- Kết quả: 3 lỗi tài liệu, không có lỗi sản phẩm:
  1. `kich-ban-demo.md`, dòng 0:40: nhãn "Dữ liệu mô phỏng" không có trên trang Danh mục (chỉ có ở Rủi ro và So sánh chỉ số).
  2. `huong-dan-su-dung-v2.md`, mục 4.5 và ghi chú mục 4.7: mua trước khi nạp tiền bị từ chối, vì dòng nạp của sao kê có ngày 2026-11-02. Đã thêm thứ tự nạp trước, mua sau, và đổi ví dụ mua còn 100 cổ phần (1.000 cổ phần cần 66.920.230 VND kèm phí).
  3. `kich-ban-demo.md`, dòng 3:00: tiêu đề đúng là "Kết quả", không phải "Kết quả bộ lọc mã". Cùng lỗi ở `huong-dan-su-dung-v2.md`, mục 4.8, đã sửa.
- Sửa ở commit này. Không đổi nội dung khác. Sửa theo đối chiếu mã frontend/src/v2 và backend (không chạy lại stack sau khi sửa).
