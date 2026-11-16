# Bàn giao T05 · Xác thực, hồ sơ rủi ro, danh mục

| Thông tin | Nội dung |
|---|---|
| Mã task | T05 · TV2 · tuần 3–4 |
| Người kiểm tra | TV1 (luồng tài khoản, hồ sơ, danh mục theo UC-01 và wireframe T01) |
| Trạng thái | **Chờ kiểm tra** |
| Nhánh | `tv2/t05-xac-thuc-danh-muc` |
| Nhánh nền | `tv2/t02-kien-truc-api` (T02 chưa vào `main`, nên PR này xếp chồng lên T02) |
| Pull request | Chưa mở. Xem mục 7 |

Trạng thái "Chờ kiểm tra" nghĩa là TV2 đã làm xong và kiểm tra được bằng máy. TV1 chưa nghiệm thu. Đây là tự đánh giá của người làm.

## 1. Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| `backend/app/core/` | Cấu hình, băm mật khẩu Argon2id, mã phiên, CSRF HMAC, định dạng lỗi, `request_id`. |
| `backend/app/db/` | Mô hình SQLAlchemy cho năm bảng, kết nối PostgreSQL. |
| `backend/app/services/` | Đăng ký, đăng nhập, khóa tạm, phiên, hồ sơ rủi ro, danh mục, nhật ký kiểm toán. |
| `backend/app/schemas/` | Kiểu dữ liệu vào và ra của API. |
| `backend/app/api/v1/` | Mười thao tác T05: đăng ký, đăng nhập, đăng xuất, `/auth/me`, hồ sơ rủi ro (2), danh mục (4). |
| `backend/app/cli.py` | Lệnh `create-admin`. |
| `backend/migrations/` | Migration `0001`: năm bảng, chỉ mục, ràng buộc. |
| `backend/tests/` | Kiểm thử đơn vị (không cần DB) và kiểm thử PostgreSQL (`-m postgres`). |
| [docs/tv2/thu-api-t05.md](./thu-api-t05.md) | Kịch bản thử API với hai tài khoản, dành cho TV1. |
| [docs/tv2/huong-dan-chay-dev.md](./huong-dan-chay-dev.md) | Cập nhật: migration, cổng PostgreSQL, lệnh kiểm thử, `create-admin`. |
| [docs/hop-dong/openapi.yaml](../hop-dong/openapi.yaml) | Mười thao tác T05 đánh dấu `x-status: implemented`. Thêm bốn mã chi tiết lỗi. |
| [docs/hop-dong/kiem_tra_mau.py](../hop-dong/kiem_tra_mau.py) | Đọc route từ `app.openapi()` vì FastAPI 0.163 lồng router. |
| `compose.dev.yaml` | Cổng PostgreSQL đổi được bằng `IPRM_PG_PORT`, mặc định vẫn là 5432. |

Endpoint đã chạy thật: `GET /api/v1/health` cộng mười thao tác T05. Tổng cộng 11. Mọi endpoint khác vẫn là `planned`.

## 2. Cách tái hiện và kết quả

Thực hiện ngày 2026-11-16 trên Windows, Python 3.12.13, uv, PostgreSQL 17 chạy bằng Docker Compose trong WSL Ubuntu, cổng 5433.

| Lệnh (từ `backend/`) | Kết quả |
|---|---|
| `uv run --locked pytest` (không có `DATABASE_URL_TEST`) | `24 passed, 82 skipped in 1.37s`. Phần bị bỏ qua là các kiểm thử cần PostgreSQL, lý do ghi rõ trong báo skip. |
| `DATABASE_URL_TEST=postgresql+psycopg://…@127.0.0.1:5433/iprm_test uv run --locked pytest -m postgres` | `82 passed, 24 deselected in 34.72s` |
| `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` | `24 thao tác, 107 ví dụ nhúng, 23 ví dụ trong mau/, 11 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau.` (thoát 0) |

Tổng cộng 106 kiểm thử: 24 chạy không cần DB, 82 chạy với PostgreSQL. Không có kiểm thử nào thất bại.

Kịch bản tay trong [thu-api-t05.md](./thu-api-t05.md) chưa được chạy từng bước trên màn hình PowerShell. Các ca tương đương đã được kiểm bằng kiểm thử tự động (xem mục 4).

## 3. Thay đổi hợp đồng so với T02

Không có thay đổi phá vỡ. Cụ thể:

- Mười thao tác T05 chuyển từ `planned` sang `implemented`.
- Thêm bốn mã chi tiết lỗi trong `ErrorDetail`: `too_long`, `invalid_choice`, `unknown_field`, `same_as_email`. Client cũ bỏ qua mã lạ được.
- Đoạn giới thiệu trong `openapi.yaml` nói rõ health và mười thao tác T05 đã chạy.

Mã lỗi đầy đủ và cách giao diện xử lý: xem [thu-api-t05.md](./thu-api-t05.md), mục 5.

## 4. Tự đánh giá sáu tiêu chí kỹ thuật

Đây là tự đánh giá của TV2, không phải nghiệm thu.

| Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|
| Hai tài khoản tách biệt dữ liệu | Đạt, đã kiểm tự động | `test_profile_portfolio_pg.py`: danh sách rỗng, `GET`/`PATCH` danh mục người khác và ID không tồn tại đều `404`. |
| CSRF và phiên | Đạt, đã kiểm tự động | `test_auth_pg.py`, `test_profile_portfolio_pg.py`: thiếu hoặc sai CSRF trả `403`. Đăng xuất rồi dùng lại cookie trả `401 session_expired`. Hết hạn idle và absolute được kiểm bằng đồng hồ giả. |
| Khóa tạm sau sai nhiều lần | Đạt, đã kiểm tự động | `test_auth_pg.py`: lần sai thứ 5 trả `401` và đặt khóa, lần thứ 6 trả `429 too_many_attempts` kèm `retry_after_seconds`. |
| Argon2id, không rò rỉ | Đạt, đã kiểm tự động | `test_unit_core.py`: hash bắt đầu bằng `$argon2id$`. `test_errors_audit_pg.py`: nhật ký không chứa mật khẩu, hash, mã phiên, CSRF hay cookie. `test_config_app.py`: lỗi thiếu cấu hình không ghi cookie vào log. |
| Khớp hợp đồng | Đạt, đã kiểm tự động | `kiem_tra_mau.py` thoát 0. `test_contract_pg.py` kiểm phản hồi thật khớp schema. |
| Migration hai chiều | Đạt, đã kiểm tự động | `test_migrations_cli_pg.py`: upgrade, downgrade, upgrade sạch. Mô hình ORM khớp migration, không sai khác. |

Không kiểm tra được: giao diện thật (chưa có frontend gọi API T05), cookie qua proxy của Vite trên cổng 5173, và kịch bản tay trong `thu-api-t05.md`.

## 5. Bàn giao cho TV1: cần xác nhận

| # | Nội dung | Cần TV1 xác nhận |
|---|---|---|
| 1 | Sai mật khẩu lần thứ 5 trả `401 invalid_credentials` và khóa 15 phút. Lần thứ 6 trả `429 too_many_attempts`. Không có lệnh mở khóa tay. | Thông điệp giao diện có đủ không? Có cần hiện đếm ngược từ `retry_after_seconds`? |
| 2 | Chưa có hồ sơ rủi ro thì `GET /profile/risk` trả `404 risk_profile_not_set`. | Giao diện hiện form trống khi gặp `404` này? |
| 3 | `transaction_count` luôn là `0` cho đến T08. | Thẻ danh mục có chấp nhận số `0` tạm thời không? |
| 4 | Đăng ký không tạo phiên, trả `201`. Đăng nhập trả `csrf_token` trong thân phản hồi và đặt cookie `ipr_session`. | Đồng ý với luồng này theo UC-01? |
| 5 | Đăng xuất trả `204` và xóa cookie. Cookie cũ sau đó trả `401 session_expired`. | Giao diện đưa người dùng về đăng nhập khi gặp `session_expired`? |
| 6 | Giao diện rẽ nhánh theo `error.code`, không theo `message`. `message` là tiếng Việt, có thể thay bằng chuỗi riêng. | Đồng ý? |
| 7 | Ở môi trường phát triển, cookie có `Secure=false` và chạy trên `http://127.0.0.1`. Bản demo luôn để `Secure`. | Cần cấu hình proxy Vite để cookie đi qua `/api` không? Chưa kiểm tra. |

Không có việc cho TV3 trong T05. Không chạm `backend/app/analytics/`.

## 6. Việc còn lại và câu hỏi mở

- **Chưa làm:** đổi mật khẩu, quên mật khẩu, xác minh email, endpoint `/admin/*`. Ngoài phạm vi T05.
- **Chưa làm:** mở khóa tay cho tài khoản bị khóa. Hiện phải đợi hết 15 phút.
- **Diễn giải của TV2, cần TV1 biết:** cookie không hợp lệ hoặc không có bản ghi phiên đều trả `session_expired`, không trả `unauthenticated`. `unauthenticated` chỉ khi hoàn toàn không có cookie.
- **Diễn giải của TV2:** lệnh `create-admin` không ghi nhật ký kiểm toán. Hiện chỉ có đăng ký thường ghi `auth.registered`.
- **Diễn giải của TV2:** IP chỉ lưu khi là địa chỉ hợp lệ. Tỷ lệ chấp nhận tổn thất được làm tròn kiểu HALF_UP đến 2 chữ số.
- **Lưu ý về commit:** các commit được tách theo nhóm, không commit nào được kiểm riêng lẻ. Kiểm tra đầy đủ chạy ở commit cuối.
- **Lưu ý về mô hình ghi trong commit:** trailer đồng tác giả ghi `Claude Haiku 5.5`, khác với `Claude Sonnet 5.5` trong brief.

## 7. GitHub

Nhánh `tv2/t05-xac-thuc-danh-muc` tạo từ `tv2/t02-kien-truc-api`. Chưa có pull request.

Lý do: môi trường soạn không đăng nhập GitHub (`gh auth status` báo chưa đăng nhập). TV2 không tự đăng nhập. Khi có quyền, mở pull request từ nhánh này về `main` bằng liên kết:

<https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/compare/main...tv2/t05-xac-thuc-danh-muc>

Lưu ý trong mô tả PR: PR này xếp chồng lên T02. Nên merge T02 trước, hoặc đổi nhánh nền sang `main` sau khi T02 vào `main`. Mời TV1 review, TV3 chỉ cần biết để tránh xung đột.
