# T21 · Giải thích thuật toán và khung kiểm thử (hoàn thiện T21-IMP-2)

| Mục | Chi tiết |
|---|---|
| Task | T21-IMP-2 · TV3 · Hoàn thiện tài liệu thuật toán và kết quả kiểm thử |
| Nền đã xác minh | `main` @ `8eee6c142d688fad0991d1be9f4cdbed46e45aee` (merge PR #29 sau #28) |
| Nhánh | `tv3/t21-tai-lieu-thuat-toan` |
| Phạm vi | Chỉ `docs/tv3/t21-thuat-toan.md`; không sửa fixture, oracle, đáp án, engine, API hay UI |
| Trạng thái | **Hoàn thiện**. G4 đã được Leader xác nhận 08:30 +07 ngày 21/11/2026; `T18-QAC-1` giai đoạn 2 **PASS sau S3** theo Hồ sơ 50; `T21-QAC-1` **PASS kỹ thuật vòng 2** trên `c53b20f`; chờ DO TV3 chốt SHA phát hành |
| Nguồn nghiệm thu | **Hồ sơ 50** — Quyết định nghiệm thu T18 sau S3 ([bản sao QA kèm theo](file:///C:/iprm-t18-qac1-gd2-out/BIEN_BAN_T18-QAC-1_GD2.md)); **Hồ sơ 45** — Mốc Leader xác nhận G4 08:30 +07 ngày 21/11/2026 ([bản sao G4 kèm theo](file:///C:/iprm-t17-do-d8d11e6-pack5/sh/MANIFEST.txt)) |
| Nguồn T18 | `tv3/t18-doi-chieu` @ `804181421ff6d20d90cb88f35bedc5c3f9e61309` |
| Bằng chứng T18 giai đoạn 1 | `C:\iprm-t18-imp4-evidence` (T18-IMP-4) |
| Bằng chứng T18 giai đoạn 2 (IMP) | `C:\iprm-t18-imp5b-evidence` (T18-IMP-5 lượt 2, ZIP G4) |
| Bằng chứng T18 giai đoạn 2 (QA) | `C:\iprm-t18-qac1-gd2-out` (T18-QAC-1 S2/S3) |

Các liên kết **bản sao bằng chứng kèm theo** mở tệp trong workspace; **Hồ sơ 45/50 gốc do DO TV3/Leader phát hành ngoài workspace**, không thay thế bằng bản sao. Đã kiểm tra mở được trên môi trường hiện tại.

Đây là tài liệu giải thích **cách engine tính** và **cách kiểm chứng**, không thay thế hợp đồng API T02/T11/T14 hay đặc tả T03. Mọi số trong tài liệu là số của fixture, oracle hoặc bằng chứng T18 đã chạy; nguồn được ghi cạnh bảng.

> **Mốc G4.** Leader xác nhận G4 lúc 08:30 +07 ngày 21/11/2026 (**Hồ sơ 45**). Số tỷ trọng trong tài liệu lấy từ fixture/engine tại `as_of`, dùng để giải thích và đối chiếu, nguồn ghi rõ; **tính năng cảnh báo tỷ trọng** theo mốc G4 này. Tài liệu không thay đổi hợp đồng hay kết quả QA độc lập.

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

MDD dùng chuỗi chỉ số TWR **cơ sở 1** (không dùng NAV thô). Ví dụ minh họa trong tài liệu nhân 100 để dễ đọc; hai cách cho cùng tỷ lệ:

```text
I_0 = 1
I_t = I_{t−1} × (1 + r_t)
P_t = max(I_0, …, I_t)
D_t = (P_t − I_t) / P_t
MDD = max(D_t)
```

- **Engine:** `I_0=1`. Với chuỗi minh họa 100→120→90, engine dùng 1→1,2→0,9; MDD `(1,2−0,9)/1,2=0,25`. Nhân cả chuỗi với 100 cho cùng `30/120=0,25` → API `25.00`. MDD là tỷ lệ, không phụ thuộc mốc cơ sở.
- Đơn vị %, là độ sâu dương/0. Số quan sát là số điểm chỉ số, **kể cả mốc**; ví dụ minh họa 100→120→90 có 3 điểm.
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
- T18-IMP-5 lượt 2 trên ZIP G4 (`8eee6c1`) đã PASS bốn lớp UI/engine/API và QĐ-9; `T18-QAC-1` giai đoạn 2 đã **PASS sau S3** theo **Hồ sơ 50**. Số đo IMP và QA được ghi riêng ở mục 10–12; `T21-QAC-1` **PASS kỹ thuật vòng 2** trên `c53b20f`, chờ DO TV3 chốt SHA phát hành.
- Số tỷ trọng lấy từ fixture dùng để giải thích với nguồn ghi rõ; **tính năng cảnh báo tỷ trọng** theo mốc G4 đã xác nhận.

## 9. Rà soát F6/F9 theo T15-QAC-2

Hai mã **F6/F9** lấy đúng theo [REPORT_T15-QAC-2.md](file:///C:/iprm-t15-qa2-out/REPORT_T15-QAC-2.md) mục 7; **không** dùng F9 cho T18. T18 vẫn được dẫn riêng ở mục 8 và bảng ca T18-01.

| Mã | Vị trí | Trước sửa | Đã sửa | Nguồn kiểm |
|---|---|---|---|---|
| F6 | `docs/tv3/ban-giao-t09.md:9`; `docs/tv3/ban-giao-t12.md:7` | Chỉ dẫn T03 `4cd79cc…`, chưa phân biệt nền lịch sử và quy ước `shortfall` hiện hành | Phân biệt **nền lịch sử T03 `4cd79cc…`** và **quy ước shortfall đang áp dụng `fce1c14…`**; dẫn `ban-giao-t03.md:71` mục **B6**: `insufficient_cash` tính bằng **USD**, `insufficient_quantity` tính bằng **đơn vị số lượng của mã trong `symbol`** | `REPORT_T15-QAC-2.md:125`; `git merge-base --is-ancestor fce1c14 8eee6c1` exit 0; B6 dòng 71 |
| F9 | `docs/tv3/t15-risk-engine.md:36` | Dẫn `openapi.yaml` và `mau/rui-ro.json` tại hợp đồng cũ `4c7498d…` | Dẫn `docs/hop-dong/openapi.yaml` tại `45fb0a65ffee5bb5f9703c464611a261e917633b` và `docs/hop-dong/mau/rui-ro.json` tại `e7fa65ca3d562ca2b7d8b666cbb82c3c02334e38` trên nền `8eee6c1`; `ddd1b6a…` chỉ là mốc QA lịch sử khi cần mô tả | `REPORT_T15-QAC-2.md:128`; `git log -1 --format=%H 8eee6c1 -- <tệp>` |

Nguồn chi tiết F6/F9: **REPORT_T15-QAC-2.md**, **mục 7**, **dòng 125** (F6) và **dòng 128** (F9); đường dẫn `C:\iprm-t15-qa2-out\REPORT_T15-QAC-2.md`. Đã đọc trực tiếp tệp tại đường dẫn này trên host QA; quyền đọc bình thường, không cần token.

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

Mỗi ca ghi **kỳ vọng**, **thực tế**, **cách tái hiện** và **nguồn bằng chứng**. Kết quả được tách theo giai đoạn: CSV/idempotency/stub giai đoạn 1 (T18-IMP-4), bốn lớp UI/engine/API cùng QĐ-9 giai đoạn 2 (T18-IMP-5 lượt 2 trên G4) và QA độc lập S2/S3 (T18-QAC-1). Phần engine T03/T12/T15 được giữ riêng ở mục 10.4 để làm nền giải thích.

### 10.1 Giai đoạn 1 — CSV, idempotency, stub (T18-IMP-4)

Nguồn: `C:\iprm-t18-imp4-evidence`; stack `iprm-t18-imp4`, backend `main` `8b8e987…`, loader `8041814…`. Giai đoạn này **không** phải kiểm UI hay QĐ-9. Tái hiện: `python C:\iprm-t18-imp4-work\csv_cases.py`, `python C:\iprm-t18-imp4-work\transactions_case.py`, `python C:\iprm-t18-imp4-work\p_cases.py`; bằng chứng tương ứng bên dưới.

| ID | Nội dung | Kỳ vọng | Thực tế | Nguồn |
|---|---|---|---|---|
| CSV-01 | FULL lần 1 | 225 insert; 0 update/unchanged/reject; 225 khóa; `success` | 225/0/0/0; 225 khóa; `success` | `live-evidence.json`, `csv-cases.json` |
| CSV-02 | FULL lần 2 | 0 insert/update; 225 unchanged; 225 khóa; `success` | 0/0/225/0; 225 khóa; `success` | cùng nguồn |
| CSV-03 | GAP | 224 insert; thiếu đúng AAPL/2026-10-05; `partial`; 224 khóa | 224/0/0/1; 224 khóa; `partial` | cùng nguồn |
| CSV-04 | RESTORE | 1 insert; AAPL/2026-10-05 = 120.33; 225 khóa; `success` | 1/0/0/0; 120.33; 225 khóa; `success` | cùng nguồn |
| TX-01 | 12 giao dịch + replay | Lượt đầu 12×201 không replay; lượt hai 12×201 replay, **cùng ID**; sổ 12; cash 8148.60; 30 AAPL/9 GLD/14 SPY | 12×201; 12 replay cùng ID; 12 giao dịch; 8148.60; 30/9/14 | `transactions-case.json` |
| P-01 | Stub price sync | HTTP 202; `partial`; ghi 2 giá; thiếu AAPL/2026-10-05 | 202; `partial`; 2 giá; missing AAPL/10-05 | `p-cases.json`, `p-requests.jsonl` |
| P-02 | Stub lỗi nhà cung cấp | HTTP 202; `failed`; 0 giá; giữ nguyên 2 giá cũ | 202; `failed`; 0 thêm; vẫn 2 giá | cùng nguồn |
| P-03 | Stub đủ giá | HTTP 202; `success`; thêm AAPL 120.33; 3 khóa | 202; `success`; +1; 120.33; 3 khóa | cùng nguồn |
| P-03R | Chạy lại P-03 | HTTP 202; `success`; 0 thêm; vẫn 3 khóa | 202; `success`; 0 thêm; 3 khóa | cùng nguồn |

`p-requests.jsonl` có 4 dòng, khóa nhà cung cấp đã che; CSV/transaction/stub đều không ghi cookie hay mật khẩu.

### 10.2 Giai đoạn 2 — bốn lớp và QĐ-9 trên G4 (T18-IMP-5 lượt 2)

Nguồn: `C:\iprm-t18-imp5b-evidence`; ZIP G4 `8eee6c1` (`f73f1ae…`), 341 tệp; stack `iprm-t18-imp5b`, loader `8041814…`, revision `0005_login_attempts`.

| Lớp/ca | Kỳ vọng | Thực tế | Nguồn |
|---|---|---|---|
| FULL, GAP-CHOT, GAP-SAU, RESTORE — engine | Khớp answers T18 sau làm tròn | 4/4 ca đúng; 76/76 check engine/API cùng khớp kỳ vọng | `case4-comparison.json`, `api-engine.json` |
| API `/valuation`, `/performance`, `/allocation`, `/risk` | HTTP 200, payload khớp engine | 16/16 request 200; 76/76 check API khớp engine/kỳ vọng | `api-engine.json`, `ui-comparison.json` |
| UI Dashboard (NAV/TWR/phân bổ) | Định dạng và trạng thái đúng từng ca | 4/4 ca đúng | `ui-*.json`, ảnh `ui-*-dashboard.png` |
| UI Risk (MDD/tập trung/tương quan) | 3×3 ô, 6 cặp duy nhất; status/reason đúng | 4/4 ca đúng (9 ô/ca) | `ui-summary.md`, `ui-comparison.json` |
| **Tổng IMP Dashboard + Risk** | 26 check/ca × 4 ca | **104/104 phép đối chiếu IMP** | `ui-comparison.json` |
| QĐ-9/T12-R1 | Median engine ≤ 20,0 s | **7,158995 s**; HTTP riêng **18,586347 s** | `perf-engine.json`, `perf-http.json` |

UI dùng cùng danh mục 12 giao dịch, kỳ `ALL`; Dashboard đọc API thật, Risk gọi `getRisk`. **104/104 là tổng số phép đối chiếu của lượt IMP trên Dashboard và Risk** (26 check/ca × 4 ca), không phải riêng Risk. Tái hiện giai đoạn 2: `python C:\iprm-t18-imp5b-work\api_engine.py`, `python C:\iprm-t18-imp5b-work\run_ui.py`, `python C:\iprm-t18-imp5b-work\evaluate_ui.py`; QĐ-9: `perf_setup.py`, `perf_engine.py`, `perf_http.py`. Bảng chi tiết ở mục 11; số QĐ-9 và môi trường ở mục 12.

### 10.3 QA T18-QAC-1 giai đoạn 2 — S2/S3 (đã nghiệm thu)

**Trạng thái:** **PASS sau S3** theo **Hồ sơ 50**, DO TV3 nghiệm thu; đây là QA độc lập của TV2, không dùng kết quả IMP thay QA. `T21-QAC-1` **PASS kỹ thuật vòng 2** trên `c53b20f`, chờ DO TV3 chốt SHA phát hành. Nguồn: `C:\iprm-t18-qac1-gd2-out` (báo cáo S2/S3, `evidence\s2`, `evidence\s3`, `evidence-manifest-s2-sha256.txt`, `evidence-manifest-s3-sha256.txt`).

| Lớp | S2 — 4 trạng thái | S3 — GAP-CHOT, `as_of=2026-10-05` | Nguồn |
|---|---|---|---|
| Engine trực tiếp | **219/219** (FULL 57/57, GAP-CHOT 48/48, GAP-SAU 57/57, RESTORE 57/57) | **11/11** mục rủi ro khớp oracle | `evidence\s2\compare-layers.json`, `evidence\s3\compare-engine-risk-asof-vs-oracle.json` |
| API qua HTTPS edge | **219/219** (cùng phân bố 57/48/57/57) | **11/11** khớp oracle; trả HTTP **200** | `evidence\s2\api-*.json`, `evidence\s3\risk-api-asof-1005.json` |
| UI Dashboard + Risk | **63/63 ô chính** (FULL 15, GAP-CHOT 17, GAP-SAU 16, RESTORE 15) + **15/15** ở lượt trở lại FULL | **18/18 ô Risk UI** | `evidence\s2-ui\*.md`, `evidence\s3-ui\GAP-CHOT-asof-ui.md` |

**S3 · GAP-CHOT trên kho GAP còn giá đến 16/11:**

- Kho có **224 dòng**, từ 2026-08-03 đến 2026-11-16; AAPL thiếu đúng 2026-10-05; có **90 dòng sau ngày chốt**.
- Risk gọi `GET /risk?period=ALL&as_of=2026-10-05` → **HTTP 200**; response `as_of=2026-10-05`, `period.end=2026-10-05`, `data_status=missing_prices`.
- UI hiện **Phiên chốt XNYS 2026-10-05**, kỳ **2026-08-04 – 2026-10-05**, cảnh báo **Thiếu giá đóng cửa tại 1 cặp mã và phiên**; MDD/weights `—`; Volatility 15,82%/42, Sharpe 2,75/42; tương quan AAPL/GLD −0,03 (43), AAPL/SPY −0,20, GLD/SPY 0,07; cặp thiếu AAPL · 2026-10-05.
- Kết quả 18/18 ô UI khớp; giá sau 10-05 không làm đổi kết quả rủi ro.

**Loại bằng chứng:** S2/S3 dùng **văn bản đọc từ UI và log request** (`*-ui.md`, `request-log.jsonl`), không có ảnh. Ảnh `ui-*.png` chỉ thuộc lượt IMP. QĐ-9 QA (6,346352 s engine / 17,319476 s HTTP) ở mục 12.2.

### 10.4 Regression engine T03/T12/T15

| ID | Ca/fixture | Lệnh tái hiện | Kỳ vọng / thực tế |
|---|---|---|---|
| T03-01 | `accounting_basic.json` | `pytest tests/test_portfolio_analytics.py::test_valuation_reuses_accounting_engine_for_basic_fixture -q` | cash 737; NAV 1.097; realized 38,20 — PASS |
| T03-02 | `twr_flat_price.json` | `pytest tests/test_portfolio_analytics.py::test_flat_price_external_flows_and_off_session_withdrawal_fixture -q` | TWR raw 0/API 0.00%; 4 quan sát — PASS |
| T03-03 | `twr_price_change_same_session_external_flow.json` | `pytest tests/test_portfolio_analytics.py::test_price_move_and_same_session_flows_match_t03_ratio -q` | raw `0.191666…`/API 19.17%; 3 quan sát — PASS |
| T03-04 | `max_drawdown.json` | `pytest tests/test_risk_engine.py::test_drawdown_from_100_120_90 -q` | raw 0,25/API 25.00%; 3 điểm — PASS |
| T03-05 | `risk_sharpe_nonzero_mean_20.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_sharpe_nonzero_mean_20]" -q` | 12,22%/5,16; 20 quan sát — PASS |
| T03-06 | `risk_metrics_missing_gap_20_positive_variance.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_metrics_missing_gap_20_positive_variance]" -q` | 16,29%/0,00; 20 quan sát; missing AAA/02-11 — PASS |
| T03-07 | `risk_metrics_missing_gap_20.json` | `pytest "tests/test_risk_engine.py::test_volatility_and_sharpe[risk_metrics_missing_gap_20]" -q` | Volatility 0,00% `ok`; Sharpe `undefined/zero_variance` — PASS |
| T03-08 | `pearson_nonunit_correlation_20.json` | `pytest "tests/test_risk_engine.py::test_pearson_fixture[pearson_nonunit_correlation_20-20]" -q` | raw 0,8/API 0.80; 20 cặp — PASS |
| T03-09 | `pearson_missing_gap_19.json` | `pytest "tests/test_risk_engine.py::test_pearson_fixture[pearson_missing_gap_19-21]" -q` | `insufficient_data/insufficient_observations`; 19 — PASS |
| T03-10 | `period_boundary_recapitalization.json` | `pytest tests/test_portfolio_analytics.py::test_period_boundary_recapitalization_matches_t03_statuses tests/test_risk_engine.py::test_drawdown_at_recapitalization_boundary -q` | return 0 ngày rút; `no_nav_baseline`; MDD recap — PASS |
| T03-11 | `missing_close.json` | `pytest tests/test_portfolio_analytics.py::test_valuation_missing_close_keeps_known_accounting_fields tests/test_portfolio_analytics.py::test_missing_price_breaks_return_link_and_twr -q` | NAV/MV/UPL null; cash/qty/basis còn; `missing_prices` — PASS |
| T18-01 | `docs/tv3/t18/oracle.py` @8041814 | `python docs/tv3/t18/oracle.py` | exit 0; FULL/GAP/RESTORE khớp — PASS |

Kết quả lệnh: 13 node ID (16 test do 4 tham số recap) → **16 passed**; ba tệp `test_accounting_engine.py` + `test_portfolio_analytics.py` + `test_risk_engine.py` → **77 passed**; oracle T18 → **exit 0**.

## 11. Đối chiếu FULL, GAP-CHOT, GAP-SAU, RESTORE

Cùng danh mục 12 giao dịch, cùng fixture T18, kỳ `ALL`; giá trị dưới đây là **sau định dạng**, khớp ở cả bốn lớp (kỳ vọng = engine = API = UI). UI Risk hiển thị ma trận **3×3 = 9 ô**; đối chiếu **6 cặp duy nhất** (3 đường chéo và 3 cặp chéo; ô đối xứng cùng giá trị). Mỗi ca có **26 check**; **104/104 là tổng phép đối chiếu IMP trên Dashboard và Risk**, không phải số của QA. QA S2/S3 dùng bộ kiểm riêng ở mục 10.3.

| Ca | Khoảng giá | Kỳ | `as_of` | NAV | TWR | MDD | Tỷ trọng AAPL/GLD/SPY | Lớn nhất | Tương quan AAPL/GLD, AAPL/SPY, GLD/SPY | Ô UI | Thiếu giá / hồi phục |
|---|---|---|---|---|---|---|---|---|---:|---|
| FULL | 225 giá, đủ 75 phiên | ALL | 2026-11-16 | 17.890,91 USD | +10,73% | 2,39% | 22,19% / 9,66% / 22,60% | SPY 22,60% | −0,08, −0,24, 0,12 | 9 | không |
| GAP-CHOT | GAP — IMP engine/API: **134 dòng**, phiên giá cuối **2026-10-05** | ALL | 2026-10-05 | — | — | — | — | — | −0,03, −0,20, 0,07 | 9 | AAPL 10-05; NAV/TWR/MDD/weights `—` |
| GAP-SAU | GAP, đến 11-16 | ALL | 2026-11-16 | 17.890,91 USD | — | — | 22,19% / 9,66% / 22,60% | SPY 22,60% | −0,06, −0,22, 0,12 | 9 | AAPL 10-05; TWR/MDD `—` |
| RESTORE | FULL, có 10-05 = 120,33 | ALL | 2026-11-16 | 17.890,91 USD | +10,73% | 2,39% | 22,19% / 9,66% / 22,60% | SPY 22,60% | −0,08, −0,24, 0,12 | 9 | trở lại FULL |

**Ví dụ chọn ngày 05/10 trên kho GAP còn giá đến 16/11 — QA S3.** QA S3 nạp `gap-first` với **224 dòng**, phiên cuối **2026-11-16**, trong đó có **90 dòng sau ngày chốt**. Đặt `as_of=2026-10-05` trên Risk:

- Risk gọi `GET /risk?period=ALL&as_of=2026-10-05` → **HTTP 200**.
- Kỳ hiệu lực 04/08–05/10; AAPL/2026-10-05 thiếu; các giá sau 05/10 **không làm đổi kết quả**.
- Kết quả QA S3: **11/11 engine**, **11/11 API**, **18/18 ô UI**; MDD/weights `—`, correlation AAPL/GLD −0,03 (43), AAPL/SPY −0,20, GLD/SPY 0,07; cảnh báo AAPL · 2026-10-05.
- Nguồn: `C:\iprm-t18-qac1-gd2-out\BIEN_BAN_T18-QAC-1_GD2_S3_GAPCHOT.md`, `evidence\s3\*`, `evidence\s3-ui\GAP-CHOT-asof-ui.md`.

Trong bảng IMP, Dashboard không có ô chọn `as_of`; để chụp GAP-CHOT ở 05/10, thủ tục UI tạm giới hạn các dòng giá T18 còn **134 dòng**, phiên cuối 10/05. Risk có ô ngày chốt và gọi đúng `as_of=2026-10-05`. Sau RESTORE, kho trở lại 225 dòng; không sửa fixture gốc. Đây là khác biệt **công cụ UI** (Dashboard lấy phiên mới nhất), không phải thay đổi engine.

- GAP-CHOT: Dashboard hiện **Giá thiếu tại ngày chốt · AAPL · 2026-10-05**; NAV/TWR/weights `—`, MDD `—`, lý do **Thiếu giá đóng cửa để tính kết quả.**
- GAP-SAU: NAV và weights xác định; TWR/MDD `—` đúng lý do missing; Volatility/Sharpe 71 quan sát.
- RESTORE: AAPL/2026-10-05 = **120,33 USD**; toàn bộ NAV/TWR/MDD/weights/correlation trở lại FULL.
- Nguồn UI: `ui-comparison.json`, `ui-summary.md`, `ui-<ca>-dashboard.png`, `ui-<ca>-risk.png`; nguồn request: `api-engine.json`, `ui-results.json` (16 request HTTP 200).

**QA S2/S3 xác nhận lại:** S2 đạt **219/219 engine**, **219/219 API**, **63/63 ô UI chính** và **15/15** ở lượt trở lại FULL. S3 GAP-CHOT đạt **11/11 engine**, **11/11 API**, **18/18 ô Risk UI**; Risk gọi `period=ALL&as_of=2026-10-05` và trả HTTP 200 khi kho GAP còn **224 dòng**, gồm **90 dòng sau ngày chốt**. QA dùng văn bản UI + request log, không dùng ảnh; chi tiết ở mục 10.3.

## 12. Bảng tính bảo vệ và QĐ-9

### 12.1 Bảng tính ngắn phục vụ bảo vệ

| Câu hỏi bảo vệ | Số/neo | Nguồn |
|---|---|---|
| NAV FULL? | `17.890,91 USD`; cash `8.148,60`; 12 giao dịch | T18 FULL / UI FULL |
| TWR FULL? | `+10,73%` trên 73 return; raw `0.10729548898599…` | T18 answers/oracle, UI FULL |
| MDD FULL? | `2,39%` trên 74 điểm chỉ số | T18/UI Risk FULL |
| Tỷ trọng? | AAPL 22,19% / GLD 9,66% / SPY 22,60%; cash 45,55%; lớn nhất SPY 22,60% | T18/UI FULL |
| Tương quan? | AAPL/GLD −0,08; AAPL/SPY −0,24; GLD/SPY 0,12; 74 cặp | T18/UI Risk FULL |
| Volatility/Sharpe? | 15,37% / 2,37; 73 quan sát | UI Risk FULL; fixture T03 12,22%/5,16 là ca tính T03 |
| GAP-CHOT khác gì? | `as_of=10/05`, thiếu AAPL/10-05; NAV/TWR/MDD/weights `—`; correlation 43 cặp cho ô có AAPL, 44 cặp cho ô không có AAPL | UI/API/engine GAP-CHOT |
| GAP-SAU khác gì? | NAV/weights còn; TWR/MDD `—`; correlation 72 cặp cho ô có AAPL | UI/API/engine GAP-SAU |
| RESTORE? | thêm AAPL 10-05 = 120,33; trở lại FULL | UI RESTORE/oracle |
| Volatility 12,22%, Sharpe 5,16? | 20 return +1%/−0,5%; `s=0.0076948376406386557…`; raw Sharpe `5.1575187832910507…` | fixture T03 `risk_sharpe_nonzero_mean_20` |
| Pearson 0,80? | 20 cặp; raw `0.8` | fixture T03 `pearson_nonunit_correlation_20` |
| MDD 25,00%? | chỉ số minh họa 100→120→90 (engine 1→1,2→0,9); `30/120 = 0,3/1,2` | fixture T03 `max_drawdown` |
| 16,29% / 0,00? | 10×(+1%), 10×(−1%), thiếu 1 cặp; sharpe mean 0 | fixture T03 `risk_metrics_missing_gap_20_positive_variance` |
| 0,00% khác null? | 20 return 0; Volatility `ok`, Sharpe `zero_variance` | fixture T03 `risk_metrics_missing_gap_20` |
| NAV 0? | rút trọn 100; valuation `ok`, return ngày rút 0; recap → `no_nav_baseline` | QA-T12-01, fixture `period_boundary_recapitalization` |
| QĐ-9 engine IMP? | **7,158995 s** trung vị (ngưỡng 20,0) | `perf-engine.json` |
| QĐ-9 HTTP IMP? | **18,586347 s** trung vị, HTTP 200 | `perf-http.json` |
| QĐ-9 engine QA? | **6,346352 s** trung vị (ngưỡng 20,0) | QA `BIEN_BAN_T18-QAC-1_GD2.md` |
| QĐ-9 HTTP QA? | **17,319476 s** trung vị, 3/3 HTTP 200 | QA `perf-http-qa.json` |

### 12.2 QĐ-9 / T12-R1

**Tải:** 500 giao dịch × 1.260 phiên XNYS + 1 phiên mốc; 3 mã `PERFA/PERFB/PERFC`; 3.783 dòng giá. Dataset SHA-256 `bcbdfc33e6a18f065c66a1c94f79195d215edc280a63045f37ad29c828c26d39`.

| Engine (`calculate_performance`) | Giây |
|---|---:|
| Làm nóng | 6,499551 |
| Đo 1 | 7,158995 |
| Đo 2 | 6,922976 |
| Đo 3 | 7,769825 |
| **Trung vị** | **7,158995** |
| **Ngưỡng** | **≤ 20,0 → PASS** |

| HTTP `/performance` | Giây | HTTP |
|---|---:|---:|
| Làm nóng | 17,392604 | 200 |
| Đo 1 | 18,668601 | 200 |
| Đo 2 | 17,721740 | 200 |
| Đo 3 | 18,586347 | 200 |
| **Trung vị** | **18,586347** | 200 |

**QA T18-QAC-1 giai đoạn 2 — QĐ-9 QA ban đầu, được S2/S3 kế thừa (dùng cùng tải):**

| Engine QA | Giây |
|---|---:|
| Làm nóng | 6,516063 |
| Đo 1 | 6,346352 |
| Đo 2 | 7,016735 |
| Đo 3 | 6,277131 |
| **Trung vị** | **6,346352** |

| HTTP QA | Giây | HTTP |
|---|---:|---:|
| Làm nóng | — | 200 |
| Đo 1 | 17,319476 | 200 |
| Đo 2 | 17,655812 | 200 |
| Đo 3 | 16,414579 | 200 |
| **Trung vị** | **17,319476** | 200 |

Trung vị engine QA **6,346352 giây** đạt ngưỡng nghiệm thu **≤20 giây**; trung vị HTTP qua edge **17,319476 giây**. Tải QA: 500 sự kiện, 1.261 phiên (1.260 trong kỳ + 1 mốc), 3 mã, 3.783 giá, dataset SHA `bcbdfc33…`; stack QA `iprm-t18qac1g2`, cổng 19080/19443, subnet `10.97.0.0/24`. QA dùng cùng ZIP `8eee6c1`/loader `8041814…`; môi trường QA theo `environment.json` của IMP (QA không đo lại). QA **219/219 engine** và **219/219 API** ở S2; **11/11 + 11/11** ở S3. Số **104/104** vẫn là tổng phép đối chiếu **IMP** trên Dashboard và Risk, không phải số QA.

**Gói/môi trường (theo `environment.json` của IMP):** ZIP `8eee6c1` (`f73f1ae…`, 341 tệp); loader `8041814…`; revision `0005_login_attempts`; PostgreSQL 17.12; backend Python 3.12.16; Intel Core Ultra 5 125H, 14 nhân/18 luồng, RAM 16.639.946.752 byte; Windows 11 26200/WSL2 6.6.87.2; Docker 29.4.0/Compose 2.40.3; backend 1,5 CPU/1 GiB, PostgreSQL 0,5 CPU/256 MiB. Nguồn: `perf-engine.json`, `perf-http.json`, `performance-summary.json`, `environment.json`; QA không đo lại môi trường này.

### 12.3 Mốc IMP và QA

| Mốc | Thời điểm/đơn vị | Phạm vi | Kết quả |
|---|---|---|---|
| IMP T18-IMP-4 | 2026-11-20, TV3 | CSV, idempotency, stub P-01–P-03 | PASS; bằng chứng `iprm-t18-imp4-evidence` |
| IMP T18-IMP-5 lượt 2 | 2026-11-21, khung 08:34–08:54 +07 theo bàn giao IMP (chưa có timestamp trong JSON) | bốn lớp UI/engine/API + QĐ-9 trên G4 | **PASS 104/104**, engine 7,158995 s, HTTP 18,586347 s; bằng chứng `iprm-t18-imp5b-evidence` |
| QA T15-QAC-2 (F6/F9) | 2026-11-18, TV2 | rà tham chiếu T03/T14 | F6/F9 đã sửa; nguồn `REPORT_T15-QAC-2.md` |
| QA T18-QAC-1 giai đoạn 2 | 2026-11-21, TV2 | QA độc lập trên ZIP G4; S2 và S3 | **PASS sau S3** theo Hồ sơ 50; engine 6,346352 s, HTTP 17,319476 s; S2 219/219 engine, 219/219 API, 63/63 UI chính + 15/15 trở lại FULL; S3 11/11 engine, 11/11 API, 18/18 UI; nguồn `iprm-t18-qac1-gd2-out` |
| QA T21-QAC-1 | **PASS kỹ thuật vòng 2** trên `c53b20f` (2026-11-21) | QA độc lập tài liệu T21 | **PASS kỹ thuật**; chờ DO TV3 chốt SHA phát hành |

**Nguồn nghiệm thu:** **Hồ sơ 50** — Quyết định nghiệm thu T18-QAC-1 sau S3; bản sao QA kèm theo tại `C:\iprm-t18-qac1-gd2-out`. **Hồ sơ 45** — Mốc Leader xác nhận G4 lúc **08:30 +07 ngày 21/11/2026**; gói G4 kèm theo `C:\iprm-t17-do-d8d11e6-pack5\sh\iprm-submission-8eee6c1.zip` (SHA-256 `f73f1ae…`).

### 12.4 Giới hạn bằng chứng và nhãn ngày

- **Ảnh `ui-*.png` thuộc lượt IMP.** QA S2/S3 không có ảnh; bằng chứng QA là văn bản đọc từ UI (`evidence\s2-ui\*.md`, `evidence\s3-ui\GAP-CHOT-asof-ui.md`) và log request (`request-log.jsonl`). Không lưu header, cookie, CSRF, token hay khóa.
- Bằng chứng IMP là JSON/request + ảnh chụp, không phải HAR đầy đủ: `api-engine.json` lưu path, HTTP status và payload của 16 request; `ui-comparison.json` lưu giá trị đọc từ DOM.
- IMP kiểm 4 ca/12 sự kiện T18; QA S2 kiểm cùng 4 ca + lượt trở lại FULL; QA S3 kiểm thêm `as_of=2026-10-05`. Không kiểm mọi danh mục; QĐ-9 là phép đo một máy/cấu hình, không phải benchmark tải song song. Engine đo sau khi nạp dữ liệu; HTTP đo qua edge.
- Dashboard không có bộ chọn `as_of`; Risk có. Vì vậy GAP-CHOT IMP dùng thủ tục giới hạn dòng giá T18 như mục 11; QA S3 đã kiểm đúng ô ngày chốt trên kho GAP còn 224 dòng/90 dòng sau cutoff.
- Ngày trong tài liệu/API dùng **ISO `YYYY-MM-DD`**; ô ngày của trình duyệt có thể hiển thị `MM/DD/YYYY` theo locale. Nhãn **Phiên chốt XNYS** trong UI vẫn ISO; khi nói “05/10” trong văn bản là ngày 05 tháng 10, không phải 10 tháng 5.
- **Nhãn ngày lệch cần DO TV1 theo dõi:** trang chi tiết danh mục ghi **“Ngày chốt 2026-11-20”** cho số dư và nắm giữ, trong khi Dashboard/Risk dùng **2026-11-16** (phiên giá mới nhất). Số tiền và số lượng không đổi vì không phụ thuộc giá; đây là nhãn UI, không phải kết quả engine.
- QA `T18-QAC-1` đã PASS sau S3; `T21-QAC-1` **PASS kỹ thuật vòng 2** trên `c53b20f`, chờ DO TV3 chốt SHA phát hành.

## 13. Rà nguồn dẫn, liên kết và thuật ngữ

Nguồn dẫn chính: [T03](ban-giao-t03.md), [quy ước](quy-uoc-tinh.md), [T06](ban-giao-t06.md), [T09](ban-giao-t09.md), [T12](ban-giao-t12.md), [T15](t15-risk-engine.md), [hợp đồng T14](../tv2/ban-giao-t14-hop-dong.md), [test_risk_engine.py](../../backend/tests/test_risk_engine.py), [openapi.yaml](../hop-dong/openapi.yaml) và [RiskContent.tsx](../../frontend/src/features/risk/RiskContent.tsx).

- **30 liên kết nội bộ** trong 4 tài liệu T21/T09/T12/T15, **0 lỗi**; hai link B6 dùng đúng fragment `#b6--hợp-đồng-lỗi-409-và-dữ-liệu-kèm-theo`. F6/F9 giữ nguyên theo `REPORT_T15-QAC-2.md` mục 7; B6 giữ nguyên.
- **2 liên kết bằng chứng kèm theo** (`file:///` tới bản sao QA và manifest G4) + **1 liên kết `REPORT_T15-QAC-2.md`** đã kiểm tra tồn tại/đọc được. Hồ sơ 45/50 gốc do DO/Leader phát hành ngoài workspace.
- **O-3 theo dõi riêng:** anchor B6 trong `quy-uoc-tinh.md` còn thiếu một dấu gạch; tệp nằm ngoài diff T21 nên **không sửa** ở lượt này.
- `git diff --check` trên phạm vi thay đổi: **exit 0**.
- Thuật ngữ thống nhất:

| Ý | Engine | API | UI |
|---|---|---|---|
| Tỷ lệ lợi nhuận | `twr` (ratio) | `twr.value` + `unit=percent` | **TWR cả kỳ** |
| Sụt giảm | `max_drawdown` | `metrics.max_drawdown` | **Mức sụt giảm tối đa (MDD)** |
| Tỷ trọng | `weight` (fraction) | `weight.value` + `unit=percent` | **Tỷ trọng** |
| Tương quan | `PearsonCell` | `correlation.matrix[i][j]` | **Tương quan Pearson** |
| Thiếu giá | `missing_prices` | `{symbol,date}`, tối đa 200 | **Thiếu giá đóng cửa tại …** |
| Không tính được | `None` | `null` + `status/reason/observations` | **—** + lý do |

- Không thấy xung đột với `openapi.yaml`/UI: `unit=percent` là điểm phần trăm; `unit=ratio` là tỷ số; `MDD` là `max_drawdown`; `observations` là số quan sát; `data_status`/`data_reason` là cấp phản hồi, `status`/`reason` là cấp chỉ số.

## 14. Tái hiện

```powershell
# T03/T12/T15 — từ backend/ của main đã xác minh
uv run --locked pytest tests/test_accounting_engine.py -q          # 29 passed
uv run --locked pytest tests/test_portfolio_analytics.py -q        # 19 passed
uv run --locked pytest tests/test_risk_engine.py -q                # 29 passed

# T18 oracle — từ checkout 8041814
Set-Location C:\iprm-t18-imp3
python docs/tv3/t18/oracle.py                                      # exit 0

# T18 giai đoạn 2 — bằng chứng đã chạy
# IMP UI/API/engine: C:\iprm-t18-imp5b-evidence\ui-comparison.json, api-engine.json
# IMP QĐ-9: C:\iprm-t18-imp5b-evidence\perf-engine.json, perf-http.json
# QA S2/S3: C:\iprm-t18-qac1-gd2-out\BIEN_BAN_T18-QAC-1_GD2_S2.md,
#           BIEN_BAN_T18-QAC-1_GD2_S3_GAPCHOT.md, evidence\s2, evidence\s3
# Kiểm lại số UI IMP: python C:\iprm-t18-imp5b-work\evaluate_ui.py      # 104/104
```

Các số T03 trong mục 10.4 đến từ fixture T03; các số T18 trong mục 11–12 đến từ `answers.json`/oracle, bằng chứng T18-IMP-5 và QA S2/S3; không có số nào được gõ tay ngoài hằng số công thức (252, 20, 100%) và giá trị đọc từ bằng chứng.

Đã tái tính từ bằng chứng ghim: UI IMP **104/104** (0 mismatch); median engine IMP **7,158995 s**, HTTP IMP **18,586347 s**; median engine QA **6,346352 s**, HTTP QA **17,319476 s**; ZIP **341 tệp/0 lệch**; T03 **77 passed**; oracle T18 **exit 0**.

---

**Trạng thái bàn giao:** tài liệu T21-IMP-2 hoàn thiện; G4 đã xác nhận; `T18-QAC-1` giai đoạn 2 **PASS sau S3** (Hồ sơ 50); `T21-QAC-1` **PASS kỹ thuật vòng 2** trên `c53b20f`, chờ DO TV3 chốt SHA phát hành. Không thay đổi engine/API/UI/fixture/oracle/answers; không push/merge `main`.
