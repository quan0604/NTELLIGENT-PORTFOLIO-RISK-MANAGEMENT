# Sườn triển khai TV2 Backend và tích hợp

**Giao việc.** Phụ trách FastAPI, PostgreSQL, xác thực, hợp đồng API, ghép hai engine và đóng gói bản chạy theo [bảy task của TV2](02_TV2_Backend_Tich_hop.md). Làm T02 trước. Cung cấp phản hồi mẫu cho TV1 và thông qua đầu vào/đầu ra của engine với TV3.

## Khởi động với T02

1. Đọc [kế hoạch tổng](00_Ke_hoach_tong.md) và chạy FastAPI theo [README](../README.md). Gọi `GET /api/v1/health` để xác nhận sườn đang chạy.
2. Soạn `docs/tv2/architecture.md`, `docs/tv2/erd.md` và `docs/hop-dong/openapi.yaml`. Xác định các lớp API, nghiệp vụ, engine, lưu trữ và tích hợp dữ liệu. Ghi quan hệ quyền sở hữu tài khoản, danh mục và giao dịch.
3. Gửi TV1 phản hồi mẫu cho màn hình tài khoản và danh mục. So lại [quy ước hợp đồng](../docs/hop-dong/README.md) với TV1 và TV3 trước khi dùng làm đầu vào cho T04, T05, T06.
4. Mở pull request T02 trên nhánh `tv2/t02-kien-truc-api` sau khi có nhánh nền. TV1 kiểm tra bằng cách dùng OpenAPI và JSON mẫu dựng luồng đầu tiên. [Chi tiết T02](02_TV2_Backend_Tich_hop.md#t02).

## Vị trí làm việc theo task

| Task | Vị trí | Bàn giao chính |
|---|---|---|
| [T02](02_TV2_Backend_Tich_hop.md#t02) | `docs/tv2/`, `docs/hop-dong/` | Kiến trúc, ERD, OpenAPI, mẫu dữ liệu và hướng dẫn phát triển. |
| [T05](02_TV2_Backend_Tich_hop.md#t05) | `backend/app/`, `backend/migrations/`, `backend/tests/` | Xác thực, quyền sở hữu, hồ sơ và danh mục cho T04. |
| [T08](02_TV2_Backend_Tich_hop.md#t08) | `backend/app/`, `backend/tests/` | Giao dịch và nắm giữ nối Accounting Engine T09. |
| [T11](02_TV2_Backend_Tich_hop.md#t11) | `backend/app/`, `docs/hop-dong/` | Định giá, TWR, phân bổ, trạng thái đồng bộ từ T12. |
| [T14](02_TV2_Backend_Tich_hop.md#t14) | `backend/app/`, `backend/tests/` | API rủi ro từ T15, quyền truy cập và quản trị cơ bản. |
| [T17](02_TV2_Backend_Tich_hop.md#t17) | `README.md`, cấu hình Docker Compose | Môi trường demo, migration, nạp dữ liệu, kiểm tra bảo mật. |
| [T20](02_TV2_Backend_Tich_hop.md#t20) | `docs/tv2/`, `README.md` | Bản nộp có mã phiên bản, tài liệu kiến trúc và cài đặt. |

Chạy `uv run --locked pytest` từ `backend/`. Ghi cách áp dụng migration hoặc tái hiện lỗi trong pull request khi task liên quan. [Quy trình GitHub](08_Workflow_GitHub.md).
