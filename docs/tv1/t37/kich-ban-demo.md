# T37 · C2 · Kịch bản demo IPRM v2 (khoảng 15 phút)

**Trạng thái:** bản kịch bản, **CHƯA DIỄN TẬP** cả buổi; thời lượng 15 phút là kế hoạch, chưa đo. Các bước đã đo trên stack thật ngày 2026-12-10 là các bước ghi "Đã kiểm" trong hướng dẫn, xem [bien-ban-chay-thu-goi-nop.md](bien-ban-chay-thu-goi-nop.md). Số kỳ vọng lấy từ [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) và [demo-flow-v2 kỳ vọng](../../tv2/demo-flow-v2-ky-vong.md); các mục ghi "Chưa chạy" trong hướng dẫn cần kiểm trên stack thật trước buổi trình bày.
**Số liệu và giới hạn:** lấy từ [bao-cao-bao-ve.md](bao-cao-bao-ve.md) và [so-lieu-bao-ve.md](so-lieu-bao-ve.md). Sáu giới hạn được nêu đúng lúc, cùng thứ tự và nội dung với mục 6 của báo cáo.
**Vai:** TV1, TV2, TV3 là vai trình bày, không phải tên người. Không ghi mật khẩu, mã tham gia thật, cookie hay đường dẫn cá nhân trong tài liệu này.

## 1. Điều kiện trước khi trình bày

