# T21 · Giải thích thuật toán và khung kiểm thử (bản nháp T21-IMP-1)

| Mục | Chi tiết |
|---|---|
| Task | T21-IMP-1 · TV3 · Implement tài liệu |
| Nền đã xác minh | `main` @ `8eee6c142d688fad0991d1be9f4cdbed46e45aee` (merge PR #29 sau #28) |
| Nhánh | `tv3/t21-tai-lieu-thuat-toan` |
| Phạm vi | Chỉ `docs/tv3/`; không sửa fixture, oracle, đáp án, engine, API hay UI |
| Trạng thái | **Bản nháp**. T18 giai đoạn 2 và QĐ-9 trên gói G4 **chờ bổ sung trong T21-IMP-2** |
| Nguồn T18 | `tv3/t18-doi-chieu` @ `804181421ff6d20d90cb88f35bedc5c3f9e61309` (checkout tham chiếu riêng) |

Đây là tài liệu giải thích **cách engine tính** và **cách kiểm chứng**, không thay thế hợp đồng API T02/T11/T14 hay đặc tả T03. Mọi số trong tài liệu là số của fixture hoặc oracle đã chạy; phần chưa chạy được đánh dấu rõ.

> **Cảnh báo G4.** Số tỷ trọng trong tài liệu lấy từ fixture/engine tại `as_of`, dùng để giải thích và đối chiếu, nguồn được ghi rõ. **Tính năng cảnh báo tỷ trọng** là hạng mục chờ cổng G4 (T16 + T18 PASS) và T21-IMP-2; tài liệu không tuyên bố nghiệm thu G4.

## 1. Đầu vào, độ chính xác và quy tắc 6/4/2

### 1.1 Đầu vào

| Đầu vào | Kiểu/đơn vị | Ghi chú |
|---|---|---|
| Sổ giao dịch | `sequence`, `date`/`trade_date`, `type`, `symbol`, `quantity`, `price`, `amount`, `fee` | `type` ∈ `deposit`, `withdrawal`, `buy`, `sell`, `fee`, `dividend`. Mua/bán cần `symbol`, `quantity > 0`, `price > 0`; nạp/rút/phí/cổ tức dùng `amount > 0`. |
| Giá | `symbol`, `session_date`/`date`, `close`, `source` | `close` là USD/đơn vị, `Decimal`, dương; mỗi cặp mã–phiên chỉ một close. |
| Danh mục tài sản | `symbol`, `asset_type`, `sector` | `asset_type` ∈ `stock`, `etf`, `gold_etf`; ngành trống vào nhóm `unclassified`. |
| Kỳ và mốc | `period.start`, `period.end`, `as_of` | Ngày XNYS; hai biên `start`/`end` bao gồm. `as_of` là phiên chốt. |
| Tỷ giá/đơn vị | USD, %/năm, tỷ số | Không có ngoại tệ trong bản cốt lõi. |

### 1.2 Quy tắc 6/4/2

Theo ERD/T02, cột lưu là `NUMERIC(24,8)` nhưng API giới hạn chặt hơn:

| Trường | Số chữ số thập phân tối đa | Ghi chú |
|---|---:|---|
| `quantity` | **6** | Số đơn vị; phần nguyên tối đa 12 chữ số. |
| `price` | **4** | USD/đơn vị. |
| `amount`, `fee` | **2** | USD. |
| Tổng tiền, phần trăm, tỷ số ở đầu ra API | **2** | Làm tròn một lần tại biên API, `ROUND_HALF_UP`. |

- Engine dùng `Decimal` với ngữ cảnh **28 chữ số có nghĩa**; không làm tròn trung gian. Lợi suất engine là **tỷ lệ** (`0.004` = 0,40%).
- API đổi `unit=percent` sang điểm phần trăm (nhân 100) rồi lượng tử hóa **một lần** đến 0,01 bằng `ROUND_HALF_UP`; `unit=ratio` lượng tử hóa trực tiếp. UI chỉ định dạng theo locale, không làm tròn lần hai.
- Chuỗi API dùng dấu chấm thập phân; UI hiển thị dấu phẩy. `null` hiển thị **—**; số 0 hợp lệ hiển thị `0,00%`.
- Số quá 6/4/2 chữ số thập phân bị API từ chối `422 validation_error`; không cắt bớt im lặng.

## 2. Định giá NAV, tập trung vốn và NAV về 0

### 2.1 Phát lại sổ và định giá

Phát lại sự kiện theo `(date, sequence)` từ tiền mặt 0 và vị thế 0. Với mua `q` tại giá `p`, phí `f`: `cash -= q×p + f`, `Q_new = Q+q`, `B_new = B + q×p + f`. Với bán: `cash += q×p − f`; giá vốn xuất `C = q×(B/Q)` (bán hết thì `C=B`); lãi/lỗ `q×p − f − C`; `Q_new = Q−q`, `B_new = B−C`. Nạp/rút cộng/trừ tiền mặt; phí riêng trừ tiền mặt; cổ tức cộng tiền mặt.

Tại phiên chốt `t`, với mỗi mã còn giữ:

```text
MV_i = Q_i × close_i
UPL_i = MV_i − B_i
NAV_t = cash_t + Σ MV_i
w_i = MV_i / NAV_t ; w_cash = cash_t / NAV_t
largest_position = max(w_i)
```

- Thiếu close của một mã đang giữ: `MV_i`, `UPL_i`, `positions_value`, `unrealized_pnl`, `NAV` và mọi tỷ trọng cần NAV là `null`; `cash`, `quantity`, `cost_basis`, realized P&L của mã có giá vẫn xác định. Không thay giá thiếu bằng giá cũ hoặc 0.
- NAV = 0: các tỷ trọng là `null`, nhưng valuation của danh mục đã có giao dịch vẫn `data_status=ok`, `data_reason=null`. Đây là quyết định **QA-T12-01**; NAV 0 không phải missing hay no_data.
- Danh mục chỉ có tiền mặt dương: `w_cash=1` (100%), không có mã để chọn `largest_position`.
- Tập trung vốn = `max(MV_i/NAV)`; hòa giá trị lấy mã tăng dần. UI hiển thị **Tập trung vốn**, **Tỷ trọng**, **Tiền mặt**.

### 2.2 Ví dụ NAV về 0 bằng rút trọn 100 USD

Sổ: nạp 100 USD ngày 13/10; rút trọn 100 USD ngày 14/10; nạp lại 100 USD ngày 15/10. Không có vị thế, không cần giá.

| Ngày | Sự kiện | NAV cuối ngày | Dòng vốn ngoài | Daily return |
|---|---|---:|---:|---|
| 2026-10-13 | Nạp 100 | 100,00 | +100,00 | null / `no_nav_baseline` |
| 2026-10-14 | Rút 100 | **0,00** | −100,00 | **0** — `(0 − (−100))/100 − 1` |
| 2026-10-15 | Nạp lại 100 | 100,00 | +100,00 | null / `no_nav_baseline` |

- Valuation tại 14/10: `cash=0.00`, `nav=0.00`, `data_status=ok`, `data_reason=null`. NAV 0 **không** làm valuation thành `missing_prices`.
- Ngày rút trọn vẫn có return 0 vì NAV trước dương và dòng vốn xác định. Ngày nạp lại từ NAV 0 có `daily_return=null`, lý do `no_nav_baseline`.
- Kỳ 14–15/10 bao trùm điểm ngắt: TWR và MDD trả `{value: null, status: no_data, reason: no_nav_baseline}`; TWR giữ `observations=1` (return 0 ở 14/10), MDD `observations=null` vì chuỗi chỉ số bị ngắt. Kỳ chỉ sau cấp vốn lại sẽ bắt đầu từ return hợp lệ đầu tiên.
- Kết quả kiểm: [engine xác nhận](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/blob/804181421ff6d20d90cb88f35bedc5c3f9e61309/docs/tv3/t18/README.md) theo T03 B4; fixture chuẩn là [period_boundary_recapitalization.json](../../backend/tests/fixtures/period_boundary_recapitalization.json).

## 3. TWR với dòng tiền cuối ngày

Với mỗi phiên XNYS `t` trong kỳ:

```text
F_t   = tổng nạp − tổng rút quy về phiên t (USD, dòng vốn ngoài)
r_t   = (NAV_t − F_t) / NAV_prev − 1
TWR   = Π(1 + r_t) − 1
```

- `F_t` là dòng vốn ngoài, xem như **vào/ra cuối phiên**. Nạp/rút ngày nghỉ được giữ ngày gốc trong sổ và quy về phiên XNYS kế tiếp. Mua/bán/phí/cổ tức là nội bộ: `F_t=0`.
- `NAV_prev` là phiên XNYS liền trước; cần `NAV_prev > 0`. Phiên cấp vốn đầu tiên không có baseline dương → `daily_return=null`, `reason=no_nav_baseline`; return này không vào TWR.
- TWR chỉ nhân các return hữu hạn liên tục. Thiếu giá làm đứt chuỗi → TWR `null/missing_prices/missing_prices`. Kỳ bao trùm NAV 0 rồi cấp vốn lại → TWR `null/no_data/no_nav_baseline`; kỳ hoàn toàn sau cấp vốn lại bắt đầu từ return hợp lệ đầu tiên.
- `twr.observations` đếm số `daily_return` khác null, kể cả khi TWR cuối cùng null vì điểm ngắt.
- UI hiển thị **TWR cả kỳ**; `data_status` của Performance bằng `twr.status`.

Ví dụ đã tính:

| Fixture/ca | Chuỗi/neo | Raw engine | API | Quan sát |
|---|---|---|---:|---:|
| [twr_flat_price.json](../../backend/tests/fixtures/twr_flat_price.json) | Giá đứng yên; nạp/rút cuối ngày | `0` | `0.00%` | 4 |
| [twr_price_change_same_session_external_flow.json](../../backend/tests/fixtures/twr_price_change_same_session_external_flow.json) | Giá 100→110→120; nạp/rút cùng phiên | `0.1916666666666666666666666667` | `19.17%` | 3 |

## 4. Volatility và Sharpe

Với `n` lợi suất ngày hợp lệ:

```text
mean = Σr_i / n
s    = sqrt(Σ(r_i − mean)² / (n − 1))
Volatility = s × sqrt(252)
Sharpe     = (mean − rf) / s × sqrt(252),  rf = 0%
```

- Volatility đơn vị `%/năm`; Sharpe là tỷ số không đơn vị. Cần **ít nhất 20** lợi suất; dưới 20 trả `null, insufficient_data, insufficient_observations`, `observations=n`.
- Nếu `s=0` và đủ 20: Volatility là **0%** với `status=ok` (số 0 hợp lệ); Sharpe `null, undefined, zero_variance`. UI hiển thị `0,00%` cho Volatility và **—** kèm lý do cho Sharpe.
- Thiếu giá: chỉ dùng return giữa hai phiên XNYS liên tiếp có NAV xác định; không bắc cầu qua gap. Nếu còn ≥20 return hợp lệ, vẫn tính và ghi `missing_prices`; nếu <20, trả insufficient.

Các mốc đã tính lại:

| Ca | Fixture | Raw trước làm tròn | API | Quan sát/trạng thái |
|---|---|---|---:|---|
| Đủ mẫu, mean khác 0 | [risk_sharpe_nonzero_mean_20.json](../../backend/tests/fixtures/risk_sharpe_nonzero_mean_20.json): 10×(+1%), 10×(−0,50%) | mean `0.0025`; `s=0.0076948376406386557…`; Volatility `0.122151760656893306…`; Sharpe `5.1575187832910507…` | **12.22%** / **5.16** | 20 / `ok` |
| Đủ mẫu, phương sai dương, thiếu giá | [risk_metrics_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20_positive_variance.json): 10×(+1%), 10×(−1%), thiếu AAA/2026-11-02 | Volatility `0.162869014209191074…`; Sharpe `0E-26` | **16.29%** / **0.00** | 20 / `ok`; còn missing AAA/2026-11-02 |
| Đủ mẫu, phương sai 0 | [risk_metrics_missing_gap_20.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20.json): 20 return 0, thiếu DEMO/2026-11-02 | Volatility `0`; Sharpe `None` | **0.00%** / **null** | 20 / Volatility `ok`, Sharpe `undefined/zero_variance` |

## 5. Maximum Drawdown trên chỉ số TWR

MDD dùng chuỗi chỉ số TWR bắt đầu từ 100, không dùng NAV thô:

```text
I_0 = 100
I_t = I_{t−1} × (1 + r_t)
P_t = max(I_0, …, I_t)
D_t = (P_t − I_t) / P_t
MDD = max(D_t)
```

- Đơn vị %, là độ sâu dương/0. Số quan sát là số điểm chỉ số, **kể cả mốc**; ví dụ 100→120→90 có 3 điểm và MDD `30/120=0,25` → API `25.00`.
- Thiếu giá làm MDD `null/missing_prices/missing_prices`; kỳ bao trùm NAV 0 rồi cấp vốn lại → `null/no_data/no_nav_baseline`. Không nối chuỗi qua gap/điểm ngắt.
- T18 FULL có MDD `2.39%` (74 điểm); GAP-CHOT/GAP-SAU MDD `null` vì missing/period; RESTORE trở lại `2.39%`. Đây là số oracle T18, không phải suy ra từ UI.

## 6. Pearson và ma trận tương quan

Với mỗi mã, lợi suất `x_t = close_t/close_prev − 1` chỉ tính khi có close ở **hai phiên XNYS liên tiếp**. Ghép hai mã theo ngày kết thúc phiên chung:

```text
rho = Σ(dx×dy) / sqrt(Σdx² × Σdy²)
```

- Đếm cặp riêng cho từng ô; không bắc cầu qua gap, không lấp giá thiếu. Kiểm tra **ngưỡng 20 trước phương sai**:
  - `<20` cặp: `null / insufficient_data / insufficient_observations`, `observations=<n>`.
  - `≥20` cặp và một chuỗi phương sai 0: `null / undefined / zero_variance`.
  - `≥20` cặp và hai phương sai dương: hệ số `ok` (đường chéo = 1.00).
- Mỗi ô có `pair`, `as_of`, `period`, `observations`, `missing_prices`; missing làm giảm số cặp nhưng không đổi status nếu vẫn đủ 20. UI hiển thị **Tương quan Pearson**; ô đối xứng cùng giá trị.
- Pearson 0,80 đã tính: [pearson_nonunit_correlation_20.json](../../backend/tests/fixtures/pearson_nonunit_correlation_20.json) có 20 cặp; raw `0.8`, API `0.80`, 20 quan sát. Ca 19 cặp [pearson_missing_gap_19.json](../../backend/tests/fixtures/pearson_missing_gap_19.json) trả insufficient dù hai chuỗi đứng yên; ca đủ 20 nhưng phương sai 0 [pearson_missing_gap_20_stationary.json](../../backend/tests/fixtures/pearson_missing_gap_20_stationary.json) trả `undefined/zero_variance`.

## 7. Phiên XNYS, L2, as_of và missing_prices

### 7.1 Phiên XNYS

- Lịch dựng bằng `exchange_calendars` 4.13.3, từ 2015-01-02; chỉ phiên XNYS. Mua/bán ngoài phiên bị từ chối `non_trading_session`; phí/cổ tức ngoài phiên vẫn giữ ngày gốc và vào NAV phiên kế tiếp, `F_t=0`.
- `period.start`/`period.end` bao gồm hai biên; `series` chỉ gồm các phiên từ `start` hiệu lực đến `as_of`.
- Baseline là phiên XNYS ngay trước `start` hiệu lực; baseline chỉ làm mẫu số cho return đầu kỳ, không được tính như một return trong kỳ.

### 7.2 L2 · quy tắc `as_of`

L2 là quyết định `AsOf` đã chốt trong hợp đồng T14 (xem [ban-giao T14](../tv2/ban-giao-t14-hop-dong.md)):

| Trường hợp | Hành vi |
|---|---|
| Bỏ `as_of` | Dùng phiên có giá mới nhất trong kho; kho trống thì lùi về phiên XNYS gần nhất không sau hôm nay. |
| `as_of` là ngày nghỉ/cuối tuần | Lùi về phiên XNYS gần nhất **trước hoặc bằng** ngày đó. |
| `as_of` trước giao dịch đầu tiên | Không có giao dịch đến mốc: `no_data/no_transactions`; kỳ có `start=end=as_of`. |
| Thiếu close của mã đang giữ tại `as_of` | **Giữ nguyên** phiên `as_of`; báo `missing_prices` theo mã/ngày, không lùi sang phiên cũ để lấy giá. |

`as_of`/`period` là ngày XNYS, không phải ngày giao dịch gốc của sự kiện. Ngày gốc của phí/cổ tức ngoài phiên vẫn được giữ trong sổ.

### 7.3 missing_prices

- Danh sách cặp `{symbol, date}` sắp theo ngày rồi mã, tối đa 200 mục ở cấp phản hồi; tổng thật nằm ở `missing_prices_total`.
- Valuation/Allocation: mã thiếu giá làm value/UPL/NAV/tỷ trọng liên quan `null`; cash/quantity/basis/realized vẫn dùng được.
- **TWR và MDD:** không áp dụng ngưỡng 20 và **không nối chuỗi qua khoảng trống giá cần thiết**. Thiếu close tại phiên `d` làm mất return kết thúc tại `d` và return kế tiếp nếu cần NAV `d` làm mẫu số; TWR/MDD trả `null/missing_prices/missing_prices`. Kỳ bao trùm NAV 0/cấp vốn lại trả `null/no_data/no_nav_baseline`.
- **Volatility/Sharpe:** ngưỡng 20 áp dụng cho **20 lợi suất** hợp lệ. Dưới 20 trả insufficient; đủ 20 và `s=0` thì Volatility 0% `ok`, Sharpe `undefined/zero_variance`.
- **Pearson:** ngưỡng 20 áp dụng cho **20 cặp lợi suất chung** của từng ô. Dưới 20 trả insufficient; đủ 20 nhưng một chuỗi phương sai 0 trả `undefined/zero_variance`; gap chỉ làm giảm số cặp.
- UI: nhãn **Thiếu giá đóng cửa tại N cặp mã và phiên**; lý do hiển thị **Thiếu giá đóng cửa để tính kết quả.**

## 8. Nguồn dữ liệu: CSV, adapter, stub T18 và giới hạn

### 8.1 CSV

Bộ nhập yêu cầu đúng bốn cột `symbol,session_date,close,source`; `source` ∈ `csv`, `twelvedata`, `fixture`; dòng `fixture` bắt buộc `is_simulated=true`. Mã phải có trong catalog, ngày phải là phiên XNYS trong coverage, close hữu hạn dương, không trùng khóa. Kết quả nhập ghi `inserted/updated/unchanged/rejected/missing` và trạng thái `success/partial/failed`; lỗi dòng có mã/ngày. Xem [T06](ban-giao-t06.md) và [T03](ban-giao-t03.md).

### 8.2 Adapter Twelve Data

Adapter gọi `/time_series`, đọc khóa từ `TWELVE_DATA_API_KEY` phía server, không nhận khóa từ client; giới hạn 8 chữ số thập phân, retry có kiểm soát, không đưa thân phản hồi nhà cung cấp vào lỗi. `Settings` không có `base_url`; muốn thay nguồn phải dùng điểm tiêm test-only. Xem [T12 Twelve Data](ban-giao-t12-twelvedata.md).

### 8.3 Stub T18

Harness T18 dùng `app.testing.stub_app` + `StubTransport`, không mở socket; chọn kịch bản P-01/P-02/P-03 bằng `/stub/scenario`; mỗi request ghi `/stub/requests.jsonl` với khóa đã che. P-01 trả 2 giá và thiếu AAPL/2026-10-05; P-02 lỗi nhà cung cấp 400, 0 giá, giữ dữ liệu cũ; P-03 trả đủ 3 giá, AAPL/2026-10-05 = 120.33. Chỉ dùng cho kiểm thử; không phải nguồn giá thật.

### 8.4 T18 và oracle

T18 dùng fixture giả lập 75 phiên XNYS từ 03/08 đến 16/11/2026, 3 mã AAPL/GLD/SPY, 225 giá FULL, 224 giá GAP thiếu đúng AAPL/2026-10-05, 1 dòng REPAIR 120.33. Oracle độc lập tính NAV/TWR/MDD/Volatility/Sharpe/Pearson và so byte fixture/answers. Lượt T21-IMP-1 chạy:

```text
python docs/tv3/t18/oracle.py   (từ checkout 8041814)
PASS: 75 XNYS sessions; 12 events; 225/224/1 CSV rows.
FULL: NAV=17890.91; TWR n=73; Pearson 74 mỗi ô.
PASS: trade chronology, accounting checkpoints, observation counts, missing link and repaired outputs.
```

SHA-256 fixture T18: `demo.json` `1e2731…f031`; `prices-full.csv` `244089…67d3`; `prices-gap.csv` `b76bcd…1a54`; `prices-repair.csv` `03bd70…de78`; `answers.json` `f86d27…8cb5`; loader `live_t11.py` `ff6b66…8174`. Không sửa các tệp này.

### 8.5 Giới hạn phép đo

- Dữ liệu T03/T18 là **giả lập**, không phải giá thị trường; mọi so sánh chỉ đúng trong phạm vi fixture và engine.
- Không có SLA hiệu năng từ T18. QĐ-9/T12-R1 là phép đo trên bản dựng cụ thể; muốn so phải cùng tải, cùng ranh giới đo và cùng tài nguyên.
- Kết quả T18 giai đoạn 2 và QĐ-9 trên gói G4 **chưa có trong tài liệu này**; T21-IMP-2 sẽ bổ sung sau khi có gói/bản dựng được chốt. Không dùng số đo sơ bộ từ lượt khác làm số liệu bảo vệ.
- Số tỷ trọng lấy từ fixture dùng để giải thích với nguồn ghi rõ; **tính năng cảnh báo tỷ trọng** chờ G4/T21-IMP-2.

## 9. Rà soát F6/F9 theo T15-QAC-2

Hai mã **F6/F9** lấy đúng theo `REPORT_T15-QAC-2.md` mục 7; **không** dùng F9 cho T18. T18 vẫn được dẫn riêng ở mục 8 và bảng ca T18-01.

| Mã | Vị trí | Trước sửa | Đã sửa | Nguồn kiểm |
|---|---|---|---|---|
| F6 | `docs/tv3/ban-giao-t09.md:9`; `docs/tv3/ban-giao-t12.md:7` | Chỉ dẫn T03 `4cd79cc…`, chưa phân biệt nền lịch sử và quy ước `shortfall` hiện hành | Phân biệt **nền lịch sử T03 `4cd79cc…`** và **quy ước shortfall đang áp dụng `fce1c14…`**; dẫn `ban-giao-t03.md:71` mục **B6**: `insufficient_cash` tính bằng **USD**, `insufficient_quantity` tính bằng **đơn vị số lượng của mã trong `symbol`** | `REPORT_T15-QAC-2.md:125`; `git merge-base --is-ancestor fce1c14 8eee6c1` exit 0; B6 dòng 71 |
| F9 | `docs/tv3/t15-risk-engine.md:36` | Dẫn `openapi.yaml` và `mau/rui-ro.json` tại hợp đồng cũ `4c7498d…` | Dẫn `docs/hop-dong/openapi.yaml` tại `45fb0a65ffee5bb5f9703c464611a261e917633b` và `docs/hop-dong/mau/rui-ro.json` tại `e7fa65ca3d562ca2b7d8b666cbb82c3c02334e38` trên nền `8eee6c1`; `ddd1b6a…` chỉ là mốc QA lịch sử khi cần mô tả | `REPORT_T15-QAC-2.md:128`; `git log -1 --format=%H 8eee6c1 -- <tệp>` |

**Cách truy vết phiên bản hiện hành** (đã chạy trên nền `8eee6c1`):

```powershell
git log -1 --format=%H 8eee6c142d688fad0991d1be9f4cdbed46e45aee -- docs/hop-dong/openapi.yaml
# 45fb0a65ffee5bb5f9703c464611a261e917633b
git log -1 --format=%H 8eee6c142d688fad0991d1be9f4cdbed46e45aee -- docs/hop-dong/mau/rui-ro.json
# e7fa65ca3d562ca2b7d8b666cbb82c3c02334e38
git merge-base --is-ancestor fce1c149c2f0e8942da269e03a7ec919edaa5990 8eee6c142d688fad0991d1be9f4cdbed46e45aee
# exit 0
```

- `fce1c14…` là tổ tiên của ứng viên; nội dung cập nhật nằm ở `ban-giao-t03.md:71` (B6). Không dùng `4cd79cc…` làm nguồn shortfall hiện hành.
- `ddd1b6a…` là mốc T14-IMP-2 lịch sử; khi cần đối chiếu lịch sử thì dẫn, nhưng nguồn hiện hành là hai tệp tại các commit `45fb0a6…`/`e7fa65c…`.
- T18 loader/oracle vẫn ở mục 8 và T18-01, không gán F9.

## 10. Bộ ca kiểm thử và kết quả

Khung dùng cho T21-IMP-2: mỗi ca ghi **lớp** (engine/API/UI), **fixture/nguồn**, **kỳ/as_of**, **lệnh**, **giá trị trước làm tròn**, **giá trị trình bày**, **trạng thái/lý do/quan sát**, **kết quả**.

| ID | Lớp/nội dung | Fixture/nguồn | Lệnh tái hiện | Kết quả hiện tại |
|---|---|---|---|---|
| T03-01 | Accounting/NAV, mua-bán-phí | `accounting_basic.json` | `pytest tests/test_portfolio_analytics.py::test_valuation_reuses_accounting_engine_for_basic_fixture -q` | PASS (cash 737; NAV 1.097; realized 38,20) |
| T03-02 | TWR giá đứng yên, nạp/rút cuối ngày | `twr_flat_price.json` | `pytest tests/test_portfolio_analytics.py::test_flat_price_external_flows_and_off_session_withdrawal_fixture -q` | PASS — TWR raw 0, API 0.00%, 4 quan sát |
| T03-03 | TWR giá đổi + dòng vốn cuối phiên | `twr_price_change_same_session_external_flow.json` | `pytest tests/test_portfolio_analytics.py::test_price_move_and_same_session_flows_match_t03_ratio -q` | PASS — raw `0.191666…`, API 19.17%, 3 quan sát |
| T03-04 | MDD 100→120→90 | `max_drawdown.json` | `pytest tests/test_risk_engine.py::test_drawdown_from_100_120_90 -q` | PASS — raw 0,25, API 25.00%, 3 điểm |
| T03-05 | Volatility/Sharpe đủ 20, mean khác 0 | `risk_sharpe_nonzero_mean_20.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_sharpe_nonzero_mean_20]" -q` | PASS — 12,22% / 5,16; 20 quan sát |
| T03-06 | Volatility/Sharpe đủ 20, thiếu giá | `risk_metrics_missing_gap_20_positive_variance.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_metrics_missing_gap_20_positive_variance]" -q` | PASS — 16,29% / 0,00; 20 quan sát; missing AAA/02-11 |
| T03-07 | Phương sai 0 | `risk_metrics_missing_gap_20.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_metrics_missing_gap_20]" -q` | PASS — Volatility 0,00% `ok`; Sharpe `undefined/zero_variance` |
| T03-08 | Pearson 0,80 | `pearson_nonunit_correlation_20.json` | `pytest "tests/test_risk_engine.py::test_pearson_fixture[pearson_nonunit_correlation_20-20]" -q` | PASS — raw 0,8, API 0.80, 20 cặp |
| T03-09 | Pearson 19 cặp | `pearson_missing_gap_19.json` | `pytest "tests/test_risk_engine.py::test_pearson_fixture[pearson_missing_gap_19-21]" -q` | PASS — `insufficient_data/insufficient_observations`, 19 |
| T03-10 | NAV 0/cấp vốn lại; MDD qua recap | `period_boundary_recapitalization.json` | `pytest tests/test_portfolio_analytics.py::test_period_boundary_recapitalization_matches_t03_statuses tests/test_risk_engine.py::test_drawdown_at_recapitalization_boundary -q` | PASS — return 0 ngày rút; `no_nav_baseline` sau đó; MDD recap đúng fixture |
| T03-11 | Thiếu close | `missing_close.json` | `pytest tests/test_portfolio_analytics.py::test_valuation_missing_close_keeps_known_accounting_fields tests/test_portfolio_analytics.py::test_missing_price_breaks_return_link_and_twr -q` | PASS — NAV/MV/UPL null; cash/qty/basis còn; `missing_prices` |
| T18-01 | Oracle T18 tại 8041814 | `docs/tv3/t18/oracle.py` | `python docs/tv3/t18/oracle.py` | PASS — exit 0; FULL/GAP/RESTORE khớp |

Kết quả lệnh thực tế: 13 node ID trong bảng (T03-01…T03-11, gồm 4 tham số MDD recap) → **16 passed**; ba tệp đầy đủ `test_accounting_engine.py` + `test_portfolio_analytics.py` + `test_risk_engine.py` → **77 passed**; oracle T18 → **exit 0**.

## 11. Bảng tính giải thích khi bảo vệ

| Câu hỏi | Công thức/neo | Fixture/ca | Trước làm tròn | Trình bày |
|---|---|---|---|---|
| Vì sao Volatility 12,22%? | `s×√252`; 20 return +1%/−0,5% | `risk_sharpe_nonzero_mean_20` | `s=0.0076948376406386557…`; vol `0.122151760656893306…` | 12.22% |
| Vì sao Sharpe 5,16? | `mean/s×√252`; rf=0 | cùng fixture | mean `0.0025`; raw `5.1575187832910507…` | 5.16 |
| Vì sao Pearson 0,80? | `Σdxdy/√(Σdx²Σdy²)`; 20 cặp | `pearson_nonunit_correlation_20` | `0.8` | 0.80 |
| Vì sao MDD 25,00%? | Chỉ số 100→120→90; `(120−90)/120` | `max_drawdown` | `0.25` | 25.00% |
| Vì sao 16,29% / 0,00? | 10×(+1%), 10×(−1%), thiếu 1 cặp; `s×√252`; mean 0 | `risk_metrics_missing_gap_20_positive_variance` | vol `0.162869014209191074…`; sharpe `0` | 16.29% / 0.00 |
| Vì sao 0,00% không phải null? | 20 return bằng 0; Volatility `s=0` vẫn `ok` | `risk_metrics_missing_gap_20` | `0` | 0.00%; Sharpe null `zero_variance` |
| Vì sao NAV 0 vẫn `ok`? | Rút trọn 100: NAV 0, return ngày rút 0; không missing | ví dụ QA-T12-01 | NAV `0.00` | `ok / null`; TWR/MDD null nếu kỳ bao trùm recap |
| Vì sao TWR null ở GAP? | Thiếu close làm đứt chuỗi | T18 GAP-CHOT/GAP-SAU | — | `null/missing_prices`; TWR vẫn đếm 42/71 return |
| Vì sao TWR 10,73%? | Tích `(1+r_t)` trên 73 return T18 | T18 FULL | `0.10729548898599…` | 10.73% |

## 12. Rà liên kết và thuật ngữ

- Liên kết nội bộ trong tài liệu trỏ tới [T03](ban-giao-t03.md), [quy ước](quy-uoc-tinh.md), [T06](ban-giao-t06.md), [T09](ban-giao-t09.md), [T12](ban-giao-t12.md), [T15](t15-risk-engine.md), [T14](../tv2/ban-giao-t14-hop-dong.md), fixture trong `backend/tests/fixtures/`, [test_risk_engine.py](../../backend/tests/test_risk_engine.py), [openapi.yaml](../hop-dong/openapi.yaml) và UI [RiskContent.tsx](../../frontend/src/features/risk/RiskContent.tsx). Đã chạy kiểm liên kết nội bộ: **0 lỗi**.
- Thuật ngữ dùng thống nhất:

| Ý | Engine | API | UI |
|---|---|---|---|
| Tỷ lệ lợi nhuận | `twr` (ratio) | `twr.value` + `unit=percent` | **TWR cả kỳ** |
| Sụt giảm | `max_drawdown` | `metrics.max_drawdown` | **Mức sụt giảm tối đa (MDD)** |
| Tỷ trọng | `weight` (fraction) | `weight.value` + `unit=percent` | **Tỷ trọng** |
| Tương quan | `PearsonCell` | `correlation.matrix[i][j]` | **Tương quan Pearson** |
| Thiếu giá | `missing_prices` | `{symbol,date}`, tối đa 200 | **Thiếu giá đóng cửa tại …** |
| Không tính được | `None` | `null` + `status/reason/observations` | **—** + lý do |

- Không thấy xung đột thuật ngữ với `openapi.yaml`/UI: `unit=percent` là điểm phần trăm; `unit=ratio` là tỷ số; `MDD` là `max_drawdown`; `observations` là số quan sát; `data_status`/`data_reason` là trạng thái cấp phản hồi, còn `status`/`reason` là cấp chỉ số.

## 13. Chờ T21-IMP-2 và G4

| Hạng mục | Trạng thái trong bản nháp |
|---|---|
| T18 giai đoạn 2 (UI/QA tích hợp) | **Chờ bổ sung trong T21-IMP-2**; chưa dùng làm kết quả bảo vệ. |
| QĐ-9/T12-R1 trên gói G4 | **Chờ bổ sung trong T21-IMP-2**; tài liệu chỉ nêu phương pháp đo, không tuyên bố đạt. |
| Tỷ trọng / phân bổ | Số từ fixture dùng để giải thích với nguồn ghi rõ; **tính năng cảnh báo tỷ trọng** chờ quyết định G4/T21-IMP-2; không tuyên bố nghiệm thu G4. |
| Fixture/oracle/answers | Giữ nguyên theo SHA nguồn; không sửa. |

## 14. Tái hiện

```powershell
# Từ backend/ của main đã xác minh
uv run --locked pytest tests/test_risk_engine.py -q      # 29 passed
uv run --locked pytest tests/test_portfolio_analytics.py -q  # 19 passed
uv run --locked pytest tests/test_accounting_engine.py -q    # 29 passed

# Từ checkout T18 8041814
Set-Location C:\iprm-t18-imp3
python docs/tv3/t18/oracle.py                            # exit 0
```

Các phép tính trong mục 2–7 đã được chạy lại bằng engine T12/T15 trên fixture T03; lệnh và kết quả nằm trong mục 10. Không có số nào trong tài liệu được gõ tay mà không có fixture/ca tương ứng, trừ các hằng số công thức (252, 20, 100%) và giá trị T18 lấy từ oracle.

---

**Trạng thái bàn giao:** bản nháp T21-IMP-1; chờ DO TV3 rà và T21-IMP-2 bổ sung kết quả T18 giai đoạn 2/QĐ-9 G4. Không push/merge `main`; chỉ thay đổi tài liệu trong `docs/tv3/`.
