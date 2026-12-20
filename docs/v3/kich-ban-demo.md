# F12 · Kịch bản demo V3 ngoài chatbot

> **Cập nhật định danh (20/12/2026 tối):** Ứng viên sản phẩm F12 hiện hành đã chuyển sang **`16e84af509d506f093730775b3f519d166fee617`** (xác minh runtime/Mailtrap/ngrok TLS/Google OAuth thật/backup-restore trên `iprm-f12-ngrok-oauth`; xem [hồ sơ nghiệm thu](../superpowers/nghiem-thu/giai-doan-9-ngoai-chatbot.md)). Các mốc `33ab6b1` / `228a021` và bảng demo trên `iprm-f12-demo` bên dưới được giữ làm **tài liệu lịch sử tham chiếu**; quyết định **BỎ QUA diễn tập 5/10 phút theo nhịp người trình bày** giữ nguyên.

**Trạng thái bàn giao cuối (20/12/2026): `BỎ QUA diễn tập theo nhịp người trình bày · CHỜ ĐIỀU PHỐI REVIEW VÀ CHỦ DỰ ÁN DUYỆT PUSH`.**
Chủ dự án đã quyết định **BỎ QUA** hai lượt diễn tập 5/10 phút theo nhịp người trình bày: không có buổi diễn tập hoàn chỉnh, **không có thời lượng diễn tập** và **không ghi PASS** cho phần này. Các bảng 5/10 phút dưới đây là bảng tham chiếu đã chuẩn bị trước quyết định bỏ qua; các số "đo tự động" là thao tác UI thật của walk kỹ thuật tự động, **không phải** thời lượng diễn tập theo nhịp người trình bày và không được trình bày như đã diễn tập.

## Phạm vi đã kiểm, quyết định và giới hạn

