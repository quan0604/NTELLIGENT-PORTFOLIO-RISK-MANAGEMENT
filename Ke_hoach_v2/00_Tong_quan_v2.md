# Kế hoạch triển khai IPRM v2 · Tổng quan

**Nền xuất phát:** tag `v1.0` (commit `5320257`), `main` ở `d2926da`. Bản v1.0 đã xong 21/21 task. Phạm vi v1.0: thị trường Mỹ (XNYS), tiền USD, cổ phiếu, ETF và tiền mặt.

**Thời lượng v2:** 12 tuần, chia 6 đợt, mỗi đợt 2 tuần. Nhóm vẫn 3 thành viên, giữ cách làm DO / IMPLEMENT / QA chéo đã dùng ở v1.

## 1. Mục tiêu

IPRM v2 biến công cụ theo dõi danh mục cho thị trường Mỹ thành một web app phục vụ **nhà đầu tư cá nhân Việt Nam** và **lớp học, câu lạc bộ đầu tư**:

1. Theo dõi danh mục nhiều sàn (Mỹ và Việt Nam) và nhiều tiền tệ (USD, VND).
2. Nhập giao dịch nhanh từ sao kê. So hiệu suất với chỉ số thị trường.
3. Luyện đầu tư bằng **giao dịch giấy**, có bảng xếp hạng.
4. Nhận cảnh báo và báo cáo định kỳ.
5. Đọc nhanh tình trạng danh mục và tin tức nhờ **trợ lý AI tóm tắt**. Trợ lý chỉ mô tả, **không khuyến nghị**.

Mục tiêu thương mại: bản v2 phải demo được như một sản phẩm, gồm luồng đăng ký đến báo cáo, dữ liệu mô phỏng đầy đủ và câu miễn trừ đúng chỗ. Phần thanh toán và triển khai đám mây thuộc v2.x, nằm ngoài 12 tuần này.

## 2. Phạm vi v2

| Mã | Hạng mục | Nội dung chính | Task chính |
|---|---|---|---|
| **E1** | Thị trường Việt Nam | Sàn HOSE/HNX/UPCoM, lịch phiên VN, lô và bước giá, phí giao dịch, thuế bán 0,1%, ngày thanh toán T+2 (chỉ hiển thị) | T24, T25, T26, T27 |
| **E2** | Đa tiền tệ | VND và USD. Tiền cơ sở theo danh mục. Bảng tỷ giá theo ngày. NAV/TWR quy đổi về tiền cơ sở. Tách lãi do giá và lãi do tỷ giá | T24, T25, T26, T27 |
| **E3** | Nhập sao kê | CSV/XLSX theo mẫu ánh xạ. Xem trước, báo dòng lỗi, ghi idempotent | T28, T29, T30 |
| **E4** | Chỉ số tham chiếu | VN-Index, VN30, S&P 500 (chuỗi mô phỏng cho demo). Beta, alpha, tracking error, information ratio | T28, T29, T30 |
| **E5** | Cảnh báo | Quy tắc theo tỷ trọng, mức sụt giảm, biến động giá, giá thiếu, đồng bộ lỗi. Gửi trong app và email; Telegram là tuỳ chọn | T31, T32, T33 |
| **E6** | Báo cáo định kỳ | Báo cáo PDF/XLSX theo tháng, quý, năm: hiệu suất, phân bổ, rủi ro, lãi lỗ đã thực hiện | T34, T35, T36 |
| **E7** | Danh sách theo dõi và bộ lọc | Danh sách mã theo dõi. Lọc mã theo sàn, ngành, loại tài sản | T29, T30 |
| **E8** | Giao dịch giấy | Danh mục mô phỏng với vốn ảo. Lệnh khớp theo giá đóng cửa phiên. Bảng xếp hạng theo nhóm (lớp học, câu lạc bộ) | T31, T32, T33 |
| **E9** | Trợ lý AI | Tóm tắt danh mục từ số liệu backend đã tính. Tóm tắt tin tức của mã đang nắm giữ. Có câu miễn trừ cố định. Không khuyến nghị | T34, T35, T36 |

