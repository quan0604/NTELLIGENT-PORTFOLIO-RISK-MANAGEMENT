# T15 · Risk Analytics Engine

T15 nhận dữ liệu đã chuẩn bị theo T03/T12. Các hàm trong `app.analytics.risk` chạy thuần Python với `Decimal` và lịch XNYS do bên gọi cung cấp.

| Hàm | Đầu vào | Đầu ra |
|---|---|---|
| `calculate_risk_metrics(performance)` | `PerformanceResult` từ `calculate_performance` | `volatility`, `sharpe`, `max_drawdown` theo kỳ của T12 |
| `calculate_pearson(symbols, xnys_sessions=..., prices=..., period_start=..., period_end=...)` | Các mã phân biệt theo thứ tự bên gọi, lịch phiên và giá đóng cửa, kỳ bao gồm hai đầu | Ma trận vuông dạng tuple theo thứ tự mã đã truyền |
| `calculate_concentration(allocation)` | `PortfolioAllocation` từ `calculate_allocation` tại `as_of` | `largest_position_symbol`, `largest_position`, `cash_weight`, `by_symbol`, `by_sector` |

Với TWR và Pearson, truyền lịch XNYS liên tục và kèm phiên liền trước đầu kỳ nếu có. Mốc trước kỳ chỉ dùng làm mẫu số cho lợi suất đầu kỳ. Pearson nhận các dạng bản ghi giá của Accounting Engine, gồm danh sách hoặc iterable dòng giá và mapping có ngày. Các bản ghi dùng ngày phiên, kiểu `date` hoặc chuỗi ISO. Khi thiếu giá, truyền tập giá thực sự có cho các mã và phiên tương ứng.

## Công thức và fixture tính tay

| Chỉ số | Phép tính và cách đếm |
|---|---|
| Volatility | Trên `n` lợi suất TWR ngày xác định, tính `s = sqrt(sum((r - mean)²) / (n - 1))` rồi nhân `sqrt(252)`. |
| Sharpe | Tính `mean / s × sqrt(252)` với lãi suất phi rủi ro bằng 0. |
| Maximum Drawdown | T12 dựng chỉ số TWR từ mốc tương đương 100. Sau mỗi lợi suất, cập nhật đỉnh lũy kế và tính `(đỉnh - chỉ số) / đỉnh`. Dùng độ sâu lớn nhất theo B4. Số quan sát của kết quả tính được là số điểm chỉ số, gồm mốc. |
| Pearson | Với mỗi mã, tính `(close_t - close_prev) / close_prev` trên hai phiên liền nhau. Ghép theo cùng ngày kết thúc phiên. Tính `sum(dx × dy) / sqrt(sum(dx²) × sum(dy²))`, với `dx`, `dy` là độ lệch so với trung bình trên chính các cặp hợp lệ. Đường chéo áp dụng cùng quy tắc ngưỡng và phương sai. |
| Tập trung vốn | Dùng tỷ trọng vị thế, nhóm ngành và tiền mặt từ T12. Mẫu số là NAV. Vị thế lớn nhất được chọn theo giá trị USD khi NAV dương, đồng hạng lấy mã tăng dần. Nhóm ngành trống có khóa `unclassified`. Danh mục chỉ có tiền mặt dương trả tỷ trọng tiền mặt 1. |

Volatility, Sharpe và Pearson cần ít nhất 20 quan sát hoặc cặp quan sát. Kiểm tra ngưỡng trước phương sai. Khi phương sai bằng 0 và đủ mẫu, Volatility có giá trị 0 với trạng thái `ok`, còn Sharpe và Pearson trả `null / undefined / zero_variance`. Giá thiếu ở phiên `d` làm mất liên kết lợi suất kết thúc tại `d` và phiên kế tiếp khi các liên kết đó nằm trong kỳ. MDD đi qua khoảng thiếu giá trả `missing_prices`, và MDD bắc qua cấp vốn lại trả `no_data / no_nav_baseline`. Với kỳ có mốc NAV mới dùng được, T12 dựng lại đoạn liên tục theo B4.

Các fixture T03 tại [backend/tests/fixtures](../../backend/tests/fixtures) chứa dữ liệu và phép kiểm chứng. Mười lợi suất +1% và mười lợi suất −0,50% cho trung bình 0,0025 và độ lệch chuẩn mẫu xấp xỉ 0,00769484. Kết quả hiển thị là 12,22%/năm và Sharpe 5,16. Fixture Pearson 0,80 có tổng tích lệch tâm 0,0032 và hai tổng bình phương đều là 0,0040. Chuỗi TWR 100 → 120 → 90 cho độ sâu `30 / 120 = 0.25`. Fixture [risk_drawdown_recovered_close.json](../../backend/tests/fixtures/risk_drawdown_recovered_close.json) bổ sung ca MDD 4,76% với NAV gốc đã phục hồi là 1.050 và NAV cuối là 1.000. Ca tập trung `accounting_basic` dùng NAV 1.097 USD, DEMO 360 USD và tiền mặt 737 USD.

