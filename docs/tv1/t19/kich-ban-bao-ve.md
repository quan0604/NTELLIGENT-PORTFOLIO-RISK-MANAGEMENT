# T19 · Kịch bản bảo vệ 12 phút

**Tổng thời lượng** 12:00 (bao gồm chuyển màn hình). **Ứng viên** `<chờ gói cuối>` (tên ZIP, commit 40 ký tự, SHA-256,
ngày trong `VERSION`). **Số liệu và ảnh** dùng trong buổi bảo vệ phải lấy từ đúng gói này; ô nào chưa có ghi
`<chờ gói cuối>` hoặc `<chờ T18/T21>`. Kịch bản dựng gói theo [README, mục 2](../../../README.md) và
[hướng dẫn sử dụng](../huong-dan-su-dung.md).

## 1. Chuẩn bị trước giờ bảo vệ

| Việc | Cách làm | Dấu hiệu đạt |
|---|---|---|
| Stack demo | `docker compose -p iprm-bv -f deploy/compose.yaml up -d --build`, seed một lần bằng `demo-seed`, chờ 5/5 dịch vụ healthy | `https://localhost:<cổng>` mở được trang đăng nhập |
| Tài khoản | Một người dùng thử, một quản trị viên thử, mật khẩu sinh tự động, không hiện trên màn hình | Đăng nhập được cả hai vai trò |
| Dữ liệu luồng chính | Nạp 1.000,00 USD ngày 13/10/2026; mua 5 AAPL giá 100,00 USD, phí 2,00 USD ngày 14/10/2026; kho giá mẫu tới 19/10/2026 | Tiền mặt 498,00 USD; 5 cổ phần; giá vốn 100,40 USD/cổ phần |
| Dữ liệu rủi ro | Một danh mục có đủ ≥ 20 quan sát và một danh mục lịch sử ngắn; ghi rõ kỳ và `as_of` dùng khi trình bày: `<chờ T18/T21>` | Mở được Risk và đổi kỳ/ngày chốt không lỗi |
| Tab dự phòng | Tab Dashboard chốt 19/10, tab Risk đủ mẫu, tab Risk thiếu giá, tab Admin | Mỗi tab đã tải xong trước khi vào phòng |
| Ảnh dự phòng | Ảnh đã che từ gói cuối, đặt sẵn trong thư mục trình chiếu | Mở được offline nếu mạng/Docker lỗi |
| Bấm giờ | Điện thoại hoặc đồng hồ đếm, mốc 0:45 · 2:30 · 4:50 · 7:40 · 10:40 | Người bấm giờ báo hiệu khi lệch > 20 giây |

## 2. Thứ tự trình bày

