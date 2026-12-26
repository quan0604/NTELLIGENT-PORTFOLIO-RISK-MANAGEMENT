# Kế hoạch triển khai xác thực bằng số điện thoại Việt Nam trên V3

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Mục tiêu** · Triển khai phương án B cho đăng ký, đăng nhập và khôi phục mật khẩu bằng SMS.

**Kiến trúc** · Bổ sung định danh điện thoại và trạng thái yêu cầu mã trong PostgreSQL. Backend V3 dùng lại cơ chế mật khẩu, khóa tài khoản, phiên và SMTP. eSMS thực hiện chuyển phát SMS.

**Công nghệ** · Python 3.12+, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, httpx, phonenumbers, React, TypeScript, Vitest, Playwright.

**Đặc tả đã duyệt** · [Đăng nhập điện thoại và chatbot](../specs/2026-12-26-v3-phone-auth-chatbot-design.md), commit `6eea762`.

## Ràng buộc chung

- Đích tích hợp là `v3/thi-truong`, repo `C:/iprm-w/v3`. Khi bắt đầu thi công, kiểm tra lại HEAD và trạng thái worktree. Chỉ stage file thuộc từng đợt.
- Chấp nhận số di động Việt Nam dạng `0…` hoặc `+84…`. Chỉ lưu dạng E.164. Tài khoản mới qua luồng điện thoại phải xác minh email và điện thoại bằng hai mã độc lập trong cùng lượt.
- Mã sáu chữ số, hiệu lực 5 phút, cách lần gửi 60 giây, 5 lượt nhập mỗi mã, 5 yêu cầu gửi mỗi số mỗi giờ và 20 yêu cầu mỗi IP mỗi giờ. Kế hoạch dùng thêm 5 lượt gửi mỗi email, 15 lượt nhập mỗi số và 60 lượt nhập mỗi IP trong một giờ. Đếm trên PostgreSQL.
- Điện thoại đã xác minh đăng nhập bằng mật khẩu kể cả khi cổng gửi tắt. Đăng ký qua điện thoại cần SMTP và eSMS. Khôi phục qua SMS cần eSMS, tài khoản thường đang hoạt động và có mật khẩu cục bộ.
- Lệnh pytest chạy từ `backend/` bằng `uv run --locked pytest`. Ca `postgres` dùng `DATABASE_URL_TEST` trỏ vào PostgreSQL cô lập. Ca bị skip do thiếu DB chưa đạt nghiệm thu. Lệnh npm chạy từ `frontend/`.
- Tích hợp eSMS dùng HTTPS và tài khoản/mẫu OTP đã được cấp. Dùng MockTransport hoặc bộ gửi giả cho kiểm thử tự động. [Tài liệu eSMS](https://samplefordevelopers.esms.vn/)

## Trọng tâm rà soát

- Gửi lại sau khi trình xử lý nền dừng trước khi gửi. Chỉ mã của yêu cầu mới được chấp nhận ở tác vụ 2.
- Hai số khác nhau xin mã về cùng hộp thư và các lần thử rải qua nhiều mã. Bộ đếm theo email, số hoặc IP vẫn có hiệu lực ở tác vụ 2.
- Hai kênh email/SMS hoàn tất đặt lại mật khẩu gần nhau. Giao dịch đầu tiên thu hồi yêu cầu của giao dịch sau ở tác vụ 3.
- Cổng gửi tắt, người dùng đã xác minh số vẫn đăng nhập được ở tác vụ 4 và 5.
- Người dùng đổi email hoặc số trong biểu mẫu đang chờ mã. UI hủy trạng thái của lượt trước ở tác vụ 5.

## Bản đồ tệp

| Phần | Tệp |
| --- | --- |
| Số di động, schema và migration | `backend/app/services/phone_numbers.py`, `backend/app/db/models.py`, `backend/migrations/versions/0026_v3_phone_auth.py`, `backend/pyproject.toml`, `backend/uv.lock` |
| Mã, chuyển phát và cấu hình | `backend/app/services/phone_challenges.py`, `backend/app/services/sms.py`, `backend/app/core/config.py`, `backend/.env.example`, `deploy/.env.example`, `deploy/compose.v3.yaml` |
| Xác thực, đăng ký và khôi phục | `backend/app/api/v1/phone_auth.py`, `backend/app/api/v1/auth.py`, `backend/app/api/v1/router.py`, `backend/app/schemas/phone_auth.py`, `backend/app/services/auth.py`, `backend/app/services/password_reset.py`, `docs/hop-dong/openapi.yaml` |
| Giao diện V3 | `frontend/src/api/phoneAuth.ts`, `frontend/src/v3/pages/PhoneAuthForm.tsx`, `frontend/src/v3/pages/LoginPage.tsx` |
| Môi trường và nghiệm thu | `.github/workflows/ci.yml`, `frontend/e2e/v3-phone-auth.e2e.ts`, `docs/v3/trien-khai.md` |

## Tác vụ 1 · Chuẩn hóa số và migration

**Giao diện** · `normalize_vn_mobile(value: str) -> str` trả chuỗi E.164 hoặc báo lỗi đầu vào. Revision `0026_v3_phone_auth` theo sau `0025_merge_chatbot_fx_heads`. Thêm `User.phone_e164`, `User.phone_verified_at`, bảng `phone_challenges` và `phone_rate_buckets`.

- [ ] Viết `backend/tests/test_v3_phone_numbers.py::test_normalize_vn_mobile` với `0912345678`, `+84 912 345 678` cùng trả `+84912345678`. Số bàn, quốc gia khác và số sai độ dài báo lỗi. Viết ca `backend/tests/test_v3_phone_auth_migration_pg.py::test_upgrade_keeps_existing_users_and_rejects_duplicate_phone` kiểm tra email và tài khoản cũ, hai trường điện thoại null, và chỉ mục duy nhất.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_phone_numbers.py tests/test_v3_phone_auth_migration_pg.py` để xác nhận ca mới đỏ vì thiếu chuẩn hóa/schema.
- [ ] Thêm phonenumbers qua uv và khóa dependency. Dùng metadata VN, chỉ chấp nhận loại mobile. Thêm ràng buộc cặp trường điện thoại cùng có giá trị hoặc cùng null. Bảng mã dùng UUID, mục đích, số chuẩn hóa, email hoặc user ID, HMAC riêng cho từng kênh, hạn dùng, lượt thử và trạng thái tiêu thụ. Bucket có khóa duy nhất theo chiều giới hạn, định danh và cửa sổ. Sửa các kỳ vọng revision của năm test DB hiện hành và hai kiểm tra CI đã ghim head. Giữ nguyên revision lịch sử.
- [ ] Chạy lại hai test, `uv run --locked alembic heads` và bộ hồi quy migration. Kỳ vọng một head `0026_v3_phone_auth` và ca PostgreSQL chạy thật.
- [ ] Commit các file thuộc tác vụ với thông điệp `feat(v3): add Vietnam phone auth schema`.

## Tác vụ 2 · Mã đăng ký, mã SMS và giới hạn gửi

**Giao diện** · Trong `phone_challenges.py`, định nghĩa `issue_challenge(db, *, purpose, phone_e164, email, user_id, ip_address, now, settings) -> IssuedPhoneChallenge`, với ID công khai và mã thô chỉ dùng nội bộ. `verify_challenge(db, *, challenge_id, purpose, phone_e164, email, user_id, sms_code, email_code, ip_address, now, settings) -> PhoneChallenge` khóa yêu cầu và ghi lượt sai. Caller tiêu thụ kết quả hợp lệ trong cùng giao dịch nghiệp vụ. Trong `sms.py`, `send_otp(*, phone_e164: str, purpose: str, code: str, request_id: UUID, settings: Settings) -> SmsSendStatus`, trạng thái `accepted`, `rejected` hoặc `unknown`.

- [ ] Thêm test `test_v3_phone_challenges_pg.py` cho hạn 5 phút, 60 giây gửi lại, sai lần thứ 5, giới hạn theo số/IP/email, yêu cầu cạnh tranh, mã lẫn mục đích/kênh/lượt, và lượt thử được giữ sau yêu cầu gửi lại. Thêm `test_v3_sms.py` cho HTTPS, hai mẫu tin, ID gửi ổn định, từ chối, timeout và dữ liệu đã che trong lỗi.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_phone_challenges_pg.py tests/test_v3_sms.py`, xác nhận test mới đỏ ở các giao diện chưa có.
- [ ] Cài bộ phát mã bằng `secrets`, HMAC theo từng mục đích/kênh và so sánh constant-time. Giữ một yêu cầu còn hiệu lực mỗi số/mục đích bằng thao tác tuần tự trong DB và dọn bản ghi hết hạn theo lô. Cấp trạng thái giới hạn theo số/IP trước khi phân nhánh tài khoản đủ điều kiện. Giữ thứ tự khóa bộ đếm nhất quán trong kiểm thử đồng thời.
- [ ] Cài eSMS theo hợp đồng nhà cung cấp và mailer hiện có cho mã email. Chạy tác vụ gửi sau phản hồi với DB session riêng. Mã thô nằm trong bộ nhớ của tác vụ gửi. Trạng thái từ chối chỉ vô hiệu yêu cầu tương ứng, timeout giữ mã tới hết hạn và không tự gửi lại. Thêm cấu hình `IPRM_PHONE_AUTH_ENABLED`, `IPRM_SMS_PROVIDER`, `IPRM_ESMS_API_KEY`, `IPRM_ESMS_SECRET_KEY` và tham số brandname/mẫu theo tài khoản eSMS vào Settings và Compose. Bộ gửi giả chỉ có ở test hoặc môi trường phát triển.
- [ ] Chạy lại hai suite. Đối chiếu mã giả ghi nhận đúng người nhận, không có mã hoặc số thô trong log, và xác nhận gửi lại thành công sau gián đoạn tác vụ nền.
- [ ] Commit `feat(v3): issue and deliver phone verification codes`.

## Tác vụ 3 · Đăng ký và khôi phục với cả hai kênh OTP

**Giao diện** · Các đường dẫn dưới `/api/v1/auth/phone` đều dùng POST.

| Đường dẫn | JSON vào | Kết quả |
| --- | --- | --- |
| `/registration/request` | `email, phone` | `202 {challenge_id, message}` |
| `/registration/confirm` | `email, phone, challenge_id, sms_code, email_code, password, display_name?` | `201 RegisterResponse` |
| `/password-reset/request` | `phone` | `202 {challenge_id, message}` |
| `/password-reset/confirm` | `phone, challenge_id, sms_code, new_password` | `200 {reset: true}` |

- [ ] Viết `backend/tests/test_v3_phone_auth_pg.py` cho đủ hai mã mới tạo user, không cấp phiên sau đăng ký, email trùng không gắn số vào user cũ, hai lượt xác nhận đồng thời chỉ một lượt thành công, và số chưa đủ điều kiện có cùng hình dạng phản hồi khôi phục. Kiểm tra OTP đúng đổi mật khẩu, thu hồi hai phiên, vô hiệu liên kết email còn mở và ngược lại. Kiểm tra mã của user bị vô hiệu hóa không đổi mật khẩu.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_phone_auth_pg.py`, xác nhận ca mới đỏ do route chưa có.
- [ ] Thêm router, Pydantic schema và OpenAPI. Mã OTP là chuỗi để giữ số 0 đầu. Gắn origin guard và `login_slot` cho hoàn tất có băm mật khẩu. Đăng ký dùng lại password policy, email uniqueness và audit, tạo user với cả hai timestamp xác minh trong giao dịch tiêu thụ yêu cầu.
- [ ] Đặt lại mật khẩu dùng khóa User trước challenge. Đổi mật khẩu, reset bộ đếm đăng nhập, thu hồi phiên, vô hiệu yêu cầu SMS và token email trong giao dịch. Móc vô hiệu challenge SMS vào đổi mật khẩu và cả hai route xác nhận reset qua email hiện hữu. `clear_session_cookie` khi hoàn tất. Dùng ID ngẫu nhiên cùng định dạng cho số không đủ điều kiện và không chờ cổng SMS trong request.
- [ ] Chạy suite tác vụ 3 cùng `tests/test_auth_pg.py`, `tests/test_v3_mailer_auth.py`, `tests/test_v3_password_reset_pg.py` và `tests/test_v3_email_verification_pg.py`. Xác nhận transaction cạnh tranh và phản hồi trung tính cho tài khoản không có số, bị vô hiệu hóa hoặc chỉ có Google.
- [ ] Commit `feat(v3): register and recover accounts by phone`.

## Tác vụ 4 · Đăng nhập và tín hiệu khả dụng

**Giao diện** · `POST /api/v1/auth/phone/login` nhận `{phone, password}`, trả `AuthSessionOut`. `GET /api/v1/auth/providers` bổ sung `phone_login`, `phone_registration`, `phone_password_reset` dưới dạng boolean và giữ trường `google`.

- [ ] Thêm các ca có tên `test_phone_login_*` trong `test_v3_phone_auth_pg.py` cho hai dạng số, cookie HttpOnly/CSRF, sai mật khẩu dùng cùng bộ đếm với email, số chưa xác minh bị từ chối, và login vẫn thành công khi eSMS tắt.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_phone_auth_pg.py -k login` để xác nhận route mới chưa đáp ứng.
- [ ] Dùng cùng đường xác thực mật khẩu trong `auth.py` cho email và số đã xác minh, với định danh cho bộ đếm yêu cầu về tài khoản không tồn tại. Giữ kiểm tra khóa, trạng thái user, chính sách xác minh email, tạo phiên và audit. Chỉ bật đăng ký khi có SMTP và eSMS, bật reset SMS khi có eSMS. Công bố dấu hiệu khả dụng theo cấu hình, cập nhật OpenAPI.
- [ ] Chạy toàn bộ test phone auth, `tests/test_auth_pg.py`, `tests/test_v3_google_oauth.py` và test OpenAPI runtime. Kiểm tra đăng nhập điện thoại khi tắt cổng gửi.
- [ ] Commit `feat(v3): add phone password sign-in`.

## Tác vụ 5 · Giao diện và nghiệm thu xác thực

**Giao diện** · Trong `phoneAuth.ts`, xuất `requestPhoneRegistration`, `confirmPhoneRegistration`, `loginByPhone`, `requestPhonePasswordReset` và `confirmPhonePasswordReset` với kiểu request/response theo bảng API. `PhoneAuthForm.tsx` dùng các callback đăng nhập/quay lại của `LoginPage.tsx`.

- [ ] Thêm `frontend/src/v3/pages/phone-auth.test.tsx` cho chọn phương thức, gửi lại, đổi dữ liệu khi đang chờ mã, lỗi backend, xác nhận mật khẩu, và login bằng số khi SMS tắt. Thêm `frontend/e2e/v3-phone-auth.e2e.ts` kiểm tra UI đầy đủ với API giả, gồm đăng nhập sau reset.
- [ ] Chạy `npm test -- src/v3/pages/phone-auth.test.tsx` để kiểm tra trạng thái đỏ khi UI chưa có.
- [ ] Hiển thị các lựa chọn theo ba capability riêng. Giữ dữ liệu và mã trong state của biểu mẫu. Khi số hoặc email đổi, bỏ challenge trước. Khóa nút trong khi gửi và áp dụng thời gian chờ gửi lại. Đảm bảo thông báo tiếng Việt, focus, nhập số và mã bằng bàn phím di động.
- [ ] Ghi vận hành trong `docs/v3/trien-khai.md`. Nêu điều kiện bật cấu hình, trình tự migration, chạy với SMTP/SMS giả, rollback ứng dụng với schema mở rộng và cách tắt luồng gửi. Chỉ chạy SMS thật khi có tài khoản/mẫu được cấp và số thử được phép.
- [ ] Chạy `npm test`, `npm run build`, `npm run test:e2e:typecheck` và `npm run test:e2e -- e2e/v3-phone-auth.e2e.ts` với `IPRM_E2E_V3=on` và `IPRM_E2E_BASE_URL` là origin HTTPS loopback của stack V3 cô lập. Chạy lại backend suite với PostgreSQL. Trong stack V3 cô lập, kiểm tra đăng ký hai mã, hai cách đăng nhập, reset SMS, phiên cũ bị từ chối và email/Google hồi quy. Ghi tách kết quả SMS giả và SMS đến điện thoại thật.
- [ ] Commit `feat(v3): wire phone auth into the V3 sign-in flow`.