- **Đích duy nhất đã dùng:** stack cô lập `iprm-f12-demo` trên WSL `iprm-f12`, `https://localhost:19492`; Mailpit local `http://127.0.0.1:19493`. Không dùng/không chạm `https://localhost:9443`, cổng `8443`, Docker Desktop hay stack bảo vệ.
- **Định danh:** sản phẩm `33ab6b1ff646f9c26ae8f8a019d709dca033aff3`; candidate hồ sơ `228a021e99984423ed2ab8428d0636f3b8f0e54a` (QA đọc read-only, khác SHA sản phẩm); DB Alembic `0021_password_reset_tokens`; bundle `/assets/index-DVnLXcr_.js` SHA-256 `3C0FDE4E61C1FDC3F36BEBFB80E591CFFBDDA069F534872BF1829628879C17F9`; health 200, 8 dịch vụ khỏe mạnh.
- **Ngoại lệ `iprm-f12`:** Chủ dự án đã duyệt dùng WSL/daemon riêng cho lượt dựng sạch F12 **trên cùng Windows host và cùng ổ vật lý** — dùng chung host, ổ `C:`, tài nguyên WSL2 và localhost; **không** phải máy hay storage vật lý độc lập.
- **Overlay `10.200.x`:** Chủ dự án đã chấp nhận cho lượt thử F12, **có điều kiện kiểm subnet, route và listener trước khi chạy**. Artifact dùng thật (bản LF 453 byte) SHA-256 `e13b2ad13950e343efbe7750259fedda0a4e4f3b48e872e7fb70d05eb2410a68`; bản checkout CRLF 469 byte có hash byte `67dfb47e88418140a59009808afd2bdd4fb494dc63db1ac24de4b2e4eb7f1928`, chuẩn hóa CRLF→LF cho cùng hash `e13b2ad1…410a68`. **Không** repin/thay đổi subnet mặc định của sản phẩm.
- **Đã PASS kỹ thuật:** UI A tạo hình chữ nhật → tự lưu → tải lại → rời trang/quay lại vẫn còn; UI B điền form báo cáo → trạng thái cuối `Sẵn sàng` → tải PDF qua UI → khớp SHA/byte với job; Ctrl+K/offline; walk kỹ thuật tự động 16/16.
- **QA độc lập (`F12-KIỂM CUỐI`) trên candidate `228a021`:** báo **PASS** cho phục hồi report job, Ctrl+K/focus, đặt lại mật khẩu, bản vẽ lưu bền, tạo/tải báo cáo qua UI và offline/feed (chạy trên stack thử dựng từ sản phẩm `33ab6b1`; không thay thế các cổng staging còn mở).
- **BỎ QUA:** diễn tập 5/10 phút theo nhịp người trình bày — không có thời lượng diễn tập hoàn chỉnh, không ghi PASS; số đo automated walk chỉ là bằng chứng kỹ thuật.
- **CHƯA KIỂM (cổng còn mở, không được miễn/không tự nghiệm thu):** TLS staging tin cậy; Google OAuth thật (cấu hình này không có nút Google); SMTP sandbox thật (Mailpit local chỉ là bằng chứng cục bộ, không phải SMTP sandbox thật); backup/restore/rollback trên staging; CI đúng SHA hồ sơ cuối (`CHƯA CÓ RUN`); nhánh lỗi báo cáo, XLSX, AI summary bật, xung đột nhiều tab (409), cảnh báo kích hoạt thực tế.
- **Nguồn dữ liệu:** `IPRM_FEED_MODE=simulated`, `IPRM_AI_PROVIDER=stub`, `IPRM_SMTP_URL=smtp://mailpit:1025`. Mọi giá, chỉ số, tin và báo cáo là **dữ liệu mô phỏng**, không phải khuyến nghị đầu tư. Không trình diễn chatbot.
- **TLS:** edge trên cổng 19492 dùng chứng chỉ tự ký (`CN=localhost`, vân tay SHA-256 `3EA4FC204AF44520A07521733DB71FD6031FD1D7645BF053671001BA29AA0189`). Quyết định của Chủ dự án chỉ cho phép `ignoreHTTPSErrors: true` trong context Playwright cô lập trỏ đúng `https://localhost:19492` cho kiểm UI cục bộ; đây là **bypass trong phạm vi kiểm**, **không phải** bằng chứng TLS staging tin cậy, **không** thay đổi kho tin cậy Windows và **không** bỏ qua cảnh báo chứng chỉ trên trình duyệt thường. Nếu trình duyệt dùng để trình bày không mở được đích này, dừng và xin hướng dẫn; không chuyển sang 9443/8443.
- **Bí mật:** không ghi email/mật khẩu/token/cookie/link đặt lại vào tài liệu, log hay chat. Thông tin đăng nhập lấy qua kênh an toàn; tệp tạm ngoài Git nằm ở `%TEMP%\opencode\f12-turn3\` (`creds.json`, `creds-walk-reset.json`, ACL hạn chế).

## Trạng thái tài khoản demo và cách chạy lại

| Hạng mục | Trạng thái tài khoản demo (sau các lần kiểm 20/12/2026) |
|---|---|
| Tài khoản demo đã seed | 4 danh mục; mật khẩu đã đặt lại qua luồng quên mật khẩu thật + Mailpit local, mật khẩu mới chỉ ở tệp tạm ngoài repo |
| Giao dịch / danh mục mẫu | `Danh mục VN mẫu 2026`: 1 khoản nắm giữ MSA 1.000 @63.720, giá mô phỏng 66.610, +2,9 tr (+4,54%), giá trị 66,6 tr; 2 giao dịch, dòng đầu `21/09/2026 Nạp tiền — — 100.000.000 0` |
| Rủi ro | 1 dòng MSA tỷ trọng 1,00; 8 giá trị số; VaR hiển thị "Chưa đủ dữ liệu" |
| Biểu đồ / bản vẽ | BTCUSDT 1h, `version=4`, **4 hình chữ nhật** đã lưu (1 từ UI A + 3 từ walk); chip/legend `Mô phỏng` hiển thị rõ |
| Báo cáo | **5 job PDF `done`** của tài khoản demo, mỗi tệp 50031 byte, SHA-256 `86e78ca64b7f9b7692267c7a525a47900d220eda55939c91aa7dc9eba6cffaa8`, PDF 2 trang, 1793 ký tự; tất cả kỳ 01/10/2026–31/10/2026 |
| Cảnh báo | 2 quy tắc `price_change` ngưỡng 5,0 đang bật/armed (Email + Trong ứng dụng); 0 cảnh báo đã kích hoạt |
| Tài khoản đặt lại mật khẩu | Tài khoản dùng-một-lần riêng cho đoạn reset của walk; mật khẩu xoay vòng chỉ lưu tệp tạm ngoài repo |

**Ghi chú trạng thái cuối (đọc-only lúc 10:32 +07:00, sau QA độc lập):** tài khoản demo ở trên không đổi (4 hình `version=4`, 5 job PDF `done`, 2 quy tắc cảnh báo); QA độc lập chạy trên tài khoản thử riêng trong cùng stack cô lập nên tổng stack thử có thêm dữ liệu QA (30 report job đều `done`, 2 dòng `chart_drawings`, 11 thư Mailpit local); stack vẫn 8/8 dịch vụ healthy, health 200. Đây là dữ liệu thử cô lập, không phải thay đổi của tài khoản demo hay hệ thống thật.

**Chạy lại (chỉ sau khi xác minh lại đích `iprm-f12-demo`/cổng 19492):**

- Mỗi lần chạy walk tự động hiện có sẽ **thêm 1 hình chữ nhật** (version tăng 1), **thêm 1 job báo cáo PDF `done`** và **đổi mật khẩu tài khoản đặt lại dùng-một-lần**. Trạng thái hiện tại (4 hình + 5 job) gồm 1 hình từ UI A, 3 hình từ 3 lần walk, 2 job từ 2 lần chạy Step B và 3 job từ 3 lần walk; đừng nhầm số lượng đó với lỗi.
- Muốn làm sạch dữ liệu demo: dùng quy trình seed demo hiện hành (`seed-demo-v2` đã dùng cho tài khoản demo) **chỉ trên stack cô lập**, không chạy seed/migration trên website thật 9443 hay đích chưa duyệt. Sau khi reset, cấp lại thông tin đăng nhập qua kênh an toàn và không ghi vào tài liệu.
- Nếu muốn reset mật khẩu tài khoản demo chính, phải cập nhật lại kênh cấp thông tin an toàn; khuyến nghị dùng tài khoản dùng-một-lần riêng cho đoạn trình diễn quên mật khẩu để không làm hỏng thông tin đăng nhập chính.
- Bằng chứng kỹ thuật chi tiết: `deploy/qa/f12/README.md` và `%TEMP%\opencode\f12-turn3\` (JSON, ảnh chụp, PDF, script tạm ngoài Git).

## Kịch bản 5 phút (bảng tham chiếu; diễn tập theo nhịp người trình bày đã BỎ QUA)

Chủ dự án đã quyết định **BỎ QUA** diễn tập theo nhịp người trình bày; bảng dưới chỉ là bảng tham chiếu thao tác/lời thoại đã chuẩn bị trước quyết định. Cột "Ước tính" là phân bổ dự kiến, không phải thời lượng đã diễn tập. "Đo tự động" là thời gian thao tác UI thật của walk kỹ thuật tự động lần 3 (20/12/2026), không gồm lời thoại/nhịp trình bày và không phải thời lượng diễn tập.

| Phút (ước tính) | Thao tác người trình bày | Lời thoại | Kết quả mong đợi | Ước tính | Đo tự động |
|---|---|---|---|---|---|
| 0:00–1:00 | Mở `https://localhost:19492`, đăng nhập bằng tài khoản demo nhận qua kênh an toàn; dừng ở Tổng quan. | "Đây là stack demo cô lập; toàn bộ giá và dữ liệu thị trường là mô phỏng, không phải khuyến nghị đầu tư. Sản phẩm trình diễn ngoài chatbot." | Đăng nhập 200, vào `#/tong-quan`; thấy Tổng tài sản/Lãi lỗ/TWR. Tổng quan không có nhãn `Mô phỏng` riêng nên lời thoại phải nêu rõ dữ liệu mô phỏng (nhãn nằm ở chip/legend biểu đồ). | 1:00 | 1.12 s (`5m-1-login`) |
| 1:00–2:00 | Xem Tổng quan; mở Danh mục, chọn `Danh mục VN mẫu 2026`; mở Giao dịch. | "Danh mục mẫu có MSA 1.000 cp, giá vốn 63.720, giá mô phỏng 66.610: giá trị 66,6 tr, lãi +2,9 tr. Kiểm nhanh 1.000 × 66.610 ≈ 66,61 tr. Giao dịch đầu là nạp tiền 100.000.000 ngày 21/09/2026, phí 0." | Tổng quan có số liệu; Danh mục 1 dòng MSA; Giao dịch 2 dòng, dòng đầu đúng như trên. | 1:00 | 0.30 s + 0.45 s + 0.33 s |
| 2:00–3:00 | Mở Rủi ro; sang Báo cáo, chỉ dòng `Sẵn sàng` (kỳ 01/10–31/10/2026, PDF), bấm `Tải về` và mở tệp. | "Rủi ro tập trung 1 mã MSA tỷ trọng 1,00; VaR chưa đủ dữ liệu. Báo cáo PDF dựng ở nền nên có thể rời trang khi chờ; tệp tải về ghi rõ dữ liệu mô phỏng." | Rủi ro: 1 dòng MSA 1,00, 8 giá trị số, VaR "Chưa đủ dữ liệu". Báo cáo: 5 dòng đều `Sẵn sàng` (trạng thái bàn giao). Tải về `bao-cao-2026-10-01_2026-10-31.pdf`, 50031 byte, SHA-256 khớp job `86e78ca6…`, PDF 2 trang mở được, có dòng "Dữ liệu mô phỏng: Có (dữ liệu mô phỏng)". | 1:00 | 1.23 s + 0.96 s |
| 3:00–4:00 | Mở Biểu đồ BTCUSDT 1h; chỉ chip/legend `Mô phỏng` và 4 hình chữ nhật đã lưu; bấm `Ctrl+K`, gõ `script`, Enter để mở trình soạn script; Esc đóng. | "Giá nến là dữ liệu mô phỏng đang cập nhật. 4 hình chữ nhật là bản vẽ đã lưu trên server, không phải khuyến nghị. Ctrl+K mở nhanh trình soạn script mẫu; ở đây chỉ mở trình soạn, không chạy chiến lược." | Canvas BTCUSDT 1h tải được, nhãn `Mô phỏng` hiện rõ, 4 hình chữ nhật còn trên biểu đồ; palette mở, `.ed` mở với script mẫu (~180 ký tự). | 1:00 | 2.41 s + 0.39 s |
| 4:00–5:00 | Mở Hồ sơ (`#/ho-so`); tổng kết và mời câu hỏi. | "Đã kiểm: lưu bản vẽ bền qua tải lại, báo cáo PDF và tải tệp khớp SHA, Ctrl+K, offline vẫn dùng được shell. Giới hạn: feed mô phỏng, AI stub; đặt lại mật khẩu chạy trên Mailpit local, không phải SMTP thật; TLS staging tin cậy, Google OAuth thật, backup/restore staging và nhánh lỗi báo cáo chưa kiểm." | Trang Hồ sơ hiển thị; không nêu số liệu/giới hạn nào vượt quá bằng chứng đã kiểm. | 1:00 | 0.89 s |
| **Tổng** | | | | **5:00** | **8.072 s** (ngân sách 300 s) |

