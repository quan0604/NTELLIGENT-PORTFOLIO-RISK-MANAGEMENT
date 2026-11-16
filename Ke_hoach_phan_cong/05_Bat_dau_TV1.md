# Sườn triển khai TV1 Giao diện

**Giao việc.** Phụ trách frontend và luồng người dùng theo [bảy task của TV1](01_TV1_Giao_dien.md). Làm T01 trước. Dùng dữ liệu mẫu để dựng wireframe và rà các trạng thái hiển thị với TV3. Dùng OpenAPI do TV2 công bố khi nối API thật.

## Khởi động với T01

1. Đọc [kế hoạch tổng](00_Ke_hoach_tong.md) và chạy [sườn frontend](../README.md#chạy-thử-sườn-trên-máy).
2. Soạn `docs/tv1/srs-use-case.md` và `docs/tv1/wireframe.md`. Bao phủ đăng ký, đăng nhập, hồ sơ rủi ro, quản lý danh mục, ghi giao dịch và xem Dashboard. Bổ sung trạng thái trống, lỗi giao dịch, hết phiên và thiếu dữ liệu giá.
3. Dựa trên [JSON Dashboard mẫu](../docs/hop-dong/dashboard-mau.json) để mô tả các thẻ cần hiển thị. Gửi TV2 yêu cầu trường dữ liệu và nhờ TV3 rà đơn vị, ngày chốt và số liệu.
4. Mở pull request cho T01 trên nhánh `tv1/t01-srs-wireframe` sau khi có nhánh nền. TV3 kiểm tra với luồng và tiêu chí trong [T01](01_TV1_Giao_dien.md#t01).

## Vị trí làm việc theo task

| Task | Vị trí | Bàn giao chính |
|---|---|---|
| [T01](01_TV1_Giao_dien.md#t01) | `docs/tv1/` | SRS, Use Case và wireframe. |
| [T04](01_TV1_Giao_dien.md#t04) | `frontend/src/features/auth/`, `frontend/src/features/portfolios/` | Tài khoản, hồ sơ rủi ro và danh mục nối API T05. |
| [T07](01_TV1_Giao_dien.md#t07) | `frontend/src/features/transactions/` | Form, lịch sử giao dịch, bảng nắm giữ và lỗi từ API T08. |
| [T10](01_TV1_Giao_dien.md#t10) | `frontend/src/features/dashboard/` | NAV, hiệu suất và phân bổ từ API T11. |
| [T13](01_TV1_Giao_dien.md#t13) | `frontend/src/features/risk/` | Thẻ rủi ro, heatmap và trạng thái chưa đủ dữ liệu từ API T14. |
| [T16](01_TV1_Giao_dien.md#t16) | `frontend/e2e/`, `docs/tv1/` | Kiểm thử Playwright và hướng dẫn sử dụng. |
| [T19](01_TV1_Giao_dien.md#t19) | `docs/tv1/` | Báo cáo, slide, kịch bản và kết quả diễn tập. |

Chạy `npm --prefix frontend run build` và `npm --prefix frontend test` cho phần mã giao diện. Ghi bước tái hiện và phiên bản hợp đồng đã dùng trong pull request. [Quy trình GitHub](08_Workflow_GitHub.md).
