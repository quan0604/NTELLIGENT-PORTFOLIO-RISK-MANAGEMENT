# 29 · DO TV2 · Bộ đầu vào V1 và bản sửa hợp đồng T23

## Mốc phối hợp

- T22 hiện dùng `92a3218776955553d184f27285340451e28d38f9` và hồ sơ 28 để đồng bộ ma trận và kiểm T23-01.
- T23 nền `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201` / tree `bf4adc90007561a8cac1d573559b9f0d20ba1cec`. Có bản vá hợp đồng T23-IMP-7 trong checkout tách riêng. SHA ứng viên cuối chỉ ghim sau khi chốt các điểm phạm vi và tạo commit.
- T24 chọn `86d91ded1c52284bed045ec0f67e831124d7627a` / tree `04d9a4948f7673713cb72555c98cb54dfc01ad2f` cho lượt tích hợp tiếp theo theo quyết định Leader. T24-QAC-3 17/17 lịch sử thuộc cặp `1117aa6 + 8c265e3`.

## Quyết định và bằng chứng từng dòng T23

| Dòng | Kết quả DO TV2 | Điều còn cần chốt |
|---|---|---|
| MT-01-04 | Đã thêm ví dụ `listPortfolios` có `kind=real/paper`. `Portfolio.kind` vẫn là trường tùy chọn ở hợp đồng, mặc định real ghi trong schema. | TV1 đối chiếu nhãn; chỉ áp mặc định cho dữ liệu v1 thiếu kind. |
| MT-06-04 | `listAssets` đã có MIC `exchange` để chọn sàn. `TransactionCreate` hiện dùng `symbol`. | Leader và TV1 cần chốt định danh request v2 khi cùng mã xuất hiện ở nhiều sàn, ưu tiên `asset_id` nếu đặc tả chấp nhận. |
| MT-06-09 | Đặc tả có `fx_exchange` và tỷ giá người dùng nhập. Schema chưa định danh rõ tiền nguồn/đích. | Leader/TV3 xác nhận tên trường, chiều tỷ giá và quy tắc phí từ tiền nguồn. |
| MT-06-10 | Có mã `insufficient_cash`. | Leader/TV1 chốt cấu trúc trả `shortfall` và `currency` trong chi tiết lỗi, hoặc phê duyệt UI hiện thông báo chung. |
| MT-09-01 | `ImportBatch` hiện có `file_sha256`, chưa có metadata hiển thị. | Leader chốt lưu `created_at/file_name` cùng quy tắc hiển thị tên gốc, hoặc chọn trường thay thế cho lịch sử nhập. |
| MT-11-01 | Đã bổ sung `ScreenerItem.symbol/name` và ví dụ có tên. | TV1 xác minh và đồng bộ ma trận. |
| MT-11-02 | Đã định kiểu `exchange/asset_type/sector`, sector nullable. | TV1 xác minh nguồn bộ lọc. |
| MT-11-03 | Đã định kiểu `close/change_pct` theo tên đã có trong mẫu. `change_pct` là đơn vị phần trăm. | TV1 xác nhận mapping `price → close` và `change_percent → change_pct` trong ma trận, chuyển Leader nếu muốn đổi tên hợp đồng. |

## Cutoff FX-6 đã đưa vào bản vá

Nguồn là fixture và bàn giao DO TV3 ở `86d91de`. Máy chủ ghi `order_time` khi chấp nhận lệnh, ISO 8601 có offset. `timezone` và `close_time` lấy từ lịch sàn/phiên. `order_date` biểu diễn ngày địa phương và `cutoff_rule` thể hiện phiên hiện tại hay kế tiếp. Request vẫn gửi asset, side và quantity. Mốc XSTC 14:45 `Asia/Ho_Chi_Minh` là mô phỏng. Ba ca ngày 03/11/2026: 14:44 → 03/11 @ 10100, 14:45 và 14:46 → 04/11 @ 10200. Đã thêm ba ví dụ và đường dẫn JSON vào hai bảng FX, giữ trạng thái planned T32.

Bản vá cũng kiểm trường hợp `tham_so={}`, query lệch response, và sửa hai mẫu Allocation về cùng đơn vị USD với NAV, dùng nhóm XNYS/USD. T23-04 còn BLOCKED vì chưa có ứng viên cuối và chưa có ủy quyền push/PR. Gói bàn giao này sẵn dùng để TV1 cập nhật ma trận và TV3 đối chiếu quy tắc. Chưa gửi ra ngoài.
