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
