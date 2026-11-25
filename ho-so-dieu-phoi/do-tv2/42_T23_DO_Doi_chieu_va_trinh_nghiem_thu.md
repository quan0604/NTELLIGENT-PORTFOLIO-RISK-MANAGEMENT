# 42 · T23-DO · Đối chiếu QA và trình nghiệm thu

**Chủ trì DO TV2.** Giữ ứng viên PR #38 ở c0cb28b327fda6132acfd9b21604e29be28753ee, tree 0c828f69eabc721f451eca674658c312d7c52d54. Run 45411107444 đã PASS 3/3, FX-0 demo-flow 67/67. Dùng hồ sơ 39–41 và lời nhắn Leader làm đầu vào.

1. Bàn giao hồ sơ 41 cho QA_TESTER TV1. Nhận verdict độc lập cho phát hiện TLS QAC-5, T23-04/08 và phần T23-02/07 chịu ảnh hưởng. Cùng DO TV1 đối chiếu SRS/ma trận từ T22-IMP-14 9103d73 và ghi SHA/tree bàn giao thực tế. Giữ Sàn/Tiền planned v2 và giao dịch giấy planned T32. MT-06-04/09/10 và MT-09-01 cần nguồn và quyết định Leader theo từng dòng. Kiểm câu miễn trừ AI theo tài liệu đã chốt.
2. Phối hợp TV3 dùng T24-IMP-5 86d91de làm mốc fixture. Nhận bảng F-02 kiểm chéo trên bộ SHA cuối, đối chiếu JSON path, kiểu, đơn vị và nullable cho các dòng bị ảnh hưởng. Xác nhận upload/commit cùng batch và danh mục, join_code, portfolio_id đúng nhóm khi join lặp và FX-6 B2. Ghi kết quả ở mức hợp đồng planned, kèm oracle và ba ca cutoff 14:44/14:45/14:46.
3. Rà đủ bộ SHA/tree T22/T23/T24, manifest, verdict, phát hiện và quyết định về phạm vi TLS. Soạn biên bản nghiệm thu T23, cập nhật thân PR ở dạng nháp và báo Leader các điều kiện còn mở theo mã, owner và bằng chứng cần bổ sung. Giữ PR #38 mở chờ quyết định nghiệm thu. Nếu head đổi, xác định phạm vi tái kiểm và lấy CI đúng SHA mới.

**Đầu ra:** Bộ SHA/tree, verdict QA theo từng mục, bảng F-02, quyết định còn chờ, biên bản T23 và nháp báo Leader.
