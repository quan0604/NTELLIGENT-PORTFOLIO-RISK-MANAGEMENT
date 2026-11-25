# 15 · Rà soát DO · T23-IMP-3

**Quyết định DO** Ghim `afa70aabdd80c3c0b4309c508d3b8e14a5274a75` làm **mốc hợp đồng để tái hiện phát hiện T24-QAC-1**, tree `7a996592bdf62d25a9847885b35d869c3063339c`. Trả sửa giới hạn qua T23-IMP-4. SHA này chưa dùng làm ứng viên nghiệm thu hoặc giao QA chéo chính thức cho T23.

| Hạng mục | Kết quả kiểm |
|---|---|
| Git | Nhánh local sạch, cha trực tiếp `485c16079609b4c32ccffe027975fd0245eba070`. Diff từ nền 14 tệp, +9.339/−2.838. Diff check IMP-2 → IMP-3 exit 0. GitHub trả `main` `f72e384741c9ee42bb153a47376990457fc70141` trên nhánh mặc định, tìm nhánh T23 remote trả rỗng. |
| Checker | DO chạy lại bằng Python trong venv backend, exit 0. 65 thao tác, 161 ví dụ nhúng, 178 ví dụ ngoài YAML, 24 endpoint implemented. |
| Manifest và runtime | DO băm lại 14/14 Git blob và 14/14 tệp bằng chứng, tất cả khớp. Đọc log demo-flow cuối đạt 67/67. Pytest, frontend, worker, T18 runtime và bản dựng do IMPLEMENT chạy. CI thật chưa có run URL. |
| T22 | T22-IMP-6 `53fc811966a0d46e532f2d18eb6e0d49aa137bce`, tree `9ce888d420d5f7cf05f7c6b83651efc25cc8ec67`, đã rà theo IMP-3 và xác nhận ca thiếu FX đúng, số dư 0, Risk thiếu dữ liệu. F6-04 còn mở vì lỗi khóa tiền cơ sở mới ở hợp đồng. |
| T24 | Bản QA `52f90f02b0f536a9b25aac1990217f2888685570`, tree `d6f27f40b47dc05319c6347f8d0856e471c2a789`. DO TV3 giữ T24-QAC-1 BLOCKED, đã mở T24-IMP-4. Còn thiếu demo-flow gắn SHA của T24 và cần đối chiếu hợp đồng cuối. Log T23 dùng cho T23. |

**Ghi nhận đạt ở mốc IMP-3.** Schema/ví dụ thiếu FX đã thể hiện `cash_total_base: null` và giữ số dư nguyên tệ. Có câu miễn trừ, ví dụ `422 ai_output_rejected` và Risk thiếu dữ liệu. Ghi nhận `F-14` của T24-QAC-1 đã sửa ở IMP-3, cần giữ ca hồi quy trên SHA tiếp theo.

| Mục cần xử lý | Quyết định DO |
|---|---|
| T24-QAC F-03/04/05/06/07/08/09/15 | Sửa số tiền VND thành chuỗi Decimal 0 lẻ, giữ định dạng USD. Gắn từng ví dụ dùng fixture với ca và JSON Path từ nguồn QA. Bổ sung các ví dụ FX còn thiếu, ưu tiên FX-5 phẳng/19 cặp, leaderboard C có 4 lệnh khớp và đơn vị TWR/MDD, FX-4 lỗi/reimport, FX-7 dedupe/cooldown, MIC và board VN. Chốt cách biểu diễn lãi FX trên tiền mặt trước khi thêm trường. Chỉ thêm trường import mới khi hợp đồng yêu cầu, có thể chứng minh reimport bằng trường hiện có nếu đủ. |
| Runtime chọn lịch | Diff cho thấy `get_valuation` thêm query `calendar`/`primary_exchange` và chặn thiếu sàn chính, rồi gọi service với riêng `as_of`/`now`. Request `primary` hợp lệ vẫn vào logic cũ. DO chọn bỏ phần nhận tham số v2 dở dang trong runtime T23 và ghi rõ phần lịch v2 là thiết kế chờ T25/T26. Giữ hành vi v1. Nếu Leader duyệt chuyển runtime vào T23, cần kiểm ngữ nghĩa trước khi đưa vào. |
| Quyết định liên nhóm | Ghi `base_currency_locked`, watchlist và opt-in là khả năng hợp đồng v2 theo mức triển khai thực. Chốt mặc định tài khoản cũ bỏ `base_currency` và xác nhận tên trường/mã lỗi với Leader/TV1. FX-6 giờ/múi giờ và log demo-flow T24 theo DO TV3. |

T23-QAC-1 chờ ứng viên T23 sau sửa. T24-QAC-1 tiếp tục dùng biên bản gốc và kiểm lại trên cặp SHA mới theo quyết định DO TV3. SHA tham chiếu được xác nhận ở hồ sơ này chỉ gỡ vướng nhận diện hợp đồng khi tái hiện lỗi.
