# Biên bản nghiệm thu · Giai đoạn 1 (Màn hình Thị trường)

- Ngày: 11/12/2026
- Bản nghiệm thu: nhánh `v3/thi-truong`, commit `9b54170`
- Kết luận: **ĐẠT**

## Kiểm tự động

| Hạng mục | Kết quả |
|---|---|
| CI trên đúng commit, [lượt 48735106570](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48735106570) | 6/6 |
| Pytest backend | 2664 đạt, 1 bỏ qua, 1 xfail |
| Nạp lịch sử giá lần hai trên stack thật | Thêm 0 dòng, sửa 0 dòng |
| Dữ liệu v3 | 33.885 phiên từ 03/01/2022, không dòng nào thiếu giá nến |

## Mười một mục bấm thử (trình duyệt tự động, tài khoản thử)

| # | Mục | Kết quả |
|---|---|---|
| 1 | Menu "Thị trường" mở biểu đồ nến | Đạt |
| 2 | Đổi khoảng thời gian (22, 66, 131, 261 nến ngày; "Tất cả" 251 nến tuần) | Đạt |
| 3 | Dạng đường và MA20 | Đạt |
| 4 | Rê chuột thấy mở, cao, thấp, đóng, khối lượng | Đạt |
| 5 | Dải hiệu suất sáu kỳ có số | Đạt |
| 6 | Mũi tên mua và đường giá vốn | Đạt |
| 7 | Bấm mã trong danh sách theo dõi | Đạt |
| 8 | Đổi danh mục vẫn giữ mã | Đạt |
| 9 | Nhãn "Dữ liệu mô phỏng" | Đạt |
| 10 | Khổ 375px không tràn ngang | Đạt |
| 11 | Website v2 (cổng 8443) vẫn chạy | Đạt |

Không có lỗi console, không có phản hồi HTTP từ 400 trở lên.

## Ràng buộc

- `main` và tag `v2.0` vẫn ở `d093ed1`.
- Database v2 vẫn ở migration `0010_price_rules`; có bản sao lưu trước khi bắt đầu.
- Chỉ thêm một phụ thuộc: `lightweight-charts`.

## Điểm nhỏ, sửa ở đầu giai đoạn 2

1. MA20 chỉ tính trên nến đang hiển thị, nên khung ngắn bị cụt.
2. Trục giá ghi `70000.00`, khác với `70.000` ở phần còn lại.
3. Chú thích ghi "▼ Bán" cả khi không có lệnh bán.

## Chưa kiểm

- Bộ Playwright của v2 chưa chạy với mục menu mới (làm ở giai đoạn 3).
