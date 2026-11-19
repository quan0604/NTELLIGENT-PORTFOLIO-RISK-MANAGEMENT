# Bàn giao T03 · Quy ước tính và dữ liệu đối chiếu

| Mục | Chi tiết |
|---|---|
| Task và phiên bản | T03 · TV3 · v3 · 2026-11-16. |
| Cơ sở triển khai | SHA đã được QA kiểm tra trước khi sửa: `13b3649406ba78f15d279033492b07e85af0f733`. |
| Trạng thái | **Chờ kiểm tra**. PR #6 đã hợp nhất; nhánh T03 đã đồng bộ `main` tại `6d7d92d0e7796a25ff844e0e2fa97e758d8803de`. TV2 cần QA độc lập trên SHA mới sau khi push. |
| Đặc tả | [Quy ước tính](quy-uoc-tinh.md) |
| GitHub | Nhánh `tv3/t03-quy-uoc-tinh`, [PR #1](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/1). |
| Phạm vi | Chỉ tài liệu T03 và fixture JSON. Không đổi OpenAPI, engine hoặc Dashboard. |

## Cách tái hiện

Từ thư mục `backend/`, mở 13 fixture đã có và 12 fixture bổ sung trong `tests/fixtures/`. Lấy dữ liệu đầu vào trước, tính lại theo `Decimal` cùng quy tắc trong đặc tả, rồi mới so `expected` và `calculation`. Các phiên phải là XNYS; lợi suất dùng hai phiên XNYS liên tiếp. Với sai số chia lặp, đối chiếu biểu thức/chữ số trước làm tròn; giá trị API chỉ làm tròn một lần theo B5.

Chạy kiểm thử nền riêng bằng `uv run --locked pytest` từ `backend/`; pytest bao gồm bộ backend sau khi đồng bộ `main`, còn fixture T03 được tái tính độc lập và không chạy trong pytest.

## Năm ca gốc đã tính lại

| Fixture | Input chính | Kết quả kỳ vọng và phép tính đối chiếu | Kết quả |
|---|---|---|---|
| [accounting_basic.json](../../backend/tests/fixtures/accounting_basic.json) | Nạp 1.000 USD; mua 5 × 100 USD phí 2; bán 2 × 120 USD phí 1; close DEMO 100 rồi 120 USD. | Sau mua: tiền mặt `1000−(5×100+2)=498`, giá vốn `5×100+2=502`. Sau bán: thu ròng `239`; giá vốn xuất `2×(502/5)=200,80`; lãi bán `38,20`; còn 3 cổ phần, giá vốn `301,20`, tiền mặt `737`, NAV `737+3×120=1.097`, UPL `58,80`. | **PASS** |
| [twr_flat_price.json](../../backend/tests/fixtures/twr_flat_price.json) | Giá 100 USD; nạp 200 USD 15/10; rút 150 USD ngày nghỉ 17/10, quy về phiên 19/10. | Các NAV: 1.000, 1.000, 1.200, 1.200, 1.050 USD. Lợi suất nạp `(1200−200)/1000−1=0%`; lợi suất rút `(1050−(−150))/1200−1=0%`. Bốn lợi suất hợp lệ đều 0%; TWR 0%. | **PASS** |
| [cash_dividend_and_fee.json](../../backend/tests/fixtures/cash_dividend_and_fee.json) | Nạp 100 USD; mua 2 × 20 USD; cổ tức 6; phí riêng 2. | Tiền mặt `60→66→64`; giá trị vị thế 40; NAV 104; dòng vốn ngoài 0; lợi suất phiên và TWR 4%. | **PASS** |
| [max_drawdown.json](../../backend/tests/fixtures/max_drawdown.json) | Chỉ số TWR 100 → 120 → 90. | Đỉnh 100, 120, 120; drawdown 0%, 0%, 25%; MDD 25%, 3 điểm chỉ số. | **PASS** |
| [missing_close.json](../../backend/tests/fixtures/missing_close.json) | Nắm 5 DEMO, thiếu close 15/10, close 110 USD ngày 16/10. | Ngày thiếu giá: cash 500, qty 5, basis 500 vẫn biết; NAV/market value/UPL/weight null. Ngày 16/10 NAV `500+5×110=1.050`; daily return null do NAV phiên trước thiếu. Còn 1 lợi suất hợp lệ, TWR/MDD bị ngắt bởi missing price. | **PASS** |

## Fixture bổ sung cho B1–B4

| Quyết định | Fixture và input | Kết quả kỳ vọng; phép tính đối chiếu | Kết quả |
|---|---|---|---|
| **B1 · Ngoài phiên** | [off_session_events.json](../../backend/tests/fixtures/off_session_events.json): mua/bán thử vào thứ Bảy 17/10; phí riêng 2 USD và cổ tức 6 USD cùng ngày gốc; giá 100 USD; phiên kế tiếp 19/10. | Mua/bán ngoài XNYS bị từ chối. Phí/cổ tức giữ `date=2026-10-17`, `sequence` 3/4, không tạo dòng vốn ngoài; được đưa vào NAV phiên 19/10. Cash `500−2+6=504`, NAV `504+5×100=1.004`; `daily_return="0.40"`, `return_unit="percent"` tức 0,40% (tỷ lệ engine `0.004`). | **PASS** |
| **B2 · Volatility/Sharpe, đủ mẫu và phương sai 0** | [risk_metrics_missing_gap_20.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20.json): giá DEMO 100 USD trên 23 phiên XNYS, thiếu close 02/11; kỳ 14/10–12/11, có NAV phiên trước kỳ. | Thiếu close 02/11 loại lợi suất 02/11 và 03/11; không nối close 30/10 sang 03/11. Còn đúng 20 return bằng 0: Volatility 0%, Sharpe null/`undefined/zero_variance`; observations 20 và missing price `DEMO/2026-11-02`. | **PASS** |
| **B2 · Volatility/Sharpe, đủ mẫu và phương sai dương** | [risk_metrics_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20_positive_variance.json): 10 return +1%, 10 return −1%, thiếu close 02/11. | Hai return quanh gap bị loại; còn đúng 20. `s=0.01×sqrt(20/19)`; Volatility năm hóa `s×sqrt(252)=16.29%`, Sharpe `0.00`; observations 20, missing `AAA/2026-11-02`. | **PASS** |
| **B3 · Pearson với 19 cặp đứng yên** | [pearson_missing_gap_19.json](../../backend/tests/fixtures/pearson_missing_gap_19.json): hai mã giá phẳng 100 USD; AAA thiếu close 02/11; 21 ngày lợi suất trong kỳ. | Bỏ cặp lợi suất 02/11 và 03/11, còn 19 cặp. Kiểm tra ngưỡng trước phương sai: trả `null / insufficient_data / insufficient_observations`, observations 19, dù hai chuỗi đứng yên. | **PASS** |
| **B3 · Pearson với 20 cặp đứng yên** | [pearson_missing_gap_20_stationary.json](../../backend/tests/fixtures/pearson_missing_gap_20_stationary.json): cùng thiết kế, kỳ dài thêm một phiên. | Cùng khoảng trống loại 2 cặp, còn 20. Đạt ngưỡng rồi kiểm tra phương sai: trả `null / undefined / zero_variance`, observations 20. | **PASS** |
| **B3 · Pearson với 20 cặp, phương sai dương** | [pearson_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/pearson_missing_gap_20_positive_variance.json): AAA có lợi suất ±1%, BBB có lợi suất tương ứng ±2%; AAA thiếu close 02/11. | Còn 20 cặp sau khi bỏ 02/11–03/11. Cả hai phương sai dương và `BBB=2×AAA`, nên `rho=+1.00`, status `ok`, observations 20; ghi missing `AAA/2026-11-02`. | **PASS** |
| **B4 · Biên kỳ và cấp vốn lại** | [period_boundary_recapitalization.json](../../backend/tests/fixtures/period_boundary_recapitalization.json): NAV 1.000 ở phiên trước kỳ; tăng lên 1.100; bán và rút để NAV về 0; nạp lại 500; giai đoạn sau giá tiền mặt đứng yên. | Kỳ bắt đầu 14/10 dùng NAV phiên trước 13/10 làm mốc: return `1100/1000−1=10%`. Ngày NAV về 0 có return 0% vì NAV trước dương. Phiên cấp vốn lại từ NAV 0 trả null/`no_nav_baseline`. Kỳ bao trùm điểm ngắt có TWR và MDD `{value: null, status: no_data, reason: no_nav_baseline}`; kỳ sau cấp vốn có một return hợp lệ 0%, TWR 0%, MDD 0%. Ca thiếu giá tiếp tục trả `{value: null, status: missing_prices, reason: missing_prices}`. | **PASS** |
| **Kiểm tra bổ sung · Thiếu tiền cùng ngày** | [insufficient_cash_same_day.json](../../backend/tests/fixtures/insufficient_cash_same_day.json): số dư đầu 0; sequence 1 mua 5 × 100 USD phí 2; sequence 2 nạp 1.000 USD cùng ngày. | Phát lại `(date, sequence)`: ngay tại giao dịch đầu, cash `0−(5×100+2)=−502`. Lỗi engine `insufficient_cash` chỉ rõ `date=2026-10-14`, `sequence=1`; khoản nạp sequence 2 không che giao dịch đầu tiên gây âm. | **PASS** |

## Bảng B1–B4 → quy tắc → fixture → kết quả

| Quyết định | Quy tắc đã ghi trong đặc tả | Fixture xác nhận | Kết quả tính lại |
|---|---|---|---|
| B1 | Mua/bán phải ở phiên XNYS; từ chối ngày ngoài phiên. Phí/cổ tức giữ ngày gốc, vào NAV phiên kế tiếp theo thứ tự sổ, dòng vốn ngoài bằng 0. | `off_session_events.json`; `twr_flat_price.json` | **PASS** — weekend trades bị từ chối; phí/cổ tức làm NAV +4 USD, `daily_return="0.40"` với `return_unit="percent"` (engine ratio `0.004`); rút cuối tuần giữ TWR 0%. |
| B2 | Chỉ lợi suất giữa hai phiên liên tiếp. Từ 20 quan sát tính trên phần còn hợp lệ; dưới 20 là insufficient; zero variance cho Volatility 0 và Sharpe undefined. | `risk_metrics_missing_gap_20_positive_variance.json`; `risk_metrics_missing_gap_20.json`; `missing_close.json` | **PASS** — đủ 20 mẫu cho Volatility 16,29%/Sharpe 0 và cho Volatility 0%/Sharpe `zero_variance`; ca thiếu close gốc còn 1 mẫu. |
| B3 | Pearson ghép theo ngày chung, đếm riêng từng cặp, không bắc cầu gap; kiểm tra ngưỡng 20 trước variance. | `pearson_missing_gap_19.json`; `pearson_missing_gap_20_stationary.json`; `pearson_missing_gap_20_positive_variance.json` | **PASS** — 19 trả insufficient; 20 đứng yên trả undefined/zero_variance; 20 cặp có phương sai dương trả Pearson +1.00. |
| B4 | Dùng NAV phiên XNYS trước kỳ làm mốc nếu dương; ngày NAV về 0 tính được nếu NAV trước dương; lần nạp lại từ NAV 0 là null; toàn kỳ qua điểm ngắt TWR/MDD `{value:null,status:no_data,reason:no_nav_baseline}`; kỳ sau tính từ return hợp lệ đầu tiên. | `period_boundary_recapitalization.json`; `missing_close.json` | **PASS** — baseline biên kỳ cho +10%; recap null/no_nav_baseline; TWR/MDD toàn kỳ có status `no_data`; kỳ sau 0%; missing-price gap có `status=missing_prices`, `reason=missing_prices`. |

## Sáu nhóm fixture bổ sung (12 ca)

| Nhóm | Fixture | Đầu vào, đáp án và phép tính tái hiện | Kết quả tính lại |
|---|---|---|---|
| **1 · Bán hết và mua lại** | [sell_all_and_rebuy.json](../../backend/tests/fixtures/sell_all_and_rebuy.json) | Mua 4×100+2 phí=402; bán hết 4×120−2 phí=478, trừ basis 402 nên realized P&L=76, quantity/basis về 0. Rút riêng 478 để cash cũng về 0. Nạp 304 rồi mua lô mới 2×150+4 phí=304; basis mới 304, average cost 152, realized P&L lũy kế vẫn 76. | **PASS** |
| **2 · Bán quá số lượng và rút quá số dư** | [insufficient_quantity.json](../../backend/tests/fixtures/insufficient_quantity.json); [insufficient_cash_overwithdrawal.json](../../backend/tests/fixtures/insufficient_cash_overwithdrawal.json) | Bán 6 khi có 5: `insufficient_quantity`, thiếu 1; từ chối sequence 3, giữ cash 495, qty 5, basis 505, realized P&L 0. Rút 130 khi có 100: `insufficient_cash`, thiếu 30 USD; từ chối sequence 2, giữ cash 100 và sổ chỉ có giao dịch nạp. | **PASS** |
| **3 · Nhập lùi ngày** | [backdated_insert_existing_trade_first_negative.json](../../backend/tests/fixtures/backdated_insert_existing_trade_first_negative.json) | Sổ đang có nạp 500 ngày 14/10 và lệnh mua đã lưu 4×100 ngày 16/10. Lệnh rút mới 250 ngày 15/10 tự nó còn 250; khi phát lại, lệnh mua đã lưu ngày 16/10 sequence 2 làm cash 250−400=−150. Trả lỗi tại `tx-buy-02`, shortfall 150; từ chối lần ghi và giữ 2 giao dịch, cash 100, qty 4, basis 400, revision không đổi. | **PASS** |
| **4 · Phân bổ** | [allocation_three_asset_types_missing_sector.json](../../backend/tests/fixtures/allocation_three_asset_types_missing_sector.json); [allocation_zero_nav.json](../../backend/tests/fixtures/allocation_zero_nav.json); [allocation_cash_only.json](../../backend/tests/fixtures/allocation_cash_only.json) | NAV 1.060 USD: AAPL/stock/Information Technology 220 (20,75%); SPY/etf/`unclassified` 180 (16,98%); GLD/gold_etf/Gold 210 (19,81%); cash 450 (42,45%). SPY thiếu ngành được gộp vào `unclassified` nhưng vẫn nằm trong NAV. Fixture riêng xác nhận NAV 0 thì mọi tỷ trọng `null`, còn danh mục chỉ có cash 250 thì tỷ trọng cash 100%. | **PASS** |
| **5 · Rủi ro khác 0 hoặc ±1** | [risk_sharpe_nonzero_mean_20.json](../../backend/tests/fixtures/risk_sharpe_nonzero_mean_20.json); [pearson_nonunit_correlation_20.json](../../backend/tests/fixtures/pearson_nonunit_correlation_20.json) | Sharpe: 20 return, mười lần +1% và mười lần −0,50%; mean ratio 0,0025, sample `s≈0.007694837640638655715925063052552316`, Sharpe năm hóa trước làm tròn `5.157518783291050700659686719132740135`, hiển thị `5.16`; Volatility năm hóa trước làm tròn `12.2151760656893306%`, hiển thị `12.22%`. Pearson: 20 cặp, centered sum products 32, sum squares 40/40, `ρ=0.8` trước làm tròn, hiển thị `0.80`. | **PASS** |
| **6 · TWR, sổ trống và giá vốn lẻ** | [twr_price_change_same_session_external_flow.json](../../backend/tests/fixtures/twr_price_change_same_session_external_flow.json); [portfolio_no_transactions.json](../../backend/tests/fixtures/portfolio_no_transactions.json); [fractional_cost_basis_partial_sale.json](../../backend/tests/fixtures/fractional_cost_basis_partial_sale.json) | Giá đổi cùng phiên nạp/rút cuối phiên: return lần lượt 10%, `1/12=8.3333…%`, 0%; TWR=`23/120=19.1666…%`, hiển thị 19.17%. Danh mục chưa giao dịch trả `no_data/no_transactions`. Mua 3 đơn vị basis 30.01 rồi bán 1: cost out=`30.01/3=10.003333…`, net proceeds 11.985, realized P&L=`1.981666…`, API làm tròn một lần thành 1.98; làm tròn cost out trước sẽ sai thành P&L 1.99. | **PASS** |

## TV2 · B5/B6 và hợp đồng liên quan

### B5 · Độ chính xác và làm tròn API

Quy tắc áp dụng cho nghiệm thu: engine giữ độ chính xác `Decimal`, không làm tròn trung gian và trả lợi suất dưới dạng tỷ lệ. API đổi sang điểm phần trăm theo đơn vị trường khi cần và làm tròn **đúng một lần** tại ranh giới API bằng `ROUND_HALF_UP`; chuỗi tiền tổng hợp, điểm phần trăm và tỷ số có đúng hai chữ số. Số lượng, đơn giá và giá đóng cửa giữ đủ độ chính xác. UI chỉ định dạng theo locale, không làm tròn lần hai. TV2 xác nhận hợp đồng và engine/API khớp quy tắc này; fixture [fractional_cost_basis_partial_sale.json](../../backend/tests/fixtures/fractional_cost_basis_partial_sale.json) bắt lỗi làm tròn sớm: đúng là realized P&L 1.98, làm tròn basis trước sẽ thành 1.99.

### B6 · Hợp đồng lỗi 409 và dữ liệu kèm theo

| Hạng mục | Quy tắc cần dùng khi triển khai/tích hợp | Người xác nhận |
|---|---|---|
| Lỗi `409` do phát lại sổ | `details[]` giữ `field` là tên trường trong body yêu cầu, cùng `sequence`, `trade_date`, `transaction_id`, `shortfall`. `transaction_id` có thể `null` nếu giao dịch gây âm chưa được lưu. `shortfall` luôn dương và có đơn vị theo mã lỗi. `insufficient_cash` tính bằng USD. `insufficient_quantity` tính bằng đơn vị số lượng của mã tài sản trong `symbol`. `field` cho biết ô nhập báo lỗi. Ví dụ, lệnh mua có `field=quantity`, `code=insufficient_cash` và `shortfall=600.00` nghĩa là thiếu 600 USD. | TV2 |
| T08 · Giao dịch ngoài phiên | Mã `non_trading_session`; chi tiết lỗi dùng cấu trúc `ErrorDetail` theo hợp đồng API. | TV2 |
| T11/T12 · TWR thiếu giá | Trả `value: null`, `status: missing_prices`, `reason: missing_prices`; kèm mã/ngày thiếu liên quan. | TV2 |
| T14 · Tương quan | Mỗi ô/cặp có metadata riêng: hai mã, `value`, `unit`, `status`, `reason`, `observations` và danh sách mã/ngày thiếu. | TV2 |
| Hiển thị Volatility | Volatility hợp lệ bằng 0 hiển thị **0,00%**, khác với `null` hoặc trạng thái thiếu dữ liệu. | TV1 |

Phạm vi PR #1 trong lượt này chỉ là tài liệu T03 và fixture. OpenAPI, engine, Dashboard cùng các kiểm tra tích hợp của T08/T11/T12/T14 thuộc nhóm sở hữu tương ứng.

## Tự kiểm tra và trạng thái QA

Kết quả độc lập: tính lại bằng `Decimal` đạt **13/13 fixture hiện có** và **12/12 fixture mới**; các khối `expected` của 13 fixture cũ không đổi. Kiểm thử nền riêng, chạy từ `backend/` sau khi đồng bộ `main`: `uv run --locked pytest` — **145 passed, 228 skipped, 373 collected**. Các ca phụ thuộc PostgreSQL bị skip do môi trường thiếu `DATABASE_URL_TEST`; một số ca còn lại tự skip khi môi trường Windows không hỗ trợ điều kiện mạng/tiến trình con. Lượt mặc định gặp `PermissionError` khi pytest dọn thư mục temp dùng chung của Windows; chạy lại cùng lệnh với `PYTEST_ADDOPTS=--basetemp=<thư-mục-tạm-riêng-trong-backend/>` đã hoàn tất với kết quả trên. Pytest không chạy hay xác nhận phép tính fixture T03.

Đây là bàn giao của Agent Implement; chưa phải QA độc lập. Đã đồng bộ PR #6 vào nhánh T03 và giữ các cập nhật T02/T05 cùng dòng T03 **Chờ kiểm tra** trong bảng tiến độ. Sau khi commit và push SHA mới, Decision Owner giao TV2 `QA TESTER` riêng để xác nhận 12 ca mới và diff trên đúng SHA. T06 là task TV3 tiếp theo sau khi T02 và T03 được nghiệm thu.
