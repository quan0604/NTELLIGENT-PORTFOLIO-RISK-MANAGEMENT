# Intelligent Portfolio & Risk Management

Workspace khởi tạo cho đồ án quản lý danh mục và phân tích rủi ro. Sườn có frontend React/TypeScript/Tailwind, backend FastAPI với endpoint kiểm tra kết nối, vị trí dành cho hai engine và bộ dữ liệu kế toán mẫu. Phần nghiệp vụ thuộc các task T01–T21 trong kế hoạch 14 tuần.

## Nhận việc

| Vai trò | Hướng dẫn bắt đầu | Task đầu tiên |
|---|---|---|
| TV1 · Giao diện | [Sườn TV1](Ke_hoach_phan_cong/05_Bat_dau_TV1.md) | T01 · SRS, Use Case, wireframe |
| TV2 · Backend và tích hợp | [Sườn TV2](Ke_hoach_phan_cong/06_Bat_dau_TV2.md) | T02 · Kiến trúc, ERD, OpenAPI |
| TV3 · Dữ liệu và phân tích | [Sườn TV3](Ke_hoach_phan_cong/07_Bat_dau_TV3.md) | T03 · Quy ước tính, bộ dữ liệu đối chiếu |

Xem [kế hoạch tổng](Ke_hoach_phan_cong/00_Ke_hoach_tong.md), [bảng tiến độ](Ke_hoach_phan_cong/04_Theo_doi_tien_do.md), [hợp đồng giữa các phần](docs/hop-dong/README.md) và [cách làm việc trên GitHub](Ke_hoach_phan_cong/08_Workflow_GitHub.md).

## Chạy thử sườn trên máy

Chuẩn bị Node.js 22.12+ trong dòng 22 hoặc Node.js 24, npm, Python 3.12+ và uv. Chạy hai cửa sổ terminal từ thư mục dự án.

**Terminal 1 · Backend**

```powershell
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 · Frontend**

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Mở [giao diện tại cổng 5173](http://127.0.0.1:5173). Khi kết nối thành công, giao diện hiển thị **Đã kết nối API**. Vite chuyển yêu cầu `/api/v1/health` sang FastAPI tại cổng 8000. Có thể xem [OpenAPI của endpoint hiện có](http://127.0.0.1:8000/docs). Bản sườn chạy được trước khi cấu hình PostgreSQL hoặc nhà cung cấp giá.

## Kiểm tra trước khi mở pull request

```powershell
npm --prefix frontend run build
npm --prefix frontend test
cd backend
uv run --locked pytest
```

Chạy thêm các ca nghiệm thu thuộc task đã nhận. Ghi kết quả và bước tái hiện vào pull request. [Tài liệu Vite](https://vite.dev/guide/), [Tailwind với Vite](https://tailwindcss.com/docs/installation/using-vite), [kiểm thử FastAPI](https://fastapi.tiangolo.com/tutorial/testing/).
