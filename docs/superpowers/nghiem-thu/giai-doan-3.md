# Biên bản nghiệm thu · Giai đoạn 3 (Màn hình Thị trường)

- Ngày nghiệm thu 12/12/2026. Chủ dự án đã chốt Giai đoạn 3.
- Bản nghiệm thu trên nhánh `v3/thi-truong`, commit `2a4f6a381f8ef82945dd146a2a0d7a8e53f1a5c2`.
- Kết luận **ĐẠT 12/12 mục**.

## Kết quả nghiệm thu

Các mục 1–10 được kiểm trực tiếp trên v3 bằng tài khoản demo. Ca mua thử dùng **Danh mục VN mẫu 2026** và nút **Xem thử**. Mục 11 được đối chiếu với GitHub Actions. Mục 12 được kiểm trên cổng 8443.

| # | Mục nghiệm thu | Kết quả và bằng chứng |
|---|---|---|
| 1 | Tab Mùa vụ hiển thị đủ 12 tháng | **Đạt.** Bảng của MSA hiển thị đủ các cột T1 đến T12. |
| 2 | Trang Thị trường có thẻ “Thử trước khi mua” | **Đạt.** Thẻ và nút “Xem thử” xuất hiện trên trang mã. |
| 3 | Mua thử 100 MSA, bảng có bốn dòng, tiền mặt giảm và tỷ trọng tăng | **Đạt.** Bảng hiện tỷ trọng mã, tỷ trọng ngành, tiền mặt và độ biến động. Tỷ trọng mã tăng từ 13,33% lên 14,66%. Tiền mặt giảm từ 433.180.000 xuống 426.509.008 VND. |
| 4 | Sổ Giao dịch giữ nguyên sau khi xem thử | **Đạt.** So sánh trước và sau trên cùng danh mục cho thấy hai dòng nạp tiền và mua MSA giống hệt nhau. |
| 5 | Mua thử vượt tiền mặt | **Đạt.** Giao diện hiện “Không đủ tiền mặt cho lệnh này.” |
| 6 | Bán thử mã chưa nắm giữ | **Đạt.** Khi bán thử MSB, giao diện hiện “Danh mục không nắm đủ số lượng để bán.” |
| 7 | Đổi mã xóa kết quả xem thử cũ | **Đạt.** Đổi mã từ MSA sang MSB làm bảng kết quả của MSA biến mất. |
| 8 | Tạo được cảnh báo RSI và SMA 200 | **Đạt.** Lưu được “RSI vượt mức” với ngưỡng 20 và “Giá dưới đường trung bình” với cửa sổ 200 phiên, cùng áp dụng cho MSA. |
| 9 | Chạy đánh giá và thấy thông báo tiếng Việt trên chuông | **Đạt.** `evaluate-alerts --as-of 2026-10-23` phát một cảnh báo. Chuông hiện “RSI 14 của MSA là 58.54, vượt mức 20 ngày 23/10/2026.” |
| 10 | Tạo được cảnh báo loại cũ | **Đạt.** Lưu được “Biến động giá · MSA · 87.00”. |
| 11 | Sáu job CI cũ và hai job Playwright đạt | **Đạt 8/8** trên đúng commit nghiệm thu. Playwright v1 đạt 14/14, Playwright v2 đạt 62/62 ca cũ và 6/6 ca Thị trường. [Lượt GitHub Actions 48906847784](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48906847784) |
| 12 | Website v2 ở cổng 8443 hoạt động | **Đạt.** Mở được trang v2 trên trình duyệt. Website vẫn phục vụ bundle `index-Deb9za78.js` và API health trả `{"status":"ok"}`. |

## Trạng thái bàn giao

| Hệ thống | Trạng thái |
|---|---|
| [v3 · iprm-v3](https://localhost:9443/) | Đã dựng lại từ commit nghiệm thu. Database ở migration `0013_alert_indicator_kinds`. API health trả `{"status":"ok"}`. Lần chạy lại `seed-market-history` trả `inserted: 0, filled: 0`. Ba quy tắc tạo trong lượt nghiệm thu còn trong tài khoản demo để đối chiếu. |
| [v2 · iprm-nghiemthu](https://localhost:8443/v2/) | Bản dự phòng tiếp tục chạy trên cổng 8443. Các dịch vụ healthy ở lượt nghiệm thu và API health vẫn trả `{"status":"ok"}` khi lưu biên bản. |

## Trạng thái Git

`origin/v3/thi-truong` trỏ đến commit nghiệm thu. `origin/main` vẫn ở `d093ed1aa0aff003c9d36955a05bed2a6b38bfa6`. Chưa merge vào `main` và chưa gắn tag cho Giai đoạn 3.
