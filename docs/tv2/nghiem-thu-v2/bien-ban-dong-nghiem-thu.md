# Biên bản đóng nghiệm thu IPRM v2

- Ngày: 11/12/2026
- Bản nghiệm thu: `main` = `c6383e3cf112279b69ebeee5eed91788c89dc52c`
- Người lập: phiên DO TV2. Chữ ký của nhóm và Chủ dự án ở mục 7.

## 1. Kết luận

**Đóng nghiệm thu kỹ thuật: ĐẠT.** Mã sản phẩm đã vào `main` đầy đủ, kiểm tự động đạt toàn bộ. Các mục ở mục 5 chưa làm và không được tính là đạt.

Sau commit này `main` chỉ thêm tài liệu; mã sản phẩm giữ nguyên như bản nghiệm thu.

## 2. Kết quả kiểm trên bản nghiệm thu

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| CI `main` (backend và hợp đồng, frontend, FX-0 67/67, demo v2 E1–E9, cú pháp PowerShell 5.1, gói nộp) | 6/6 | [Lượt CI](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48579371653) |
| Playwright v1 | 14/14 | [Lượt Playwright](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48694342080) |
| Playwright v2 | 62/62, không bỏ qua ca nào | Cùng lượt trên |
| Bảo mật v2 | Đạt trong job demo v2 của CI; chạy tay 20/20 | Lượt CI |
| Bảo mật v1 | 34/34 (33 ca qua script, 1 ca kiểm tay), chạy tay ngày 10/12 trên bản `a104551` | |
| Sao lưu và khôi phục PostgreSQL, tệp báo cáo (Linux) | Đạt, so SHA-256 | Job demo v2 |
| Kiểm tay trên website, ngày 10/12 | Chức năng E1–E9 đạt; lỗi tìm thấy đã sửa ở #95, #96 | |

Lượt Playwright chạy trên GitHub Actions bằng workflow tạm ở nhánh `tv2/qa-playwright-cuoi` (`0c7007b`), checkout đúng bản nghiệm thu, PostgreSQL 17, AI giả lập.

## 3. Rà soát nhánh và PR

- PR còn mở: [#94](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/94) (Draft, tài liệu bảo vệ của TV1, 6 tệp tài liệu, không có mã). Để nguyên vì nhóm tự viết tài liệu báo cáo.
- PR đóng không merge: #7 (bản cũ), #88 (cả 7 tệp trùng với `main` tại `f7f4cb7`).
- Các nhánh còn commit ngoài `main` đã được đối chiếu: biên bản QA, bằng chứng và bản nháp tài liệu; workflow tạm; hai nhánh có mã cũ đã được thay thế (`tv1/g-ui1-e2e-on-dinh`, `tv3/t06-du-lieu-gia-lich-su`); `claude/implement-b4-regression` (#88). Không có mã sản phẩm nào còn thiếu trong `main`.
- Hai nhánh biên bản QA chỉ có trên máy, chưa đẩy lên GitHub: `tv1/qa-b4-lan2` (`50afef3`, được bảng theo dõi dẫn tới) và `tv2/qa-V3QAC-59-1` (`91a0ea8`).

## 4. Trạng thái theo cổng

| Cổng | Kỹ thuật | Còn thiếu so với tiêu chí ở `Ke_hoach_v2/08` |
|---|---|---|
| V1 Hợp đồng, đặc tả | Hợp đồng và oracle đạt trong CI | T22 (tài liệu SRS, wireframe v2) chưa chốt |
| V2 Đa thị trường, đa tiền tệ | Đạt | Biên bản kiểm chéo T25 chưa được ký |
| V3 Sao kê, chỉ số, theo dõi | Đạt | Biên bản kiểm chéo T28 chưa được ký |
| V4 Giao dịch giấy, cảnh báo | Đạt trong phạm vi XSTC phiên thường | Biên bản kiểm chéo T31 chưa được ký |
| V5 Báo cáo, trợ lý AI | Đạt ở chế độ giả lập | Chấm tay FX-8 của hai người |
| V6 Bản nộp v2.0 | Gói, demo-flow, bảo mật, Playwright đạt | Hồ sơ diễn tập, tag `v2.0` |

## 5. Chưa làm

1. Chấm tay FX-8 bởi hai người độc lập.
2. Diễn tập và tài liệu báo cáo: Chủ dự án quyết định bỏ diễn tập; nhóm tự viết tài liệu.
3. Cắt chuyển mặc định sang giao diện v2 (hiện bật bằng `VITE_UI_V2=true`).
4. Tag `v2.0` và phát hành.
5. Đo tải và hiệu năng qua nginx/TLS trên bản nghiệm thu. Số đo gần nhất của một báo cáo: PDF 14,2 giây, XLSX 8,2 giây.
6. Kiểm khôi phục sao lưu thật trên Windows.

## 6. Giới hạn của sản phẩm và quyết định chờ Chủ dự án

Giới hạn:

- Trợ lý AI chạy giả lập. Lớp chặn khuyến nghị còn lọt (lượt QA ghi nhận 20/41 câu mới), nên chưa được bật model thật.
- Quy tắc giá lệnh giấy chỉ áp dụng cho XSTC phiên thường; chưa có HNX, UPCoM, lô lẻ.
- Dữ liệu là dữ liệu mô phỏng; website cục bộ dùng chứng chỉ tự ký.

Quyết định chờ:

- Mở rộng dự án hay dừng ở bản này.
- Nếu phát hành: cắt chuyển giao diện v2, tag `v2.0`.
- Có bật model AI thật hay không (cần duyệt chi phí và bổ sung lớp chặn).
- Có công khai NAV theo phiên của thành viên trong bảng xếp hạng hay không.
- Người không phải chủ nhóm có được nhận mã tham gia khi gọi API tham gia nhóm hay không.

## 7. Xác nhận

| Vai | Họ tên | Kết luận | Ngày |
|---|---|---|---|
| TV1 | | | |
| TV2 | | | |
| TV3 | | | |
| Chủ dự án | | | |

## Phụ lục · Mở sản phẩm

Từ thư mục `deploy/` của `main`:

1. Tạo bí mật (một lần): `sh gen-secrets.sh`
2. Bật giao diện v2: thêm dòng `VITE_UI_V2=true` vào `deploy/.env`
3. Dựng và chạy: `docker compose -p iprm-demo up -d --build --wait`
4. Nạp dữ liệu mẫu và tạo quản trị viên: `sh demo-seed.sh -p iprm-demo <email-của-bạn>`
5. Mở `https://localhost:8443`

Dữ liệu mẫu chủ yếu đến tháng 10/2026; để xem đủ số của danh mục đa tiền, chọn ngày chốt 13/10/2026.