- Stack đã dựng và kiểm trong biên bản (project `iprm-c2-goi`, đã `down -v`). Trước buổi trình bày phải dựng lại theo [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 2 và nạp dữ liệu theo mục 3.1.
- Mở `https://localhost:8443` và tin cậy chứng chỉ tự ký (mục 2.8). Đăng nhập bằng tài khoản quản trị demo do người chuẩn bị cấp; không ghi thông tin đăng nhập vào tài liệu.
- Chế độ trợ lý AI là `stub`. Không bật model thật trong buổi trình bày (giới hạn 1).
- Không dựng lại stack hay chạy lại Docker giữa buổi trình bày. Nếu stack lỗi, chuyển sang bằng chứng dự phòng ở cột cuối.
- Mở sẵn các tệp dự phòng và `slide-bao-ve.pptx` trước buổi trình bày.

## 2. Bảng kịch bản

Thời gian là mốc tích lũy trong buổi trình bày 15 phút. Tên nút và nhãn giữ đúng chữ trên giao diện v2.

| Thời gian | Người trình bày | Thao tác (tên nút đúng UI) | Kết quả mong đợi | Bằng chứng dự phòng khi thao tác gặp sự cố |
|---|---|---|---|---|
| 0:00 – 0:40 | TV1 | Nêu mục đích và ranh giới: dữ liệu mô phỏng, không đặt lệnh thật, không giữ tiền thật. Mở `https://localhost:8443`, nhập "Email" và "Mật khẩu", bấm **Đăng nhập**. | Tiêu đề "Chào mừng trở lại" trước khi đăng nhập. Sau khi đăng nhập, thanh trên có nút **Đăng xuất**. | Nếu không đăng nhập được: trình bày bằng slide 3 của `slide-bao-ve.pptx` và [bao-cao-bao-ve.md](bao-cao-bao-ve.md) mục 2. |
| 0:40 – 1:40 | TV1 | Mở mục **Danh mục**. Ở ô **Chọn danh mục**, chọn "Danh mục VN mẫu 2026". Đặt **Ngày chốt** là 2026-10-23, bấm **Áp dụng**. Chỉ vào khối **Tổng quan**. | Tiêu đề danh mục và dòng "Danh mục · VND". Dòng dưới tiêu đề hiện 2 giao dịch. Có "Giá trị tài sản ròng (NAV)". Trang Danh mục không có nhãn "Dữ liệu mô phỏng"; nhãn này có ở Rủi ro và So sánh chỉ số (bước 3:45). | [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 3.2 (số kỳ vọng) và mục 4.4. |
| 1:40 – 3:00 | TV2 | Mục **Nhập sao kê**. Chọn một danh mục VND thử, không phải danh mục đang dùng. Ở "Mẫu ánh xạ", chọn mẫu CSV. Ở "Tệp sao kê", chọn `docs/tv3/v2/fixtures/fx4_import.csv`. Bấm **Xem trước tệp**, ở "Chế độ ghi" chọn **Chỉ ghi dòng hợp lệ**, bấm **Xác nhận ghi**. **Không** dùng chế độ "Tất cả hoặc không gì" (xem mục 4). | Xem trước: "Tổng số dòng" 30, "Dòng hợp lệ" 25, "Dòng lỗi" 5. Sau ghi: thông báo "Đã ghi" với 25 dòng. Ghi lại cùng tệp: "0 dòng mới". | [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 4.7 (năm dòng lỗi E026 đến E029 và D001). Tệp mẫu: `docs/tv3/v2/fixtures/fx4_import.csv`. |
| 3:00 – 3:45 | TV2 | Mục **Danh sách theo dõi**: nhập "Tên danh sách mới", bấm **Tạo danh sách**; ở "Sàn" chọn XSTC, "Mã tài sản" chọn MSA, bấm **Thêm mã**. Mục **Bộ lọc mã**: chọn "Sàn" XSTC, bấm **Áp dụng bộ lọc**. | "Đã tạo danh sách". Bảng "Giá theo danh sách" có MSA, ngày 2026-10-23, giá 66.610 VND. Bảng dưới tiêu đề "Kết quả" chỉ có mã thuộc sàn XSTC. | [demo-flow-v2 kỳ vọng](../../tv2/demo-flow-v2-ky-vong.md), mục E7. Danh sách ca Playwright v2: [playwright-list-v2-2026-12-09.txt](playwright-list-v2-2026-12-09.txt). |
| 3:45 – 5:00 | TV3 | Mục **So sánh chỉ số**: chọn danh mục "Danh mục so sánh chỉ số mẫu 2026". Ở "Chỉ số tham chiếu", chọn **VN-Index · VND**; ở "Kỳ", chọn **1 tháng**; ở "Ngày chốt tùy chọn", chọn 2026-10-23 và bấm **Áp dụng ngày chốt**. Sang mục **Rủi ro**, chọn danh mục "Danh mục VN mẫu 2026", "Kỳ tính" **Tất cả**, bấm **Áp dụng ngày chốt**. | So sánh: trạng thái "ok", 22 cặp quan sát mỗi chỉ số (từ 20 trở lên). Có biểu đồ "Hai chuỗi trên cùng trục thời gian". Rủi ro (danh mục VN mẫu 2026, phiên chốt 2026-10-23): có nhãn "Dữ liệu mô phỏng"; Volatility, Sharpe và MDD hiện "—" với lý do "Chưa đủ 20 quan sát hợp lệ" (9 quan sát). Đây là hành vi đúng. | [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 4.9 và 4.10; [demo-flow-v2 kỳ vọng](../../tv2/demo-flow-v2-ky-vong.md), mục E4. |
| 5:00 – 6:00 | TV1 | Mục **Cảnh báo**: ở "Tạo quy tắc", chọn "Loại" là "Biến động giá", "Ngưỡng" là 5, "Tài sản" là MSA · XSTC; đánh dấu "Trong ứng dụng"; bấm **Lưu**. Bấm nút chuông "Thông báo" ở thanh trên. | Quy tắc mới hiện trong danh sách, đang bật; ngưỡng hiển thị 5.00 (như hai quy tắc seed). Lịch sử quy tắc hiện "Chưa có sự kiện", vì biến động lớn nhất của MSA là 1,36%, dưới ngưỡng 5%. | [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 4.11. |
| 6:00 – 7:15 | TV2 | Mục **Nhóm giấy**: ở "Tham gia nhóm", nhập "Mã tham gia" của nhóm seed (mục 4.12 của hướng dẫn) và bấm **Tham gia**. Sau mỗi lần tải lại trang, bấm **Tham gia** lại trước khi vào Lệnh giấy. Mục **Lệnh giấy**: chọn "Tài sản", "Loại lệnh" là Mua, nhập "Số lượng", bấm **Đặt lệnh giấy**, rồi bấm **Cập nhật trạng thái**. **Nêu giới hạn 2** ngay khi đặt lệnh (xem mục 3). | Tiêu đề nhóm có "· Mô phỏng". Lệnh vào danh sách "Lệnh đã đặt" với trạng thái "Chờ khớp". Lệnh được khớp khi worker `match-paper-orders` chạy, không tức thời. | Phạm vi T31: [dot4-t31.md](../../tv2/qa/dot4-t31.md) dòng 56. Giới hạn 2 trong [bao-cao-bao-ve.md](bao-cao-bao-ve.md) mục 6. |
| 7:15 – 8:00 | TV3 | Trong mục **Nhóm giấy**, đọc bảng **Bảng xếp hạng**: cột "Hạng", "Tên", "TWR", "MDD", "Giao dịch". **Nêu giới hạn 4**: NAV theo phiên của thành viên chưa đưa vào bảng, chờ Chủ dự án quyết định công khai. | Bảng đúng các cột nêu trên, không có cột NAV theo phiên. Bỏ trống "Ngày chốt bảng xếp hạng" để chốt theo phiên mới nhất. | [srs-v2.md](../t22/srs-v2.md) dòng 23; [so-lieu-bao-ve.md](so-lieu-bao-ve.md) S47. |
| 8:00 – 9:15 | TV1 | Mục **Báo cáo**: ở "Kỳ báo cáo" chọn **Tùy chọn**, "Ngày bắt đầu" 2026-10-01, "Ngày kết thúc" 2026-10-15, bỏ chọn "Kèm tóm tắt AI", "Định dạng" **XLSX**, bấm **Tạo báo cáo**. **Nêu giới hạn 3**: đường sản phẩm `app.worker --once` đo 23,4 giây, vượt ngưỡng 20 giây; số 14 giây là của harness. Vòng worker trong compose dựng báo cáo mỗi 300 giây, nên để không chờ, chạy ngay lệnh `build-reports` bằng tay (hướng dẫn mục 4.13). Khi chuyển sang "Hoàn tất", bấm **Tải tệp**. | Báo cáo mới trong "Báo cáo đã tạo", tiêu đề "2026-10-01 — 2026-10-15 · XLSX". Trạng thái: "Đang chờ", "Đang tạo", "Hoàn tất". Nếu thấy "Đang chờ hạn mức", chờ rồi thử lại. | [qd9-chot-v2.md](../../tv3/v2/nghiem-thu/qd9-chot-v2.md) (bảng đo và dòng 88); [so-lieu-bao-ve.md](so-lieu-bao-ve.md) mục C (S26 đến S30). |
| 9:15 – 10:30 | TV1 | Mục **Hồ sơ rủi ro**: ở phần "Quyền riêng tư", mục "Trợ lý AI", chọn **Bật trợ lý AI**, bấm **Lưu lựa chọn**. Mục **Danh mục**: chọn "Danh mục VN mẫu 2026", đặt **Ngày chốt** 2026-10-23, bấm **Áp dụng**; trong khối **Tóm tắt AI**, bấm **Tạo tóm tắt**. **Nêu giới hạn 1**: model thật đang tắt, tóm tắt do provider stub tạo; chốt chặn guard bỏ lọt 32 trên 100 khuyến nghị của bộ giữ riêng. | Dòng "Máy chủ xác nhận đã lưu: trợ lý AI đang bật." Tóm tắt có đoạn miễn trừ: "không phải khuyến nghị hay tư vấn đầu tư". Hai nút phản hồi là biểu tượng 👍 và 👎, không có chữ. | [dot5-guard-intent.md](../../tv2/qa/dot5-guard-intent.md) mục V2.4 và V2.5; [srs-v2.md](../t22/srs-v2.md) dòng 12 (model thật tắt). |
| 10:30 – 11:15 | TV3 | Mục **Quản trị** (tài khoản quản trị). Khối "Thao tác đồng bộ". **Chỉ bấm** **Đồng bộ giá** nếu biết chưa cấu hình khóa nguồn giá. **Nêu giới hạn 5**: lớp WSL của `backup.ps1` và demo trên Windows PowerShell 5.1 chưa chạy thật; không chạy sao lưu trong buổi trình bày. | Thông báo "Chưa cấu hình nhà cung cấp giá. Liên hệ quản trị hệ thống." là hành vi đúng khi chưa cấu hình nguồn giá (mã lỗi không hiện trên màn hình). | [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) mục 4.15 và mục 7; [trien-khai.md](../../tv2/trien-khai.md) dòng 256-257; [so-lieu-bao-ve.md](so-lieu-bao-ve.md) S55, S56. |
| 11:15 – 12:45 | TV2 | Trình bày bằng chứng và phần không demo được trên màn hình. **Nêu giới hạn 6**: chấm tay FX-8 chưa có người nhận, cột TV1 và TV3 để trống. Trình bày số QĐ-9 và ranh giới pháp lý (mục 8 của báo cáo) bằng slide 7 (QĐ-9) và slide 12 đến 13 (pháp lý) của `slide-bao-ve.pptx`. | Hội đồng nghe đủ sáu giới hạn. Mọi số trình bày đều có mã S-ID trong so-lieu. | [bao-cao-bao-ve.md](bao-cao-bao-ve.md) mục 6 và 8; [so-lieu-bao-ve.md](so-lieu-bao-ve.md) S52. |
| 12:45 – 15:00 | TV1 | Kết luận: nhắc ba điều cần nói rõ (slide 2) và các quyết định cần Chủ dự án (slide 14). Hỏi đáp ngắn. | Không có số liệu mới ngoài [so-lieu-bao-ve.md](so-lieu-bao-ve.md). Câu hỏi chưa có nguồn: ghi nhận, không đoán. | [bao-cao-bao-ve.md](bao-cao-bao-ve.md) mục 1 và 10. |

**Ghi chú:** mục nào trong [huong-dan-su-dung-v2.md](huong-dan-su-dung-v2.md) ghi "Chưa chạy" thì chưa kiểm trên stack thật. Khi số trên màn hình khác với kỳ vọng, ưu tiên số trên màn hình và ghi lại trong biên bản diễn tập.

## 3. Sáu giới hạn và nơi nêu

| Số | Giới hạn (nguyên nghĩa theo báo cáo mục 6) | Nêu ở dòng |
|---|---|---|
| 1 | Guard AI còn bỏ lọt khuyến nghị; model AI thật đang tắt. | 9:15 – 10:30 |
| 2 | T31 chỉ hỗ trợ phiên thường XSTC, cổ phiếu và ETF, khớp theo giá đóng cửa. | 6:00 – 7:15 |
| 3 | Báo cáo đo 14 đến 23 giây; đường sản phẩm đã vượt ngưỡng 20 giây. | 8:00 – 9:15 |
| 4 | NAV theo phiên của thành viên trong bảng xếp hạng chờ Chủ dự án duyệt công khai. | 7:15 – 8:00 |
| 5 | `backup.ps1` theo đường WSL và demo trên Windows PowerShell 5.1 chưa được chạy thật. | 10:30 – 11:15 |
| 6 | Chấm tay FX-8 chưa có người nhận. | 11:15 – 12:45 |

## 4. Lưu ý khi trình bày

- **Chế độ "Tất cả hoặc không gì" (FX-4):** không nằm trong kịch bản chính. Đã kiểm trên gói 98d72a8 (hướng dẫn mục 4.7): lô có dòng lỗi không ghi dòng nào, `created` 0, `rows_ok` 25. Nếu được hỏi, trả lời theo số này.
- **Phần "Dữ liệu còn thiếu" của tóm tắt AI:** đã sửa theo PR #93 và kiểm trên gói 98d72a8 (hướng dẫn mục 4.14). Bản live cũ trên head `da521b3` là thời điểm khác; nếu được hỏi, nói rõ điều đó.
- **Ngoài sáu giới hạn, hướng dẫn mục 7 còn ghi:** lệnh giấy chưa kiểm bước giá và biên độ giá; ô "Tìm mã nhanh" và nút "Tài khoản" chưa có chức năng; `demo-flow-v2.ps1` chưa chạy trọn trên Windows PowerShell 5.1. Đây không nằm trong sáu giới hạn của báo cáo. Chỉ trả lời khi được hỏi.

## 5. Biên bản diễn tập

**Trạng thái: Chờ diễn tập.** Người thật điền các ô trống sau buổi diễn tập. Không tự điền kết quả.

| Mục | Nội dung |
|---|---|
| Phiên bản gói (tên gói hoặc SHA) | |
| Ngày diễn tập | |
| Trình duyệt và môi trường (không ghi đường dẫn cá nhân) | |
| Người tham gia: TV1 | |
| Người tham gia: TV2 | |
| Người tham gia: TV3 | |
| Người quan sát (nếu có) | |

**Kết quả từng bước**

| Dòng kịch bản | Thời gian thực tế | Vai thực hiện | Kết quả (Đạt / Lệch / Chưa làm) | Ghi chú (kể cả số trên màn hình khác kỳ vọng) |
|---|---|---|---|---|
| 0:00 – 0:40 | | | | |
| 0:40 – 1:40 | | | | |
| 1:40 – 3:00 | | | | |
| 3:00 – 3:45 | | | | |
| 3:45 – 5:00 | | | | |
| 5:00 – 6:00 | | | | |
| 6:00 – 7:15 | | | | |
| 7:15 – 8:00 | | | | |
| 8:00 – 9:15 | | | | |
| 9:15 – 10:30 | | | | |
| 10:30 – 11:15 | | | | |
| 11:15 – 12:45 | | | | |
| 12:45 – 15:00 | | | | |

**Kết luận diễn tập:** ______________________________

**Các giới hạn được nêu đúng lúc (đánh dấu từng số):** 1 [ ]  2 [ ]  3 [ ]  4 [ ]  5 [ ]  6 [ ]

**Việc cần sửa sau diễn tập:** ______________________________
