# Bàn giao T03 · Quy ước tính và dữ liệu đối chiếu

| Mục | Chi tiết |
|---|---|
| Task và phiên bản | T03 · TV3 · v1 · 2026-11-16 |
| Trạng thái | **Chờ kiểm tra** tại workspace. TV2 kiểm tra các phép tính và đầu vào của hai engine. |
| Đặc tả | [Quy ước tính](quy-uoc-tinh.md) |
| GitHub | Nhánh `tv3/t03-quy-uoc-tinh` từ `main` của repo nhóm. Đề nghị TV2 xác nhận kết quả trên [PR #1](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/1). |

## Ca kiểm chứng và cách tái hiện

Các mức giá DEMO dưới đây là dữ liệu mô phỏng. Từ thư mục `backend/`, mở tệp tương ứng trong `tests/fixtures/`, đọc các trường đầu vào rồi tái tính theo cột đối chiếu. So kết quả với `expected`. Với ca kế toán gốc, xem thêm từng phép tính trong [mục định giá](quy-uoc-tinh.md#2-định-giá-lãi-lỗ-chưa-thực-hiện-và-phân-bổ).

| Tệp và đầu vào | Kết quả kỳ vọng và phép tính |
|---|---|
| [accounting_basic.json](../../backend/tests/fixtures/accounting_basic.json) · Nạp 1.000 USD, mua 5 × 100 USD phí 2 USD, bán 2 × 120 USD phí 1 USD. Giá đóng cửa DEMO 100 USD ngày 14/10 và 120 USD ngày 15/10. | Sau mua, `1000 − 502 = 498` USD tiền mặt, `500 + 2 = 502` USD giá vốn. Sau bán, `239 − 2 × 100.40 = 38.20` USD lãi đã thực hiện. Còn 3 cổ phần, giá vốn 301,20 USD, tiền mặt 737 USD. NAV `737 + 360 = 1097` USD, lãi chưa thực hiện `360 − 301.20 = 58.80` USD. TWR từ 13/10 đến 15/10 là `(998 / 1000) × (1097 / 998) − 1 = 9.70%`. |
| [twr_flat_price.json](../../backend/tests/fixtures/twr_flat_price.json) · Giá 100 USD, nạp 200 USD ngày 15/10, rút 150 USD thứ Bảy 17/10, ghi vào phiên 19/10. | `(1200 − 200) / 1000 − 1 = 0%` ngày nạp. `(1050 − (−150)) / 1200 − 1 = 0%` ngày rút. Ghép 4 lợi suất hợp lệ bằng 0 cho TWR kỳ bằng 0%. Phiên cấp vốn đầu có lợi suất `null`. |
| [cash_dividend_and_fee.json](../../backend/tests/fixtures/cash_dividend_and_fee.json) · Hai cổ phần giá 20 USD, nhận 6 USD cổ tức, trả 2 USD phí riêng cùng ngày. | Tiền mặt từ 60 lên 66 rồi còn 64 USD. Giá vốn 40 USD, dòng vốn ngoài 0 USD, NAV 104 USD. Lợi suất ngày `104 / 100 − 1 = 4%`. TWR kỳ cũng là 4%. |
| [max_drawdown.json](../../backend/tests/fixtures/max_drawdown.json) · Chỉ số TWR 100 → 120 → 90. | Đỉnh lũy kế là 100, 120, 120. Độ sâu phiên cuối `(120 − 90) / 120 = 25%` là lớn nhất. Số quan sát là 3 điểm chỉ số. |
| [missing_close.json](../../backend/tests/fixtures/missing_close.json) · Nắm 5 DEMO, thiếu giá ngày 15/10, có giá 110 USD phiên 16/10. | Ngày 15/10 còn xác định được tiền mặt 500 USD, số lượng 5 và giá vốn 500 USD. NAV, lãi chưa thực hiện và tỷ trọng là `null`. Ngày 16/10 NAV là `500 + 5 × 110 = 1050` USD, còn lợi suất là `null` do thiếu NAV ngày 15/10. TWR và MDD cả kỳ báo thiếu giá. Volatility và Sharpe còn 1 quan sát, dưới ngưỡng 20. |

**Minh chứng ngày 2026-11-16.** Tính tay theo bảng rồi tính lại từ đầu vào JSON bằng Python với `Decimal`. Cả 5 ca khớp, kể cả 4 giá trị tóm tắt của [mẫu Dashboard](../hop-dong/dashboard-mau.json). Ví dụ rủi ro trong đặc tả cho Volatility năm hóa 16,29%, Sharpe 0 và Pearson +1 cho chuỗi đồng biến tuyến tính. Chạy `uv run --locked pytest` từ `backend/` trên Python 3.12.13 cho **1 passed** (`test_health_endpoint`). Đây là kiểm thử nền của sườn Backend. Đối chiếu T03 là phép tính độc lập từ bộ dữ liệu.

## TV2 · Kiểm tra và tích hợp

- Đề nghị TV2 tính tay lại ca `accounting_basic.json` từ sổ và giá chốt. Xác nhận tiền mặt 498 USD và giá vốn 502 USD sau mua. Tiếp tục lấy 239 USD thu ròng khi bán, trừ vốn xuất 200,80 USD để ra lãi đã thực hiện 38,20 USD, sau đó đối chiếu NAV 1.097 USD.
- Chuyển `trade_date` từ API và `sequence` của sổ thành ngày `date` và số nguyên cho engine. Truyền `type`, `symbol`, `quantity`, `price`, `fee`, `amount` theo loại. Parse số từ chuỗi sang `Decimal`. Truyền thêm danh sách phiên XNYS theo thứ tự, kỳ tính, ngày chốt, metadata tài sản và giá đóng cửa theo mã và ngày phiên. Các module phân tích nhận dữ liệu qua tham số tại `backend/app/analytics/`. Phần lấy và nhập giá đặt tại `backend/app/market_data/`.
- Nhận kết quả kế toán gồm tiền mặt, vị thế theo mã, số lượng, giá vốn còn lại, bình quân và lãi/lỗ bán. Nhận định giá và phân bổ theo ngày chốt, chuỗi NAV và TWR theo kỳ, chỉ số rủi ro và số quan sát. Khi giá trị chưa xác định, trả `null` cùng trạng thái, lý do và mã/ngày thiếu nếu có. Với ma trận tương quan, chuẩn bị số cặp hợp lệ và lý do theo từng ô trong lớp phân tích. OpenAPI T02 hiện có trạng thái/lý do chung và mảng giá trị cho ma trận. TV2 cần thống nhất cách truyền thông tin từng ô.
- Xác nhận `price_source` và cấu trúc `missing_prices` theo T02. Fixture kế toán đã có giá mô phỏng ngày 14/10. TV2 có thể bỏ ghi chú “fixture chỉ ghi giá ngày 10-15” trong mô tả endpoint hiệu suất khi cập nhật hợp đồng. Các câu hỏi về làm tròn, ngày giao dịch và khoảng trống chuỗi nằm trong [mục 5 của đặc tả](quy-uoc-tinh.md#5-trạng-thái-và-điểm-cần-chốt-với-tv2).

## TV1 · Đối chiếu Dashboard

| Hạng mục | Nội dung cần so trên mẫu |
|---|---|
| Kế toán và NAV | Vị thế 3 cổ phần, tiền mặt 737,00 USD, lãi đã thực hiện +38,20 USD lũy kế đến ngày chốt, lãi chưa thực hiện +58,80 USD và NAV 1.097,00 USD ngày 2026-10-15. Hiển thị nguồn giá mô phỏng và ngày phiên. |
| Hiệu suất và phân bổ | TWR ngày và TWR kỳ dùng %, kèm ngày phiên hoặc ngày đầu/cuối kỳ. Chuỗi đứng yên có nạp/rút hiển thị 0,00% cho ngày đủ mốc. Phân bổ ca kế toán gồm DEMO 32,82% NAV và tiền mặt 67,18%. |
| Rủi ro | Volatility hiển thị %/năm, MDD hiển thị độ sâu dương 25,00% ở ca mẫu. Sharpe và Pearson là tỷ số. Kèm kỳ tính, ngày chốt và số quan sát, theo từng cặp với Pearson. |
| Dữ liệu giới hạn | Hiển thị dấu gạch và lý do cho giá trị `null`, gồm mã DEMO và phiên 2026-10-15 khi thiếu giá. Giữ tiền mặt và các số từ sổ. Trong ca này, phiên 2026-10-16 có NAV 1.050 USD và lợi suất ngày để trống. Dùng lý do riêng cho chưa đủ mẫu, phương sai bằng 0, chưa có giao dịch hoặc chưa có NAV đầu kỳ dương. |

T06 là task TV3 tiếp theo theo kế hoạch. Bàn giao danh mục mã, CSV và quy tắc phiên cho TV2 sau khi chốt các đầu vào liên quan, với T02 và T03 là điều kiện nghiệm thu T06.
