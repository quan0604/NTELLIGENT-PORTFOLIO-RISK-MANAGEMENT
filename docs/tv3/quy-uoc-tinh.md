# T03 · Quy ước tính danh mục và rủi ro

Phạm vi bản cốt lõi gồm cổ phiếu Mỹ, ETF, ETF vàng và tiền mặt bằng USD. Giá dùng là giá đóng cửa gốc theo lịch XNYS, với mã và khoảng giá đã rà soát chia tách cổ phiếu. Giá mang ngày phiên tại New York (`YYYY-MM-DD`); thời điểm đồng bộ dùng trường dấu thời gian có múi giờ riêng. [Kế hoạch tổng](../../Ke_hoach_phan_cong/00_Ke_hoach_tong.md) · [Kế hoạch TV3](../../Ke_hoach_phan_cong/03_TV3_Du_lieu_Phan_tich.md#t03) · [Lịch NYSE 2026](https://www.nyse.com/publicdocs/nyse/ICE_NYSE_2026_Yearly_Trading_Calendar.pdf)

## Đầu vào và độ chính xác

| Đầu vào | Kiểu trong engine và đơn vị |
|---|---|
| Sổ giao dịch của một danh mục | Danh sách sự kiện. `sequence` là số nguyên tăng theo thứ tự ghi; `date` là ngày gốc; `type` thuộc `deposit`, `withdrawal`, `buy`, `sell`, `fee`, `dividend`. `symbol` là chuỗi khi áp dụng. |
| Giá trị giao dịch | `quantity` là số đơn vị, `price` là USD/đơn vị, `amount` và `fee` là USD. Engine nhận `Decimal`. Mua/bán cần mã, số lượng và giá dương; phí từ 0. Nạp/rút, phí riêng và cổ tức nhận số tiền dương. Mã trả cổ tức là tùy chọn. |
| Giá và mã tài sản | Bản ghi `symbol`, ngày phiên, `close` (`Decimal` dương, USD/đơn vị), `source` (chuỗi). Mỗi cặp mã/ngày phiên chỉ có một giá dùng để tính. Metadata theo mã gồm loại (`stock`, `etf`, `gold_etf`) và ngành dùng khi phân nhóm. |
| Mốc định giá và kỳ | `as_of` là ngày phiên chốt. Kỳ có ngày đầu/cuối. Engine nhận danh sách phiên XNYS tăng dần, gồm phiên liền trước nếu cần làm mốc so sánh. TV2 cung cấp lịch, dữ liệu và kỳ qua tham số. |

Tính tiền, số lượng, giá vốn và lợi suất bằng `Decimal`; engine không làm tròn trung gian và trả lợi suất dưới dạng tỷ lệ (`0.004` nghĩa là 0,40%). Theo B5, API đổi sang điểm phần trăm khi trường dùng `unit=percent` và làm tròn đúng một lần tại ranh giới API bằng `ROUND_HALF_UP`. API trả chuỗi đúng hai chữ số cho tiền tổng hợp, điểm phần trăm và tỷ số; số lượng, đơn giá và giá đóng cửa giữ đủ độ chính xác đầu vào. UI chỉ định dạng theo locale, không làm tròn lại. Có thể lưu dữ liệu với `NUMERIC(24,8)` nếu phạm vi chính xác của trường phù hợp; xem [quyết định B5 trong bàn giao](ban-giao-t03.md#b5-độ-chính-xác-và-làm-tròn-api).

## 1. Kế toán danh mục

Phát lại sổ theo `(date, sequence)` từ tiền mặt và vị thế bằng 0. Cùng ngày dùng thứ tự ghi. Mỗi bước phải giữ tiền mặt và số lượng từng mã từ 0 trở lên. Khi thêm sự kiện lùi ngày, kiểm tra lại toàn bộ lịch sử kể từ điểm chèn và trả giao dịch đầu tiên gây thiếu tiền (`insufficient_cash`) hoặc thiếu số lượng (`insufficient_quantity`). Kết quả lỗi engine nêu ngày và `sequence` của sự kiện đầu tiên làm số dư âm, như [fixture thiếu tiền cùng ngày](../../backend/tests/fixtures/insufficient_cash_same_day.json), [rút quá số dư](../../backend/tests/fixtures/insufficient_cash_overwithdrawal.json), [bán quá số lượng](../../backend/tests/fixtures/insufficient_quantity.json) và [nhập lùi ngày](../../backend/tests/fixtures/backdated_insert_existing_trade_first_negative.json). Theo B6, API 409 trả `details[]` có `field`, `sequence`, `trade_date`, `transaction_id` và `shortfall`; `transaction_id` là `null` nếu giao dịch gây âm chưa được lưu.

### B1 · Ngày ngoài phiên XNYS

Mua và bán chỉ hợp lệ nếu `date` nằm trong danh sách phiên XNYS. Từ chối giao dịch mua/bán ngoài phiên với mã `non_trading_session`, không đưa giao dịch bị từ chối vào sổ. Phí riêng và cổ tức ngoài phiên vẫn giữ ngày gốc và `sequence` trong sổ; khoản tiền này được phản ánh vào NAV ở phiên XNYS kế tiếp. Khi dựng NAV của phiên đó, phát lại các sự kiện theo ngày gốc và thứ tự `(date, sequence)`. Phí và cổ tức là khoản nội bộ, luôn đóng góp `0` vào dòng vốn ngoài dùng tính TWR. Trong [off_session_events.json](../../backend/tests/fixtures/off_session_events.json), `expected.return_unit = "percent"`; `daily_return = "0.40"` nghĩa là **0,40%**, tương ứng tỷ lệ `0.004` trong engine. T08 giữ lỗi phiên không giao dịch theo cấu trúc `ErrorDetail` của hợp đồng API; chi tiết bàn giao ở [B6](ban-giao-t03.md#b6-hợp-đồng-lỗi-409-và-dữ-liệu-kèm-theo).

| Sự kiện | Tiền mặt | Vị thế và lãi/lỗ |
|---|---|---|
| Nạp `a` | `cash += a` | Dòng vốn ngoài `+a`. |
| Rút `a` | `cash -= a` | Dòng vốn ngoài `−a`. |
| Mua `q` tại giá `p`, phí `f` | `cash -= q × p + f` | `Q_new = Q + q`, `B_new = B + q × p + f`, `A_new = B_new / Q_new`. |
| Bán `q` tại giá `p`, phí `f` | `cash += q × p − f` | Tính từ vị thế ngay trước bán. Giá vốn xuất `C = q × (B / Q)` (bán hết thì `C = B`). Lãi/lỗ phát sinh `q × p − f − C`, cộng vào lũy kế. `Q_new = Q − q`, `B_new = B − C`. |
| Phí riêng `a` | `cash -= a` | Chi phí nội bộ; dòng vốn ngoài bằng 0. |
| Cổ tức tiền mặt `a` | `cash += a` | Thu nhập nội bộ; dòng vốn ngoài bằng 0. |

Theo cách trình bày T03, `realized_pnl` là lãi/lỗ lũy kế từ giao dịch bán. Cổ tức tiền mặt và phí riêng đi qua tiền mặt nên ảnh hưởng NAV và hiệu suất, không làm đổi giá vốn.

## 2. Định giá, lãi lỗ chưa thực hiện và phân bổ

Tại cuối phiên `t`, lấy tiền mặt và vị thế sau các sự kiện đã có hiệu lực đến mốc chốt. Dùng giá đóng cửa đúng phiên cho mỗi mã còn nắm giữ.

- Giá trị vị thế `MV_i = Q_i × close_i` (USD). Lãi/lỗ chưa thực hiện `UPL_i = MV_i − B_i` (USD). Tổng lãi/lỗ chưa thực hiện là tổng các `UPL_i`.
- `NAV_t = cash_t + sum(MV_i)` (USD). Danh mục có tiền mặt và không còn vị thế lấy NAV bằng tiền mặt. Danh mục chưa giao dịch có thể xác định số dư bằng 0 và có trạng thái `no_data / no_transactions`.
- Tỷ trọng mã `w_i = MV_i / NAV_t`, tỷ trọng tiền mặt `w_cash = cash_t / NAV_t`. Với loại và ngành, cộng giá trị nhóm trước khi chia cho NAV. Tập trung vốn lấy tỷ trọng vị thế lớn nhất trên NAV (`max(w_i)`). Trình bày tiền mặt riêng. Khi NAV bằng 0, tỷ trọng chưa xác định. Với danh mục chỉ có tiền mặt dương, tỷ trọng tiền mặt là 100% và trường vị thế lớn nhất chưa có mã để báo.
- Nếu mã còn nắm giữ thiếu giá phiên, trả `missing_prices` theo mã và ngày. Giá trị và lãi/lỗ chưa thực hiện của mã đó, tổng giá trị vị thế, tổng lãi/lỗ chưa thực hiện, NAV và tỷ trọng theo NAV là `null`. Số dư tiền mặt, số lượng, giá vốn, lãi/lỗ bán và định giá của các mã có giá vẫn dùng được. Không thay giá thiếu bằng giá cũ hoặc 0.

**Ví dụ mua/bán có phí.** Nạp 1.000 USD. Sau khi mua 5 cổ phần giá 100 USD với phí 2 USD, tiền mặt còn 498 USD, giá vốn 502 USD và giá vốn bình quân 100,40 USD/cổ phần. Khi bán 2 cổ phần giá 120 USD với phí 1 USD, thu ròng 239 USD, xuất giá vốn 200,80 USD và lãi bán 38,20 USD. Còn 3 cổ phần với giá vốn 301,20 USD và tiền mặt 737 USD. Tại giá chốt 120 USD, vị thế trị giá 360 USD, lãi chưa thực hiện 58,80 USD, NAV 1.097 USD. Tập trung ở DEMO là `360 / 1097` hay 32,82%; tỷ trọng tiền mặt là 67,18%.

## 3. Lợi suất theo phiên và TWR theo kỳ

1. `F_t = tổng nạp − tổng rút` quy về phiên định giá `t`, tính bằng USD. Dòng vốn ngoài được xem là vào cuối phiên. Nạp/rút ngoài lịch XNYS được giữ ngày gốc và ghi nhận tại phiên kế tiếp. Mua, bán, phí và cổ tức là nội bộ; phí/cổ tức ngoài phiên vẫn có `F_t = 0`.
2. `r_t = (NAV_t − F_t) / NAV_prev − 1`, trong đó `prev` là phiên XNYS liền trước. Cần cả hai NAV và `NAV_prev > 0`. Phiên cấp vốn đầu không có NAV đầu kỳ dương nên `daily_return = null`, lý do `no_nav_baseline`.
3. `TWR = product(1 + r_t) − 1` trên các lợi suất hợp lệ trong một đoạn liên tục. Khoảng trống định giá do thiếu giá làm TWR cả kỳ trả `{value: null, status: missing_prices, reason: missing_prices}`. Nếu chuỗi bị ngắt vì NAV về 0 rồi được cấp vốn lại, kỳ bao trùm hai đoạn có TWR `{value: null, status: no_data, reason: no_nav_baseline}`; không ghép nối hoặc tự đặt lại chỉ số.

### B4 · Biên kỳ và cấp vốn lại

Ngày `period.start` và `period.end` là biên ngày bao gồm. Với phiên XNYS đầu tiên trong kỳ, dùng NAV của phiên XNYS ngay trước đó làm mẫu số nếu NAV này xác định và dương; phiên mốc trước kỳ không được tính như một lợi suất trong kỳ. Nếu không có mẫu số dương, lợi suất phiên đó là `null / no_nav_baseline`.

Ngày NAV về 0 vẫn tính lợi suất nếu NAV phiên trước dương và dòng vốn phiên đó xác định được. Sau khi NAV về 0, phiên cấp vốn lại có `daily_return = null / no_nav_baseline`, vì mẫu số phiên trước bằng 0. TWR và MDD của kỳ bao trùm cả đoạn trước lẫn sau điểm ngắt đều trả `{value: null, status: no_data, reason: no_nav_baseline}`. Ca gián đoạn do thiếu giá vẫn trả `{value: null, status: missing_prices, reason: missing_prices}`. Kỳ chỉ bao gồm đoạn sau cấp vốn lại bắt đầu ghép từ lợi suất hợp lệ đầu tiên sau khi có NAV dương làm mốc. Tái hiện hai trạng thái bằng [period_boundary_recapitalization.json](../../backend/tests/fixtures/period_boundary_recapitalization.json) và [missing_close.json](../../backend/tests/fixtures/missing_close.json).

## 4. Chỉ số rủi ro

| Chỉ số | Đầu vào và công thức | Đơn vị và điều kiện |
|---|---|---|
| Volatility | Từ `n` lợi suất ngày hợp lệ, `s = sqrt(sum((r_i − mean(r))²) / (n − 1))`; năm hóa `s × sqrt(252)`. | %/năm. Cần ít nhất 20 quan sát. Nếu tất cả bằng nhau thì Volatility bằng 0%; giá trị hợp lệ này được TV1 hiển thị `0,00%`, phân biệt với `null`/thiếu dữ liệu. |
| Sharpe Ratio | Với lãi suất phi rủi ro mặc định 0% cho demo, `Sharpe = mean(r) / s × sqrt(252)`. | Tỷ số không đơn vị. Cần ít nhất 20 quan sát và `s > 0`; nếu `s = 0`, `null / undefined / zero_variance`. |
| Maximum Drawdown | Bắt đầu chỉ số TWR tại 100, `I_t = I_prev × (1+r_t)`. `P_t = max(I_0, …, I_t)`, `D_t = (P_t − I_t) / P_t`, `MDD = max(D_t)`. | Độ sâu dương hoặc 0, đơn vị %. Cần chuỗi chỉ số liên tục có ít nhất một lợi suất. Số quan sát là số điểm chỉ số, kể cả mốc. Khoảng ngắt vì thiếu giá trả `{value: null, status: missing_prices, reason: missing_prices}`; khoảng ngắt do cấp vốn lại trả `{value: null, status: no_data, reason: no_nav_baseline}`. |
| Tương quan Pearson | Lợi suất mã `x_t = close_t / close_prev − 1`. Ghép hai mã theo cùng ngày phiên; mỗi lợi suất chỉ hợp lệ nếu có giá ở hai phiên XNYS liền nhau. | Tỷ số từ −1 đến 1. Đếm quan sát riêng theo từng cặp. Cần ít nhất 20 cặp; kiểm tra ngưỡng trước phương sai. Nếu dưới 20, trả `insufficient_data / insufficient_observations`; nếu đủ 20 mà một chuỗi phương sai 0, trả `undefined / zero_variance`. T14 cần metadata theo từng ô/cặp gồm hai mã, giá trị, đơn vị, `status`, `reason`, `observations` và ngày/mã thiếu giá liên quan. |
| Tập trung vốn | Tỷ trọng lớn nhất của một mã tại ngày chốt, `max(MV_i / NAV)`. Kèm tỷ trọng tiền mặt `cash / NAV`. | %. Cần NAV dương và định giá đủ các vị thế. Ví dụ DEMO 32,82%, tiền mặt 67,18%. |

### B2 · Volatility và Sharpe khi thiếu giá

Chỉ dùng lợi suất giữa hai phiên XNYS liền nhau có NAV xác định ở cả hai phiên. Không bắc cầu qua phiên thiếu giá. Giá thiếu tại phiên `d` làm mất lợi suất của chính phiên `d` và phiên kế tiếp nếu lợi suất đó cần NAV phiên `d` làm mẫu số. Nếu sau khi loại các lợi suất không hợp lệ còn ít nhất 20 mẫu, tính Volatility/Sharpe trên các mẫu còn lại, ghi số quan sát và mã/ngày thiếu giá. Dưới 20 mẫu, trả `insufficient_data / insufficient_observations`. Khi đủ mẫu nhưng phương sai bằng 0, Volatility bằng 0; Sharpe là `null / undefined / zero_variance`. Fixtures: [risk_metrics_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20_positive_variance.json) kiểm tra chỉ số có phương sai dương; [risk_metrics_missing_gap_20.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20.json) kiểm tra trường hợp phương sai 0; ca dưới ngưỡng: [missing_close.json](../../backend/tests/fixtures/missing_close.json).

### B3 · Pearson khi thiếu giá

Tạo lợi suất từng mã chỉ từ hai giá ở hai phiên XNYS liền nhau; ghép hai chuỗi theo ngày lợi suất chung và đếm riêng cho từng cặp. Không lấp giá thiếu và không bắc cầu qua khoảng trống. Kiểm tra ngưỡng trước phương sai: 19 cặp với chuỗi đứng yên trả `null / insufficient_data / insufficient_observations`; ít nhất 20 cặp với một chuỗi phương sai 0 trả `null / undefined / zero_variance`. Khi đủ mẫu và phương sai dương, tính Pearson trên các cặp hợp lệ và kèm danh sách ngày thiếu liên quan. Fixtures: [pearson_missing_gap_19.json](../../backend/tests/fixtures/pearson_missing_gap_19.json) kiểm tra 19 cặp đứng yên; [pearson_missing_gap_20_stationary.json](../../backend/tests/fixtures/pearson_missing_gap_20_stationary.json) kiểm tra đủ 20 cặp nhưng phương sai 0; [pearson_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/pearson_missing_gap_20_positive_variance.json) kiểm tra tính Pearson khi đủ cặp và phương sai dương.

Ví dụ với 20 lợi suất ngày gồm mười lần +1% và mười lần −1%, trung bình bằng 0, `s = 0.01 × sqrt(20/19)`, Volatility năm hóa xấp xỉ 16,29% và Sharpe bằng 0. Fixture [risk_sharpe_nonzero_mean_20.json](../../backend/tests/fixtures/risk_sharpe_nonzero_mean_20.json) dùng mười lần +1% và mười lần −0,50%; mean `0.0025`, `s≈0.0076948376406386557`, Sharpe năm hóa trước làm tròn `≈5.1575187832910507`, trình bày `5.16`. [pearson_nonunit_correlation_20.json](../../backend/tests/fixtures/pearson_nonunit_correlation_20.json) có 20 cặp cho `ρ=0.8`, nằm giữa 0 và 1. Nếu chuỗi Y có lợi suất gấp đôi chuỗi X trên 20 phiên chung, Pearson bằng +1. Hai mươi lợi suất bằng 0 cho Volatility 0%, Sharpe chưa xác định và tương quan với chuỗi đứng yên cũng chưa xác định.

## 5. Trạng thái và dữ liệu thiếu

| Trường hợp | Kết quả và lý do |
|---|---|
| Đủ dữ liệu và công thức tính được, kể cả kết quả bằng 0 | `ok`; lý do `null`. |
| Thiếu giá làm mất kết quả cần giá hoặc làm gián đoạn TWR/MDD | Giá trị bị ảnh hưởng là `null`, `status: missing_prices`, `reason: missing_prices`; kèm mã và ngày phiên. |
| Còn ít hơn 20 lợi suất hợp lệ hoặc cặp lợi suất | Giá trị tương ứng `null`, `insufficient_data / insufficient_observations`; ghi số mẫu còn lại. |
| Đủ mẫu nhưng Sharpe/Pearson có phương sai bằng 0 | Giá trị `null`, `undefined / zero_variance`. Volatility bằng 0 nếu chuỗi lợi suất đều bằng nhau. |
| Thiếu NAV đầu kỳ dương, gồm phiên cấp vốn lại từ NAV 0 | Lợi suất phiên `null / no_nav_baseline`; TWR/MDD của kỳ bao trùm điểm ngắt trả `value: null`, `status: no_data`, `reason: no_nav_baseline`. |
| Danh mục chưa có giao dịch | Trạng thái tổng và TWR/MDD là `no_data / no_transactions`. Volatility và Sharpe ở cấp chỉ số trả `value: null`, `status: insufficient_data`, `reason: insufficient_observations`, `observations: 0`. |

Khi có missing price nhưng Volatility/Sharpe còn ít nhất 20 lợi suất hợp lệ, vẫn tính các chỉ số này và nêu số quan sát; danh sách thiếu giá vẫn được trả. Mỗi lợi suất và cặp tương quan chỉ dùng các phiên hợp lệ liền nhau, không nối xuyên khoảng trống. TWR bị gián đoạn do thiếu giá dùng `value: null`, `status: missing_prices`, `reason: missing_prices` cho T11/T12. Hợp đồng T02 hiện có metric-level `status`, `reason`, `observations`; khi tích hợp, đối chiếu đủ ba trường này cho từng metric và từng cặp tương quan. B5/B6 về độ chính xác, đơn vị API và lỗi 409 được ghi trong [bàn giao T03](ban-giao-t03.md). Ca thiếu giá được tái hiện trong [missing_close.json](../../backend/tests/fixtures/missing_close.json).

## Ca kiểm chứng và bàn giao

Bảng dữ liệu đầu vào, kết quả kỳ vọng, phép tính kiểm chứng, lệnh chạy và trạng thái B1–B4 nằm trong [bàn giao T03](ban-giao-t03.md). T06 tiếp tục là task kế tiếp của TV3 sau khi T02 và T03 được nghiệm thu; quy tắc phân ngành cho mã thiếu ngành được giao ở T06.