**Ngoài phạm vi v2** (ghi rõ trong báo cáo):
- Đặt lệnh thật, kết nối tài khoản giao dịch có quyền ghi, giữ tiền của người dùng.
- Khuyến nghị mua hoặc bán, giá mục tiêu, chấm điểm "nên đầu tư".
- Giá realtime. Dữ liệu sàn có bản quyền dùng cho thương mại.
- Thanh toán, gói trả phí, triển khai đám mây. Các phần này chuyển sang v2.x.
- Trái phiếu, phái sinh, crypto. Các phần này chuyển sang v3.

## 3. Nguyên tắc bắt buộc

1. **Giữ đúng số liệu.** Mỗi công thức mới phải có fixture tính tay **trước** khi viết engine, và phải đối chiếu được ba tầng engine, API, UI như T18. Các quy ước của v1 giữ nguyên:
   - sổ giao dịch chỉ ghi thêm;
   - Decimal; số lượng 6 chữ số, giá 4, tiền 2; làm tròn ROUND_HALF_UP một lần ở biên API;
   - `as_of` theo quyết định L2;
   - TWR với dòng tiền cuối ngày.
2. **Tương thích ngược.** Một danh mục USD và XNYS tạo ở v1 phải cho **đúng cùng số liệu** sau khi nâng cấp. Fixture T03, T18 và `demo-flow` 67/67 là bộ hồi quy bắt buộc.
3. **Chỉ đọc và chỉ mô tả.**
   - IPRM không gửi lệnh ra ngoài.
   - Trợ lý AI chỉ nhận số liệu đã tính sẵn. Trợ lý không tự tính, không gọi công cụ có tác dụng ghi, không khuyến nghị.
4. **Dữ liệu mô phỏng cho demo và QA.** Giá VN, tỷ giá, chỉ số và tin tức dùng fixture có nhãn "mô phỏng". QA không cần khoá thật.
   - Trợ lý AI có **chế độ stub** trả JSON cố định. Lượt chạy với khoá thật là lượt riêng, chỉ chạy khi Chủ dự án cấp khoá qua biến môi trường.
5. **Bí mật.** Không đưa khoá Anthropic, khoá Telegram, SMTP, cookie, CSRF, mật khẩu hay `.env` vào repo, log, ảnh hoặc bằng chứng. Khoá API của người dùng (nếu có ở v2.x) phải được mã hoá khi lưu.
6. **Quy trình.**
   - Merge bằng **merge commit**, không squash.
   - Tracker chỉ sửa trong PR chốt riêng.
   - Đóng băng SHA khi đã giao QA.
   - Chỉ QA chéo mới được tính khi nghiệm thu: TV3 kiểm TV1, TV1 kiểm TV2, TV2 kiểm TV3.

## 4. Phân công và lịch

| Vai trò | Phụ trách v2 | Người kiểm tra |
|---|---|---|
| [TV1 · Giao diện](05_Task_TV1_Giao_dien_v2.md) | Luồng người dùng v2, các màn hình mới, trợ lý AI trên UI, Playwright, hồ sơ bảo vệ | TV3 |
| [TV2 · Backend và tích hợp](06_Task_TV2_Backend_v2.md) | Schema, migration, API, tác vụ nền, thông báo, báo cáo, dịch vụ AI, đóng gói, CI | TV1 |
| [TV3 · Dữ liệu và thuật toán](07_Task_TV3_Du_lieu_Thuat_toan_v2.md) | Đặc tả và engine (VN, đa tiền tệ, chỉ số, giao dịch giấy, cảnh báo), gói dữ kiện cho AI, đánh giá AI, đối chiếu | TV2 |

