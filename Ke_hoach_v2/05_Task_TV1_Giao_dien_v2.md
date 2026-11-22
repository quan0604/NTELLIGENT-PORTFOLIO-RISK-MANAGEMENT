# TV1 · Giao diện, luồng người dùng, kiểm thử trình duyệt, hồ sơ v2

**Người kiểm tra các task của TV1:** TV3.
**Việc kiểm chéo TV1 đảm nhận:** kiểm các task của TV2 (T23, T26, T29, T32, T35, T38).

**Tài liệu cần đọc:**
- Tài liệu chung: [00](00_Tong_quan_v2.md), [01 mục 6](01_Kien_truc_va_du_lieu_v2.md), [03](03_Hop_dong_API_v2.md), [04 mục 7](04_Tro_ly_AI.md).
- Đặc tả nghiệp vụ: [02](02_Dac_ta_nghiep_vu_v2.md).

**Quy ước giao diện chung cho mọi task:**
- Mọi số tiền ghi kèm loại tiền.
  - VND: không có số lẻ, phân cách nghìn bằng dấu chấm.
  - USD: 2 chữ số thập phân.
- Mọi số liệu phân tích ghi `as_of`.
- Giá trị không xác định hiện "—" kèm lý do.
- Có nhãn "Dữ liệu mô phỏng" khi API trả `is_simulated=true`. Nhãn này phải theo dữ liệu API trả về, không theo chế độ build (bài học F4).

## T22

