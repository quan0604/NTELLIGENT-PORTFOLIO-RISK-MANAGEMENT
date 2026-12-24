# Backlog SEC-03 - passkey, recovery, xác nhận thao tác nhạy cảm

Trạng thái: **BACKLOG, chưa triển khai trong SEC-02.** Chủ dự án chưa duyệt triển khai các mục này.
Mỗi mục ghi sẵn audit event dự kiến để khi triển khai không bỏ sót nhật ký.

## 1. Passkey (WebAuthn)

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Đăng ký/đăng nhập bằng passkey cho người dùng đã xác thực, có thể dùng song song mật khẩu |
| Thay đổi dự kiến | Bảng `webauthn_credentials` (id, user_id, credential_id, public_key, sign_count, transports, created_at, last_used_at, revoked_at); thư viện WebAuthn; endpoint đăng ký/đăng nhập; UI |
| Audit event | `auth.passkey_registered`, `auth.passkey_login_succeeded`, `auth.passkey_login_failed`, `auth.passkey_revoked` |
| Bảo mật | Challenge ngắn hạn một lần, origin/RP ID kiểm chặt, không lưu private key, chống replay bằng sign_count/challenge, rate limit riêng |
| Phụ thuộc | Chủ dự án duyệt; migration mới nối từ head thực tế; QA E2E |
| Điều kiện hoàn tất | Đăng ký/đăng nhập/khóa passkey có test PG + E2E; audit đủ actor/action/object/time/result; không lộ credential |
| Lý do hoãn | SEC-02 không mở rộng bề mặt xác thực; cần thiết kế và migration riêng |

## 2. Recovery

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Mã recovery dùng một lần khi mất passkey/mật khẩu, có thể thu hồi toàn bộ phiên |
| Thay đổi dự kiến | Bảng `recovery_codes` (hash, used_at, created_at, revoked_at); luồng tạo lại mã sau xác thực mạnh; UI |
| Audit event | `auth.recovery_code_created`, `auth.recovery_code_used`, `auth.recovery_code_revoked` |
| Bảo mật | Chỉ lưu hash; mỗi mã dùng một lần; đổi mã thu hồi phiên cũ; rate limit; không gửi mã qua log |
| Phụ thuộc | Passkey/chính sách xác thực mạnh được duyệt trước |
| Điều kiện hoàn tất | Test dùng lại/hết hạn/thu hồi; audit; không lộ mã trong log/DB |
| Lý do hoãn | Liên quan trực tiếp đến passkey và cần chính sách khôi phục của chủ dự án |

## 3. Xác nhận thao tác nhạy cảm

| Hạng mục | Nội dung |
|---|---|
| Mục tiêu | Bước xác nhận lại (mật khẩu/passkey/TOTP) trước thao tác phá hủy hoặc đổi quyền |
| Phạm vi đề xuất | Xóa danh mục, thu hồi toàn bộ phiên, đổi email/mật khẩu, thao tác admin, xóa dữ liệu |
| Thay đổi dự kiến | Dependency `require_recent_auth`/`require_confirmation`, hạn 5 phút, nonce một lần, UI hộp thoại |
| Audit event | `auth.sensitive_action_confirmed`, `auth.sensitive_action_rejected` |
| Bảo mật | Không dùng lại nonce; kiểm CSRF; không ghi bí mật; từ chối nếu phiên quá cũ |
| Phụ thuộc | Danh sách thao tác nhạy cảm do chủ dự án chốt |
| Điều kiện hoàn tất | Test từng thao tác (đúng/sai/hết hạn), audit, E2E |
| Lý do hoãn | Cần chốt danh sách thao tác và trải nghiệm người dùng |

## 4. Ghi chú triển khai

- Khi bắt đầu một mục: tạo migration mới nối từ `0024_twelvedata_fx_source` (hoặc head khi đó), kiểm cả DB
  sạch và nâng cấp DB cũ; thêm action vào `AUDIT_ACTIONS` cùng lúc với luồng thật.
- Không thêm trước các action dự kiến vào `AUDIT_ACTIONS` khi chưa có luồng: tránh sự kiện chết và test giả.
- Cập nhật [audit-va-phan-quyen.md](audit-va-phan-quyen.md) và ma trận quyền khi triển khai.
