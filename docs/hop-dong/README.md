# Hợp đồng bàn giao giữa giao diện, backend và phần phân tích

## Bắt đầu với T01, T02 và T03

TV2 soạn OpenAPI tại `docs/hop-dong/openapi.yaml`. TV1 rà các màn hình, dữ liệu hiển thị và phản hồi lỗi. TV3 rà đơn vị, ngày phiên, cách diễn giải chỉ số và trạng thái thiếu dữ liệu. Cập nhật mẫu JSON khi cả ba thống nhất phiên bản đầu ở cuối tuần 2.

[Phản hồi Dashboard mẫu](dashboard-mau.json) dùng dữ liệu mô phỏng từ [ca kế toán](../../backend/tests/fixtures/accounting_basic.json). TV1 có thể dùng để dựng giao diện trước. Dạng trường của mẫu là đề xuất để TV2 đối chiếu trong T02. Endpoint đang chạy trong sườn là `GET /api/v1/health` với phản hồi `{"status":"ok"}`.

## Bản đầu của T02

| Tệp | Nội dung |
|---|---|
| [openapi.yaml](openapi.yaml) | Hợp đồng OpenAPI 3.1. `x-status` cho biết endpoint đang chạy (`implemented`) hay mới là thiết kế (`planned`). |
| [mau/](mau/) | JSON mẫu cho tài khoản, hồ sơ rủi ro và danh mục, kèm các ca lỗi. |
| [kiem_tra_mau.py](kiem_tra_mau.py) | Kiểm tra hợp đồng hợp lệ, mọi ví dụ khớp schema và `implemented` khớp route thật. Cách chạy ở [hướng dẫn chạy](../tv2/huong-dan-chay-dev.md). |

Các điểm TV1 và TV3 cần xác nhận được liệt kê ở [bàn giao T02](../tv2/ban-giao-t02.md).

## Trường cần thống nhất trong OpenAPI

| Nội dung | Quy ước để bắt đầu |
|---|---|
| Đường dẫn | Dùng tiền tố `/api/v1`. TV2 ghi rõ phương thức, đường dẫn, quyền và ví dụ lỗi theo từng nghiệp vụ. |
| Định danh và ngày | Định danh danh mục là chuỗi. Ngày phiên dạng `YYYY-MM-DD` theo lịch Mỹ. Thời điểm đồng bộ dùng dấu thời gian có múi giờ. |
| Số tiền và số lượng | Giữ dạng chuỗi thập phân trong JSON để bảo toàn độ chính xác. Định nghĩa rõ cách hiển thị USD, phần trăm và tỷ lệ. |
| Trạng thái giá và chỉ số | Kèm ngày chốt, kỳ tính, nguồn giá và lý do khi không đủ dữ liệu. Trường chưa tính được dùng `null`, danh sách giá thiếu nêu mã và ngày bị ảnh hưởng. |
| Lỗi | Ghi rõ phản hồi khi hết phiên, thiếu quyền, trường dữ liệu không hợp lệ và khi số dư không đủ. TV1 dựng trạng thái từ các trường lỗi TV2 công bố. |

## Bàn giao và ghép từng đợt

| Đợt | TV3 → TV2 | TV2 → TV1 | Cách đối chiếu |
|---|---|---|---|
| Tuần 2–4 | Quy ước ngày, số liệu, dữ liệu mẫu | OpenAPI, JSON mẫu, API xác thực và danh mục | Hai tài khoản thao tác trên danh mục riêng. |
| Tuần 5–6 | Accounting Engine, đầu vào/đầu ra, kết quả tính tay | API ghi giao dịch và đọc nắm giữ | Nạp, mua, bán rồi đối chiếu số dư và lãi đã thực hiện. |
| Tuần 7–8 | Kết quả NAV, TWR, phân bổ và dữ liệu giá | API hiệu suất, phân bổ, ngày chốt và nguồn | Nạp thêm khi giá đứng yên và có NAV đầu kỳ cho TWR ngày 0%. |
| Tuần 9–10 | Risk Engine, ma trận tương quan, kỳ tính, số mẫu | API rủi ro và trạng thái dữ liệu | UI khớp kết quả mẫu và giải thích trường hợp chưa tính được. |

Khi thay đổi hợp đồng, ghép ví dụ mới và bước kiểm tra trong pull request để người dùng hợp đồng có thể cập nhật cùng đợt.

## Quy ước tham_so

Ví dụ trong `mau/*.json` có thể kèm khối `tham_so`, liệt kê tham số truy vấn cần gửi để tái tạo đúng ví dụ đó. Ví dụ không có `tham_so` dùng giá trị mặc định của thao tác trong `openapi.yaml`. Các khóa đang dùng: `as_of`, và `period` nếu có.

Với `getRisk`, `period` mặc định là `ALL` (xem tham số `Period`). Các ví dụ kỳ `1M` trong `rui-ro.json` ghi rõ `"period": "1M"` trong `tham_so`.

## Phạm vi ví dụ

Bốn thao tác sau không có ví dụ trong `mau/`: `getHealth`, `listAssets`, `listTransactions`, `getHoldings`.

- `listAssets`, `listTransactions`, `getHoldings`: `backend/tests/test_openapi_runtime_t08.py` đối chiếu với phản hồi thật của ứng dụng.
- `getHealth`: không có kiểm thử đối chiếu với hợp đồng. `backend/tests/test_health.py` kiểm endpoint nhưng không đọc `openapi.yaml`; chỉ có schema trong `openapi.yaml`.
