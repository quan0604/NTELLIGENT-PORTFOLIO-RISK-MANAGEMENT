# T25 · Lời giải độc lập FX-1, FX-2 và FX-3

Dữ liệu đầu vào từ [fixture T24](../fixtures/). Các phép tính dưới đây dùng Decimal với số gốc, sau đó áp ROUND_HALF_UP ở biên hiển thị. Giá vốn bình quân hiển thị bốn chữ số thập phân. Phí và thuế được giữ thành hai khoản riêng.

## FX-1 · Phí, thuế, giá vốn

1. Sau mua 1.000 ABC, giá 25.000, giá trị khớp 25.000.000 VND. Phí mua 0,15% là 37.500. Giá vốn 25.037.500 và tiền mặt 74.962.500. Giá một cổ phiếu bình quân là 25.037,5000.
2. Bán 400 ở 30.000, thu gộp 12.000.000, trừ phí 18.000 và thuế 12.000 còn 11.970.000. Giá vốn phần bán 10.015.000. Lãi đã thực hiện 1.955.000, giá vốn còn 15.022.500, tiền mặt 86.932.500. NAV 86.932.500 + 600 × 30.000 = 104.932.500. Lãi chưa thực hiện 2.977.500. Phí cộng dồn 55.500.

## FX-2 · Cổ tức cổ phiếu

1. Mua 1.000 XYZ ở 20.000 cộng phí 30.000, giá vốn 20.030.000 và tiền mặt 29.970.000. Nhận 250 cổ phiếu, số lượng lên 1.250, giá vốn giữ 20.030.000, giá vốn đơn vị 16.024,0000. Tiền mặt, thuế và lãi đã thực hiện giữ lần lượt 29.970.000, 0 và 0.
2. Bán 250 ở 22.000, thu gộp 5.500.000. Phí 8.250 và thuế 5.500. Thu ròng 5.486.250, giá vốn phần bán 4.006.000. Lãi đã thực hiện 1.480.250. Còn 1.000 cổ phiếu, giá vốn 16.024.000, tiền mặt 35.456.250, NAV 57.456.250 và lãi chưa thực hiện 5.976.000.

## FX-3 · Tỷ giá, NAV và TWR

1. D1 đổi 254.000.000 VND tại 25.400 thành 10.000 USD. Mua 50 XYZ ở 100 USD dùng 5.000 USD, còn 5.000 USD. NAV 254.000.000 VND. D2 giá 110, tỷ giá 25.900. Vị thế 142.450.000 và tiền mặt 129.500.000, NAV 271.950.000. Lãi giá 12.950.000, lãi FX vị thế 2.500.000, lãi FX tiền 2.500.000. Tổng lãi 17.950.000. TWR D2 = 17.950.000 / 254.000.000 = 0,07066929133858267716535433071, hiện 7,07%.
2. Tỷ giá D2 ngày 03/11 còn hiệu lực ngày 08/11 (5 ngày lịch). Ngày 09/11 (6 ngày lịch) thiếu FX. Tại D8 ngày 11/11, vị thế có giá đóng cửa 120 USD, nhưng tỷ giá đã quá hạn nên NAV và số quy đổi phải null, trạng thái và lý do là missing_fx. Cặp thiếu là USD/VND ngày 11/11.

## Ca biên tính trước

- Mua gộp 100.000 VND với tỷ lệ 0,15% và phí tối thiểu 1.000. Phí là 1.000. Với giá trị bán bằng 100.000 và cùng tỷ lệ, phí 1.000, thuế 100, thu ròng 98.900.
- Đổi 300 VND tại 20.000 VND/USD, phí nguồn 2 VND. Ghi nợ 302 VND, tiền đích 0,02 USD từ 0,015 USD. Đổi 1,01 USD tại 25.450 VND/USD, phí nguồn 0,01 USD. Ghi nợ 1,02 USD, tiền đích 25.705 VND từ 25.704,50 VND.
- Mua lô lẻ 17 XYZ ở 10.000 VND, không phí, từ số dư 200.000 VND. Còn 30.000 VND và 17 cổ phiếu. Mua cùng mã vào ngày không có phiên phải báo non_trading_session.
- Tài khoản còn 60 USD, mua 1 cổ phiếu Mỹ ở 100 USD. Báo insufficient_cash, currency USD, shortfall 40 USD dù có đủ tiền VND.

## Danh mục đa tiền mẫu · 23/10/2026

Nạp 300.000.000 VND rồi đổi 25.400.000 VND thành 1.000 USD tại tỷ giá 25.400. Mua 5 AAPL ở 100 USD, còn 274.600.000 VND và 500 USD với giá vốn 12.700.000 VND. Tỷ giá ngày chốt 25.400 cho tiền mặt quy đổi 287.300.000 VND và lãi FX tiền mặt 0. Đổi riêng tỷ giá ngày chốt trong DB thử thành 25.900, tiền mặt là 287.550.000 VND, lãi FX là 250.000 VND. Cả hai ca vẫn thiếu giá AAPL ngày 23/10 nên NAV, tỷ trọng tiền mặt, lãi giá, lãi FX vị thế và tổng lãi chưa thực hiện đều `null`.
