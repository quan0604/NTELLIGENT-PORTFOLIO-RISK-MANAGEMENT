# Kiểm thử và nghiệm thu v2

**Chủ tài liệu:** Leader. Áp dụng cho mọi task T22–T39.

## 1. Các lớp kiểm thử

| Lớp | Công cụ | Ai chạy | Khi nào |
|---|---|---|---|
| Unit test engine | Pytest + fixture FX-n | IMPLEMENT của chủ task | Mỗi commit |
| Test tích hợp API | Pytest + PostgreSQL 17 thử nghiệm (cổng 5433, mỗi lượt một DB riêng) | IMPLEMENT | Mỗi commit |
| Hồi quy v1 (FX-0) | T03, T18, `demo-flow` 67/67 | CI | **Mỗi PR** |
| Test frontend | Vitest | IMPLEMENT TV1 | Mỗi commit |
| Playwright | 14 ca v1 + ≥ 16 ca v2 | TV1 (T37), TV3 kiểm | Cuối đợt và gói ứng viên |
| Kiểm bảo mật | `kiem-tra-bao-mat` v2 | TV2 (T38), TV1 kiểm | Cuối đợt 6 và gói |
| Đối chiếu ba tầng | Oracle v2 + bảng máy đọc | TV3 (T39), TV2 kiểm | V5, V6 |
| Đánh giá AI | FX-8: stub trong CI, model thật trong lượt riêng | TV3 + TV2 | V5, V6 |
| QA chéo | Phiếu QA_TESTER độc lập trên đúng SHA | Bên kiểm theo phân công | Mỗi task |

## 2. Quy tắc QA (kế thừa và siết từ v1)

1. **Chốt trước khi đo.** Bên kiểm chốt tiêu chí và phương pháp đo trước khi đo. Phiếu QA ghi SHA đủ 40 ký tự.
2. **Đóng băng SHA.** Khi đã giao QA, nhánh không nhận commit mới cho tới khi có verdict. Có sửa thì mở lượt mới.
3. **Môi trường riêng.** Mỗi lượt QA dùng checkout sạch và project Compose, volume, cổng, subnet riêng. Không đụng `tj_postgres` (cổng 5432).
4. **Bằng chứng.**
   - Có manifest SHA-256.
   - Che cookie, CSRF, mật khẩu, `sk-ant-…` và `.env` trước khi bàn giao.
   - Script che phải xử lý cả header dạng dòng và cookie dạng mảng JSON.
5. **QA nội bộ không thay QA chéo.** Lượt QA do chính chủ task giao chỉ là QA nội bộ (QAN), không được tính khi nghiệm thu.
6. **Dùng lại verdict cũ.** Chỉ được dùng lại verdict của SHA cũ khi kèm lệnh diff chứng minh phần thay đổi nằm ngoài phạm vi đã kiểm.

## 3. Tiêu chí cổng

| Cổng | Hạng mục | Điều kiện đạt | Minh chứng |
|---|---|---|---|
| **V1** | Hợp đồng và đặc tả | `openapi.yaml` 2.0.0 cùng ví dụ được `kiem_tra_mau.py` thoát 0. Fixture FX-1 đến FX-7 có đáp án; `oracle.py` v2 thoát 0. Wireframe và ma trận trường đã duyệt. CI xanh | PR T22, T23, T24 có biên bản QA chéo |
| **V2** | Đa thị trường, đa tiền tệ | FX-1, FX-2, FX-3 khớp ở ba tầng. FX-0 không đổi. Nâng cấp DB v1 thành công, `downgrade` chạy được | Biên bản T25, T26, T27 |
| **V3** | Nhập sao kê, chỉ số tham chiếu, theo dõi | FX-4: 25 dòng hợp lệ / 5 dòng lỗi, nhập lại tạo 0 dòng mới. FX-5 khớp. Tệp quá cỡ và tệp sai loại bị chặn | Biên bản T28, T29, T30 |
| **V4** | Giao dịch giấy, cảnh báo | FX-6 khớp với 3 tài khoản. FX-7 kích hoạt đúng ca bằng/dưới/trên ngưỡng, không gửi lặp. Người ngoài nhóm nhận 404 | Biên bản T31, T32, T33, ảnh MailHog đã che |
| **V5** | Báo cáo, trợ lý AI | Báo cáo FX-3 khớp API. FX-8 ở chế độ stub: 0 câu khuyến nghị, 0 số không có nguồn, schema 100%, chống tiêm lệnh 5/5. Câu miễn trừ luôn hiển thị | Biên bản T34, T35, T36 |
| **V6** | Bản nộp v2.0 | Gói dựng sạch được (kể cả `--no-cache`). `worker` healthy. `demo-flow` v2 đạt. Kiểm bảo mật v2 đạt. Playwright v2 đạt. Đối chiếu v2 đạt. Hiệu năng ≤ 20 s. Đánh giá AI đạt (stub, và model thật nếu được duyệt). Hồ sơ đã diễn tập | Biên bản T37, T38, T39, tag `v2.0` |

## 4. Luồng demo v2 (khoảng 15 phút, dùng cho T37 và buổi bảo vệ)

1. **Tài khoản và danh mục (TV1).**
   - Đăng ký, bật trợ lý AI.
   - Tạo danh mục VND.
   - Nạp tiền, mua mã HOSE (phí và thuế hiện rõ), đổi sang USD, mua mã Mỹ.
2. **Nhập sao kê (TV1).** Tải tệp mẫu lên, xem trước 5 dòng lỗi, ghi 25 dòng hợp lệ, nhập lại để chứng minh không tạo trùng.
3. **Dashboard (TV1, TV3).**
   - NAV quy đổi, lãi do giá và lãi do tỷ giá.
   - So với VN-Index: beta, alpha.
   - TV3 đối chiếu một phép tính FX-3 từ giao dịch đến UI.
4. **Rủi ro, cảnh báo, báo cáo (TV2).**
   - Đặt cảnh báo tỷ trọng, chạy đánh giá, xem thông báo và email trong MailHog.
   - Tạo báo cáo tháng PDF, đối chiếu SHA-256.
5. **Trợ lý AI (TV2).**
   - Tạo tóm tắt, chỉ ra dữ kiện được dẫn và câu miễn trừ.
   - Trình bày ca tin tiêm lệnh bị vô hiệu.
   - Giải thích vì sao trợ lý không khuyến nghị.
6. **Giao dịch giấy (TV1).** Lớp học 3 người, đặt lệnh, khớp ở phiên kế tiếp, xem bảng xếp hạng.
7. **Kiến trúc, bảo mật, thương mại hoá (TV2, cả nhóm).**
   - Sơ đồ thành phần, CI, gói nộp có checksum.
   - Lộ trình v2.x: thanh toán, đám mây, dữ liệu có giấy phép.
