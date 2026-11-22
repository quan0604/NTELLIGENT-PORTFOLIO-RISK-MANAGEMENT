# Bộ tài liệu triển khai IPRM v2 · Mở rộng

Lập ngày 22/11/2026. Bộ tài liệu dùng để dẫn giai đoạn mở rộng sau bản `v1.0`: tag `v1.0` trỏ commit `5320257`, `main` đang ở `d2926da`.

**Phạm vi v2:**
- Tám mở rộng nhóm A (E1–E8).
- Trợ lý AI tóm tắt danh mục và tin tức (E9). Trợ lý **không đưa khuyến nghị mua bán**.

| Tệp | Nội dung | Chủ tài liệu | Người duyệt |
|---|---|---|---|
| [00_Tong_quan_v2.md](00_Tong_quan_v2.md) | Mục tiêu, phạm vi, nguyên tắc, cổng, lịch 12 tuần, phân công | Leader | Chủ dự án |
| [01_Kien_truc_va_du_lieu_v2.md](01_Kien_truc_va_du_lieu_v2.md) | Thành phần mới, mô hình dữ liệu, migration, tác vụ nền, cấu hình, bảo mật | TV2 | TV1, TV3 |
| [02_Dac_ta_nghiep_vu_v2.md](02_Dac_ta_nghiep_vu_v2.md) | Quy tắc thị trường VN, đa tiền tệ, chỉ số tham chiếu, giao dịch giấy, cảnh báo, báo cáo, nhập sao kê | TV3 | TV2 |
| [03_Hop_dong_API_v2.md](03_Hop_dong_API_v2.md) | Danh sách endpoint mới và endpoint sửa, mã lỗi, quy ước | TV2 | TV1, TV3 |
| [04_Tro_ly_AI.md](04_Tro_ly_AI.md) | Thiết kế trợ lý AI: dữ liệu vào, gọi Claude API, hàng rào an toàn, chi phí, đánh giá | TV2 và TV3 | TV1, Leader |
| [05_Task_TV1_Giao_dien_v2.md](05_Task_TV1_Giao_dien_v2.md) | Phiếu task của TV1 (T22, T27, T30, T33, T36, T37) | TV1 | TV3 |
| [06_Task_TV2_Backend_v2.md](06_Task_TV2_Backend_v2.md) | Phiếu task của TV2 (T23, T26, T29, T32, T35, T38) | TV2 | TV1 |
| [07_Task_TV3_Du_lieu_Thuat_toan_v2.md](07_Task_TV3_Du_lieu_Thuat_toan_v2.md) | Phiếu task của TV3 (T24, T25, T28, T31, T34, T39) | TV3 | TV2 |
| [08_Kiem_thu_va_nghiem_thu_v2.md](08_Kiem_thu_va_nghiem_thu_v2.md) | Chiến lược QA, tiêu chí từng cổng, luồng demo v2 | Leader | Cả nhóm |
| [09_Theo_doi_tien_do_v2.md](09_Theo_doi_tien_do_v2.md) | Bảng tiến độ 18 task v2 | Leader | Chủ dự án |

**Cách dùng:**
1. Đọc tệp `00` trước.
2. Mỗi Decision Owner (DO) đọc tệp task của mình, cùng các tệp `01`, `02`, `03` (và `04` nếu task có phần AI).
3. Khi tài liệu được duyệt, đưa bộ này vào repo qua một PR riêng, thư mục `Ke_hoach_v2/`. Giữ nguyên `Ke_hoach_phan_cong/` của v1.
4. Mọi thay đổi phạm vi đi qua Leader và Chủ dự án. Ghi thay đổi vào mục "Nhật ký thay đổi" cuối tệp `00`.
