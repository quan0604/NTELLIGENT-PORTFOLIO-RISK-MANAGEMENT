# Bàn giao T09 · Accounting Engine

## Phiên bản và cơ sở đặc tả

| Hạng mục | Giá trị |
|---|---|
| Branch triển khai | `tv3/t09-accounting-engine` |
| Worktree | `C:\iprm-t09` |
| SHA cơ sở | `4cd79cc95c047852becad2f81d4dfc88e9384fcb` — T03 đã nghiệm thu, gồm đặc tả và fixture |
| T03 trên `main` | Chưa hợp nhất tại lúc bắt đầu T09; engine được triển khai trực tiếp trên SHA T03 nêu trên |
| Hợp đồng T08 được rà | `c34dc77ccc4496efe79540727df47f24db5d85ac` — commit của TV2 trên branch `tv2/hop-dong-t08` |
| Tệp T09 | `backend/app/analytics/accounting.py`, `backend/app/analytics/__init__.py`, `backend/tests/test_accounting_engine.py`, `backend/app/analytics/README.md`, tài liệu này |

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

Giá định giá nhận dưới dạng các hàng `{symbol, session_date|date, close}` hoặc ánh xạ theo mã. Engine chỉ dùng giá đúng `valuation_date`, không lấp bằng close cũ. Nếu một vị thế mở thiếu giá, tiền mặt, số lượng, giá vốn và realized P&L vẫn xác định; `market_value`, `unrealized_pnl`, `nav` là `None` và `missing_prices` chỉ ra mã/ngày. Engine không làm tròn số.

## Hợp đồng đầu ra và lỗi cho TV2

`AccountingResult` gồm `as_of`, `cash`, `positions`, `realized_pnl`, `market_value`, `unrealized_pnl`, `nav`, `missing_prices` và `event_states`. Mọi giá trị số là `Decimal`. Mỗi vị thế có `quantity`, `cost_basis`, `average_cost`, `realized_pnl`; định giá hợp lệ bổ sung `market_value`, `unrealized_pnl`, `valuation_close`. Mã từng xuất hiện trong sổ vẫn có thể hiện trong `positions` với số lượng và giá vốn bằng 0 sau khi bán hết để giữ lịch sử P&L của mã. TV2 có thể chiếu danh sách này sang DTO Holdings T08 và áp dụng quy tắc lọc của API.

Khi chèn giao dịch, TV2 gọi `validate_transaction_insert` với toàn bộ lịch sử và giao dịch mới trước khi ghi. Hàm không sửa hai đầu vào và luôn phát lại toàn bộ lịch sử. Nếu request chưa có `sequence`, hàm dùng `max(sequence)+1` nội bộ. Nếu vi phạm, `AccountingViolation` mang `code`, `field`, `trade_date`, `sequence`, `transaction_id`, `shortfall` dương và `symbol` nếu thiếu số lượng. `.sequence` luôn là sequence nội bộ của giao dịch đầu tiên gây âm, kể cả khi đó là giao dịch cũ bị ảnh hưởng bởi lần nhập lùi ngày.

Để tạo `409` theo T08/B6, TV2 dùng:

```python
detail = violation.to_error_detail()
# error.code = violation.code
# error.details = [detail]
```

Chi tiết gồm `field`, `code`, `message`, `transaction_id`, `sequence`, `trade_date`, `shortfall`, và `symbol` với `insufficient_quantity`. `field` là `amount` cho thiếu tiền mặt và `quantity` cho thiếu số lượng. Khi chính giao dịch mới chưa lưu gây lỗi, `transaction_id` và `sequence` trong ErrorDetail là `null`; engine vẫn giữ `violation.sequence` để ghi log hoặc kiểm chứng. Khi một giao dịch đã lưu bị làm âm, `transaction_id`, `sequence` và ngày gốc trỏ tới giao dịch cũ. Lỗi mua/bán ngoài XNYS là `AccountingInputError` với `field=trade_date`, `code=non_trading_session`; đó là lỗi xác thực `422`, không phải lỗi số dư `409`.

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

## Cách tái hiện và kiểm thử

Chạy trong PowerShell từ `C:\iprm-t09\backend`:

```powershell
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t09-pytest-baseline'
uv run --locked pytest -q --ignore=tests/test_accounting_engine.py
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t09-pytest-engine'
uv run --locked pytest -q tests/test_accounting_engine.py
$env:PYTEST_ADDOPTS='--basetemp=C:/iprm-t09-pytest-full'
uv run --locked pytest
```

Ba lệnh chạy từ `C:\iprm-t09\backend`. `PYTEST_ADDOPTS --basetemp` dùng thư mục riêng để pytest không tranh chấp dọn thư mục tạm Windows. Pytest tổng hợp là kiểm chứng kỹ thuật của implementer; chưa phải QA độc lập của TV2. Decision Owner cần giao QA tester xác nhận lại trên đúng SHA bàn giao.

## Trạng thái bàn giao

| Kiểm tra | Kết quả |
|---|---|
| SHA ứng viên | Commit chứa bản bàn giao này; lấy chính xác bằng `git rev-parse HEAD` sau commit |
| Baseline hiện có (không gồm file test mới) | `145 passed, 228 skipped` — 373 collected, 44.95s |
| Bộ test Accounting Engine | `11 passed` — 0.08s |
| `uv run --locked pytest` toàn backend | `156 passed, 228 skipped` — 384 collected, 44.94s |
| `git diff --cached --check` | PASS; các thay đổi T09 đã stage không có lỗi khoảng trắng |
| QA độc lập TV2 | Chưa giao; chờ Decision Owner |

T09 dừng ở bàn giao SHA ứng viên cho review. Chưa tích hợp API T08, chưa merge và chưa thay đổi trạng thái nghiệm thu ngoài task này.
