# Bàn giao T02 · Kiến trúc, ERD, OpenAPI

| Thông tin | Nội dung |
|---|---|
| Mã task | T02 · TV2 · tuần 1–2 |
| Người kiểm tra | TV1 (rà theo wireframe T01), TV3 góp ý quy ước tính (T03) |
| Trạng thái | **Chờ kiểm tra** |
| Nhánh | `tv2/t02-kien-truc-api` |
| Pull request | Mở bằng liên kết ở mục 6 (cần tài khoản GitHub có quyền) |

## 1. Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| [docs/tv2/architecture.md](./architecture.md) | Modular Monolith, các lớp và quy tắc phụ thuộc, ba luồng dữ liệu (ghi giao dịch, đọc phân tích, đồng bộ giá), bảo mật, mô hình lỗi. |
| [docs/tv2/erd.md](./erd.md) | ERD cho 9 bảng, ràng buộc `CHECK` theo loại giao dịch, quy tắc quyền sở hữu. |
| [docs/hop-dong/openapi.yaml](../hop-dong/openapi.yaml) | OpenAPI 3.1, 24 thao tác. Mỗi thao tác có `x-status` và `x-task`. Xác thực, hồ sơ và danh mục chi tiết đầy đủ. Các nhóm sau (giao dịch, giá, hiệu suất, phân bổ, rủi ro, quản trị) có hình dạng đề xuất và ví dụ. |
| [docs/hop-dong/mau/](../hop-dong/mau/) | 23 ví dụ JSON cho tài khoản, hồ sơ rủi ro và danh mục, gồm thành công, lỗi nhập liệu, chưa đăng nhập, hết phiên, thiếu CSRF, khóa tạm và `404` khi truy cập danh mục người khác. |
| [docs/hop-dong/kiem_tra_mau.py](../hop-dong/kiem_tra_mau.py) | Kiểm tra OpenAPI hợp lệ, mọi ví dụ khớp schema, `implemented` khớp route thật. |
| [docs/tv2/huong-dan-chay-dev.md](./huong-dan-chay-dev.md), `compose.dev.yaml`, `backend/.env.example` | Hướng dẫn chạy môi trường phát triển và cấu hình PostgreSQL. |

Endpoint đã chạy thật: **chỉ** `GET /api/v1/health`. Mọi endpoint khác là `planned`.

## 2. Cách tái hiện và kết quả

Thực hiện ngày 2026-11-16 trên Windows, Python 3.12.13, uv.

| Lệnh (từ `backend/`) | Kết quả |
|---|---|
| `uv run --locked pytest` | `1 passed` (`test_health_endpoint`) |
| `uv run --locked uvicorn app.main:app --port 8765` rồi `GET /api/v1/health` | `{"status":"ok"}`, `GET /openapi.json` trả 200 |
| `uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema python ../docs/hop-dong/kiem_tra_mau.py` | `24 thao tác, 107 ví dụ nhúng, 23 ví dụ trong mau/, 1 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau.` |

**Chưa kiểm chứng:** `compose.dev.yaml` (máy soạn không có Docker daemon hoạt động) và các kiểm thử `npm` của frontend (không thuộc phạm vi T02, không chạy).

## 3. Bàn giao cho TV1: cần xác nhận theo wireframe T01

Dùng `openapi.yaml` và `mau/` để dựng luồng đầu tiên của T04. TV1 đối chiếu và trả lời:

| # | Nội dung đề xuất | Cần TV1 xác nhận |
|---|---|---|
| 1 | Hồ sơ rủi ro có 6 trường: mục tiêu, thời hạn, chấp nhận biến động, chấp nhận tổn thất (%), nhu cầu thanh khoản, phong cách. `risk_category` do server tính, chỉ hiển thị tham khảo | Đủ trường so với wireframe? Nhãn và lựa chọn của từng trường |
| 2 | Chưa có hồ sơ thì `GET /profile/risk` trả `404 risk_profile_not_set` | Giao diện xử lý được `404` này, hay muốn `200` với giá trị rỗng? |
| 3 | Danh sách danh mục có `transaction_count` để biết "danh mục trống" | Cần thêm NAV hoặc tóm tắt khác trên thẻ danh mục? |
| 4 | **Đã sửa theo UC-01 của TV1:** đăng ký không tạo phiên, trả `201` với `user`, giao diện mở màn hình đăng nhập. Form chỉ cần email và mật khẩu (`display_name` tùy chọn). Đăng nhập trả `csrf_token`, giao diện giữ trong bộ nhớ và gọi `GET /auth/me` khi tải lại trang | Đồng ý? Email trùng trả `409 email_already_registered` |
| 5 | Mật khẩu tối thiểu 10 ký tự. `message` lỗi là tiếng Việt, giao diện có thể thay bằng chuỗi riêng theo `code` | Đồng ý? |
| 6 | Sổ giao dịch chỉ thêm, chưa có sửa hoặc xóa | Người dùng nhập nhầm sẽ làm gì trên wireframe? Nếu cần sửa/xóa, đề xuất thêm vào T08 |
| 7 | Các kỳ phân tích: `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL` | Khớp bộ chọn kỳ của Dashboard? |

