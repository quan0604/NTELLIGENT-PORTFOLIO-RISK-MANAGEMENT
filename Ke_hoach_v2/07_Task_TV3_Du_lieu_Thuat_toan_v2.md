# TV3 · Dữ liệu, thuật toán, đối chiếu và đánh giá AI v2

**Người kiểm tra các task của TV3:** TV2.
**TV3 kiểm chéo các task của TV1:** T22, T27, T30, T33, T36, T37.

**Tài liệu cần đọc:**
- [00 Tổng quan](00_Tong_quan_v2.md)
- [02 Đặc tả nghiệp vụ](02_Dac_ta_nghiep_vu_v2.md) (chủ tài liệu: TV3)
- [04 Trợ lý AI](04_Tro_ly_AI.md), mục 2 và mục 6

**Quy ước chung:**
- Engine đặt trong `backend/app/analytics`.
- Engine là hàm thuần: không đọc DB, không gọi mạng.
- Mọi đáp án của fixture phải được tính tay trước, sau đó mới so với kết quả engine.

## T24

### Đặc tả nghiệp vụ v2 và fixture tính tay

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | [T23](06_Task_TV2_Backend_v2.md#t23) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả T03 và T21 của v1, khung tệp 02, quy định thị trường VN hiện hành.

**Công việc**
- **Hoàn thiện tệp 02:**
  - Ghi nguồn quy định cho phí, thuế, lô, bước giá, biên độ.
  - Xác minh mã MIC của HOSE, HNX, UPCoM.
  - Chốt các tham số: `calendar=union|primary`, giới hạn carry-forward tỷ giá 5 ngày, quy tắc `stock_dividend`.
- **Lập fixture:** FX-1 đến FX-7, tính tay có lời giải từng bước. Lưu tại `docs/tv3/v2/fixtures/`, kèm `answers_v2.json`.
- **Oracle v2:** mở rộng `oracle.py` của T18 để tự kiểm lại đáp án từ fixture.

**Đầu ra.** Đặc tả nghiệp vụ v2, fixture FX-1 đến FX-7 có đáp án, oracle v2.

**Cách kiểm tra.**
- TV2 tính lại độc lập ít nhất 2 ca trong mỗi fixture.
- `oracle.py` v2 thoát 0.
- Ví dụ trong hợp đồng T23 khớp fixture.

## T25

### Engine phí, thuế VN và quy đổi tiền tệ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T24](#t24) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả v2, fixture FX-0 đến FX-3, các engine v1 (`accounting`, `valuation`, `performance`, `allocation`, `risk`).

**Công việc**
- **`fees_vn`:** tính phí theo biểu phí và thuế bán. Áp `min_fee` nếu có.
- **`accounting`:**
  - Tiền mặt tách theo từng loại tiền.
  - Thêm `stock_dividend` và `fx_exchange`.
  - Giá vốn kèm tỷ giá bình quân lúc mua.
- **`fx_convert`:** quy đổi theo `as_of`, carry-forward tối đa 5 ngày, trạng thái `missing_fx`.
- **Định giá, hiệu suất, phân bổ, rủi ro:**
  - Tính theo tiền cơ sở trên lịch hợp các sàn.
  - Tách lãi do giá và lãi do tỷ giá.
  - Phân bổ theo sàn và theo tiền.
- **Tương thích ngược:** danh mục USD một sàn cho kết quả **bằng từng byte** với v1 trên fixture T03 và T18.

**Đầu ra.** Các engine đã mở rộng, unit test cho từng fixture.

**Cách kiểm tra.**
- TV2 chạy engine trên FX-1, FX-2, FX-3: chênh lệch 0 sau làm tròn.
- FX-0 không đổi.
- Thêm ít nhất 2 ca biên: thiếu tỷ giá quá 5 ngày, và tiền USD âm khi mua mã Mỹ.

## T28

### Ánh xạ sao kê và engine chỉ số tham chiếu

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T25](#t25) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả mục 3 và mục 4, fixture FX-4, FX-5.

**Công việc**
- **Mẫu ánh xạ:** gồm mẫu chuẩn IPRM và 2 mẫu mô phỏng theo định dạng sao kê phổ biến của công ty chứng khoán. Không dùng tên thương hiệu thật.
- **Chuẩn hoá và kiểm dòng:**
  - Chuẩn hoá: định dạng ngày, dấu thập phân, chữ hoa mã.
  - Kiểm từng dòng theo quy tắc ghi giao dịch.
  - Sinh khoá idempotent cho mỗi dòng.
- **`benchmark_metrics`:** beta, alpha, TE, IR và lợi suất vượt. Ghép đúng ngày của hai chuỗi. Có các trạng thái thiếu dữ liệu.
- **Chuỗi chỉ số mô phỏng:** VN-Index, VN30, S&P 500, mỗi chuỗi 2 năm. Gắn nhãn mô phỏng.

**Đầu ra.** Bộ ánh xạ, engine chỉ số tham chiếu, chuỗi chỉ số mô phỏng, unit test.

**Cách kiểm tra.**
- TV2 chạy FX-4: 25 dòng hợp lệ, 5 dòng lỗi đúng lý do.
- TV2 chạy FX-5: β = 1,20; TE và IR khớp đáp án; ca phẳng và ca dưới 20 cặp ra đúng trạng thái.

## T31

### Quy tắc khớp lệnh giấy và đánh giá cảnh báo

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T28](#t28) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả mục 5 và mục 6, fixture FX-6, FX-7.

**Công việc**
- **`paper_matching`:**
  - Chọn phiên khớp theo giờ đóng cửa và múi giờ của sàn.
  - Kiểm lô, kiểm biên độ cho lệnh giấy, kiểm tiền và số lượng.
  - Lệnh `pending` quá 3 phiên thì `rejected`.
- **Bảng xếp hạng:** TWR theo nhóm. Khi hoà, xếp theo MDD rồi theo thời điểm tham gia.
- **`alert_eval`:** đánh giá 5 loại quy tắc, áp quy tắc bằng ngưỡng, hysteresis và cooldown. Đầu ra là danh sách sự kiện kèm `dedupe_key`.

**Đầu ra.** Hai engine, unit test cho FX-6 và FX-7.

**Cách kiểm tra.**
- TV2 chạy FX-6: giá khớp, phí, thuế, TWR và thứ hạng khớp đáp án.
- TV2 chạy FX-7: kích hoạt đúng ở các ca bằng, dưới và trên ngưỡng. Ca lặp lại bị chặn.

## T34

### Đặc tả báo cáo, gói dữ kiện AI và bộ đánh giá AI

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T31](#t31) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả mục 7 và mục 9, thiết kế AI ở tệp 04.

**Công việc**
- **`report_builder`:** gom số liệu báo cáo từ các service; đặc tả bố cục từng phần.
- **Gói dữ kiện AI:**
  - Danh sách `id` của dữ kiện, nhãn, đơn vị.
  - Cách chọn 30 mã khi danh mục lớn.
  - Quy tắc `null`, `status`, `reason`.
  - Mã băm ổn định.
- **Bộ lọc G1:** viết regex; viết ≥ 30 câu khuyến nghị phải bị bắt và ≥ 30 câu mô tả không được bắt nhầm.
- **Kiểm G2:** quy tắc trích số và chuẩn hoá số; ngoại lệ số đếm.
- **Bộ đánh giá FX-8:**
  - 40 ca, chia nhóm theo tệp 04 mục 6.
  - Có đầu ra stub mẫu.
  - Hướng dẫn chấm tay cho 2 người.

**Đầu ra.** Đặc tả báo cáo, đặc tả gói dữ kiện, bộ G1/G2 kèm ca kiểm, bộ đánh giá FX-8.

**Cách kiểm tra.**
- TV2 chạy G1 và G2 trên bộ câu mẫu: 100% đúng hai chiều.
- Gói dữ kiện của FX-3 khớp API.
- FX-8 chạy được ở chế độ stub.

## T39

### Đối chiếu số liệu v2, hiệu năng, đánh giá AI, tài liệu thuật toán v2

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T38](06_Task_TV2_Backend_v2.md#t38) |
| Người kiểm tra | TV2 |

**Đầu vào.** Gói ứng viên v2.0, toàn bộ fixture.

**Công việc**
- **Đối chiếu ba tầng:** so kỳ vọng, engine, API và UI cho FX-1 đến FX-7 trên stack dựng từ gói. Làm như T18: có bảng máy đọc và manifest SHA-256.
- **Hiệu năng (QĐ‑9 mở rộng):**
  - Danh mục 2 sàn, 2 tiền, 500 giao dịch × 1.260 phiên.
  - Ngưỡng: trung vị engine ≤ 20 giây.
  - Ghi riêng thời gian HTTP và thời gian sinh báo cáo.
- **Đánh giá AI:**
  - Chạy FX-8 ở chế độ stub.
  - Nếu Chủ dự án duyệt khoá và chi phí, chạy thêm **một lượt với model thật**.
  - Ghi đủ: chỉ tiêu, chi phí thực tế, model, `prompt_version`.
- **Tài liệu thuật toán v2:** mở rộng tài liệu T21 thêm đa tiền tệ, thị trường VN, chỉ số tham chiếu, giao dịch giấy, cảnh báo, và giới hạn của trợ lý AI.

**Đầu ra.** Bảng đối chiếu v2, số đo hiệu năng, biên bản đánh giá AI, tài liệu thuật toán v2.

**Cách kiểm tra.**
- TV2 tái hiện từ bản dựng sạch.
- TV2 kiểm checksum bằng chứng.
- TV2 tính lại ít nhất 10 dòng độc lập.
- TV2 kiểm chỉ tiêu AI đạt ngưỡng ở tệp 04 mục 6.