## Kịch bản 10 phút (bảng tham chiếu; diễn tập theo nhịp người trình bày đã BỎ QUA)

Bảng tham chiếu dùng 5 phút đầu như bảng 5 phút; phần thêm gồm bản vẽ/lưu bền, cảnh báo, tạo báo cáo qua UI và đặt lại mật khẩu. Không có buổi diễn tập 10 phút theo nhịp người trình bày nào được thực hiện hay ghi PASS.

| Phút (ước tính) | Thao tác người trình bày | Lời thoại | Kết quả mong đợi | Ước tính | Đo tự động |
|---|---|---|---|---|---|
| 0:00–5:00 | Lặp lại kịch bản 5 phút ở trên. | (Như bảng 5 phút.) | (Như bảng 5 phút.) | 5:00 | 8.072 s |
| 5:00–6:15 | Trên Biểu đồ BTCUSDT 1h: chọn `Hình học` → `Hình chữ nhật`, click 2 điểm trên canvas, chờ ~1 giây cho tự lưu. | "Sau ~800 ms debounce, nét vẽ tự lưu lên server; số phiên bản và số bản vẽ tăng thêm 1. Nét màu xanh ngọc là hình chữ nhật vừa tạo." | Tool chọn được, menu có Hình chữ nhật / Hình elip / Tam giác / Ghi chú chữ / Cờ đánh dấu. PUT `/api/v1/instruments/1/drawings` trả 200; `version` 4→5, số bản vẽ 4→5; hình mới hiện trên canvas. | 1:15 | 4.66 s (`10m-6a`, lúc walk: 3→4) |
| 6:15–6:45 | Tải lại trang (hoặc rời trang rồi quay lại Biểu đồ). | "Bản vẽ nằm trên server, không chỉ trong bộ nhớ trình duyệt; tải lại vẫn còn nguyên." | GET drawings 200, `version=5`, đủ 5 hình chữ nhật, hình mới còn trên canvas; chip/legend vẫn `Mô phỏng`. | 0:30 | 2.92 s (`10m-6b`, lúc walk: v4/4 hình) |
| 6:45–7:45 | Mở Cảnh báo (`#/canh-bao`). | "Hai quy tắc cảnh báo giá đang bật (Email và Trong ứng dụng), nhưng chưa có cảnh báo nào kích hoạt trong dữ liệu hiện tại; phần này chỉ giới thiệu quy tắc, không trình diễn gửi thông báo." | Bảng cảnh báo đã kích hoạt 0 dòng, có "Chưa có cảnh báo nào"; 2 quy tắc hiện chip `Email: Đang bật`, `Trong ứng dụng: Đang bật`; nút tạo cảnh báo hiện diện. Không kỳ vọng thông báo mới. | 1:00 | 1.04 s |
| 7:45–9:00 | Báo cáo → `Tạo báo cáo` → chọn `Báo cáo tháng`, từ `01/10/2026` đến `31/10/2026`, định dạng PDF, **không tick** tóm tắt AI → `Tạo báo cáo`; theo dõi trạng thái đến `Sẵn sàng` rồi bấm `Tải về`. | "Báo cáo dựng ở nền: Đang chờ → Đang dựng → Sẵn sàng, khoảng vài giây. Có thể rời trang trong lúc chờ. Tệp tải về phải khớp kích thước và SHA với job." | POST 202; trạng thái `Đang chờ` → `Đang dựng` → `Sẵn sàng`; dòng mới hiện kỳ 01/10/2026–31/10/2026 PDF `Sẵn sàng` (bàn giao 5→6 dòng); tải `bao-cao-2026-10-01_2026-10-31.pdf`, 50031 byte, SHA-256 `86e78ca6…` khớp job; PDF 2 trang, 1793 ký tự. | 1:15 | 13.94 s (chờ trạng thái cuối ~2,82 s) |
| 9:00–10:00 | Về trang Đăng nhập → `Quên mật khẩu` → nhập email tài khoản dùng-một-lần riêng (lấy từ kênh an toàn) → gửi; mở Mailpit local `http://127.0.0.1:19493`, mở thư mới, bấm liên kết đặt lại; nhập mật khẩu mới 2 lần → xác nhận → đăng nhập lại. | "Đây là luồng quên mật khẩu thật trên ứng dụng nhưng thư đi qua Mailpit local — sandbox, không phải SMTP thật. Tài khoản dùng-một-lần riêng để không đổi mật khẩu tài khoản demo chính. Sau khi bấm liên kết, URL được làm sạch về `#/dang-nhap`." | Request 200; thư mới xuất hiện trong Mailpit local (độ trễ đo được 137 ms); trang đặt lại hiện 2 ô mật khẩu; confirm 200; báo thành công; đăng nhập lại 200; `/api/v1/auth/me` 200. Không chiếu mật khẩu/token lên màn hình. | 1:00 | 2.73 s |
| **Tổng** | | | | **10:00** | **33.374 s** (ngân sách 600 s) |

