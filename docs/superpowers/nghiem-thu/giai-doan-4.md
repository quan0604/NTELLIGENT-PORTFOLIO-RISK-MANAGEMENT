# Biên bản nghiệm thu · Giai đoạn 4 (Bàn biểu đồ)

- Bản đối chiếu trên nhánh `v3/thi-truong`, commit cục bộ `5a994191b4921a12c90055c3e81102bdf1e24427`.
- Kết luận hiện tại **đã bàn giao mã Task 15–19 và đạt các kiểm tra tự động đã chạy tại máy. Chờ nghiệm thu giao diện và CI trên đúng commit Giai đoạn 4.**
- Phạm vi theo [plan Bàn biểu đồ realtime](../plans/2026-12-12-ban-bieu-do-realtime.md), Task 15–19.

## Commit và bằng chứng đã có

| Task | Commit | Kết quả |
|---|---|---|
| 15 · Danh mục mã, cờ và nến mô phỏng | `94171fc` | Đạt 79/79 test trong lượt kiểm độc lập, gồm hai vòng migration 0013/0014, OHLC sát trần và seed chỉ bù ô thiếu. |
| 16 · API danh mục và nến | `32e170a`, sửa tại `8b281d4` | Lượt sửa đạt 66/66 test. Xác nhận gộp đúng khối lượng sát trần, không trộn nguồn và cờ tách theo tài khoản. Hợp đồng đạt 78 thao tác và 57/57 ca tự kiểm. |
| 17 · Khung Bàn biểu đồ | `ed525db` | Đã có route, biểu đồ, bộ chọn khung và bố cục. Chờ xác nhận hiển thị sau đăng nhập. |
| 18 · Watchlist, tìm kiếm và Yêu thích | `f07cc04`, sửa tại `5a99419` | Test mô hình đạt cho tìm kiếm, nhóm danh mục và khóa ghi theo từng mã. Chờ kiểm luồng trên trình duyệt. |
| 19 · Cột phải và liên kết Thị trường | `4630f9f` | Test mô hình đạt cho dữ liệu lịch và liên kết theo asset_id. Chờ kiểm tích hợp trên trình duyệt. |

Lượt kiểm độc lập trên `5a99419` cho kết quả **27/27 test workspace-model** và **445/445 test frontend** trên 47 tệp. `build`, `build:v2`, `check:offline` và `test:e2e:typecheck` đều thoát 0. HTML/CSS có 0 tham chiếu URL ngoài. Diff commit sửa cờ đúng 5 tệp và `git diff --check` đạt.

## Nghiệm thu còn chờ

| Mục | Cần xác nhận |
|---|---|
| Biểu đồ | XAUUSD 5m có nến, khối lượng, nhãn Mô phỏng và ghi chú Hợp đồng Binance XAUUSDT. Đổi khung và kiểu biểu đồ hoạt động. Ghi phạm vi dữ liệu thực khi bấm 5Y và ALL. |
| Watchlist và tìm kiếm | Gắn/bỏ cờ BTCUSDT từ cả hai bề mặt, tải lại để đối chiếu. Tìm NVDA bằng bàn phím và kiểm nhóm Yêu thích. |
| Cột phải và liên kết | Thứ tự Watchlist, Cảnh báo, Lịch kinh tế. Kiểm cuộn và bố cục hẹp. AAPL đi được hai chiều và giữ danh mục khi quay về Thị trường. |
| Lịch kinh tế | Quan sát một sự kiện từ trước giờ công bố đến khi số thực tế tự hiện sau lần làm mới. |
| CI | Push riêng nhánh v3/thi-truong khi được phép và xác nhận CI xanh trên đúng commit nghiệm thu. |

Công cụ trình duyệt của chat chưa truy cập được phiên v3 đã đăng nhập tại lượt kiểm trước. Cơ sở dữ liệu ban đầu được seed 730 ô ngày mỗi mã. Preset 5Y cần được đối chiếu với khoảng thực tế hiển thị.

## Trạng thái triển khai và Git khi lập biên bản

| Hạng mục | Trạng thái |
|---|---|
| v3 · iprm-v3 · 9443 | Health trả `{"status":"ok"}`. PostgreSQL ở `0014_instruments`, có 16 mã và 92.368 nến, toàn bộ mang nguồn `simulated`. |
| v2 · iprm-nghiemthu · 8443 | Health trả `{"status":"ok"}`. |
| Remote | `origin/v3/thi-truong` vẫn ở mốc Giai đoạn 3 `2a4f6a3`. `origin/main` ở `d093ed1`. Chưa có lượt CI cho commit Giai đoạn 4. |

## Bàn giao sang Giai đoạn 5

Theo plan, Task 20 xây feed Binance và bộ mô phỏng, Task 21 nối SSE qua Nginx, Task 22 cập nhật biểu đồ và Watchlist trực tiếp. Khi chốt Giai đoạn 4, dùng đúng commit đã nghiệm thu làm mốc giao Task 20. Giữ nến thật và nến mô phỏng theo nguồn, kiểm riêng chiến lược khôi phục kết nối và cách cập nhật nến ở các khung lớn.