| Mốc | Người | Thao tác trên màn hình | Nội dung nói (ý chính) | Bằng chứng |
|---|---|---|---|---|
| 0:00–0:45 | TV1 | Slide 1 | Chào hội đồng, tên đề tài, phạm vi: danh mục USD, cổ phiếu Mỹ/ETF/ETF vàng, giá đóng cửa XNYS; nêu phiên bản đang bảo vệ trong `VERSION`. | `<chờ gói cuối>` (B01) |
| 0:45–2:30 | TV1 | Đăng nhập → tạo danh mục → nạp tiền → mua AAPL → xem lịch sử và nắm giữ | Luồng cốt lõi của nhà đầu tư: ghi đúng giao dịch đã thực hiện, không sửa lịch sử. Nêu số tiền mặt 498,00 USD, 5 cổ phần, giá vốn 100,40 USD/cổ phần và nhấn mạnh đây là số lấy từ gói đang bảo vệ. | `<chờ gói cuối>` (B02); ảnh nắm giữ |
| 2:30–4:50 | TV1 | Dashboard (chốt 19/10, kỳ **Tất cả**) → Risk của danh mục ngắn → Risk đủ mẫu | Dashboard: `as_of`, NAV, TWR, phân bổ theo mã. Risk: ba thẻ chỉ số, tập trung vốn, heatmap; giải thích vì sao danh mục 5 phiên hiện “—” kèm “Chưa đủ 20 quan sát hợp lệ.”, rồi chuyển sang danh mục đủ mẫu để thấy heatmap có giá trị, ô chưa xác định hiện **—** kèm “Thiếu mẫu”, ngành `unclassified` hiện **Chưa phân loại**. Nêu giới hạn 20 mã khi quá 20 mã. | `<chờ gói cuối>` (B02), đối chiếu `<chờ T18/T21>` (B03) |
| 4:50–7:40 | TV2 | Slide kiến trúc → ERD → Activity ghi giao dịch → `/admin` | Chỉ luồng React → Nginx HTTPS → FastAPI → PostgreSQL và engine thuần. Giải thích sổ chỉ thêm + phát lại + khóa gửi lại; quyền sở hữu trả 404 thay vì 403; CSRF cho yêu cầu ghi; admin chỉ thấy tài khoản/nhật ký/trạng thái, không thấy dữ liệu tài chính. | H-01, H-03, H-10; `<chờ gói cuối>` (B05) |
| 7:40–10:40 | TV3 | Fixture MDD → bảng đối chiếu engine·API·UI | Tính MDD từ chuỗi TWR: đỉnh 100 → 120 → 120, đáy 90 ⇒ `(120 − 90) / 120 = 25,00%`. Nêu cùng một `as_of` và kỳ, engine, API và UI cho cùng số; nhắc lại các trạng thái đặc biệt (thiếu giá, lịch sử ngắn, NAV 0) và cách ghi nhận khi nguồn giá lỗi. | `<chờ T18/T21>` (B03, B04) |
| 10:40–11:40 | Cả nhóm | Slide 11–12 | Kết quả đã chứng minh: 82/82 frontend, 14/14 Playwright trên hai lượt volume mới, tiêu chí 13 a–f. Giới hạn: dữ liệu mô phỏng, một tiền tệ, engine cần ≥ 20 quan sát. Hướng phát triển: đa tiền tệ, nguồn giá thật, báo cáo rủi ro theo thời gian. | `<chờ gói cuối>` (B02), `<chờ T18/T21>` (B04) |
| 11:40–12:00 | TV1 | Slide 12 | Cảm ơn, mời câu hỏi; giữ nguyên màn hình Dashboard để hội đồng đối chiếu. | — |

**Phân bổ thời gian theo người:** TV1 4:05 · TV2 2:50 · TV3 3:00 · chung 1:20 · đệm 0:45.

## 3. Lời thoại mẫu (rút gọn)

- **Mở đầu.** “Đề tài xây dựng công cụ theo dõi danh mục cá nhân: ghi lại giao dịch đã thực hiện, tính hiệu suất theo
  phương pháp TWR và chỉ ra mức rủi ro của danh mục. Bản đang trình bày là gói `<chờ gói cuối>`, commit `<chờ gói cuối>`.”
- **Khi số liệu Risk là “—”.** “Danh mục mới có 4 lợi suất, dưới ngưỡng 20 quan sát của hợp đồng, nên Volatility và
  Sharpe để trống kèm lý do; MDD vẫn tính được vì chỉ cần chuỗi chỉ số TWR. Đây là hành vi theo hợp đồng, không phải lỗi.”
- **Khi hội đồng hỏi vì sao 404 thay vì 403.** “Để không tiết lộ sự tồn tại của danh mục thuộc người khác; API kiểm
  phiên trước, rồi quyền sở hữu, rồi tham số, nên danh mục lạ luôn trả 404 trước 422.”
- **Khi hỏi về dữ liệu mô phỏng.** “Toàn bộ giá trong bản demo là dữ liệu mô phỏng có cột `is_simulated` và nhãn
  **Dữ liệu mô phỏng** trên giao diện; không dùng cho quyết định đầu tư thật.”