**Lưu ý cho bảng tham chiếu (không phải biên bản diễn tập):** (1) sau khi bấm tạo báo cáo, thời gian chờ thực tế phụ thuộc tải worker, có thể lâu hơn mức ~2,8 s đo được; (2) đoạn đặt lại mật khẩu làm đổi mật khẩu tài khoản dùng-một-lần — phải lấy mật khẩu mới từ kênh an toàn cho lần sau; (3) nếu đã tạo thêm báo cáo/hình ở phần trước, số dòng/số phiên bản tăng tương ứng, không phải lỗi; (4) **không** ghi các số đo tự động thành thời lượng diễn tập; do diễn tập đã **BỎ QUA**, không có thời lượng thực hay PASS cho diễn tập theo nhịp người trình bày.

## Dự phòng khi trình diễn

1. **Mất mạng / offline:** đã kiểm tự động — shell ứng dụng vẫn hiện, Ctrl+K vẫn mở palette offline, có chữ "thử lại"; khi có mạng lại, tải lại trang thì phục hồi (đo được 1418 ms). Khi đó nói rõ "đang mất kết nối/đang dùng shell offline", không tiếp tục mô tả như đang live; nếu chưa phục hồi, dừng phần live và dùng ảnh chụp đã chuẩn bị (`%TEMP%\opencode\f12-turn3\shots\`), nói rõ đó là ảnh dự phòng.
2. **Feed/API mô phỏng lỗi hoặc đứng:** chỉ ra chip/legend `Mô phỏng` và thời điểm dữ liệu; không nói là dữ liệu thị trường thật. Không có phụ thuộc Binance trong chế độ `simulated`; nếu biểu đồ không tải, dùng ảnh dự phòng đã che thông tin nhạy cảm và ghi nhận sự cố.
3. **Báo cáo chậm hoặc lỗi:** chờ thêm hoặc tải lại trang để xem trạng thái; nhánh lỗi UI chưa được kiểm nên không hứa hẹn thông báo lỗi cụ thể. Nếu quá ~30 s chưa `Sẵn sàng`, dừng phần tạo mới, chỉ dùng dòng báo cáo đã `Sẵn sàng` (5 dòng hiện có) hoặc tệp PDF đã tải trước đó, nêu rõ là tệp đã chuẩn bị.
4. **Đăng nhập/TLS lỗi:** không bỏ qua cảnh báo chứng chỉ trên trình duyệt thường, không đổi kho tin cậy Windows, không chuyển sang 9443/8443 hay stack khác. Dừng, ghi lỗi và xin hướng dẫn; dùng ảnh dự phòng nếu được phép.
5. **Mailpit/đặt lại mật khẩu lỗi:** kiểm tra thư mới trong `http://127.0.0.1:19493` (lọc theo thời gian gửi), không đọc to token/mật khẩu. Nếu không có thư, bỏ đoạn reset (chỉ ở kịch bản 10 phút), ghi rõ "chưa trình diễn reset trong phiên này" và không tuyên bố đã kiểm.
6. **Hết giờ:** ở kịch bản 10 phút, cắt lần lượt cảnh báo (6:45–7:45), rồi phần vẽ thêm (5:00–6:45), giữ lại báo cáo và đặt lại mật khẩu nếu còn thời gian; ở kịch bản 5 phút, bỏ phần Hồ sơ hoặc rút gọn lời thoại, không bỏ lời nêu rõ dữ liệu mô phỏng.
7. **Sự cố hạ tầng:** kiểm health bằng `curl --cacert <cert>` tới `https://localhost:19492/api/v1/health`; nếu 8 dịch vụ không khỏe, dừng và báo, không tự chạy seed/migration/down ngoài phạm vi được duyệt.

## Danh sách kiểm tham chiếu trước buổi (lịch sử; không thực hiện vì diễn tập đã BỎ QUA)

Ghi chú: danh sách dưới đây được giữ làm tham chiếu vận hành đã chuẩn bị trước quyết định của Chủ dự án; **không** phải điều kiện bàn giao hay kế hoạch diễn tập đang chờ thực hiện. Mọi thao tác nếu về sau được duyệt riêng vẫn chỉ áp dụng cho stack cô lập `iprm-f12-demo`/19492 và Mailpit local, không dùng 9443/8443.

- [ ] Xác nhận chỉ dùng `iprm-f12-demo` trên WSL `iprm-f12`, cổng 19492; health 200; 8 dịch vụ healthy; không mở 9443/8443 hay Docker Desktop.
- [ ] Đối chiếu nhanh định danh: sản phẩm `33ab6b1…`, DB head `0021_password_reset_tokens`, bundle `DVnLXcr_` SHA-256 `3C0FDE4E…`, overlay dùng thật `e13b2ad1…`.
- [ ] Xác nhận `IPRM_FEED_MODE=simulated`, `IPRM_AI_PROVIDER=stub`, SMTP trỏ Mailpit local; chuẩn bị câu nêu rõ "dữ liệu mô phỏng" ở đầu buổi (kể cả khi Tổng quan không có nhãn).
- [ ] Nhận thông tin đăng nhập qua kênh an toàn (không dán vào chat/log/tài liệu); xác nhận tài khoản demo đăng nhập được; có email + mật khẩu hiện tại của tài khoản dùng-một-lần cho đoạn reset.
- [ ] Kiểm tra trạng thái ban đầu: 4 danh mục; 4 hình chữ nhật trên BTCUSDT (`version=4`); 5 báo cáo PDF `Sẵn sàng` (50031 byte, SHA `86e78ca6…`); 2 quy tắc cảnh báo bật, 0 cảnh báo; 2 giao dịch, 1 khoản nắm giữ MSA. Nếu muốn trạng thái sạch hơn, reset trên stack cô lập trước buổi và xác minh lại.
- [ ] Quyết định dùng kịch bản 5 hay 10 phút; in/để bảng trước mặt; có đồng hồ bấm giờ và người ghi chép thời lượng/lỗi.
- [ ] Chuẩn bị ảnh dự phòng đã soát (không chứa thông tin đăng nhập/token) và câu nói rõ "ảnh dự phòng, không phải thao tác trực tiếp"; biết đường dẫn Mailpit local.
- [ ] Kiểm tra TLS: nếu trình duyệt trình bày không mở được `https://localhost:19492` mà không tắt kiểm tra chứng chỉ, dừng và xin hướng dẫn (quyết định `ignoreHTTPSErrors` chỉ áp dụng cho Playwright cô lập, không cho trình duyệt thường).
- [ ] Sau buổi (nếu có): xóa/khóa tệp thông tin đăng nhập tạm ngoài Git; cập nhật mật khẩu tài khoản dùng-một-lần nếu đã reset; không ghi bí mật vào tài liệu.

**Thời lượng diễn tập theo nhịp người trình bày:** **BỎ QUA** theo quyết định Chủ dự án (20/12/2026). Không có bảng thời lượng thực, không có tổng thời lượng diễn tập và không ghi PASS cho diễn tập; các số đo automated walk ở trên chỉ là bằng chứng kỹ thuật.

---

## Kịch bản cũ: tham khảo lịch sử (không dùng cho lượt F12)

Cảnh báo: các lệnh/đường dẫn build, seed và cổng 9443/8443 ở phần cũ dưới đây chỉ là lịch sử, **không** được dùng cho lượt F12 này và **không** được chạy trên website thật hay đích chưa được duyệt. Mọi thao tác đã thực hiện trong lượt F12 chỉ nhắm `iprm-f12-demo`/`https://localhost:19492` và Mailpit local.

# Kịch bản demo màn hình Thị trường (khoảng 8 phút)

Áp dụng cho stack v3 `iprm-v3` trên `https://localhost:9443`. Mọi giá, chỉ số, lịch và tin trong bản demo là dữ liệu mô phỏng; nói rõ điều đó ở phút đầu.

Mọi lệnh dưới đây chạy trong `deploy/`, dùng cùng một bộ tệp compose (`compose.yaml`, `compose.mail.yaml`, `compose.v3.yaml`). Thay `<ngày-phiên>` và `<ngưỡng>` theo mục "Chuẩn bị đánh giá cảnh báo".

## Chuẩn bị, làm ngay trước giờ demo

1. Bảo đảm stack đang chạy đúng bản đã kiểm:

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml up -d --build --wait
   ```

2. Nạp lịch sử giá. Chạy lại không đổi gì:

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-market-history
   ```

3. Nạp lịch kinh tế **ngay trước khi bắt đầu** (giờ công bố tính từ lúc chạy lệnh):

   ```text
   docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli seed-economic-events
   ```

   Sự kiện "Đơn xin trợ cấp thất nghiệp lần đầu" công bố sau 3 phút, nên đến phút 5–6 đã có số thực tế. Lúc đầu nhãn "Sắp công bố" nằm ở dòng này. Khi dòng này công bố, nhãn chuyển sang "PMI sản xuất Việt Nam" (sau 90 phút).

4. Mở `https://localhost:9443`, đăng nhập bằng tài khoản demo của chủ dự án (không ghi trong tài liệu này), rồi chọn danh mục **"Danh mục VN mẫu 2026"**.

## Chuẩn bị đánh giá cảnh báo

Đánh giá cảnh báo chỉ có kết quả khi `--as-of` trùng một phiên có giá MSA. Ngày hôm nay thường không có giá, nên **không** chạy `evaluate-alerts` không có `--as-of`.

1. Tìm id của MSA: mở `https://localhost:9443/api/v1/assets?q=MSA` trong trình duyệt đã đăng nhập.
2. Lấy phiên giá mới nhất của MSA: mở `https://localhost:9443/api/v1/assets/<id-MSA>/summary`, đọc `last_date`. Đây là `<ngày-phiên>`, định dạng `YYYY-MM-DD`.
3. Đọc RSI của phiên đó: mở `https://localhost:9443/api/v1/assets/<id-MSA>/technicals?interval=day`, tìm mục có `key` là `rsi14` (nhãn "RSI (14)"), đọc `value`.
4. Chọn ngưỡng cách RSI đủ xa để kết quả không phụ thuộc làm tròn. Ví dụ RSI là 58 thì đặt ngưỡng **50** cho "RSI vượt mức" để quy tắc kích hoạt. Ngưỡng 70 sẽ không kích hoạt ở phiên đó. Ghi lại `<ngưỡng>`.

Lệnh đánh giá, chạy sau khi đã tạo quy tắc RSI ở phút 7–8:

```text
docker compose -p iprm-v3 -f compose.yaml -f compose.mail.yaml -f compose.v3.yaml exec -T backend python -m app.cli evaluate-alerts --as-of <ngày-phiên>
```

Đánh giá có khóa theo quy tắc và phiên. Chạy lại cùng phiên sẽ không báo thêm. Nếu cần lặp lại trong buổi, tạo quy tắc mới hoặc dùng phiên khác có giá MSA.

## Kịch bản

| Phút | Làm | Nói |
|---|---|---|
| 0–1 | Thị trường → MSA | Một mã, một màn hình. Giá, chỉ số và lịch đều là dữ liệu mô phỏng. |
| 1–2 | Bấm `1T`, rồi `1N`; bật `MA20`; rê chuột trên nến | Mỗi nến cho biết mở, cao, thấp, đóng của phiên đó. |
| 2–3 | Chỉ dấu mua trên biểu đồ và đường `Giá vốn` nét đứt | Biểu đồ cho thấy đã mua ở đâu và giá vốn bình quân. Đây là điểm khác so với một biểu đồ xem giá thông thường. |
| 3–4 | Tab Kỹ thuật: `Ngày`, rồi `Tuần` | Ba đồng hồ và 14 chỉ báo bỏ phiếu. Hệ thống chỉ mô tả diễn biến giá, không khuyên mua hay bán. |
| 4–5 | Tab Mùa vụ: tắt bật từng năm | So ba năm gần nhất để xem tháng nào thường tăng. Bảng dưới cho thấy từng tháng T1–T12. |
| 5–6 | Tab Lịch KT | Dòng "Đơn xin trợ cấp" đã công bố: số thực tế 218 so với dự báo 225, hiện "▼ thấp hơn dự báo". Dòng vừa công bố được tô nổi trong 10 phút. Nhãn "Sắp công bố" nằm ở dòng chưa công bố đầu tiên. Số thực tế chỉ hiện sau giờ công bố. |
| 6–7 | Thử trước khi mua: 100 MSA, bấm `Xem thử` | Bảng cho thấy tỷ trọng mã, tỷ trọng ngành, tiền mặt và độ biến động trước và sau lệnh. Không có gì được ghi vào sổ. Có thể thử bán một mã chưa nắm để thấy thông báo không đủ số lượng. |
| 7–8 | Cảnh báo: tạo "RSI vượt mức", mã MSA, mức `<ngưỡng>`; bấm Lưu; rồi chạy `evaluate-alerts --as-of <ngày-phiên>` | Quy tắc hiện trong danh sách với mức RSI đã đặt. Khi đánh giá xong, chuông hiện thông báo tiếng Việt, nêu RSI của MSA và mức đã vượt. |

## Phương án dự phòng

- Nếu chuông không đổi: kiểm `--as-of` có trùng `<ngày-phiên>` không, và `<ngưỡng>` có thấp hơn RSI của phiên đó không. Chạy lại lệnh đánh giá đúng phiên.
- Nếu trang Thị trường không tải: bản v2 vẫn chạy ở `https://localhost:8443`. Bản này không có màn hình Thị trường.
- Nếu hết thời gian: bỏ phút 4–5 (Mùa vụ) trước, rồi đến phút 2–3. Giữ phút 5–6 và 7–8 vì đó là phần cho thấy dữ liệu theo giờ và cảnh báo.
