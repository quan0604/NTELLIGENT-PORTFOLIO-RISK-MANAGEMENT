# T03 · Quy ước tính danh mục và rủi ro

Phạm vi bản cốt lõi gồm cổ phiếu Mỹ, ETF, ETF vàng và tiền mặt bằng USD. Áp dụng giá đóng cửa gốc theo lịch XNYS, với mã và khoảng giá đã rà soát chia tách cổ phiếu. Giá mang ngày phiên tại New York (`YYYY-MM-DD`). Thời điểm đồng bộ là một trường có múi giờ riêng. [Kế hoạch tổng](../../Ke_hoach_phan_cong/00_Ke_hoach_tong.md) · [Kế hoạch TV3](../../Ke_hoach_phan_cong/03_TV3_Du_lieu_Phan_tich.md#t03) · [Lịch NYSE 2026](https://www.nyse.com/publicdocs/nyse/ICE_NYSE_2026_Yearly_Trading_Calendar.pdf)

## Đầu vào và độ chính xác

| Đầu vào | Kiểu trong engine và đơn vị |
|---|---|
| Sổ giao dịch của một danh mục | Danh sách sự kiện. Trường `sequence` là số nguyên tăng theo thứ tự ghi, `date` là ngày giao dịch, `type` thuộc `deposit`, `withdrawal`, `buy`, `sell`, `fee`, `dividend`. Trường `symbol` là chuỗi khi áp dụng. |
| Giá trị giao dịch | `quantity` là số đơn vị, `price` là USD/đơn vị, `amount` và `fee` là USD. Engine nhận `Decimal`. Mua/bán cần mã, số lượng và giá dương, phí từ 0. Nạp/rút, phí riêng và cổ tức nhận số tiền dương. Mã trả cổ tức là tùy chọn. |
| Giá và mã tài sản | Bản ghi `symbol`, ngày phiên, `close` (`Decimal` dương, USD/đơn vị), `source` (chuỗi). Một giá dùng để tính cho mỗi cặp mã và ngày phiên. Metadata theo mã gồm loại (`stock`, `etf`, `gold_etf`) và ngành dùng khi phân nhóm. |
| Mốc định giá và kỳ | `as_of` là ngày phiên chốt. Kỳ có ngày đầu/cuối. Engine nhận danh sách phiên XNYS tăng dần, gồm phiên liền trước nếu cần làm mốc so sánh. TV2 cung cấp lịch, dữ liệu và kỳ qua tham số. |

Tính tiền và số lượng bằng `Decimal`. Giữ độ chính xác khi nhân, chia, trừ giá vốn và ghép lợi suất. Khi báo cáo nhiều kỳ, dùng giá trị trước khi làm tròn để tính kỳ tiếp theo. Đề xuất dùng `NUMERIC(24,8)` cho đầu vào lưu trữ theo ERD T02 và làm tròn nửa lên (`ROUND_HALF_UP`) tới hai chữ số ở lớp trình bày USD, phần trăm và tỷ số. Số lượng dùng độ chính xác cần thiết để giữ cổ phần lẻ. Trong engine, lợi suất và tỷ trọng là tỷ lệ (`0.25` nghĩa là 25%). Khi xuất API theo T02, trường `unit=percent` dùng chuỗi điểm phần trăm (`"25.00"`), còn `unit=ratio` giữ tỷ số. Trường số thập phân trong JSON dùng chuỗi.

## 1. Kế toán danh mục

Phát lại sổ theo `(date, sequence)` từ tiền mặt và vị thế bằng 0. Cùng ngày dùng thứ tự ghi. Mỗi bước giữ tiền mặt và số lượng từng mã từ 0 trở lên. Khi thêm sự kiện lùi ngày, kiểm tra lại toàn bộ lịch sử kể từ điểm chèn và trả giao dịch đầu tiên gây thiếu tiền (`insufficient_cash`) hoặc thiếu số lượng (`insufficient_quantity`). Lưu riêng số lượng `Q`, giá vốn còn lại `B` và lãi/lỗ bán lũy kế cho từng mã. Giá vốn bình quân là `A = B / Q` nếu `Q > 0`. Khi bán hết, số lượng và giá vốn còn lại về 0, giá vốn bình quân của vị thế đã đóng không còn áp dụng, và lãi/lỗ đã thực hiện vẫn được giữ.

| Sự kiện | Tiền mặt | Vị thế và lãi/lỗ |
|---|---|---|
| Nạp `a` | `cash += a` | Dòng vốn ngoài `+a`. |
| Rút `a` | `cash -= a` | Dòng vốn ngoài `−a`. |
| Mua `q` tại giá `p`, phí `f` | `cash -= q × p + f` | `Q_new = Q + q`, `B_new = B + q × p + f`, `A_new = B_new / Q_new`. |
| Bán `q` tại giá `p`, phí `f` | `cash += q × p − f` | Tính từ vị thế ngay trước bán. Giá vốn xuất `C = q × (B / Q)` (bán hết thì `C = B`). Lãi/lỗ phát sinh `q × p − f − C`, cộng vào lũy kế. `Q_new = Q − q`, `B_new = B − C`. |
| Phí riêng `a` | `cash -= a` | Chi phí nội bộ của danh mục. |
| Cổ tức tiền mặt `a` | `cash += a` | Thu nhập nội bộ của danh mục. |

Theo cách trình bày T03, `realized_pnl` là lãi/lỗ lũy kế từ giao dịch bán. Cổ tức tiền mặt và phí riêng đi qua tiền mặt nên ảnh hưởng NAV và hiệu suất. Với ca cổ tức, 2 cổ phần có giá vốn 40 USD và giá giữ ở 20 USD. Tiền mặt 60 USD tăng lên 66 USD sau cổ tức 6 USD rồi xuống 64 USD sau phí riêng 2 USD. NAV là 104 USD.

## 2. Định giá, lãi lỗ chưa thực hiện và phân bổ

Tại cuối phiên `t`, lấy tiền mặt và vị thế sau các sự kiện đã có hiệu lực đến mốc chốt. Dùng giá đóng cửa đúng phiên cho mỗi mã còn nắm giữ.

- Giá trị vị thế `MV_i = Q_i × close_i` (USD). Lãi/lỗ chưa thực hiện `UPL_i = MV_i − B_i` (USD). Tổng lãi/lỗ chưa thực hiện là tổng các `UPL_i`.
- `NAV_t = cash_t + sum(MV_i)` (USD). Danh mục có tiền mặt và không còn vị thế lấy NAV bằng tiền mặt. Danh mục chưa giao dịch có thể xác định số dư bằng 0 và có trạng thái `no_data / no_transactions`.
- Tỷ trọng mã `w_i = MV_i / NAV_t`, tỷ trọng tiền mặt `w_cash = cash_t / NAV_t`. Với loại và ngành, cộng giá trị nhóm trước khi chia cho NAV. Tập trung vốn lấy tỷ trọng vị thế lớn nhất trên NAV (`max(w_i)`). Trình bày tiền mặt riêng. Khi NAV bằng 0, tỷ trọng chưa xác định. Với danh mục chỉ có tiền mặt dương, tỷ trọng tiền mặt là 100% và trường vị thế lớn nhất chưa có mã để báo.
- Nếu mã còn nắm giữ thiếu giá phiên, trả `missing_prices` theo mã và ngày. Giá trị và lãi/lỗ chưa thực hiện của mã đó, tổng giá trị vị thế, tổng lãi/lỗ chưa thực hiện, NAV và tỷ trọng theo NAV là `null`. Số dư tiền mặt, số lượng, giá vốn, lãi/lỗ bán và kết quả định giá của các mã có giá vẫn dùng được. Dùng giá đúng phiên và để trống phiên thiếu giá.

**Ví dụ mua/bán có phí.** Nạp 1.000 USD. Sau khi mua 5 cổ phần giá 100 USD với phí 2 USD, tiền mặt còn 498 USD, giá vốn là 502 USD và giá vốn bình quân là 100,40 USD/cổ phần. Khi bán 2 cổ phần giá 120 USD với phí 1 USD, thu ròng 239 USD, xuất giá vốn 200,80 USD và lãi bán 38,20 USD. Còn 3 cổ phần với giá vốn 301,20 USD và tiền mặt 737 USD. Tại giá chốt 120 USD, vị thế trị giá 360 USD, lãi chưa thực hiện 58,80 USD, NAV 1.097 USD. Tập trung ở mã DEMO là `360 / 1097` hay 32,82%. Tỷ trọng tiền mặt là 67,18%.

## 3. Lợi suất theo phiên và TWR theo kỳ

1. `F_t = tổng nạp − tổng rút` tại phiên `t`, tính bằng USD. Quy ước dòng vốn ngoài vào cuối phiên. Nạp/rút ngoài lịch XNYS được ghi vào phiên tiếp theo cho định giá và TWR. Mua, bán, phí và cổ tức là nội bộ.
2. `r_t = (NAV_t − F_t) / NAV_prev − 1`, trong đó `prev` là phiên XNYS liền trước. Cần cả hai NAV và `NAV_prev > 0`. Phiên cấp vốn đầu tiên thiếu mốc NAV đầu kỳ dương nên có `daily_return = null`. Với phiên có NAV bằng 0, lợi suất phiên đó vẫn tính được nếu mốc đầu kỳ dương. Phiên kế tiếp thiếu mẫu số dương.
3. `TWR = product(1 + r_t) − 1` cho các phiên tính được trong kỳ liên tục. Giữ phiên chưa có mốc ở đầu chuỗi để hiển thị, rồi bắt đầu ghép từ lợi suất đầu tiên có mốc hợp lệ. Nếu kỳ không có lợi suất vì chưa có NAV đầu kỳ dương, báo `no_data / no_nav_baseline`. Khoảng trống định giá trong chuỗi cần dùng làm cho TWR cả kỳ là `null`. Khi giá trở lại, NAV tính được ngay và lợi suất ngày vẫn cần NAV của phiên liền trước.

Ví dụ với giá đứng yên, phiên nạp có `NAV_prev = 1000`, `NAV_t = 1200` và `F_t = +200` cho lợi suất bằng 0%. Phiên rút có `NAV_prev = 1200`, `NAV_t = 1050` và `F_t = −150` cho lợi suất bằng 0%. Ca mua/bán có phí có NAV lần lượt 1.000 → 998 → 1.097 USD, với lợi suất ngày đầu là `null` và hai ngày sau là −0,20% và 9,92% sau khi hiển thị. Ghép giá trị chính xác cho TWR kỳ 9,70%.

## 4. Chỉ số rủi ro

| Chỉ số | Đầu vào và công thức | Đơn vị và điều kiện |
|---|---|---|
| Volatility | Từ `n` lợi suất ngày của danh mục, tính `s = sqrt(sum((r_i − mean(r))²) / (n − 1))`. Volatility năm hóa `s × sqrt(252)`. | %/năm. Cần ≥ 20 lợi suất hợp lệ. Nếu tất cả bằng nhau thì Volatility bằng 0%. |
| Sharpe Ratio | Với lãi suất phi rủi ro mặc định 0% cho demo, `Sharpe = mean(r) / s × sqrt(252)`. | Tỷ số không đơn vị. Cần ≥ 20 lợi suất hợp lệ và `s > 0`. Khi `s = 0`, trả `undefined / zero_variance`. |
| Maximum Drawdown | Bắt đầu chỉ số TWR tại 100, với `I_t = I_prev × (1+r_t)`. `P_t = max(I_0, …, I_t)`, `D_t = (P_t − I_t) / P_t`, `MDD = max(D_t)`. | % dưới dạng độ sâu dương hoặc 0. Cần chỉ số nối tiếp có mốc đầu và ít nhất một lợi suất. Số quan sát là số điểm chỉ số, kể cả mốc. Khoảng trống làm mất đường đi của chỉ số nên trả `null`. |
| Tương quan Pearson | Lợi suất từng mã `x_t = close_t / close_prev − 1`. Ghép hai mã theo ngày phiên của lợi suất. Cả hai giá của từng mã phải thuộc hai phiên liền nhau. Với mỗi cặp chuỗi, `rho = sum((x−mean(x))(y−mean(y))) / sqrt(sum((x−mean(x))²) × sum((y−mean(y))²))`. | Tỷ số từ −1 đến 1. Cần ≥ 20 cặp lợi suất hợp lệ cùng phiên, biểu thị số quan sát theo từng cặp. Khi một chuỗi có phương sai 0, ô tương quan trả `undefined / zero_variance`. |
| Tập trung vốn | Tỷ trọng lớn nhất của một mã tại ngày chốt, `max(MV_i / NAV)`. Kèm tỷ trọng tiền mặt `cash / NAV`. | %. Cần NAV dương và định giá đủ các vị thế. Ví dụ mã DEMO 32,82%, tiền mặt 67,18%. |

Ví dụ với 20 lợi suất ngày gồm mười lần +1% và mười lần −1%, trung bình bằng 0, `s = 0.01 × sqrt(20/19)`, Volatility năm hóa xấp xỉ 16,29% và Sharpe bằng 0. Nếu chuỗi Y có lợi suất gấp đôi chuỗi X ở cùng 20 phiên, Pearson bằng +1. Hai mươi lợi suất bằng 0 cho Volatility 0%, Sharpe chưa xác định và tương quan với chuỗi đứng yên cũng chưa xác định. Chuỗi chỉ số 100 → 120 → 90 có đỉnh 120 và mức giảm tối đa `(120−90)/120 = 25%`.

## 5. Trạng thái và điểm cần chốt với TV2

| Trường hợp | Trạng thái / lý do theo T02 |
|---|---|
| Đủ dữ liệu và công thức tính được, kể cả kết quả bằng 0 | `ok / null` |
| Thiếu giá làm mất kết quả cần giá hoặc làm gián đoạn chuỗi TWR/MDD | `missing_prices / missing_prices`, kèm mã và ngày phiên |
| Lịch sử ngắn hoặc còn quá ít cặp sau khi bỏ phiên thiếu | `insufficient_data / insufficient_observations`, kèm số quan sát hợp lệ |
| Sharpe hoặc Pearson có mẫu số bằng 0 do phương sai | `undefined / zero_variance` |
| Chưa thể bắt đầu do thiếu mốc NAV dương, hoặc tỷ trọng thiếu NAV dương | `no_data / no_nav_baseline` |
| Danh mục chưa có giao dịch | `no_data / no_transactions` |

Các giá trị chưa tính được là `null`. Giữ lý do theo chỉ số và theo ô tương quan khi hợp đồng API hỗ trợ. Ví dụ DEMO thiếu giá ngày 2026-10-15 làm lợi suất danh mục và lợi suất của mã vắng ở cả ngày đó và 2026-10-16. TWR và MDD của kỳ có khoảng trống trả `missing_prices`. Ca này còn 1 lợi suất danh mục hợp lệ, dưới ngưỡng Volatility và Sharpe.

| Câu hỏi cần chốt | Ảnh hưởng và đề xuất TV3 |
|---|---|
| API có bắt buộc ngày mua/bán là phiên XNYS? Phí riêng và cổ tức ghi ngoài phiên được quy về ngày nào? | Ảnh hưởng kiểm tra đầu vào và phiên đưa biến động vào NAV. Dữ liệu mua/bán mẫu dùng phiên XNYS. Đề xuất TV2 yêu cầu phiên XNYS cho mua/bán và đưa khoản phí/cổ tức ngoài phiên vào lần định giá kế tiếp. |
| Chốt làm tròn nửa lên khi trình bày và mức chính xác truyền API? | Ảnh hưởng chữ số cuối trong API/UI, nhất là giá vốn lẻ và tỷ trọng. Đề xuất áp dụng cách làm tròn ở mục đầu vào và giữ số đầy đủ đến trước bước trình bày. |
| Khi có ngày thiếu giá nhưng còn ≥ 20 lợi suất ngày hợp lệ, có trả Volatility/Sharpe cùng cờ thiếu giá? Trạng thái tổng hợp và trạng thái từng điểm/ô ưu tiên thế nào? | Đề xuất tính Volatility/Sharpe trên các lợi suất một phiên hợp lệ, công bố số quan sát và ngày thiếu, và giữ `null` cho TWR/MDD của kỳ có khoảng trống. Pearson đếm cặp hợp lệ riêng. Đề nghị TV2 thống nhất trạng thái tổng hợp và cách truyền lý do theo điểm/ô. |
| Kỳ có thể lấy phiên liền trước `period.start` làm mốc không? Xử lý TWR khi NAV về 0 rồi cấp vốn lại thế nào? | Ảnh hưởng tập quan sát, TWR kỳ và MDD. Đề xuất đọc một phiên liền trước biên kỳ để tính lợi suất đầu nếu có NAV dương và công bố riêng quy tắc ghép sau khi cấp vốn lại trước T12. |
| Nhóm ngành cho ETF, ETF vàng và mã thiếu ngành dùng khóa và nhãn nào? | Ảnh hưởng phân bổ theo ngành. TV3 bàn giao danh mục mã và quy tắc phân nhóm ở T06. |
| Có định nghĩa lãi suất phi rủi ro khác 0% ngoài demo? | Ảnh hưởng lợi suất vượt trội của Sharpe. Demo dùng 0%. Cần chốt cách quy đổi lãi suất năm sang phiên nếu hỗ trợ giá trị khác 0. |

Xem [bàn giao T03](ban-giao-t03.md) để chạy lại các ca và đối chiếu với TV2 và TV1.
