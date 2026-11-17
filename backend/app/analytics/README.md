# Module phân tích TV3

Accounting Engine ở [`accounting.py`](accounting.py) là hàm thuần: nhận sổ, lịch phiên XNYS và bảng giá qua tham số; không truy cập FastAPI, cơ sở dữ liệu, mạng hoặc lịch phiên bên ngoài. Adapter của TV2 chịu trách nhiệm đọc bản ghi lưu trữ và nạp lịch/giá.

```python
from app.analytics.accounting import calculate_accounting, validate_transaction_insert

result = calculate_accounting(
    transactions,
    xnys_sessions=sessions,
    valuation_date="2026-10-15",
    prices=price_rows,
)
```

Đầu vào chấp nhận trường giao dịch T03 (`date`) hoặc T08 (`trade_date`), cùng `sequence`, `type`, `symbol`, `quantity`, `price`, `amount`, `fee` và `id`/`transaction_id`. Replay theo `(trade_date, sequence)` bằng `Decimal`. Kết quả giữ nguyên độ chính xác, gồm tiền mặt, vị thế, giá vốn bình quân, P&L đã thực hiện lũy kế và—nếu có close đúng ngày chốt cho mọi vị thế đang mở—giá trị thị trường, P&L chưa thực hiện và NAV. Không tự dùng giá cũ. Thiếu close được liệt kê trong `missing_prices` và làm các tổng giá trị cần định giá thành `None`; các số dư kế toán vẫn có.

Khi truyền `valuation_date`, mỗi giá phải mang ngày phiên: hàng `{symbol, session_date, close}` (chấp nhận bí danh `date`), khóa `(symbol, date)`, hoặc bản ghi theo mã có `session_date`/`date` và `close`. `symbol → close` và bản ghi thiếu ngày bị từ chối bằng `AccountingInputError(field="session_date", code="required")`. Giá có ngày khác ngày chốt được bỏ qua, không dùng làm giá thay thế. TV2 cần giữ ngày phiên trong mọi hàng giá khi gọi engine.

Sau khi chuẩn hóa ngày và bỏ các giá không thuộc `valuation_date`, mỗi cặp `(symbol, session_date)` chỉ được xuất hiện một lần, kể cả khi hai close giống nhau hoặc ngày được ghi bằng dạng khác nhau. Khóa trùng bị từ chối với `AccountingInputError(code="duplicate_price_key")`; thông báo nêu mã và ngày phiên. Quy tắc này áp dụng đồng nhất cho hàng giá, khóa `(symbol, date)` và bản ghi theo mã.

`validate_transaction_insert(existing_transactions, candidate_transaction, ...)` phát lại bản sao lịch sử cùng giao dịch mới, không sửa đầu vào. Nếu lịch sử có bước đầu tiên làm tiền mặt hoặc số lượng âm, hàm ném `AccountingViolation`. `.sequence` và `.trade_date` luôn chỉ giao dịch vi phạm trong replay. `.to_error_detail()` tạo trường B6 cho TV2: `field`, `code`, `message`, `transaction_id`, `sequence`, `trade_date`, `shortfall` và `symbol` khi bán thiếu số lượng. Với giao dịch mới chưa lưu, `transaction_id` và `sequence` trên chi tiết API là `null`; engine vẫn giữ sequence nội bộ để kiểm tra và tái hiện.

Giá trị engine là `Decimal`, không làm tròn tại biên API và không đổi lợi suất sang điểm phần trăm. `calculate_accounting` và `validate_transaction_insert` chạy trong ngữ cảnh Decimal cục bộ cố định 28 chữ số có nghĩa, độc lập với precision của caller; ngữ cảnh caller được khôi phục khi hàm kết thúc. Lỗi số học do đầu vào vượt miền được chuyển thành `AccountingInputError(code="out_of_range")`. TV2 chuyển `Decimal` sang chuỗi tại biên API và áp dụng B5 đúng một lần. TV2 cũng cần ghi giao dịch và kết quả phát lại trong cùng transaction cơ sở dữ liệu để lần ghi bị từ chối không làm thay đổi sổ.

Dùng [các fixture kế toán T03](../../tests/fixtures/) và [báo cáo bàn giao T09](../../../docs/tv3/ban-giao-t09.md) để tái hiện.

## Định giá, hiệu suất và phân bổ T12

