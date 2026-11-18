# T18-IMP-1 · Dữ liệu và đáp án đối chiếu

**Phần chuẩn bị** trên `main` tại `ce7222266c3ab3e061b16cf0fefff84712a8cf93`. Các cột kết quả engine/API/UI đang ở trạng thái **CHƯA CHẠY**. Số liệu dưới đây là đáp án tính độc lập cho TV2 tái hiện sau khi có bản tích hợp.

- [Fixture lịch, danh mục và sổ giao dịch](fixtures/demo.json), [225 giá đầy đủ](fixtures/prices-full.csv), [224 giá có khoảng trống](fixtures/prices-gap.csv), [dòng giá để phục hồi](fixtures/prices-repair.csv).
- [Đáp án JSON](answers.json), [bảng đối chiếu](doi-chieu.md), [script tính độc lập](oracle.py), [kịch bản nguồn giá và đo thời gian](tai-hien.md).

## Đầu vào và các ca

Dữ liệu giả lập USD cho AAPL, GLD và SPY, với `source=fixture` và `is_simulated=true`. Giá đóng cửa sinh theo công thức số nguyên cent trong `demo.json`, với bốn tham số riêng cho mỗi mã và chỉ số phiên bắt đầu từ 0. Giá khớp lệnh trong sổ cũng là dữ liệu giả lập và được khai báo riêng. Lịch cố định có **75 phiên XNYS** từ **03/08 đến 16/11/2026** theo New York, bỏ cuối tuần và ngày Labor Day **07/09**. Phiên 03/08 có giá của cả ba mã và NAV trước giao dịch bằng 0. [Lịch NYSE](https://www.nyse.com/trade/hours-calendars)

Sổ có **12 sự kiện** theo `(date, sequence)` và đủ sáu loại nạp, rút, mua, bán, cổ tức và phí. Cổ tức ngày 05/09 và phí ngày 07/09 giữ ngày gốc trong sổ và cùng vào NAV ngày 08/09. Cả hai là dòng tiền nội bộ, nên dòng vốn ngoài ngày 08/09 bằng 0.

| Mã ca | Dữ liệu giá | Kỳ ALL và ngày chốt | Phiên trong kỳ | Lợi suất TWR hợp lệ | Cặp Pearson |
|---|---|---|---:|---:|---|
| FULL | CSV đầy đủ | 04/08 → 16/11/2026 | 74 | 73 | 74 mỗi ô |
| GAP-CHOT | CSV thiếu AAPL/05/10 | 04/08 → 05/10/2026 | 44 | 42 | 43 nếu có AAPL, 44 với các ô còn lại |
| GAP-SAU | Cùng CSV thiếu | 04/08 → 16/11/2026 | 74 | 71 | 72 nếu có AAPL, 74 với các ô còn lại |
| RESTORE | CSV thiếu, sau đó nhập CSV phục hồi | 04/08 → 16/11/2026 | 74 | 73 | 74 mỗi ô |

Từ lịch phiên, TWR ca đủ có `74 − 1 = 73` lợi suất do phiên cấp vốn đầu chưa có NAV gốc dương. Pearson dùng giá ngày 03/08 làm mẫu số cho phiên 04/08 nên có **74** liên kết. Ngày thiếu là **AAPL/05/10**. Kỳ kết thúc đúng ngày đó mất một liên kết, kỳ kéo dài đến 16/11 mất hai liên kết tại **05/10 và 06/10**. NAV ngày 06/10 xác định trở lại, và lợi suất ngày 07/10 dùng NAV ngày 06/10. Nhập lại **AAPL/05/10 = 120,33 USD** khôi phục cả hai liên kết. Script kiểm các số đếm bằng cách liệt kê liên kết từ lịch rồi đếm độc lập số liên kết chạm mốc thiếu.

## Công thức và mốc kiểm bằng tay

Oracle dùng thư viện chuẩn Python, số hữu tỷ cho tiền, số lượng, giá vốn, chuỗi NAV và các tổng thống kê, cùng `Decimal` 64 chữ số có nghĩa cho phép căn và biểu diễn số. Lợi suất nội bộ ở dạng tỷ lệ. Chuyển trường `unit=percent` sang điểm phần trăm bằng cách nhân 100, sau đó áp dụng `ROUND_HALF_UP` một lần đến hai chữ số cho tiền tổng hợp, phần trăm và tỷ số. Số lượng giữ nguyên độ chính xác đầu vào.

| Chỉ số | Công thức kiểm |
|---|---|
| Tiền mặt, số lượng, giá vốn | Phát lại sự kiện. Mua cộng `số lượng × giá + phí` vào giá vốn và trừ vào tiền. Bán tăng tiền theo `số lượng × giá − phí` và giảm giá vốn theo bình quân gia quyền trước bán. Lãi bán là số thu ròng trừ giá vốn xuất. Cổ tức cộng tiền, phí riêng trừ tiền. |
| NAV và tỷ trọng | `NAV = cash + Σ(q × close)`. Tỷ trọng theo mã hoặc ngành lấy giá trị tương ứng chia NAV. Tiền mặt chia NAV riêng. Giá đóng cửa phải đúng ngày phiên. |
| TWR và MDD | `r = (NAV − vốn ngoài ròng) / NAV phiên liền trước − 1`. TWR là tích `1+r` trừ 1 trên chuỗi liên tục. MDD là giá trị lớn nhất của `1 − chỉ số/đỉnh lũy kế`, tính trên chỉ số TWR từ mốc 100, tính cả mốc khi đếm điểm. |
| Volatility và Sharpe | Từ ít nhất 20 lợi suất ngày hợp lệ, dùng phương sai mẫu với mẫu số `n−1`. Volatility là `s × √252`. Sharpe là `mean(r) × √252 / s`, lãi suất phi rủi ro 0. |
| Pearson | Tính `close_t/close_prev − 1` theo phiên liền nhau và ghép theo cùng ngày. Mỗi ô đếm riêng. Hệ số là tổng tích lệch tâm chia căn tích hai tổng bình phương lệch tâm, trên tập ngày chung của cặp. |

Mốc tiền sau các lệnh mua đầu tiên là `15.000 − 2.582,50 − 4.343,10 − 2.117,90 = 5.956,50 USD`. Tiền tại ngày thiếu giá là **7.581,65 USD**. Tại 16/11, tiền là `7.581,65 + (3 × 190,20 − 0,90) − 2,75 = 8.148,60 USD`. Giá vốn GLD sau bán là `2.117,90 × 9/12 = 1.588,425 USD`, hiển thị **1.588,43 USD**. Vị thế cuối là 30 AAPL, 9 GLD và 14 SPY. Tổng vốn ngoài ròng là **16.200,00 USD**.

| Ca | NAV | TWR | MDD | Volatility | Sharpe | Tỷ trọng lớn nhất / tiền mặt |
|---|---:|---:|---:|---:|---:|---|
| FULL và RESTORE | 17.890,91 USD | 10,73% | 2,39% | 15,37%/năm | 2,37 | SPY 22,60% / 45,55% |
| GAP-CHOT | null | null | null | 15,82%/năm | 2,75 | null / null |
| GAP-SAU | 17.890,91 USD | null | null | 15,50%/năm | 2,62 | SPY 22,60% / 45,55% |

Ở **GAP-CHOT**, số dư tiền, số lượng, giá vốn, lãi đã thực hiện, giá trị và lãi chưa thực hiện của GLD/SPY vẫn xác định. Giá trị và lãi chưa thực hiện của AAPL, các tổng cần đủ giá, NAV và toàn bộ tỷ trọng theo NAV trả `null / missing_prices / missing_prices`. Ở **GAP-SAU**, snapshot định giá và phân bổ cuối kỳ vẫn xác định. Cả hai kỳ đi qua khoảng trống trả TWR `null` dù còn 42 hoặc 71 lợi suất hợp lệ, và MDD `null` với số quan sát `null`. Volatility, Sharpe và các ô Pearson tính được giữ `ok`, với số quan sát tương ứng và chi tiết giá thiếu ở cấp kỳ hoặc cặp. Tỷ trọng từng ngành, hệ số Pearson và từng điểm tái hiện có trong đáp án và bảng đối chiếu.

## Tái tạo và dùng bảng

Chạy từ gốc repository bằng Python 3.12 trở lên.

```powershell
python docs/tv3/t18/oracle.py
# Sau khi chủ động thay đổi đầu vào, sinh lại các tệp rồi chạy kiểm lần nữa.
python docs/tv3/t18/oracle.py --write
python docs/tv3/t18/oracle.py
```

Lệnh mặc định so sánh byte của CSV, đáp án JSON và bảng sinh lại với bản lưu. SHA-256 của gói theo ca được tính trên byte UTF-8/LF của `demo.json`, nối với CSV chính và CSV sửa nếu có, phân cách từng tệp bằng một byte NUL. `answers.json.file_sha256` chứa SHA-256 từng tệp. Cùng gói có thể xuất hiện ở nhiều hàng hoặc nhiều kỳ. RESTORE có gói khác FULL và tập khóa/giá hiệu lực sau nhập giống FULL.

Sao chép bảng sang thư mục bằng chứng tích hợp trước khi điền. Mỗi ô thực tế ghi giá trị, đơn vị, trạng thái, lý do, số quan sát và đường dẫn bằng chứng tương ứng với trường được hiển thị. So số sau chuẩn hóa và làm tròn với **chênh lệch 0**, giữ `null` riêng với số 0. Với UI dùng dấu phẩy thập phân, chuẩn hóa cách trình bày để so sánh. Với trường không được một lớp công bố theo hợp đồng đã ghim, ghi `N/A` và mục hợp đồng làm căn cứ, giữ kết quả lớp có trường đó. Các trạng thái và số quan sát dẫn xuất trong bảng cho điểm định giá là chuẩn đối chiếu T18. Trường snapshot có một quan sát khi tính được, và `null` khi thiếu giá. Chỉ so thuộc tính HTTP thực có trong schema, và đối chiếu thiếu giá qua cặp mã/ngày cùng trạng thái cấp phản hồi.

| Nhóm trường trong bảng | Điểm đọc khi tích hợp |
|---|---|
| Tiền mặt, NAV, `positions_value`, lãi/lỗ, giá vốn và số lượng | Engine T09/T12, API `/holdings`, `/valuation?as_of=…`, thẻ tổng quan và bảng vị thế T16. |
| Tỷ trọng mã/ngành/tiền mặt và vị thế lớn nhất | T12 phân bổ và T15 tập trung, `/allocation?as_of=…`, `/risk?period=ALL&as_of=…`, màn phân bổ và tập trung T16. Dùng mã của vị thế có tỷ trọng lớn nhất ở kết quả engine hoặc bảng phân bổ. |
| Baseline, dòng vốn, NAV ngày, lợi suất ngày, TWR | T12 và `/performance?period=ALL&as_of=…`. So các điểm theo ngày phiên trong biểu đồ T16. |
| MDD, Volatility, Sharpe, Pearson và giá thiếu | T15 và `/risk?period=ALL&as_of=…`. Ô Pearson đọc theo hai mã trong `correlation.symbols`, kiểm cả ô đối xứng từ nửa ma trận lưu trong bảng. Quy đổi `session_date` trong fixture thành `date` trong phản hồi thiếu giá. |

## Nguồn quy ước và đầu vào còn chờ

Đáp án đọc quy ước từ T03 `fce1c149c2f0e8942da269e03a7ec919edaa5990`, Accounting T09 `21705bcbeb48b711b57c89b10cb0d56a7f18d2a6`, T12 `28119caf47e0e7474517ca56d90f03341851cc5a` và T15 `0c6c39a4d785ddad0637006c55bc7eabbc0005d9`. Script tính độc lập với các module đó. Dùng hợp đồng T14 `4c7498d20c7391ba91a0d91804970d68cdd35835` làm tham chiếu ánh xạ. Nếu ứng viên tích hợp chọn kỳ, mẫu số Pearson hoặc cơ chế thiếu giá khác, lưu sai lệch và gửi DO TV3 chốt trước khi sửa oracle.

- Chờ Leader ghim SHA/bộ SHA tích hợp chứa T09/T12/T15, T11/T14 và luồng UI T16.
- Chờ bản dựng sạch T17 trên bộ SHA đó, hồ sơ image/migration và cách seed tài sản, lịch XNYS, nguồn giá mô phỏng. T17 `937e499d42a1bf11d5c58ef38ae52784bfee9f48` hiện thiếu ứng viên T11 `9b8afa14`, T15 `0c6c39a` và frontend phân tích tích hợp.
- Chờ DO TV3 giao lượt chạy engine/API/UI, thực thi kịch bản nguồn giá, đo hiệu năng và giao TV2 tái hiện độc lập trong `T18-QAC-1` sau khi có bằng chứng.
