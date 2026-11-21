# Bàn giao T09 · Accounting Engine

## Phiên bản và cơ sở đặc tả

| Hạng mục | Giá trị |
|---|---|
| Branch triển khai | `tv3/t09-accounting-engine` |
| Worktree | `C:\iprm-t09` |
| SHA cơ sở lịch sử | `4cd79cc95c047852becad2f81d4dfc88e9384fcb` — T03 tại thời điểm bắt đầu T09 (mốc lịch sử, không phải quy ước `shortfall` hiện hành) |
| Quy ước `shortfall` đang áp dụng | `fce1c149c2f0e8942da269e03a7ec919edaa5990` — cập nhật tại [`ban-giao-t03.md:71`](ban-giao-t03.md#b6--hợp-đồng-lỗi-409-và-dữ-liệu-kèm-theo) mục **B6**; `insufficient_cash` tính bằng **USD**, `insufficient_quantity` tính bằng **đơn vị số lượng của mã trong `symbol`** |
| SHA T09 đã QA trước lượt P04 | `ad8365e7d23483f795d9d3481942b4e04d9f8e8c` |
| SHA nền đã QA trước lượt X1 | `f00a721999012dd882b341a7e3c5c4db3de7a709` |
| T03 trên `main` | Chưa hợp nhất tại lúc bắt đầu T09; engine được triển khai trực tiếp trên SHA T03 nêu trên |
| Hợp đồng T08 được rà | `9b28843` — commit của TV2 trên branch `tv2/hop-dong-t08` |
| Tệp T09 | `backend/app/analytics/accounting.py`, `backend/app/analytics/__init__.py`, `backend/tests/test_accounting_engine.py`, `backend/app/analytics/README.md`, tài liệu này |

`4cd79cc…` là **nền lịch sử** của T03, dùng để tái hiện bối cảnh triển khai T09. Quy ước `shortfall` hiện hành đọc theo **`fce1c14…`** và B6: `insufficient_cash` tính bằng USD; `insufficient_quantity` tính bằng đơn vị số lượng của mã. `fce1c14…` là tổ tiên của `main` `8eee6c1…`; nguồn rà là `REPORT_T15-QAC-2.md` mục 7, F6.

## Hợp đồng đầu vào

Module thuần Python, không truy cập API, cơ sở dữ liệu, mạng hoặc lịch sàn. TV2 truyền dữ liệu qua các hàm:

```python
calculate_accounting(
    transactions,
    *,
    xnys_sessions,
    opening_cash=Decimal("0"),
    valuation_date=None,
    prices=None,
)

validate_transaction_insert(
    existing_transactions,
    candidate_transaction,
    *,
    xnys_sessions,
    opening_cash=Decimal("0"),
)
```

Giao dịch nhận được cả tên trường fixture T03 (`date`) và bản ghi T08 (`trade_date`, `id`). Các trường dùng: `sequence`, `type`, `symbol`, `quantity`, `price`, `amount`, `fee`, `id` hoặc `transaction_id`. Số phải truyền bằng `Decimal` hoặc chuỗi thập phân, không truyền `float`. Mọi mua/bán phải có ngày nằm trong danh sách `xnys_sessions`; phí và cổ tức vẫn giữ ngày gốc ngoài phiên. Replay sắp theo `(trade_date, sequence)` và dừng tại sự kiện đầu tiên làm tiền mặt hoặc số lượng âm.

Khi có `valuation_date`, mỗi giá truyền vào phải có ngày phiên và giá đóng cửa. Đầu vào hỗ trợ hàng `{symbol, session_date, close}` (chấp nhận bí danh `date`), khóa `(symbol, date)`, hoặc bản ghi theo mã có trường `session_date`/`date`. Dạng `symbol → close` và bản ghi thiếu ngày bị từ chối bằng `AccountingInputError(field="session_date", code="required")`. Giá có ngày khác ngày chốt được bỏ qua khi định giá, không dùng thay thế. Sau khi chuẩn hóa ngày và lọc theo `valuation_date`, mỗi cặp `(symbol, session_date)` chỉ được xuất hiện một lần. Giá trùng bị từ chối bằng `AccountingInputError(code="duplicate_price_key")`, kể cả khi close giống nhau; thông báo nêu mã và ngày. Quy tắc áp dụng cho tất cả dạng đầu vào giá, kể cả ngày chuỗi và `date` object cùng chuẩn hóa về một khóa. TV2 phải truyền ngày phiên cùng mỗi giá. Nếu vị thế mở thiếu close đúng ngày chốt, tiền mặt, số lượng, giá vốn và realized P&L vẫn xác định; `market_value`, `unrealized_pnl`, `nav` là `None` và `missing_prices` chỉ ra mã/ngày. Engine không làm tròn số.

## Hợp đồng đầu ra và lỗi cho TV2

`AccountingResult` gồm `as_of`, `cash`, `positions`, `realized_pnl`, `market_value`, `unrealized_pnl`, `nav`, `missing_prices` và `event_states`. Mọi giá trị số là `Decimal`. Mỗi vị thế có `quantity`, `cost_basis`, `average_cost`, `realized_pnl`; định giá hợp lệ bổ sung `market_value`, `unrealized_pnl`, `valuation_close`. Mã từng xuất hiện trong sổ vẫn có thể hiện trong `positions` với số lượng và giá vốn bằng 0 sau khi bán hết để giữ lịch sử P&L của mã. TV2 có thể chiếu danh sách này sang DTO Holdings T08 và áp dụng quy tắc lọc của API.

`AccountingViolation` và `AccountingInputError` là exception mutable để có thể đi qua `contextlib.contextmanager` mà traceback không bị lỗi gán thuộc tính. Hai hàm public chạy với ngữ cảnh Decimal cục bộ cố định 28 chữ số có nghĩa; không phụ thuộc `getcontext().prec` của caller và luôn khôi phục ngữ cảnh caller. Precision 28 giữ được các giới hạn số nhập theo hợp đồng T08 và độ chính xác 28 chữ số mà fixture T03 đã kiểm chứng. Nếu phép toán Decimal tràn/không thể tính do đầu vào ngoài miền, hàm trả `AccountingInputError(field="calculation", code="out_of_range")`.

Khi chèn giao dịch, TV2 gọi `validate_transaction_insert` với toàn bộ lịch sử và giao dịch mới trước khi ghi. Hàm không sửa hai đầu vào và luôn phát lại toàn bộ lịch sử. Nếu request chưa có `sequence`, hàm dùng `max(sequence)+1` nội bộ. Nếu vi phạm, `AccountingViolation` mang `code`, `field`, `trade_date`, `sequence`, `transaction_id`, `shortfall` dương và `symbol` nếu thiếu số lượng. `.sequence` luôn là sequence nội bộ của giao dịch đầu tiên gây âm, kể cả khi đó là giao dịch cũ bị ảnh hưởng bởi lần nhập lùi ngày.

Theo hợp đồng T08 `9b28843`, `to_error_detail().field` là thông tin engine gắn với vi phạm trong replay; lớp API chọn `field` cuối cùng theo loại giao dịch đang gửi, không theo sự kiện cũ bị ảnh hưởng. API không nên dùng nguyên `field` mặc định trong `AccountingViolation.to_error_detail()` mà cần ánh xạ theo bảng:

| Giao dịch đang gửi | `code` | `field` trong ErrorDetail |
|---|---|---|
| `withdrawal`, `fee` | `insufficient_cash` | `amount` |
| `buy` | `insufficient_cash` | `quantity` |
| `sell` | `insufficient_quantity` | `quantity` |
| `sell` (phí làm tiền mặt âm) | `insufficient_cash` | `fee` |

`shortfall` giữ nguyên giá trị dương từ engine; đơn vị do `code` quyết định: USD với `insufficient_cash`, đơn vị số lượng của mã với `insufficient_quantity`. Điều này vẫn đúng khi `transaction_id` trỏ tới giao dịch cũ do lần chèn lùi ngày. P08 về cấp `sequence` lưu trữ thuộc lớp lưu trữ TV2; engine chỉ dùng sequence tạm `max(sequence)+1` khi candidate chưa có sequence để xác định thứ tự replay.

Để tạo `409` theo T08/B6, TV2 có thể dùng phần còn lại của chi tiết từ:

```python
detail = violation.to_error_detail()
# error.code = violation.code
# error.details = [detail]
```

Chi tiết gồm `field`, `code`, `message`, `transaction_id`, `sequence`, `trade_date`, `shortfall`, và `symbol` với `insufficient_quantity`. Khi chính giao dịch mới chưa lưu gây lỗi, `transaction_id` và `sequence` trong ErrorDetail là `null`; engine vẫn giữ `violation.sequence` để ghi log hoặc kiểm chứng. Khi một giao dịch đã lưu bị làm âm, `transaction_id`, `sequence` và ngày gốc trỏ tới giao dịch cũ. Lỗi mua/bán ngoài XNYS là `AccountingInputError` với `field=trade_date`, `code=non_trading_session`; đó là lỗi xác thực `422`, không phải lỗi số dư `409`.

TV2 cần đưa lần lưu và kiểm tra phát lại trong cùng transaction cơ sở dữ liệu để từ chối ghi mà không đổi sổ. Việc phân quyền, tính sequence lưu trữ, khóa ghi đồng thời, chuyển chuỗi `Decimal` sang DTO, làm tròn API theo B5 và tạo request ID vẫn thuộc lớp TV2.

## Fixture và kết quả engine

Các test đọc trực tiếp fixture T03, không chép đáp án vào dữ liệu test. Phép tính được kiểm lại từ event và giá đầu vào:

| Ca | Fixture | Đối chiếu |
|---|---|---|
| Mua/bán có phí | `accounting_basic.json` | Nạp 1.000; mua 5 × 100 + phí 2 ⇒ cash 498, basis 502. Bán 2 × 120 − phí 1 ⇒ cost out 200,80, realized 38,20; còn 3 cổ phần, basis 301,20, cash 737. Close 120 ⇒ UPL 58,80, NAV 1.097. |
| Cổ tức và phí riêng | `cash_dividend_and_fee.json` | Cash sau mua 60; cổ tức +6 ⇒ 66; phí riêng −2 ⇒ 64. Vị thế 2 × close 20, NAV 104; realized và unrealized P&L bằng 0. |
| Mua/bán ngoài phiên | `off_session_events.json` | Fee 2 và dividend 6 giữ ngày gốc 17/10; replay vào số dư trước phiên định giá kế tiếp 19/10 cho cash 504, NAV 1.004. Hai lệnh buy/sell thứ Bảy bị `non_trading_session`. |
| Thiếu tiền cùng ngày | `insufficient_cash_same_day.json` | Sequence 1 cần 502 khi cash 0 ⇒ `insufficient_cash`, shortfall 502 tại ngày 14/10, sequence 1. Nạp sequence 2 không che được lỗi trước đó. |
| Rút quá số dư | `insufficient_cash_overwithdrawal.json` | Cash 100, rút 130 ⇒ shortfall 30. B6 trả `field=amount`, mã giao dịch và sequence là null cho candidate mới. |
| Bán quá số lượng | `insufficient_quantity.json` | Có 5, bán 6 ⇒ shortfall 1, `field=quantity`, `symbol=DEMO`; giao dịch bị từ chối và input không bị sửa. |
| Nhập lùi ngày | `backdated_insert_existing_trade_first_negative.json` | Nạp 500 ngày 14, candidate rút 250 ngày 15, lệnh mua lưu ngày 16 cần 400 ⇒ lệnh `tx-buy-02`, sequence 2, thiếu 150 là điểm âm đầu tiên. |
| Bán hết và mua lại | `sell_all_and_rebuy.json` | Bán hết lô basis 402 thu ròng 478 ⇒ realized 76, qty/basis 0. Rút 478; nạp 304 rồi mua lô mới basis 304, average cost 152, realized lũy kế vẫn 76. Close 150 ⇒ UPL −4, NAV 300. |
| Giá vốn lẻ | `fractional_cost_basis_partial_sale.json` | Mua basis 30,01 cho 3; bán 1 tại 12,005 phí 0,02 ⇒ cost out 30,01/3, proceeds 11,985, realized 1,981666…; cash 81,975, basis còn 20,006666… và NAV 105,985. Engine không làm tròn sớm. |
| Thiếu close tại ngày chốt | `accounting_basic.json` với close chỉ đến 14/10 | Ledger vẫn trả cash 737, realized 38,20, qty 3 và basis 301,20; valuation ngày 15/10 thiếu `DEMO`, nên NAV/UPL là `None`. |

## P04 · Ngày phiên bắt buộc cho giá định giá

Các ca hồi quy dùng sổ `accounting_basic.json`, ngày chốt `2026-10-15`, lịch phiên 13–15/10 và phát lại cùng giao dịch gốc:

| Đầu vào giá | Kết quả kỳ vọng/đối chiếu |
|---|---|
| `{"DEMO": "100.00"}`, `{"DEMO": {"close": "100.00"}}` hoặc hàng thiếu ngày | Từ chối bằng `AccountingInputError`; `field=session_date`, `code=required`, thông điệp nêu rõ giá cần ngày phiên. |
| Close 100,00 có ngày 14/10 | Ngày không khớp ngày chốt nên bỏ qua. NAV và UPL là `None`, thiếu giá `DEMO/2026-10-15`; cash 737, realized P&L 38,20 vẫn có. |
| Close 120,00 có ngày 15/10 | Dùng giá đúng ngày: market value `3×120=360`; UPL `360−301,20=58,80`; NAV `737+360=1.097`. |

Test P04 nằm trong `backend/tests/test_accounting_engine.py`; tái hiện cùng bộ với test Accounting Engine bên dưới.

## X1 · Giá trùng khóa sau chuẩn hóa

Các ca dùng cùng sổ `accounting_basic.json` và ngày chốt `2026-10-15`:

| Đầu vào giá | Kết quả kỳ vọng/đối chiếu |
|---|---|
| Hai hàng DEMO ngày 15/10, close 120 và 130; thử cả hai thứ tự | Cả hai thứ tự trả `AccountingInputError(code=duplicate_price_key)`; thông báo nêu `DEMO` và `2026-10-15`. |
| Hai hàng DEMO ngày 15/10, cùng close 120 | Vẫn là khóa trùng, trả cùng mã lỗi. |
| Khóa `(DEMO, "2026-10-15")` và `(DEMO, date(2026, 10, 15))`; hoặc khóa tuple kết hợp bản ghi theo mã | Chuẩn hóa về cùng khóa và trả `duplicate_price_key`, không phụ thuộc dạng biểu diễn hoặc đầu vào. |
| Close 100 ngày 14/10 và close 120 ngày 15/10; thử cả hai thứ tự | Khác phiên nên không trùng sau lọc. Engine dùng close ngày 15/10: UPL 58,80 và NAV 1.097. |

Các giá ở phiên khác ngày chốt bị lọc trước bước kiểm tra trùng. Vì vậy chỉ một close cho mỗi mã/ngày chốt có thể tham gia định giá; hai giá cho phiên cũ không ghi đè hoặc làm đổi giá phiên chốt.

## R1–R3 · Exception và ngữ cảnh số học

| Mục | Ca hồi quy/kết quả |
|---|---|
| R1 | Hai lần gọi engine bên trong `contextlib.contextmanager`: mua ngoài phiên thoát dưới dạng `AccountingInputError(code=non_trading_session)`; rút 130 USD khi có 100 USD thoát dưới dạng `AccountingViolation(code=insufficient_cash, shortfall=30.00)`. Cả hai exception không frozen. |
| R2 | Cùng ca giá vốn lẻ được chạy với caller `getcontext().prec` là 8 và 28. `calculate_accounting` và `validate_transaction_insert` cho cùng các giá trị; precision của caller vẫn giữ nguyên sau mỗi lời gọi. Engine dùng precision cục bộ cố định 28 chữ số có nghĩa. |
| R3 | Nạp `1E+999999999` gây vượt miền Decimal và được trả thành `AccountingInputError(field=calculation, code=out_of_range)` cho cả `calculate_accounting` và `validate_transaction_insert`, không để `decimal.Overflow` thoát ra. |

## Cách tái hiện và kiểm thử

Chạy trong PowerShell từ `C:\iprm-t09\backend`:

```powershell
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t09-r123-engine-final'
uv run --locked pytest -q tests/test_accounting_engine.py
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t09-r123-full-final'
uv run --locked pytest
```

Hai lệnh chạy từ `C:\iprm-t09\backend`. `PYTEST_ADDOPTS --basetemp` dùng thư mục riêng để pytest không tranh chấp dọn thư mục tạm Windows. Pytest tổng hợp là kiểm chứng kỹ thuật của implementer; chưa phải QA độc lập của TV2. Decision Owner cần giao QA tester xác nhận lại trên đúng SHA bàn giao.

## Trạng thái bàn giao

| Kiểm tra | Kết quả |
|---|---|
| SHA ứng viên | Commit chứa bản bàn giao này; lấy chính xác bằng `git rev-parse HEAD` sau commit |
| Bộ test Accounting Engine, gồm P04, X1 và R1–R3 | `28 passed, 0 skipped` — 0.08s |
| `uv run --locked pytest` toàn backend | `173 passed, 228 skipped` — 401 collected, 44.89s |
| `git diff --cached --check` | Chờ kiểm tra |
| Windows teardown và chạy lại | Không tái xuất hiện với thư mục `--basetemp` riêng; không cần chạy lại |
| QA độc lập TV2 | Chưa giao; chờ Decision Owner |

T09 dừng ở bàn giao SHA ứng viên cho review. Chưa tích hợp API T08, chưa merge và chưa thay đổi trạng thái nghiệm thu ngoài task này.