`calculate_valuation`, `calculate_performance` và `calculate_allocation` ở `valuation.py`, `performance.py` và `allocation.py` là các hàm thuần. Chúng nhận sổ giao dịch, lịch XNYS, giá theo mã/ngày phiên và ngày chốt/kỳ qua tham số; không đọc cơ sở dữ liệu, gọi mạng hay tự lấy giá. Ngày `as_of` không phải phiên được lùi về phiên XNYS gần nhất trước đó. Giá chỉ được ghép đúng ngày phiên đã phân giải.

`calculate_valuation(...) -> PortfolioValuation` trả `as_of`, `cash`, vị thế theo mã, `positions_value`, `realized_pnl`, `unrealized_pnl`, `nav`, `missing_prices`, `data_status` và `data_reason`. Khi thiếu giá, tiền mặt, số lượng, giá vốn và lãi đã thực hiện vẫn có; các tổng phụ thuộc đủ định giá trả `None`.

`calculate_performance(...) -> PerformanceResult` nhận thêm `period_start`, `period_end` và `as_of` tùy chọn. `series` gồm NAV, tiền mặt, giá trị vị thế, dòng vốn ngoài ròng cuối phiên và lợi suất từng phiên. Nạp/rút được gán vào phiên XNYS kế tiếp nếu ngày gốc nằm ngoài lịch; phí, cổ tức, mua và bán có dòng vốn ngoài bằng 0. Lợi suất ngày là `(NAV_t - external_flow_t) / NAV_prev - 1`. `twr.value`, `daily_return` và `max_drawdown.value` là tỷ lệ `Decimal` chưa làm tròn; `0.004` tương ứng 0,40%. `baseline` là NAV của phiên ngay trước phiên đầu kỳ nếu lịch được cung cấp.

TWR bỏ qua lợi suất null ở phiên cấp vốn đầu khi các lợi suất hợp lệ sau đó tạo thành một đoạn liên tục. `twr.observations` luôn đếm số điểm `daily_return` khác null, kể cả khi TWR phải trả null vì kỳ bao trùm điểm cấp vốn lại. Khi đó TWR/MDD trả `no_data / no_nav_baseline`; MDD observations là `null` vì không dựng chuỗi chỉ số không liên tục. Nếu không có lợi suất hợp lệ nhưng cũng không có điểm ngắt qua recap, TWR observations bằng 0 và MDD observations bằng 0. Chỉ dựng chuỗi MDD cho kỳ có lợi suất liên tục; kỳ sau recap bắt đầu từ mốc mới khi có lợi suất hợp lệ. Nếu giá thiếu trong chuỗi cần thiết, TWR và MDD trả `missing_prices / missing_prices`, không nối qua khoảng trống. MDD là độ sâu dương hoặc 0; observations gồm mốc chỉ số và các lợi suất hợp lệ trong chuỗi liên tục.

`calculate_allocation(...) -> PortfolioAllocation` trả tỷ lệ `Decimal` theo mã, loại, ngành và tiền mặt riêng. `assets` nhận mapping `symbol -> {type|asset_type, sector}` hoặc iterable hàng metadata. Vị thế có quantity bằng 0 được bỏ qua trước khi tra metadata và phân nhóm; metadata chỉ bắt buộc với mã đang nắm giữ. Ngành null/rỗng được gom vào `unclassified` và vẫn tính trong NAV. Khi thiếu giá, NAV và tỷ trọng là `None`; giá trị của từng nhóm chỉ xác định nếu tất cả vị thế trong nhóm được định giá. Khi NAV bằng 0, mọi tỷ trọng là `None`; theo T03 và bản nháp T11 `82637f2`, định giá/phân bổ vẫn có `data_status=ok` nếu NAV đã biết và danh mục từng có giao dịch. `no_nav_baseline` chỉ dùng cho TWR/MDD khi thiếu mốc hiệu suất. Xem [bàn giao T12](../../../docs/tv3/ban-giao-t12.md#đối-chiếu-hợp-đồng-t11).

Cả ba hàm giữ Decimal trong ngữ cảnh cục bộ 28 chữ số có nghĩa như T09; API TV2 chịu trách nhiệm đổi tỷ lệ sang điểm phần trăm và làm tròn đúng một lần theo B5. Giá trị nguồn, `price_source` và `is_simulated` lấy từ metadata giá do TV2 cung cấp và được tổng hợp tại adapter API.
