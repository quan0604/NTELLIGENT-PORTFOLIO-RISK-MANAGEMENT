# Bàn giao T12 · Định giá, TWR và phân bổ

## Phạm vi và nền

- Nhánh: `tv3/t12-dinh-gia-twr`.
- Nền Accounting Engine T09 đã QA: `21705bcbeb48b711b57c89b10cb0d56a7f18d2a6`.
- Nền lịch sử T03: `4cd79cc95c047852becad2f81d4dfc88e9384fcb` (mốc lịch sử, không phải quy ước `shortfall` hiện hành).
- Quy ước `shortfall` đang áp dụng: `fce1c149c2f0e8942da269e03a7ec919edaa5990` — cập nhật tại [`ban-giao-t03.md:71`](ban-giao-t03.md#b6--hợp-đồng-lỗi-409-và-dữ-liệu-kèm-theo) mục **B6**; `insufficient_cash` tính bằng **USD**, `insufficient_quantity` tính bằng **đơn vị số lượng của mã trong `symbol`**.
- Bản nháp hợp đồng T11 được đọc: `82637f2`.
- SHA nền của lượt sửa này: `22e50b8ab0f1483666eda242d74f1c8da0151975`.
- SHA ứng viên QA được gửi trong báo cáo bàn giao cùng nhánh `tv3/t12-dinh-gia-twr`.
- Trạng thái phần tính toán T12: **Chờ kiểm tra độc lập TV2**.
- Phạm vi hiện tại là phép tính thuần, test và tài liệu. Không gồm adapter Twelve Data, đồng bộ giá, lưu trữ hay API.

`4cd79cc…` là nền lịch sử của T03; quy ước `shortfall` hiện hành đọc theo `fce1c14…` và B6 (`ban-giao-t03.md:71`). `fce1c14…` là tổ tiên của `main` `8eee6c1…`; nguồn rà là `REPORT_T15-QAC-2.md` mục 7, F6.

## Hợp đồng tính toán

### Định giá

```python
calculate_valuation(
    transactions,
    xnys_sessions=sessions,
    prices=price_rows,
    as_of="2026-10-15",
)
```

`as_of` có thể là ngày dương lịch; hàm dùng phiên XNYS gần nhất không sau ngày đó. Mỗi close phải có mã và ngày phiên, và chỉ close đúng ngày đã phân giải mới được dùng. Kết quả `PortfolioValuation` có `as_of`, `cash`, `positions`, `positions_value`, `realized_pnl`, `unrealized_pnl`, `nav`, `missing_prices`, `data_status`, `data_reason`. Số liệu kế toán vẫn có khi thiếu giá; tổng định giá phụ thuộc vị thế thiếu giá là `None`.

### Lợi suất và TWR

```python
calculate_performance(
    transactions,
    xnys_sessions=sessions,
    prices=price_rows,
    period_start="2026-10-14",
    period_end="2026-10-19",
    as_of="2026-10-19",  # tùy chọn; mặc định là phiên cuối trong lịch
)
```

`PerformanceResult.series` chứa `date`, `cash`, `positions_value`, `nav`, `net_cash_flow`, `daily_return`, `reason`. Nạp/rút quy về phiên XNYS kế tiếp nếu ngày giao dịch nằm ngoài lịch và được xem là dòng vốn cuối phiên. Phí/cổ tức/mua/bán luôn có dòng vốn ngoài bằng 0. Công thức lợi suất là `(NAV_t - F_t) / NAV_prev - 1`; baseline dùng phiên liền trước phiên đầu kỳ. Lợi suất và TWR giữ dạng tỷ lệ Decimal, chưa đổi sang phần trăm hoặc làm tròn. `twr.observations` đếm từng `daily_return` khác null. Với kỳ qua điểm cấp vốn lại, TWR vẫn null/no_data/no_nav_baseline nhưng số quan sát giữ số lợi suất hợp lệ. MDD chỉ dựng chuỗi chỉ số cho kỳ liên tục có lợi suất; nếu kỳ bị ngắt bởi recap thì MDD null/no_data/no_nav_baseline với `observations=null`. Nếu không có lợi suất hợp lệ và không bắc cầu qua recap, MDD observations bằng 0.

TWR tính lãi kép trên các lợi suất hợp lệ. Phiên cấp vốn ban đầu có thể không có baseline mà không làm hỏng các lợi suất hợp lệ tiếp theo. Nếu trong kỳ NAV về 0 rồi tăng lại, TWR và MDD của cả kỳ là `value=None`, `status=no_data`, `reason=no_nav_baseline`; một kỳ sau cấp vốn lại bắt đầu từ lợi suất hợp lệ đầu tiên. Thiếu giá trong chuỗi cần thiết trả `status=missing_prices`, `reason=missing_prices` và không nối qua phiên thiếu.

### Phân bổ

```python
calculate_allocation(
    transactions,
    xnys_sessions=sessions,
    prices=price_rows,
    assets={"AAPL": {"type": "stock", "sector": "Information Technology"}},
    as_of="2026-10-16",
)
```

`PortfolioAllocation` trả giá trị và tỷ lệ Decimal chưa làm tròn qua `by_symbol`, `by_asset_type`, `by_sector`, cùng `cash`, `cash_weight`, `nav` và thông tin trạng thái/giá thiếu. Metadata hỗ trợ mapping theo mã hoặc danh sách hàng có `symbol`, `type`/`asset_type`, `sector`. Position quantity 0 được bỏ qua trước khi tra metadata hoặc tạo nhóm. Mã đang nắm giữ vẫn cần metadata; thiếu metadata trả `AccountingInputError(field="symbol", code="unknown")`. Ngành thiếu được xếp vào `unclassified` và giá trị vẫn nằm trong NAV. NAV bằng 0 làm tất cả tỷ trọng thành `None`.

## Đối chiếu hợp đồng T11

T03 và bản nháp T11 `82637f2` cùng quy định danh mục đã có giao dịch, NAV xác định bằng 0 trả `data_status=ok`, `data_reason=null`. Với allocation, NAV 0 làm mọi tỷ trọng `null`; [fixture `allocation_zero_nav.json`](../../backend/tests/fixtures/allocation_zero_nav.json) xác nhận các giá trị. `no_nav_baseline` chỉ dùng cho TWR/MDD khi không có NAV phiên trước dương. Bản nháp cũ `1416df9` đã được thay thế và không còn là hợp đồng áp dụng.

Khi thiếu close của vị thế đang mở, trạng thái vẫn là `missing_prices / missing_prices`; NAV, tổng giá trị vị thế, lãi chưa thực hiện và tỷ trọng cần NAV vẫn null. Tiền mặt, số lượng, giá vốn và lãi đã thực hiện còn xác định được. Ca này tiếp tục được kiểm tra bằng `missing_close.json`.

API TV2 chịu trách nhiệm tổng hợp `price_source`/`is_simulated` từ metadata giá và áp dụng B5 một lần: tiền/điểm phần trăm/tỷ số trả chuỗi hai chữ số `ROUND_HALF_UP`; UI chỉ định dạng locale. Đây là module tính toán; chưa chứng minh truy cập API, cơ sở dữ liệu, nguồn giá ngoài hoặc đồng bộ T12.

## Fixture T03 → số liệu đối chiếu

| Fixture | Đầu vào tái hiện | Kết quả cần đối chiếu |
|---|---|---|
| `accounting_basic.json` | Deposit 1,000; mua 5×100 phí 2; bán 2×120 phí 1; close 120 phiên 15/10 | Cash 737, DEMO 3, MV 360, realized 38.20, unrealized 58.80, NAV 1,097 USD. |
| `twr_flat_price.json` | Giá 100; nạp 200 phiên 15/10; rút 150 ngày nghỉ 17/10 | NAV 1,000; 1,000; 1,200; 1,200; 1,050. Dòng rút quy về 19/10; bốn lợi suất hợp lệ 0%; TWR ratio 0. |
| `twr_price_change_same_session_external_flow.json` | Tăng close 100→110→120, nạp 100 ngày 14/10, rút 100 ngày 15/10 | Daily return ratio 0.10, 1/12, 0; TWR ratio 23/120 = 0.1916666666666666666666666667 (19.1666…%). |
| `cash_dividend_and_fee.json` | Nạp 100, mua 2×20; cổ tức 6 và phí riêng 2 phiên 15/10 | External flow 0; cash 64, NAV 104, return/TWR ratio 0.04 (4%). |
| `off_session_events.json` | Mua hợp lệ 16/10; phí 2 và cổ tức 6 ngày nghỉ 17/10 | Giao dịch nội bộ, external flow 0; NAV phiên 19/10 là 1,004 và return ratio 0.004 (0.40%). |
| `period_boundary_recapitalization.json` | NAV 1,000 → 1,100 → 0 → nạp lại 500 | Ngày NAV 0 return 0; ngày nạp lại null/no_nav_baseline. Kỳ 14–16/10: TWR observations 2; MDD observations null. Kỳ 14–19/10: TWR observations 3; MDD observations null. Cả hai kỳ qua điểm ngắt giữ TWR/MDD null/no_data/no_nav_baseline. Chỉ 16/10: TWR observations 0, MDD observations 0. Kỳ 16–19/10 sau recap: TWR 0 với 1 quan sát, MDD 0 với 2 điểm chỉ số. |
| `missing_close.json` | DEMO 5; thiếu close 15/10, có close 110 ngày 16/10 | Ngày thiếu vẫn cash 500, basis 500, realized 0; NAV/MV/UPL null. NAV 16/10 là 1,050 nhưng return null vì baseline thiếu. TWR null/missing_prices; đúng một return trước khoảng trống hợp lệ. |
| `allocation_three_asset_types_missing_sector.json` | AAPL stock, SPY ETF thiếu ngành, GLD gold ETF, cash; closes 110/60/210 | NAV 1,060; group values 220/180/210/cash 450; missing sector vào unclassified; tỷ lệ engine lần lượt 220/1060, 180/1060, 210/1060, 450/1060. |
| `allocation_cash_only.json` | Cash 250, không có vị thế | NAV 250, cash weight ratio 1, không có mã. |
| `allocation_zero_nav.json` | Mua 1 DEMO 100 rồi bán và rút hết | NAV/cash 0; DEMO quantity 0 bị loại khỏi các nhóm allocation; mọi tỷ trọng null; allocation `ok` theo T03/T11. |
| `allocation_sold_out_missing_metadata.json` | Mua rồi bán hết DEMO, còn cash 100, không có metadata | NAV/cash 100, cash weight ratio 1; groups theo mã/loại/ngành rỗng; không phát sinh lỗi metadata cho mã đã đóng. |

## Tái hiện

Chạy từ `backend/`:

```powershell
uv run --locked pytest -q tests/test_portfolio_analytics.py
uv run --locked pytest -q tests/test_accounting_engine.py
uv run --locked pytest
```

Từng phép tính được khóa bằng test `test_portfolio_analytics.py`, đọc trực tiếp fixture JSON nêu trên. Bằng chứng toàn bộ backend tại SHA nền `5b9155090cda1baf6c492c90ffc0f2e85178a281`:

- Fixture analytics T12: **15/15 passed**.
- Accounting Engine T09: **28/28 passed**.
- Toàn backend: **188 passed, 228 skipped** trong 416 test; exit code 0. Nhóm PostgreSQL-dependent được skip trong môi trường này.
- Lượt đầu chạy toàn backend bằng lệnh thường hoàn tất toàn bộ ca nhưng pytest báo `PermissionError: [WinError 5]` khi dọn thư mục tạm Windows. Lượt xác nhận sạch dùng thư mục tạm riêng:

  ```powershell
  $tag = [guid]::NewGuid().ToString('N')
  $env:PYTEST_ADDOPTS = "--basetemp=C:/iprm-t12-pytest-final-$tag"
  uv run --locked pytest
  ```

- `git diff --check`: ghi nhận sau kiểm tra cuối.

T06 và T09 vẫn là điều kiện nghiệm thu toàn bộ T12. Kết quả test tại đây chỉ xác nhận phần tính toán độc lập, không nghiệm thu tích hợp hoặc đồng bộ giá.

## Sửa hồi quy trên nền `5b915509`

`calculate_performance` hiện xác định lịch sử giao dịch trực tiếp từ các sự kiện có ngày không sau `as_of`, không suy ra lịch sử từ `data_status` hoặc NAV. `calculate_valuation` khớp T11 `82637f2`: sau các giao dịch làm NAV về 0, trạng thái là `ok / null`; missing close vẫn là `missing_prices / missing_prices`.

| Ca hồi quy | Kết quả kỳ vọng | Kết quả thực tế |
|---|---|---|
| `test_period_after_full_withdrawal_keeps_zero_nav_points`: nạp 100 USD ngày 13/10, rút hết ngày 14/10, kỳ 15–16/10 | Giữ hai điểm NAV 0; return từng phiên null/no_nav_baseline; TWR và MDD null/no_data/no_nav_baseline. | Đạt: chuỗi gồm 15/10 và 16/10, cả hai NAV 0 và return null/no_nav_baseline; TWR/MDD đúng trạng thái kỳ vọng. |
| `test_empty_ledger_returns_no_transactions_status`: sổ rỗng | Series rỗng; TWR/MDD null/no_data/no_transactions. | Đạt: series rỗng, cả hai metric và trạng thái tổng là no_data/no_transactions. |
| `test_zero_nav_valuation_with_transaction_history_is_ok`: `allocation_zero_nav.json` | Cash, positions value và NAV bằng 0; `data_status=ok`, `data_reason=null`. | Đạt: 0 / 0 / 0, `ok / null`, không có giá thiếu. |
| `test_valuation_missing_close_keeps_known_accounting_fields`: `missing_close.json` | Giữ số liệu kế toán xác định; NAV/MV/UPL null; `missing_prices / missing_prices` kèm DEMO/15-10. | Đạt: cash 500 USD, quantity 5, basis 500 USD, NAV/MV/UPL null và đúng cặp mã/ngày thiếu. |

Chạy từ `backend/`: analytics T12 **17/17 passed** (`uv run --locked pytest -q tests/test_portfolio_analytics.py`); Accounting Engine T09 **28/28 passed** (`uv run --locked pytest -q tests/test_accounting_engine.py`). Toàn backend chưa chạy lại ở ứng viên này; kết quả 188 passed/228 skipped phía trên áp dụng cho SHA nền `5b915509`.

## L6 và R6 trên nền `22e50b8`

L6 bỏ qua quantity 0 trước khi tra metadata hoặc nhóm theo symbol/type/sector. R6 đếm TWR observations theo daily_return khác null. Sau rà soát tiếp theo trên SHA `22e50b8`, MDD chỉ dựng khi có chuỗi lợi suất liên tục; kỳ đi qua điểm recap giữ MDD observations null, còn kỳ không có lợi suất hợp lệ nhưng không bắc cầu qua recap giữ observations 0.

Mã, fixture và test được chạy ở SHA `f5c2d70bb67231a992eb9c1f8c8596f1ebf56ce2`: analytics T12 **19/19 passed** và Accounting Engine T09 **28/28 passed**. Commit bàn giao tài liệu sau đó chỉ bổ sung dòng ghi nhận này.

| Ca kiểm tra | Kết quả kỳ vọng | Kết quả thực tế |
|---|---|---|
| `allocation_sold_out_missing_metadata.json`: mua rồi bán hết DEMO, cash 100, không có metadata | NAV 100; cash weight 1; nhóm mã/loại/ngành rỗng; không lỗi metadata. | Đạt: cash/NAV 100; cash weight 1; ba nhóm rỗng. |
| DEMO còn quantity 1 nhưng thiếu metadata | `AccountingInputError(field="symbol", code="unknown")`. | Đạt: đúng field/code và thông báo nêu DEMO. |
| `allocation_zero_nav.json` sau L6 | DEMO quantity 0 không còn trong các nhóm; NAV 0, weights null, `ok / null`. | Đạt: các nhóm allocation rỗng, tiền mặt/tỷ trọng null, NAV 0 và `ok / null`. |
| `period_boundary_recapitalization.json`, kỳ 14–16/10 | TWR null/no_data/no_nav_baseline, observations 2; MDD null/no_data/no_nav_baseline, observations null. | Đạt: status/reason đúng; số đếm TWR 2, MDD null. |
| Cùng fixture, kỳ 14–19/10 | TWR null/no_data/no_nav_baseline, observations 3; MDD null/no_data/no_nav_baseline, observations null. | Đạt: status/reason đúng; số đếm TWR 3, MDD null. |
| Cùng fixture, chỉ phiên cấp vốn lại 16/10 | Không có daily return hợp lệ; TWR observations 0; MDD observations 0. | Đạt: cả hai null/no_data/no_nav_baseline với số đếm 0. |
| Cùng fixture, kỳ sau recap 16–19/10 | TWR 0 với 1 quan sát; MDD 0 với 2 điểm chỉ số. | Đạt: TWR 0/1 và MDD 0/2. |
| `missing_close.json` | Tiếp tục `missing_prices / missing_prices`; số liệu kế toán xác định còn trả. | Đạt trong test analytics: cash 500, quantity 5, basis 500; NAV/MV/UPL null và cặp DEMO/15-10 được liệt kê. |

Toàn backend không chạy lại ở lượt này; lần chạy toàn backend gần nhất thuộc SHA nền `5b915509`.

## Bước kế tiếp

TV2 chạy QA độc lập trên đúng SHA bàn giao cho định giá, chuỗi NAV/TWR, khoảng trống giá, dòng vốn cuối phiên, cấp vốn lại và ba chiều phân bổ. Sau QA, lượt T12 tiếp theo mới làm adapter Twelve Data và kiểm thử đồng bộ giá. Nghiệm thu toàn bộ T12 còn phụ thuộc T06 và T09.