## 4. Bàn giao cho TV3: cần xác nhận theo T03

| # | Nội dung đề xuất | Cần TV3 xác nhận |
|---|---|---|
| 1 | Chỉ số phần trăm là chuỗi **điểm phần trăm** (`"25.00"` là 25%), kèm `unit: percent`. Sharpe và tương quan dùng `unit: ratio` | Quy ước đơn vị và số chữ số hiển thị (đề xuất lưu `NUMERIC(24,8)`, hiển thị 2 chữ số) |
| 2 | Maximum Drawdown trả **độ lớn dương** (`"0.20"` nghĩa là sụt 0,20%) | Dấu mong muốn (dương hay âm) |
| 3 | `data_status` tổng hợp lấy trạng thái xấu nhất của các chỉ số. Lý do: `missing_prices`, `insufficient_observations`, `zero_variance`, `no_nav_baseline`, `no_transactions` | Đủ lý do chưa? Thứ tự ưu tiên khi có nhiều lý do |
| 4 | Giao diện engine nhận danh sách sự kiện cùng cấu trúc `accounting_basic.json` (`sequence, date, type, symbol, quantity, price, fee, amount`) và trả vị thế, tiền mặt, lãi lỗ, nguyên nhân từ chối | Chốt tên trường và kiểu trả về khi bàn giao T09 |
| 5 | Adapter giá nằm ở `backend/app/integrations/prices/`, tách khỏi `analytics/` | Đồng ý vị trí? |
| 6 | Mua/bán có buộc `trade_date` là phiên XNYS không? Hiện hợp đồng chưa ép | Quy tắc ngày phiên |
| 7 | Ví dụ `performance` dựng từ `accounting_basic.json` với **giả định mô phỏng** giá DEMO ngày 2026-10-14 là 100.00, vì fixture chỉ có giá ngày 10-15 | Bổ sung giá theo ngày vào bộ dữ liệu T03 để thay giả định này |
| 8 | `dashboard-mau.json` được giữ nguyên. Schema `Valuation` là siêu tập của nó (thêm `positions_value` và `positions`) | Xác nhận trường `price_source`, `missing_prices` đúng ý TV3 |

## 5. Thay đổi hợp đồng so với tài liệu có sẵn

Không có thay đổi phá vỡ. `docs/hop-dong/README.md` có thêm mục chỉ đường tới các tệp T02. `dashboard-mau.json` không đổi.

## 6. GitHub

Ngày 2026-11-16, repo ban đầu còn trống. Chủ repo đồng ý để TV2 tạo nhánh nền, nên `main` được khởi tạo bằng commit `3ca540a` (`chore: bootstrap portfolio risk workspace`, 32 tệp). Commit này chỉ chứa sườn gốc. Phần việc dở của TV1 (`docs/tv1/`) và TV3 (fixture mới trong `backend/tests/fixtures/`, bản sửa của `accounting_basic.json`) nằm cùng thư mục làm việc nhưng **không** đưa vào, và `accounting_basic.json` trên `main` là bản gốc.

Nhánh T02: `tv2/t02-kien-truc-api`, tạo từ `origin/main`. Tệp đã stage:

```powershell
git add -- docs/tv2/ docs/hop-dong/ compose.dev.yaml backend/.env.example Ke_hoach_phan_cong/04_Theo_doi_tien_do.md
```

Mở pull request về `main`: <https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/compare/main...tv2/t02-kien-truc-api>. Môi trường soạn không có đăng nhập GitHub (`gh` chưa đăng nhập), nên việc bấm tạo pull request cần người có quyền thực hiện. Dùng mục 1 đến 5 của tệp này làm mô tả, mời TV1 review và TV3 góp ý.

Lưu ý cho TV3: bản `accounting_basic.json` đang sửa trong thư mục làm việc đã có thêm mảng `prices` với giá DEMO ngày 2026-10-14 là 100.00, trùng giả định của ví dụ `performance` ở mục 4, câu 7. Khi TV3 đưa bản đó vào `main`, nên bỏ ghi chú giả định trong `openapi.yaml`.
