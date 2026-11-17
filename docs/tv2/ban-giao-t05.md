# Bàn giao T05 · Xác thực, hồ sơ rủi ro, danh mục

| Thông tin | Nội dung |
|---|---|
| Mã task | T05 · TV2 · tuần 3–4 |
| Người kiểm tra | TV1 (luồng tài khoản, hồ sơ, danh mục theo UC-01 và wireframe T01) |
| Trạng thái | **Chờ TV1 xác nhận (QA kỹ thuật PASS vòng 4)** |
| Nhánh | `tv2/t05-xac-thuc-danh-muc` |
| Nhánh nền | `tv2/t02-kien-truc-api` (T02 chưa vào `main`, nên PR này xếp chồng lên T02) |
| Pull request | <https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/4> (PR #4, T05). Nhánh nền `tv2/t02-kien-truc-api` là PR #3 (T02). |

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
| `uv run --locked pytest` (không có `DATABASE_URL_TEST`) | `145 passed, 228 skipped in 44.06s`. Phần bị bỏ qua là các kiểm thử cần PostgreSQL, lý do ghi rõ trong báo skip. |
| `DATABASE_URL_TEST=postgresql+psycopg://…@127.0.0.1:5433/iprm_test uv run --locked pytest -m postgres` | `228 passed, 145 deselected in 85.48s (0:01:25)` |
| `DATABASE_URL_TEST=postgresql+psycopg://…@127.0.0.1:5433/iprm_test uv run --locked pytest` (toàn bộ, chạy hai lần) | `373 passed in 129.12s (0:02:09)` và `373 passed in 117.97s (0:01:57)` |
| `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` | `24 thao tác, 109 ví dụ nhúng, 26 ví dụ trong mau/, 11 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau.` (thoát 0) |

Tổng cộng 373 kiểm thử: 145 chạy không cần DB, 228 chạy với PostgreSQL. Không có kiểm thử nào thất bại. Số liệu này là sau vòng sửa QA 4 (K1 đến K4). Kiểm thử đồng thời `test_concurrency_pg.py` chạy ba lần liên tiếp, đều 6 passed (6.62s, 6.11s, 5.89s).

Kịch bản tay trong [thu-api-t05.md](./thu-api-t05.md) chưa được chạy từng bước trên màn hình PowerShell. Các ca tương đương đã được kiểm bằng kiểm thử tự động (xem mục 4).

## 3. Thay đổi hợp đồng so với T02

Không có thay đổi phá vỡ. Cụ thể:

- Mười thao tác T05 chuyển từ `planned` sang `implemented`.
- Thêm bốn mã chi tiết lỗi trong `ErrorDetail`: `too_long`, `invalid_choice`, `unknown_field`, `same_as_email`. Client cũ bỏ qua mã lạ được.
- Đoạn giới thiệu trong `openapi.yaml` nói rõ health và mười thao tác T05 đã chạy.
- Sau các vòng QA, thêm mã chi tiết `invalid_characters` (chuỗi chứa ký tự điều khiển, ký tự đảo chiều hoặc surrogate), thêm phản hồi `403 csrf_failed` cho `registerUser` và `loginUser` (Origin không hợp lệ), kèm ví dụ trong `docs/hop-dong/mau/`. Trường enum luôn trả `invalid_choice` (hoặc `invalid_format` với surrogate), không trả `invalid_characters`.
- Ràng buộc `pattern` của `loss_tolerance_pct` dùng `[0-9]`, không nhận chữ số Unicode.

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

| Pull request | Nhánh | Nhánh nền | Nội dung |
|---|---|---|---|
| PR #3 | `tv2/t02-kien-truc-api` | `main` | T02, kiến trúc và hợp đồng |
| PR #4 | `tv2/t05-xac-thuc-danh-muc` | `tv2/t02-kien-truc-api` | T05, xác thực, hồ sơ rủi ro, danh mục |

PR #4 xếp chồng lên PR #3. Nên merge PR #3 trước, hoặc đổi nhánh nền của PR #4 sang `main` sau khi PR #3 đã vào `main`. Mời TV1 review, TV3 chỉ cần biết để tránh xung đột.

Commit cuối đã push trong vòng QA 2 được ghi ở mục 10.

## 8. Lỗi QA vòng 1 và cách xử lý

QA vòng 1 tìm năm lỗi trên commit `a520cb2`. Mỗi lỗi được tái hiện bằng test trước khi sửa.

| Mã | Mức | Tóm tắt | Cách xử lý | Commit sửa |
|---|---|---|---|---|
| QA-001 | High | Khóa đăng nhập bị tranh chấp. 40 yêu cầu sai song song cho 40×401, không có 429, bộ đếm cuối chỉ 3–4. | `login()` nạp lại người dùng bằng `SELECT ... FOR UPDATE` và `populate_existing`, giữ khóa đến khi commit. Yêu cầu sau thấy trạng thái khóa mới nhất và trả 429 mà không verify mật khẩu. | `de64d6c` (test: `0dadec0`) |
| QA-002 | Medium | Đăng ký đồng thời cùng email cho 500 thay vì 409. `flush()` nằm ngoài khối `try`. | Đưa `flush()` và `commit()` vào cùng khối `try`. Chỉ trả 409 khi đúng ràng buộc `uq_users_email_lower`. Lỗi khác vẫn nổi lên. | `e438291` (test: `0dadec0`) |
| QA-003 | Low | Tài khoản bị vô hiệu hóa trả 401 nhanh hơn sai mật khẩu, vì không chạy verify. | Gọi `burn_password_check(password)` trước khi trả 401. Thông điệp và mã không đổi. | `34df77a` |
| QA-004 | Low | `SECRET_KEY=dev-only-change-me` vẫn chạy khi `COOKIE_SECURE=true`. | `require_secret_key()` từ chối khóa dưới 32 ký tự hoặc có tiền tố `dev-only` khi cookie Secure bật. Thông báo không in giá trị khóa. Ghi chú trong `.env.example`. | `421461d` |
| QA-005 | Low | `kiem_tra_mau.py` lỗi `UnicodeEncodeError` trên console cp1258. | Ép stdout và stderr sang UTF-8 khi bắt đầu `main()`. Chạy được không cần `PYTHONUTF8` hay `PYTHONIOENCODING`. Điểm mù của route `include_in_schema=False` được ghi trong docstring, không sửa. | `9622e1a` |

Kết quả đỏ trước khi sửa, trên `a520cb2`:

- Đăng nhập song song: `Counter({(401, 'invalid_credentials'): 40})`, mong đợi `5×401` và `35×429`.
- Đăng ký song song: `Counter({(409, 'email_already_registered'): 12, (500, 'internal_error'): 7, (201, None): 1})`.

Sau khi sửa, kiểm thử đồng thời chạy năm lần, đều `6 passed`.

## 9. Rủi ro chấp nhận và việc hoãn

| # | Nội dung | Quyết định |
|---|---|---|
| 1 | Dò email tồn tại: sau năm lần sai, email có tài khoản trả `429 too_many_attempts`, email không tồn tại vẫn trả `401 invalid_credentials`. Kẻ tấn công phân biệt được hai trường hợp. | Chấp nhận ở quy mô demo. Lưu lại để xử lý khi có người dùng thật. |
| 2 | Bảng `sessions` không dọn phiên hết hạn. Phiên cũ tích lũy trong bảng. | Hoãn sang T17. Cần lệnh hoặc job dọn. Không làm trong T05. |
| 3 | `kiem_tra_mau.py` không đối chiếu route có `include_in_schema=False` với hợp đồng. Route ẩn đang chạy nhưng không được kiểm. | Ghi nhận như điểm mù. Không sửa trong T05. |

## 10. Lỗi QA vòng 2 và cách xử lý

QA vòng 2 tìm các lỗi dưới đây trên commit `371bbd6`. Mỗi lỗi được tái hiện bằng test trước khi sửa.

| Mã | Mức | Tóm tắt | Cách xử lý | Commit sửa |
|---|---|---|---|---|
| QA-101 | Medium | `description: null` hoặc toàn khoảng trắng làm 500 khi tạo và sửa danh mục. Giới hạn 500 ký tự được áp lên cả `None`. | Đặt `max_length` trong nhánh `str` của `Optional`. Null và khoảng trắng thành `description = null`. Chuỗi 501 ký tự vẫn trả 422 `too_long` ở `description`. | `aa9a6f2` (gồm test) |
| QA-102 | Medium | Khi DB không tới được, mỗi yêu cầu chờ khoảng 130 giây rồi trả 500, và /health bị chậm theo. | `connect_timeout=5` và `pool_timeout=10` trong `make_engine`. Vẫn trả 500 `internal_error`. Thông báo không lộ DSN hay mật khẩu. | `22af40d` (gồm test) |
| QA-103 | Low | `SECRET_KEY` yếu với `COOKIE_SECURE=true` chỉ bị từ chối khi có yêu cầu, server vẫn khởi động. | Kiểm tra độ mạnh trong lifespan của `create_app`, dùng chung hàm với `require_secret_key`. Thiếu khóa thì vẫn khởi động, /health vẫn chạy. | `25d17c2` (gồm test) |
| QA-104 | Low | `loss_tolerance_pct` nhận chữ số Unicode như `١٠` và `１０`. | Thay `\d` bằng `[0-9]` trong pattern. Chữ số Unicode nay trả 422 ở `loss_tolerance_pct`. | `a9aa16e` (gồm test) |
| QA-105 | Low | Hợp đồng không khai báo 403 khi `Origin` lạ ở đăng ký và đăng nhập. | Thêm response `OriginForbidden` cho hai thao tác và hai ví dụ trong `mau/tai-khoan.json`. Đây là thay đổi hợp đồng duy nhất trong vòng này. | `afaa644` (hợp đồng), `91e169e` (test) |

Củng cố test (không phải lỗi mới, theo nhận xét QA): ca đồng thời được đối chiếu với nhật ký kiểm toán và bộ đếm. Commit `240c8c2`. Mutant bỏ `with_for_update()` làm ca mixed đỏ.

Kết quả đỏ và xanh của từng lỗi được ghi trong báo cáo bàn giao vòng QA 2, không lặp lại ở đây.

## 11. Lỗi QA vòng 3 và cách xử lý

QA vòng 3 tìm các lỗi dưới đây trên commit `d4d1556`. Mỗi lỗi được tái hiện bằng test trước khi sửa: commit `test(tv2)` ghi test đỏ, commit `fix(tv2)` ngay sau đó làm test xanh.

| Mã | Mức | Tóm tắt | Cách xử lý | Commit sửa |
|---|---|---|---|---|
| QA-201 | Medium | Chuỗi chứa byte NUL làm psycopg báo `DataError` và trả 500, ở `description`, tên danh mục và `display_name`. Surrogate cũng không ghi được vào DB. | Kiểm tra ký tự ở lớp schema, trước mọi kiểm tra khác, trả 422 `invalid_characters`. Áp cho mọi chuỗi người dùng nhập: email, mật khẩu, tên hiển thị, đăng nhập, mức tổn thất, tên và mô tả danh mục. | `474949d` (sửa), test `64cea68` |
| QA-202 | Medium, chặn nghiệm thu | Traceback của uvicorn in tham số truy vấn, gồm `password_hash` và email. Handler `Exception` của FastAPI trả phản hồi rồi ném lại lỗi, nên uvicorn vẫn in traceback. | Engine tạo với `hide_parameters=True`. Thêm `UnhandledErrorMiddleware` bên trong `RequestIdMiddleware`: bắt lỗi, ghi một dòng ERROR chỉ có loại lỗi, request_id, phương thức và đường dẫn, rồi trả 500 `internal_error` mà không ném lại. Bỏ handler `Exception` cũ. CLI `create-admin` in thông báo chung khi lỗi DB và thoát 3. | `e956f8a` (sửa), test `45080a4` |
| QA-203 | Low | Ký tự đảo chiều U+202E và U+2066 được lưu vào `description`. | Cùng quy tắc với QA-201. Hợp đồng khai báo `invalid_characters`, thêm `pattern` cho `name` và `description` của danh mục, và thêm ví dụ 422 trong `mau/danh-muc.json`. Riêng `description` cho phép `\t`, `\n`, `\r`. | `474949d` (sửa), `54bbfe3` (hợp đồng), test `64cea68` và `54a48c4` |
| QA-204 | Low | Có `DATABASE_URL` mà thiếu `SECRET_KEY` thì app vẫn khởi động. Đăng ký vẫn 201, đăng nhập trả 500 muộn. | `check_startup_configuration` từ chối khởi động khi có `DATABASE_URL` mà `SECRET_KEY` thiếu hoặc rỗng. Thông báo tiếng Việt, không in giá trị nào. Thiếu cả hai thì vẫn chạy chế độ chỉ có `/health`. | `68f0b92` (sửa), test `edb5fc0` |

Ghi chú thêm:

- **B12-02, `GET /auth/register` trả 405, là hành vi chuẩn của framework, không phải lỗi.** Route đăng ký chỉ khai báo `POST`, nên FastAPI trả 405 cho `GET`. Mã `method_not_allowed` giữ đúng hình dạng lỗi của hợp đồng.
- **Test log.** `tests/test_log_hygiene.py` gồm các ca: engine có `hide_parameters`, lỗi thật của SQLAlchemy không kèm tham số, lỗi không lường trước không bị ném lại, uvicorn thật (tiến trình con) không in `Traceback` khi lỗi DB, CLI không in traceback, và ca quét log tổng hợp với 401, 403, 404, 409, 422, 429, 500 cưỡng bức và DB không tới được.
- **Hợp đồng đổi trong vòng này** (đối chiếu với mục 3, mục này chưa được cập nhật theo phạm vi vòng QA 3): thêm `invalid_characters` vào mã chi tiết lỗi; thêm `pattern` không ký tự điều khiển cho `name` và `description` của `PortfolioCreate` và `PortfolioUpdate`; thêm ví dụ 422 `invalid_characters` trong `mau/danh-muc.json`. Không đổi thao tác, mã lỗi hay hình dạng lỗi khác.
- **Giới hạn đã biết.** Thông điệp lỗi kiểu dữ liệu của PostgreSQL có thể lặp lại giá trị sai. Ứng dụng không ghi hay trả thông điệp đó. Nếu phản hồi đã bắt đầu gửi thì middleware không thể đổi thành 500. Trường hợp này chỉ ghi log và không ném lại.

## 12. Lỗi QA vòng 4 và cách xử lý

QA vòng 4 PASS 6 tiêu chí kỹ thuật trên commit `2cd449f`, với 264 kiểm thử. Tiêu chí 7 chờ TV1 xác nhận, nên trạng thái ở đầu tài liệu là chờ TV1.

| Mã | Mức | Tóm tắt | Cách xử lý |
|---|---|---|---|
| QA-205 | Low | Trường enum (ví dụ `goal`, `volatility_tolerance`) trả `invalid_choice`, không trả `invalid_characters`. | Đây là hành vi đúng và đã chốt. `invalid_characters` chỉ dành cho trường văn bản tự do. Hợp đồng ghi rõ điều này trong `ErrorDetail`. Không đổi mã lỗi. |

Ghi chú thêm:

- **Việc làm sau vòng 4.** K1 thêm năm ký tự cấm còn thiếu (`\x08`, `\x9f`, `\u202a`, `\u2069`, `\udfff`). K2 kiểm bốn trường enum của hồ sơ rủi ro: 422, đúng tên trường, mã thuộc `invalid_choice` hoặc `invalid_format` (surrogate), và không đổi bảng `risk_profiles`. K3 kiểm phản hồi 422 sống khớp schema `Error` và khớp ví dụ trong `mau/danh-muc.json`. K4 dọn tiến trình uvicorn của bộ test (xem dưới). Không sửa `backend/app/`.
- **Tiến trình uvicorn của bộ test.** Cổng luôn là cổng trống do hệ điều hành cấp, không dùng 8000 hay 8765. Tiến trình con được dừng trong `finally`: đóng stdin, terminate, chờ 5 giây, rồi giết cả cây. Driver tự thoát khi tiến trình cha mất, hoặc sau 120 giây. Sau hai lần chạy toàn bộ bộ test, không còn tiến trình driver nào. Tiến trình uvicorn trên cổng 8000 không do bộ test tạo ra.
- **Mutant và quét log.** Bỏ `hide_parameters` làm 2 test đỏ. Bỏ `UnhandledErrorMiddleware` làm 5 test đỏ. Quét log tổng hợp (`test_full_error_sweep_logs_and_output_hide_all_secrets`) xanh.
- **Số liệu.** Mục 2 ghi số sau commit này: 373 kiểm thử, gồm 145 không cần DB và 228 với PostgreSQL.