### Đặc tả luồng người dùng và wireframe v2

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | [T23](06_Task_TV2_Backend_v2.md#t23), [T24](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t24) |
| Người kiểm tra | TV3 |

**Đầu vào.** Phạm vi E1–E9, khung hợp đồng API v2, đặc tả nghiệp vụ v2, UI v1.0.

**Công việc**
- **SRS v2:** viết use case cho các luồng:
  - tạo danh mục VND hoặc USD;
  - nhập sao kê;
  - xem so sánh với chỉ số tham chiếu;
  - danh sách theo dõi và bộ lọc;
  - đặt cảnh báo và xem thông báo;
  - tham gia lớp giao dịch giấy, đặt lệnh, xem xếp hạng;
  - tạo và tải báo cáo;
  - bật trợ lý AI, tạo tóm tắt, xem tin.
- **Wireframe:** vẽ mọi màn hình mới và mọi màn hình sửa (Dashboard đa tiền tệ, chi tiết danh mục có cột sàn và tiền). Ghi rõ:
  - trạng thái đang tải, rỗng, lỗi, thiếu dữ liệu;
  - hạn mức AI;
  - vị trí câu miễn trừ.
- **Ma trận trường:** đối chiếu từng trường trên wireframe với trường trong hợp đồng API v2.

**Đầu ra.** SRS v2, wireframe, ma trận trường trên UI ↔ API.

**Cách kiểm tra.**
- TV3 kiểm mỗi số liệu trên wireframe có nguồn trong đặc tả và hợp đồng.
- TV3 kiểm câu miễn trừ AI có ở mọi chỗ cần có.

## T27

### Giao diện đa thị trường và đa tiền tệ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T25](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t25), [T26](06_Task_TV2_Backend_v2.md#t26) |
| Người kiểm tra | TV3 |

**Đầu vào.** API v2 của danh mục, giao dịch, nắm giữ, định giá. Fixture FX-1, FX-2, FX-3.

**Công việc**
- **Tạo danh mục:** cho chọn tiền cơ sở.
- **Form giao dịch:**
  - chọn sàn, rồi chọn mã (lọc theo sàn);
  - hiện phí và thuế dự kiến theo biểu phí;
  - thêm loại giao dịch `stock_dividend` và `fx_exchange`;
  - cảnh báo khi đặt sai lô (chỉ cảnh báo, không chặn với sổ thật).
- **Bảng nắm giữ:** thêm cột sàn, tiền, tỷ giá, giá trị quy đổi, lãi do giá, lãi do tỷ giá. Tiền mặt hiển thị theo từng loại tiền.
- **Dashboard:** thêm phân bổ theo sàn và theo tiền. Khi có `missing_fx`, hiện trạng thái kèm danh sách cặp tiền và ngày bị thiếu.
- **Hồi quy:** danh mục USD v1 phải hiển thị đúng như v1.0.

**Đầu ra.** Các màn hình đa thị trường và đa tiền tệ, nối với API thật.

**Cách kiểm tra.**
- TV3 đối chiếu FX-1 và FX-3 trên UI: tiền mặt, giá vốn, lãi đã thực hiện, lãi do giá, lãi do tỷ giá, NAV quy đổi.
- TV3 chạy lại ca demo v1 để kiểm hồi quy.

## T30

### Nhập sao kê, danh sách theo dõi, bộ lọc, so sánh với chỉ số

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T28](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t28), [T29](06_Task_TV2_Backend_v2.md#t29) |
| Người kiểm tra | TV3 |

**Đầu vào.** API nhập sao kê, chỉ số tham chiếu, danh sách theo dõi, bộ lọc. Fixture FX-4, FX-5.

**Công việc**
- **Luồng nhập sao kê:**
  1. Chọn mẫu ánh xạ và tải tệp lên.
  2. Xem trước: bảng dòng hợp lệ và bảng dòng lỗi (số dòng, trường, lý do).
  3. Chọn chế độ ghi.
  4. Xác nhận, xem kết quả.
  5. Xem lịch sử các lần nhập.
- **Danh sách theo dõi:** tạo, sửa, xoá danh sách; thêm và bỏ mã; xem bảng giá có `as_of`.
- **Bộ lọc mã:** lọc theo sàn, loại tài sản, ngành, khoảng giá, mức thay đổi; có phân trang. **Không** có cột điểm hay khuyến nghị.
- **Dashboard so với chỉ số:**
  - Biểu đồ chồng chỉ số danh mục và chỉ số tham chiếu.
  - Các thẻ beta, alpha, TE, IR, lợi suất vượt.
  - Ghi chú quy đổi tiền khi có.

**Đầu ra.** Các màn hình nhập sao kê, theo dõi, bộ lọc, so sánh với chỉ số.

**Cách kiểm tra.**
- TV3 nhập tệp FX-4: 25 dòng hợp lệ, 5 dòng lỗi đúng lý do. Nhập lại tạo 0 dòng mới.
- TV3 đối chiếu FX-5 trên UI: β = 1,20; ca chỉ số phẳng và ca dưới 20 cặp hiện đúng lý do.

## T33

### Giao dịch giấy, bảng xếp hạng, cảnh báo, thông báo

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T31](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t31), [T32](06_Task_TV2_Backend_v2.md#t32) |
| Người kiểm tra | TV3 |

**Đầu vào.** API giao dịch giấy, cảnh báo, thông báo. Fixture FX-6, FX-7.

**Công việc**
- **Nhóm giao dịch giấy:**
  - Tạo nhóm và nhận mã tham gia. Tham gia bằng mã.
  - Danh mục giấy có nhãn "Mô phỏng", tách khỏi danh mục thật.
- **Đặt lệnh giấy:**
  - Khi đặt lệnh, hiện kiểm tra lô, phí và thuế dự kiến, phiên sẽ khớp.
  - Danh sách lệnh hiện trạng thái `pending`, `filled`, `rejected`, kèm lý do.
- **Bảng xếp hạng:** gồm hạng, tên hiển thị, TWR, MDD, số giao dịch. **Không** hiện nắm giữ của người khác.
- **Cảnh báo:**
  - Trang quản lý quy tắc: tạo, sửa, bật/tắt, chọn kênh nhận.
  - Lịch sử kích hoạt.
- **Thông báo:** chuông thông báo có số chưa đọc; danh sách thông báo; đánh dấu đã đọc.

**Đầu ra.** Các màn hình giao dịch giấy và cảnh báo, nối với API thật.

**Cách kiểm tra.**
- TV3 chạy lớp học FX-6 bằng 3 tài khoản: giá khớp, TWR và thứ hạng khớp đáp án.
- Người ngoài nhóm không xem được bảng xếp hạng.
- TV3 chạy FX-7 (bằng, dưới, trên ngưỡng và ca lặp lại) bằng `admin/alerts/evaluate`; thông báo hiện đúng.

## T36

### Báo cáo định kỳ và trợ lý AI

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T34](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t34), [T35](06_Task_TV2_Backend_v2.md#t35) |
| Người kiểm tra | TV3 |

**Đầu vào.** API báo cáo, API trợ lý. Thiết kế UI ở [04 mục 7](04_Tro_ly_AI.md). Fixture FX-8.

**Công việc**
- **Báo cáo:**
  - Trang tạo báo cáo: chọn kỳ, định dạng, có hoặc không kèm tóm tắt AI.
  - Danh sách báo cáo và trạng thái; tải tệp; hiện SHA-256 của tệp.
- **Bật trợ lý AI:** công tắc ở trang Hồ sơ, kèm giải thích dữ liệu gửi đi. Mặc định tắt.
- **Thẻ "Tóm tắt AI" trên Dashboard:**
  - Hiện tiêu đề và các câu tóm tắt.
  - Mỗi câu xem được dữ kiện đã dẫn.
  - Có mục dữ liệu còn thiếu, câu miễn trừ cố định, bộ đếm lượt còn lại, nút 👍/👎.
- **Tab "Tin tức":** tóm tắt tin, nguồn, link, nhãn mô phỏng.
- **Trạng thái lỗi:** 429, 503, 422, chưa bật trợ lý.

**Đầu ra.** Các màn hình báo cáo và trợ lý AI.

**Cách kiểm tra.**
- TV3 tạo báo cáo tháng cho FX-3: mọi ô số khớp API.
- Ở chế độ stub, UI hiện đúng tóm tắt FX-8. Câu miễn trừ luôn có mặt. Mỗi câu dẫn đúng dữ kiện.
- Các trạng thái lỗi hiển thị trung tính.

## T37

### Kiểm thử trình duyệt v2, hướng dẫn sử dụng, hồ sơ bảo vệ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T38](06_Task_TV2_Backend_v2.md#t38), [T39](07_Task_TV3_Du_lieu_Thuat_toan_v2.md#t39) |
| Người kiểm tra | TV3 |

**Đầu vào.** Gói ứng viên v2.0, bộ fixture, kết quả đối chiếu của T39.

**Công việc**
- **Playwright v2:** giữ đủ 14 ca của v1. Thêm ít nhất 16 ca:
  - danh mục VND;
  - danh mục nhiều tiền;
  - nhập sao kê;
  - danh sách theo dõi;
  - bộ lọc;
  - so sánh với chỉ số;
  - giao dịch giấy, gồm 2 ca;
  - xếp hạng;
  - cảnh báo;
  - thông báo;
  - báo cáo;
  - bật trợ lý AI;
  - tóm tắt AI ở chế độ stub;
  - tin tức;
  - quyền truy cập nhóm.
- **Che bí mật:** sửa script che trước khi chạy. Phải che cả cookie dạng mảng JSON (bài học QAC2-F1) và khoá `sk-ant-…`.
- **Hướng dẫn sử dụng v2:** dùng dữ liệu mẫu tái hiện được, ảnh chụp từ gói ứng viên.
- **Hồ sơ bảo vệ:** báo cáo, slide, kịch bản demo v2 (khoảng 15 phút), có một phần "Kế hoạch thương mại hoá" và "Giới hạn pháp lý của trợ lý AI".

**Đầu ra.** Báo cáo Playwright v2, hướng dẫn sử dụng v2, hồ sơ bảo vệ đã diễn tập.

**Cách kiểm tra.**
- TV3 chạy lại toàn bộ ca trên gói ứng viên.
- Làm theo hướng dẫn từng bước.
- Rà mọi số liệu trong slide với T39.
- Cả nhóm diễn tập trên đúng gói nộp.