| Tuần | TV1 | TV2 | TV3 | Cổng cuối đợt |
|---|---|---|---|---|
| 1–2 | [T22](05_Task_TV1_Giao_dien_v2.md#t22) Đặc tả luồng và wireframe v2 | [T23](06_Task_TV2_Backend_v2.md#t23) Kiến trúc, schema, hợp đồng API v2 | [T24](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t24) Đặc tả nghiệp vụ v2 và fixture tính tay | **V1:** chốt phạm vi, hợp đồng, fixture |
| 3–4 | [T27](05_Task_TV1_Giao_dien_v2.md#t27) UI đa thị trường, đa tiền tệ | [T26](06_Task_TV2_Backend_v2.md#t26) Migration sàn, tiền tệ, tỷ giá; API cập nhật | [T25](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t25) Engine phí/thuế VN và quy đổi tiền tệ | **V2:** danh mục VND và USD tính đúng qua UI |
| 5–6 | [T30](05_Task_TV1_Giao_dien_v2.md#t30) UI nhập sao kê, theo dõi, so với chỉ số | [T29](06_Task_TV2_Backend_v2.md#t29) API nhập sao kê, chỉ số, theo dõi, bộ lọc | [T28](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t28) Ánh xạ sao kê và engine chỉ số tham chiếu | **V3:** nhập sao kê mẫu, beta/alpha đúng |
| 7–8 | [T33](05_Task_TV1_Giao_dien_v2.md#t33) UI giao dịch giấy, xếp hạng, cảnh báo | [T32](06_Task_TV2_Backend_v2.md#t32) Tác vụ nền, cảnh báo, thông báo, API giao dịch giấy | [T31](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t31) Quy tắc khớp lệnh giả, đánh giá cảnh báo | **V4:** lớp học mô phỏng, cảnh báo kích hoạt đúng |
| 9–10 | [T36](05_Task_TV1_Giao_dien_v2.md#t36) UI báo cáo và trợ lý AI | [T35](06_Task_TV2_Backend_v2.md#t35) Dịch vụ báo cáo và dịch vụ AI | [T34](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t34) Đặc tả báo cáo, gói dữ kiện AI, bộ đánh giá AI | **V5:** bản mở rộng cốt lõi |
| 11–12 | [T37](05_Task_TV1_Giao_dien_v2.md#t37) Playwright v2, hướng dẫn, hồ sơ bảo vệ | [T38](06_Task_TV2_Backend_v2.md#t38) Bảo mật, CI, đóng gói v2.0 | [T39](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t39) Đối chiếu v2, hiệu năng, đánh giá AI, tài liệu thuật toán | **V6:** gói nộp v2.0, tag `v2.0` |

**Thứ tự bàn giao trong mỗi đợt** (giữ như v1):
1. TV3 bàn giao đặc tả và engine.
2. TV2 nối vào API và kiểm phản hồi.
3. TV1 dựng UI trên API thật.
4. Bên kiểm chéo đối chiếu.

Trong cùng đợt, bên nhận được bắt đầu từ hợp đồng hoặc fixture, rồi kiểm lại khi có đầu ra thật.

## 5. Cổng nghiệm thu (chi tiết ở tệp 08)

| Cổng | Điều kiện đạt |
|---|---|
| V1 | Hợp đồng API v2 và schema đã duyệt. Fixture tính tay cho VN, FX, chỉ số, giao dịch giấy, cảnh báo đã có đáp án. Wireframe đã duyệt |
| V2 | Danh mục USD cũ cho số liệu y hệt v1.0. Danh mục VND có phí và thuế đúng fixture. Danh mục gồm cả mã Mỹ và mã VN quy đổi đúng tiền cơ sở và tách được lãi do giá và do tỷ giá |
| V3 | Nhập sao kê mẫu: nhập lại không tạo trùng; dòng lỗi được báo rõ. Beta/alpha/TE/IR khớp fixture. Danh sách theo dõi và bộ lọc dùng được |
| V4 | Lớp học mô phỏng 3 người: lệnh khớp đúng giá phiên, bảng xếp hạng đúng TWR. Cảnh báo kích hoạt đúng ở ba trường hợp bằng, dưới, trên ngưỡng, không gửi lặp |
| V5 | Báo cáo PDF/XLSX khớp API. Trợ lý AI: 0 câu khuyến nghị và 100% số liệu có nguồn trong bộ đánh giá; chạy được ở chế độ stub |
| V6 | Dựng sạch từ gói, kể cả `--no-cache`. `demo-flow` v2 đạt. Kiểm bảo mật v2 đạt. Playwright v2 đạt. Hồ sơ bảo vệ đã diễn tập. Tag `v2.0` |

## 6. Định nghĩa hoàn thành một task

Một task được tính là xong khi đủ các điều kiện sau:
1. Đầu ra đúng mục "Đầu ra" của phiếu, nằm trên nhánh task với SHA đã đóng băng.
2. QA chéo PASS trên đúng SHA, có biên bản và manifest bằng chứng (SHA-256).
3. DO chủ task ghi hồ sơ nghiệm thu.
4. PR vào `main` bằng merge commit, đúng thứ tự Leader trình.
5. Tracker v2 được cập nhật trong PR chốt của đợt.

## 7. Rủi ro chính và cách giảm

| Rủi ro | Ảnh hưởng | Cách giảm |
|---|---|---|
| Đa tiền tệ làm sai số liệu v1 | Mất tin cậy với bản đã nghiệm thu | Nguyên tắc 3.2. Chạy bộ hồi quy v1 trong CI ở mọi PR |
| Quy tắc thị trường VN hiểu sai (phí, thuế, lô, biên độ) | Số liệu sai | TV3 trích nguồn quy định vào đặc tả. Phí đưa vào cấu hình theo từng công ty chứng khoán, không đặt cứng |
| Bản quyền dữ liệu VN, chỉ số, tin tức | Không dùng thương mại được | Demo dùng fixture mô phỏng. Ghi rõ điều kiện cần mua dữ liệu ở v2.x |
| AI viết câu mang tính khuyến nghị hoặc bịa số | Rủi ro pháp lý, sai lệch | Hàng rào nhiều lớp ở tệp 04: dữ kiện đóng, schema có cấu trúc, bộ lọc câu, kiểm số có nguồn, bộ đánh giá |
| Chi phí gọi AI | Vượt ngân sách | Lưu kết quả theo mã băm dữ kiện, giới hạn số lượt mỗi ngày, prompt caching, chạy tóm tắt tin theo lô |
| Tác vụ nền (cảnh báo, báo cáo) gây khó QA | Kết quả không tái lập được | Đồng hồ hệ thống tiêm vào được (`core/clock.py` có sẵn), lệnh CLI chạy một lượt, không phụ thuộc giờ thật khi kiểm |
| Nhánh tiếp tục nhận commit sau khi đã giao QA | QA vô hiệu | Quy định đóng băng SHA, áp dụng từ đầu v2 |

## 8. Quyết định cần Chủ dự án chốt trước khi bắt đầu đợt 1

| Mã | Câu hỏi | Đề xuất |
|---|---|---|
| D-V2-01 | Tiền cơ sở mặc định | VND cho người dùng mới. Danh mục v1 giữ USD. Mỗi danh mục tự chọn khi tạo, không đổi sau khi đã có giao dịch |
| D-V2-02 | Kênh gửi cảnh báo trong phạm vi v2 | Trong app và email (SMTP thử nghiệm như MailHog). Telegram là tuỳ chọn nếu còn thời gian |
| D-V2-03 | Model AI và ngân sách | `claude-opus-5-5`, effort `low` cho tóm tắt, giới hạn 20 lượt mỗi người mỗi ngày. Lựa chọn model rẻ hơn (ví dụ `claude-haiku-5-5`) do Chủ dự án quyết sau khi chạy bộ đánh giá (tệp 04 mục 6) |
| D-V2-04 | Nguồn tin tức | Demo: fixture tin mô phỏng. Bản thật: chỉ dùng nguồn có điều khoản cho phép, như thông tin công bố chính thức hoặc nhà cung cấp tin có giấy phép |
| D-V2-05 | Ngày khởi động v2 | Chủ dự án cho ngày. Leader ghi lịch tuần vào tracker v2 |

## 9. Nhật ký thay đổi

| Ngày | Thay đổi | Người duyệt |
|---|---|---|
| 22/11/2026 | Bản đầu: phạm vi E1–E9, 18 task T22–T39, 6 cổng V1–V6 | Chờ Chủ dự án |