## Trường để TV2 ánh xạ sang T14

- Mỗi `RiskMetric` có `value`, `unit`, `period_start`, `period_end`, `observations`, `status`, `reason` và `missing_prices`. Hai ngày của tỷ trọng cùng bằng `as_of`. Danh sách thiếu giá dùng `MissingPrice(symbol, date)`, bỏ trùng và sắp theo ngày rồi theo mã.
- Giá trị tính toán là `Decimal` theo độ chính xác 28 chữ số có nghĩa của T12. `unit="percent"` mô tả đơn vị **khi trình bày**. Ví dụ, giá trị MDD trong engine là `Decimal("0.25")`, còn giá trị API là `"25.00"`. T14 nhân 100 với các giá trị có `unit="percent"`, rồi lượng tử hóa một lần đến 0,01 bằng `ROUND_HALF_UP`. Với `unit="ratio"`, lượng tử hóa trực tiếp. Giữ `null` khi giá trị không xác định.
- `PearsonCell.symbols` chứa hai mã theo thứ tự hàng và cột. T14 có thể biểu diễn hai mã bằng vị trí trong `correlation.symbols`. Ô chứa danh sách thiếu của hai mã, kể cả ngày làm mẫu số trước kỳ nếu liên quan. Ví dụ ô AAA–BBB của `pearson_missing_gap_20_positive_variance` có hệ số 1, 20 cặp, `ok` và `missing_prices=[{symbol: AAA, date: 2026-11-02}]`.
- Các mốc kỳ HTTP, giới hạn 20 mã, `symbols_total`, trạng thái ma trận và `data_status` cấp phản hồi, danh sách thiếu giá tối đa 200 mục ở cấp phản hồi, nguồn giá và nhận diện dữ liệu mô phỏng thuộc ánh xạ T14. TV2 lấy tập mã từ phân bổ tại `as_of` và truyền cùng thứ tự sẽ xuất ra `correlation.symbols`.

## Đối chiếu cần DO TV3 chốt cho T14

Đối chiếu với [openapi.yaml](../hop-dong/openapi.yaml) tại `45fb0a65ffee5bb5f9703c464611a261e917633b` và [mau/rui-ro.json](../hop-dong/mau/rui-ro.json) tại `e7fa65ca3d562ca2b7d8b666cbb82c3c02334e38` — hai commit chỉnh gần nhất của từng tệp trên nền `8eee6c142d688fad0991d1be9f4cdbed46e45aee`. Khi cần mô tả đúng mốc QA lịch sử T14-IMP-2, dẫn `ddd1b6aa52537968e96223243e9b6ff521599df2`; đây **không phải** nguồn hiện hành.

Cách truy vết phiên bản hiện hành: `git log -1 --format=%H 8eee6c142d688fad0991d1be9f4cdbed46e45aee -- docs/hop-dong/openapi.yaml` trả `45fb0a65…`; cùng lệnh với `docs/hop-dong/mau/rui-ro.json` trả `e7fa65ca…`. Nguồn rà là `REPORT_T15-QAC-2.md` mục 7, F9.

1. **Danh mục chỉ có tiền mặt.** Ví dụ T14 kỳ 13–14/10 trả 0 mẫu cho Volatility/Sharpe và MDD `no_data / no_positions`. Theo B4, NAV 250 ngày 13/10 là mốc cho lợi suất 0 ngày 14/10, tức 1 mẫu. MDD bằng 0, có 2 điểm chỉ số. `no_positions` áp dụng ở vị thế lớn nhất và ma trận rỗng.
2. **Mốc NAV bằng 0.** Mô tả `getRisk` gắn NAV gốc không dương với đứt chuỗi. B4 vẫn dựng chuỗi khi NAV dương đầu tiên trong kỳ làm mốc cho lợi suất tiếp theo. Kỳ 16–19/10 trong fixture cấp vốn lại cho MDD 0 với 2 điểm. Kỳ bao trùm cả hai đoạn trả `no_data / no_nav_baseline`.
3. **Phương sai bằng 0.** Câu mô tả ngưỡng trong `getRisk` dùng `undefined` chung, còn ví dụ T14 và T03 cùng cho Volatility 0 với `ok`. Cần làm rõ ngoại lệ Volatility trong văn bản hợp đồng.
4. **MDD chưa có giao dịch.** T12 trả bộ đếm 0 với `no_transactions`. Ví dụ T14 dùng `null`. Đây là lựa chọn biểu diễn số quan sát ở biên HTTP.
5. **Hai quy tắc ở `as_of`.** Mô tả tỷ trọng cần phân biệt tiền mặt dương với NAV 0. Khi cần giới hạn 20 mã nhưng một số vị thế thiếu giá chốt, T14 cần chốt cách xếp mã chưa định giá. Engine trả trạng thái thiếu giá cho tỷ trọng và nhận danh sách mã Pearson do bên gọi chọn.
