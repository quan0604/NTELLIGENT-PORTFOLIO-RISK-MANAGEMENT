# Biên bản nghiệm thu · Giai đoạn 2 (Màn hình Thị trường)

- Ngày: 11/12/2026
- Bản nghiệm thu: nhánh `v3/thi-truong`, commit `892023d`
- Kết luận: **ĐẠT**

## Kiểm tự động

| Hạng mục | Kết quả |
|---|---|
| CI trên đúng commit, [lượt 48788321700](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48788321700) | 6/6 |
| Pytest backend | 2697 đạt, 1 bỏ qua, 1 xfail |
| Engine chỉ báo và mùa vụ so với bản trong plan | Giống hệt |
| Test cũ | Chỉ đổi số phiên bản database và danh sách bảng |

## Mười ba mục bấm thử (trình duyệt tự động, tài khoản thử)

| # | Mục | Kết quả |
|---|---|---|
| 1 | MA20 chạy suốt biểu đồ ở khung 1 tháng | Đạt |
| 2 | Trục giá dạng `70.000`; chú thích không ghi "Bán" khi chưa bán | Đạt |
| 3 | Tab Kỹ thuật: ba đồng hồ, 14 chỉ báo | Đạt |
| 4 | Đổi Ngày, Tuần, Tháng thì đồng hồ đổi | Đạt |
| 5 | Không có chữ khuyên mua hay bán | Đạt |
| 6 | Mùa vụ: ba năm, tắt bật từng năm | Đạt |
| 7 | Bảng tháng có màu và hàng "Số năm tăng" | Đạt |
| 8 | Lịch có sự kiện "Sắp công bố" | Đạt |
| 9 | Sự kiện tự hiện số thực tế, không tải lại trang | Đạt |
| 10 | Lọc "Chỉ quan trọng cao" (10 dòng còn 5) | Đạt |
| 11 | Tin của MSA; mã không có tin hiện lời giải thích | Đạt |
| 12 | Khổ 375px: cả năm tab không tràn ngang | Đạt |
| 13 | Website v2 vẫn chạy | Đạt |

Không có lỗi console, không có phản hồi HTTP từ 400 trở lên. `main` và tag `v2.0` vẫn ở `d093ed1`; database v2 vẫn ở `0010_price_rules`.

## Điểm nhỏ, sửa ở đầu giai đoạn 3

1. Bảng mùa vụ trên máy tính che mất tháng 11 và 12, phải cuộn ngang.
2. Nhãn "Dữ liệu mô phỏng" hiện hai lần ở tab Kỹ thuật và Mùa vụ.

## Chưa kiểm

- Bộ Playwright của v2 chưa chạy với giao diện mới (Task 14).