## 4. Phương án dự phòng

| Sự cố | Xử lý trong 10 giây | Ghi chú |
|---|---|---|
| Stack không lên | Chuyển sang ảnh đã chuẩn bị, nói rõ “ảnh chụp từ gói `<chờ gói cuối>`”; không sửa cấu hình trước hội đồng | Đã có tab dự phòng |
| Mạng/Docker chậm | Giữ tab Dashboard đã tải; tiếp tục phần kiến trúc bằng slide, quay lại demo ở phần TV3 | Không bấm tải lại toàn bộ |
| Quên mật khẩu tài khoản thử | Dùng tài khoản dự phòng đã đăng nhập sẵn ở tab khác | Không đọc mật khẩu thành tiếng |
| Hết giờ | Bỏ phần demo Admin (2:50 ở mốc TV2), giữ phần đối chiếu MDD | Ưu tiên: luồng chính → rủi ro → đối chiếu |
| Câu hỏi ngoài phạm vi | Ghi lại, hẹn trả lời sau; không suy đoán số liệu | Ghi vào biên bản |

## 5. Câu hỏi thường gặp và ý trả lời

| Câu hỏi | Ý trả lời |
|---|---|
| Vì sao chọn TWR thay vì lợi suất đơn giản? | TWR loại ảnh hưởng của nạp/rút, đo đúng hiệu quả quản lý; phù hợp so sánh nhiều kỳ và nhiều danh mục. |
| Sharpe 5,16 có thực tế không? | Con số thuộc bộ ví dụ hợp đồng với chuỗi lợi suất ±1%/±0,5%; mục tiêu là kiểm đúng công thức và cách làm tròn, không phải dự báo thị trường. |
| Vì sao giới hạn 20 mã cho heatmap? | Ma trận N×N tăng bậc hai; 20 mã là ngưỡng đọc được trên màn hình và đủ cho báo cáo; vẫn hiện `symbols_total` để biết tổng. |
| Thiếu giá xử lý thế nào? | Loại lợi suất của phiên thiếu, ghi cặp mã·phiên vào danh sách, đặt chỉ số liên quan thành `null` kèm lý do; không nội suy. |
| NAV bằng 0 thì sao? | Không có mẫu số hợp lệ: hai bảng tỷ trọng rỗng, thông báo “NAV bằng 0 tại ngày chốt”, MDD và tương quan `no_data`. |
| Bảo vệ dữ liệu người dùng thế nào? | Băm Argon2id, phiên lưu SHA-256, cookie HttpOnly/SameSite=Lax, CSRF cho ghi, kiểm quyền sở hữu ở mọi endpoint danh mục, admin tách dữ liệu tài chính. |
| Kiểm thử có tái lập được không? | Có: `npm ci` + build + 82 test; 14 ca Playwright trên stack HTTPS riêng, volume mới, kèm lệnh trong hướng dẫn. |
| Vì sao một số ô để “—” thay vì 0? | 0 là một giá trị hợp lệ; “—” biểu thị chưa xác định và luôn kèm lý do để tránh hiểu nhầm. |

## 6. Biên bản diễn tập

| Lần | Ngày/giờ | Phiên bản gói | TV1 | TV2 | TV3 | Tổng | Sai lệch và cách sửa |
|---|---|---|---|---|---|---|---|
| 1 | `<chờ gói cuối>` | `<chờ gói cuối>` | | | | | |
| 2 | `<chờ gói cuối>` | `<chờ gói cuối>` | | | | | |
| Chính thức | `<chờ gói cuối>` | `<chờ gói cuối>` | | | | | |

**Sau diễn tập, phải đạt:** tổng ≤ 12:00; mỗi mốc lệch ≤ 20 giây; không đọc mật khẩu/cookie; ảnh trên slide trùng
phiên bản gói; mọi ô `<chờ gói cuối>` và `<chờ T18/T21>` đã được thay hoặc có lý do giữ lại.
