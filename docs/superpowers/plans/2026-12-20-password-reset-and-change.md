# Quên mật khẩu & Đổi mật khẩu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay thế thông báo tĩnh "Quên mật khẩu" bằng luồng đặt lại mật khẩu qua liên kết email dùng một lần, đồng thời bổ sung chức năng đổi mật khẩu trong trang Hồ sơ (`#/ho-so`).

**Architecture:** Tách riêng bảng `password_reset_tokens` (migration `0022_password_reset`) và service `backend/app/services/password_reset.py` song song với `email_verification.py`; bổ sung `change_password` và `has_usable_password` vào `backend/app/services/auth.py` cùng 3 endpoint trong `backend/app/api/v1/auth.py`. Trên frontend `v3`, mở rộng `LoginPage` thêm chế độ `forgot`, tạo trang công khai `ResetPasswordPage` ở `#/dat-lai-mat-khau`, và thêm thẻ **Mật khẩu** vào `ProfilePage`.

**Tech Stack:** Python 3.12+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL / Argon2id (`argon2-cffi`) / Pytest; React / TypeScript / Vite / Vitest / Playwright.

**Spec:** `docs/superpowers/specs/2026-12-20-password-reset-and-change-design.md`

## Global Constraints

- Migration mới là `0022_password_reset` với `down_revision = "0021_email_verification"`; model SQLAlchemy trong `backend/app/db/models.py` phải khớp tuyệt đối với migration (`compare_metadata` pass).
- Không lưu token đặt lại mật khẩu dạng văn bản thuần trong DB hoặc log; chỉ lưu SHA-256 hex 64 ký tự (`CHAR(64)`).
- Không tiêu thụ token qua `GET`; mọi thao tác đổi trạng thái dùng `POST` có `enforce_allowed_origin` (hoặc `CsrfAuth` cho endpoint đã đăng nhập).
- Không giữ kết nối DB hoặc khóa hàng trong lúc chạy Argon2id (`hash_password` / `verify_password`): luôn `db.rollback()` trước khi hash/verify và bọc endpoint trong `with login_slot(settings):`.
- Chính sách mật khẩu: 10–128 ký tự, không trùng email (không phân biệt hoa/thường); riêng đổi mật khẩu yêu cầu thêm mật khẩu mới phải khác mật khẩu hiện tại.
- Gửi email plain text tiếng Việt qua `app.services.mailer.send_mail` với `max_attempts=1`; mọi thông báo UI bằng tiếng Việt đúng văn bản trong spec.
- Không làm lộ trạng thái tồn tại/loại tài khoản ở `POST /api/v1/auth/forgot-password` (chống user enumeration); mọi email nhận `503 email_provider_not_configured` như nhau khi chưa cấu hình SMTP.
- Lỗi sai mật khẩu hiện tại ở `POST /api/v1/auth/change-password` trả `400 invalid_current_password` (không trả `401`).

## Review Focus

- **Email có khoảng trắng hoặc chữ hoa khi gọi `forgot-password` / `reset-password`:** `"  User@Example.COM  "` phải chuẩn hóa chữ thường trước khi tra tài khoản, kiểm cooldown và kiểm `same_as_email`. *(Pinned in Task 2 & Task 3)*
- **Mật khẩu mới vi phạm chính sách kèm token reset hợp lệ (`< 10` ký tự hoặc trùng email):** Phải trả `422 validation_error` mà **không** đánh dấu `used_at` lên token để người dùng sửa mật khẩu và bấm lại cùng liên kết vẫn thành công. *(Pinned in Task 2 & Task 3)*
- **Tài khoản mật khẩu đã liên kết Google (`google_sub != None` và `password_hash` là Argon2):** Phải được coi là có mật khẩu (`has_password: true`), nhận liên kết đặt lại mật khẩu (không gửi email nhắc Google) và dùng được chức năng Đổi mật khẩu. *(Pinned in Task 2 & Task 3)*
- **Đặt lại mật khẩu khi trình duyệt đang có cookie phiên cũ:** `POST /api/v1/auth/reset-password` phải xóa cookie phiên trong response và `ResetPasswordPage` gọi `onPasswordReset` (`session.retry()`) để bấm **Đăng nhập** không bị đẩy ngược về `#/tong-quan`. *(Pinned in Task 3 & Task 5)*
- **Đổi mật khẩu thành công trong Hồ sơ khi vẫn còn link reset chưa dùng:** `change_password` phải vô hiệu hóa các `password_reset_tokens` đang mở của người dùng đó để link cũ không thể ghi đè mật khẩu mới. *(Pinned in Task 3)*

---

## File Structure

- **Create:**
  - `backend/migrations/versions/0022_password_reset.py` — Migration tạo bảng `password_reset_tokens` + index `ix_password_reset_tokens_user_id`.
  - `backend/app/services/password_reset.py` — Sinh/hash token, kiểm SMTP, `request_reset`, `reset_password`, `invalidate_open_tokens`.
  - `backend/tests/test_v3_password_reset_unit.py` — Unit tests cho config, audit, `has_usable_password`, helper của `password_reset.py`.
  - `backend/tests/test_v3_password_reset_pg.py` — PostgreSQL integration tests cho schema, service và các HTTP endpoints (`forgot-password`, `reset-password`, `change-password`, `/auth/me`).
  - `frontend/src/v3/pages/ResetPasswordPage.tsx` — Trang công khai `#/dat-lai-mat-khau` nhập mật khẩu mới từ token.
  - `frontend/src/v3/pages/reset-password.test.tsx` — Vitest cho `ResetPasswordPage` và validation mật khẩu mới.
- **Modify:**
  - `backend/app/db/models.py` — Thêm model `PasswordResetToken`.
  - `backend/app/core/config.py` — Thêm `password_reset_ttl_minutes` và `password_reset_cooldown_seconds`.
  - `backend/.env.example` — Ghi chú 2 biến cấu hình mới.
  - `backend/app/services/audit.py` — Thêm 3 action vào `AUDIT_ACTIONS`.
  - `backend/app/services/auth.py` — Thêm `has_usable_password` và `change_password`.
  - `backend/app/schemas/auth.py` — Thêm `has_password` vào `AuthMeOut`; thêm schema cho forgot/reset/change password.
  - `backend/app/api/v1/auth.py` — Thêm 3 route `/forgot-password`, `/reset-password`, `/change-password` và trả `has_password` ở `/auth/me`.
  - `frontend/src/api/resources.ts` — Thêm `requestPasswordReset`, `resetPassword`, `changePassword`.
  - `frontend/src/v3/pages/profile-api.ts` — Thêm `has_password?: boolean` vào `AuthMeInfo`.
  - `frontend/src/v3/router.ts` — Thêm `"dat-lai-mat-khau"` vào `ROUTE_IDS` và `isPublicRoute`.
  - `frontend/src/v3/pages/LoginPage.tsx` — Thay thông báo tĩnh bằng chế độ `forgot` (nhập email, cooldown 60s, quay lại đăng nhập).
  - `frontend/src/v3/App.tsx` — Render `ResetPasswordPage` khi `route.id === "dat-lai-mat-khau"`.
  - `frontend/src/v3/pages/ProfilePage.tsx` — Thêm thẻ **Mật khẩu** (form đổi mật khẩu hoặc ghi chú Google-only).
  - `frontend/src/v3/pages/login.test.tsx` — Cập nhật test Quên mật khẩu và thêm test thẻ Mật khẩu trong `ProfilePage`.
  - `frontend/e2e/v3-ho-so.e2e.ts` — Cập nhật kịch bản E2E cho Quên mật khẩu mới và bổ sung kiểm tra Đổi mật khẩu trong Hồ sơ.

---

### Task 1: Migration `0022_password_reset`, Model, Config, Audit Actions & `has_usable_password`

**Files:**
- Create: `backend/migrations/versions/0022_password_reset.py`
- Modify: `backend/app/db/models.py:93-110`
- Modify: `backend/app/core/config.py:78-102`
- Modify: `backend/.env.example`
- Modify: `backend/app/services/audit.py:17-30`
- Modify: `backend/app/services/auth.py:50-75`
- Test: `backend/tests/test_v3_password_reset_unit.py`
- Test: `backend/tests/test_v3_password_reset_pg.py`

**Interfaces:**
- Consumes: `EmailVerificationToken` pattern in `backend/app/db/models.py`, `Settings` in `backend/app/core/config.py`, `AUDIT_ACTIONS` in `backend/app/services/audit.py`.
- Produces:
  - Table `password_reset_tokens` & model `app.db.models.PasswordResetToken(id, user_id, token_hash, expires_at, used_at, created_at)`
  - `Settings.password_reset_ttl_minutes: int` (default `30`, `ge=5`, `le=1440`, aliases `IPRM_PASSWORD_RESET_TTL_MINUTES` / `password_reset_ttl_minutes`)
  - `Settings.password_reset_cooldown_seconds: int` (default `60`, `ge=10`, `le=3600`, aliases `IPRM_PASSWORD_RESET_COOLDOWN_SECONDS` / `password_reset_cooldown_seconds`)
  - `AUDIT_ACTIONS` entries: `"auth.password_reset_requested"`, `"auth.password_reset_completed"`, `"auth.password_changed"`
  - `app.services.auth.has_usable_password(user: User) -> bool`

- [ ] **Step 1: Write failing unit & PG schema tests**

Create `backend/tests/test_v3_password_reset_unit.py`:
```python
"""Unit tests for password reset config, audit actions, and helpers."""

from __future__ import annotations

from types import SimpleNamespace
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.audit import AUDIT_ACTIONS
from app.services.auth import has_usable_password


def test_settings_password_reset_defaults_aliases_and_bounds() -> None:
    defaults = Settings(_env_file=None)
    assert defaults.password_reset_ttl_minutes == 30
    assert defaults.password_reset_cooldown_seconds == 60

    configured = Settings(
        _env_file=None,
        IPRM_PASSWORD_RESET_TTL_MINUTES=45,
        IPRM_PASSWORD_RESET_COOLDOWN_SECONDS=90,
    )
    assert configured.password_reset_ttl_minutes == 45
    assert configured.password_reset_cooldown_seconds == 90

    with pytest.raises(ValidationError):
        Settings(_env_file=None, IPRM_PASSWORD_RESET_TTL_MINUTES=4)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, IPRM_PASSWORD_RESET_COOLDOWN_SECONDS=5)


def test_audit_actions_include_password_events() -> None:
    assert "auth.password_reset_requested" in AUDIT_ACTIONS
    assert "auth.password_reset_completed" in AUDIT_ACTIONS
    assert "auth.password_changed" in AUDIT_ACTIONS


def test_has_usable_password_distinguishes_google_sentinel() -> None:
    assert has_usable_password(SimpleNamespace(password_hash="$argon2id$v=19$m=65536$abc")) is True
    assert has_usable_password(SimpleNamespace(password_hash="!google")) is False
    assert has_usable_password(SimpleNamespace(password_hash="")) is False
```

Create `backend/tests/test_v3_password_reset_pg.py`:
```python
"""PostgreSQL integration tests for password reset and change password."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import PasswordResetToken, User
from tests.conftest import START


@pytest.mark.postgres
def test_password_reset_tokens_schema_and_unique_hash(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    cols = {col["name"]: col for col in inspector.get_columns("password_reset_tokens")}
    assert {"id", "user_id", "token_hash", "expires_at", "used_at", "created_at"} <= cols.keys()
    indexes = {idx["name"] for idx in inspector.get_indexes("password_reset_tokens")}
    assert "ix_password_reset_tokens_user_id" in indexes

    user = User(
        id=uuid.uuid4(),
        email="reset-schema@example.com",
        password_hash="!test",
        display_name="Schema",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()

    same_hash = "b" * 64
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    db_session.flush()

    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest backend/tests/test_v3_password_reset_unit.py -v` (from `backend/`: `pytest tests/test_v3_password_reset_unit.py -v`)
Expected: FAIL (`ImportError` on `has_usable_password` and missing Settings fields).

- [ ] **Step 3: Implement migration, model, config, `.env.example`, audit actions, and `has_usable_password`**

1. Create `backend/migrations/versions/0022_password_reset.py` with `revision = "0022_password_reset"`, `down_revision = "0021_email_verification"`, creating `password_reset_tokens` (exact columns as `email_verification_tokens`: `id` UUID PK, `user_id` UUID FK `users.id` ON DELETE CASCADE NOT NULL, `token_hash` CHAR(64) NOT NULL UNIQUE, `expires_at` DateTime(timezone=True) NOT NULL, `used_at` DateTime(timezone=True) NULL, `created_at` DateTime(timezone=True) NOT NULL `server_default=sa.text("now()")`) and index `ix_password_reset_tokens_user_id`; `downgrade()` drops index then table.
2. Add `class PasswordResetToken(Base)` right after `EmailVerificationToken` in `backend/app/db/models.py` matching the migration columns and `__table_args__`.
3. Add `password_reset_ttl_minutes` and `password_reset_cooldown_seconds` fields to `Settings` in `backend/app/core/config.py` with the exact defaults, bounds, and `AliasChoices` listed in Interfaces, and document both commented defaults in `backend/.env.example`.
4. Add `"auth.password_reset_requested"`, `"auth.password_reset_completed"`, `"auth.password_changed"` to `AUDIT_ACTIONS` in `backend/app/services/audit.py`.
5. Add `has_usable_password(user: User) -> bool` in `backend/app/services/auth.py` returning `bool(user.password_hash and not user.password_hash.startswith("!"))`.

- [ ] **Step 4: Run unit, PG schema, and metadata comparison tests**

Run (from `backend/`): `pytest tests/test_v3_password_reset_unit.py tests/test_v3_password_reset_pg.py tests/test_migrations_cli_pg.py -v`
Expected: PASS (all unit tests, schema test, and Alembic `compare_metadata` pass).

- [ ] **Step 5: Commit**

```bash
git add backend/migrations/versions/0022_password_reset.py backend/app/db/models.py backend/app/core/config.py backend/.env.example backend/app/services/audit.py backend/app/services/auth.py backend/tests/test_v3_password_reset_unit.py backend/tests/test_v3_password_reset_pg.py
git commit -m "feat(auth): add password_reset_tokens migration, config, and audit actions"
```

---

### Task 2: Password Reset Service (`backend/app/services/password_reset.py`)

**Files:**
- Create: `backend/app/services/password_reset.py`
- Test: `backend/tests/test_v3_password_reset_unit.py`
- Test: `backend/tests/test_v3_password_reset_pg.py`

**Interfaces:**
- Consumes: `PasswordResetToken`, `User`, `UserSession`, `AuditLog` (`app.db.models`), `Settings` (`app.core.config`), `ApiError`, `field_detail` (`app.core.errors`), `hash_password` (`app.core.security`), `has_usable_password`, `normalize_email`, `password_policy_details` (`app.services.auth`), `audit.record` (`app.services.audit`), `send_mail`, `MailError` (`app.services.mailer`), `config_problem` (`app.services.price_alert_mail`).
- Produces (`app.services.password_reset`):
  - Constants: `FORGOT_PASSWORD_MESSAGE`, `INVALID_RESET_TOKEN_MESSAGE`, `SMTP_NOT_CONFIGURED_MESSAGE`, `RESET_EMAIL_SUBJECT`, `GOOGLE_ONLY_EMAIL_SUBJECT`
  - `hash_token(raw_token: str) -> str`
  - `generate_token() -> tuple[str, str]`
  - `build_reset_url(settings: Settings, raw_token: str) -> str`
  - `require_smtp_ready(settings: Settings) -> None`
  - `invalidate_open_tokens(db: Session, *, user_id: uuid.UUID, now: datetime) -> None`
  - `request_reset(db: Session, *, email: str, settings: Settings, now: datetime, ip_address: str | None, request_id: str | None, send: SendFn | None = None) -> None`
  - `reset_password(db: Session, *, raw_token: str, new_password: str, now: datetime, ip_address: str | None, request_id: str | None) -> User`

- [ ] **Step 1: Add failing unit tests for `password_reset` helpers**

Append to `backend/tests/test_v3_password_reset_unit.py`:
- `test_generate_token_and_build_reset_url`: asserts `raw` >= 32 chars, `digest` == SHA-256 hex, `build_reset_url(Settings(_env_file=None, IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173/"), "tok+1")` == `"http://127.0.0.1:5173/#/dat-lai-mat-khau?token=tok%2B1"`.
- `test_require_smtp_ready_rejects_missing_or_invalid`: empty `IPRM_SMTP_URL` or auth without `STARTTLS` raises `ApiError(503, "email_provider_not_configured")`; valid `smtp://mailpit:1025` passes.
- `test_reset_password_rejects_blank_token_without_querying_db`: `""`, `"   "`, `"\n"` raise `ApiError(400, "invalid_or_expired_token")` without calling `db.scalar`.

- [ ] **Step 2: Add failing PG integration tests for `request_reset` and `reset_password`**

Append to `backend/tests/test_v3_password_reset_pg.py`:
- `test_request_reset_checks_smtp_before_user_lookup`: with `IPRM_SMTP_URL=""`, calling `request_reset` for an unknown email raises `ApiError(503, "email_provider_not_configured")`.
- `test_request_reset_silent_for_unknown_inactive_and_admin`: sends 0 emails and inserts 0 `PasswordResetToken` rows for unknown email, `is_active=False` user, and `role="admin"` user.
- `test_request_reset_google_only_sends_reminder_with_cooldown`: user with `password_hash="!google"` and `google_sub="sub-1"` gets 1 email with `GOOGLE_ONLY_EMAIL_SUBJECT` and `#/dang-nhap` link, 0 `PasswordResetToken` rows, 1 `AuditLog(action="auth.password_reset_requested", details={"delivery": "google_only_reminder"})`; second call at `START + 30s` sends nothing; third call at `START + 61s` sends a 2nd email.
- `test_request_reset_password_and_google_linked_user_normalizes_email_and_rotates_token`: user with Argon2 `password_hash` AND `google_sub="sub-linked"` requested with `"  LinkedUser@Example.COM  "` receives reset link (`RESET_EMAIL_SUBJECT`, `#/dat-lai-mat-khau?token=...`), stores only SHA-256 hash (never raw token), ignores repeat within 60s, and after 61s invalidates the first token (`used_at` set) and creates a new one. Also test `MailError` during send rolls back token row and returns without raising.
- `test_reset_password_updates_hash_unlocks_verifies_revokes_sessions_and_rejects_reuse`: user with `failed_login_count=5`, `locked_until=START + 15m`, `email_verified_at=None`, and 2 active `UserSession` rows:
  1. First try submitting `"short"` or `user.email` -> raises `ApiError(422, "validation_error")` with `details[0]["field"] == "new_password"`, and token's `used_at` remains `None` (review focus: invalid password must NOT consume valid token).
  2. Submit valid `"mat-khau-moi-1234"` -> succeeds, `verify_password(user.password_hash, "mat-khau-moi-1234")` is True, `failed_login_count == 0`, `locked_until is None`, `email_verified_at == now`, both sessions have `revoked_at == now`, token has `used_at == now`, audit `auth.password_reset_completed` recorded.
  3. Reusing the same token raises `ApiError(400, "invalid_or_expired_token")`.
- `test_reset_password_rejects_expired_inactive_admin_and_google_only_tokens`: each case raises `ApiError(400, "invalid_or_expired_token")`.

- [ ] **Step 3: Run tests to verify they fail**

Run (from `backend/`): `pytest tests/test_v3_password_reset_unit.py tests/test_v3_password_reset_pg.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.services.password_reset'`).

- [ ] **Step 4: Implement `backend/app/services/password_reset.py`**

Implement all constants and functions in the Interfaces block following Spec §5.4:
- Exact copy constants:
  - `FORGOT_PASSWORD_MESSAGE = "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (kể cả thư rác)."`
  - `INVALID_RESET_TOKEN_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."`
  - `SMTP_NOT_CONFIGURED_MESSAGE = "Hệ thống gửi email chưa được cấu hình. Vui lòng thử lại sau."`
  - `RESET_EMAIL_SUBJECT = "Đặt lại mật khẩu tài khoản IPRM"`
  - `GOOGLE_ONLY_EMAIL_SUBJECT = "Hướng dẫn đăng nhập tài khoản IPRM"`
- In `request_reset`: call `require_smtp_ready(settings)` first; normalize email; query `User` `with_for_update()`; return silently for `None`/`not is_active`/`role == "admin"`; handle Google-only branch (cooldown via latest `AuditLog.occurred_at` where `actor_user_id == user.id` and `action == "auth.password_reset_requested"`, send reminder with `max_attempts=1`, catch `MailError` -> warn + rollback + return, else audit + commit) and password branch (cooldown via latest `PasswordResetToken.created_at`, invalidate open tokens, insert hashed token with `expires_at = now + timedelta(minutes=settings.password_reset_ttl_minutes)`, flush, send reset email with `max_attempts=1`, catch `MailError` -> warn + rollback + return, else audit + commit).
- In `reset_password`: clean token; read token + user; validate token active/unexpired and user active/non-admin/`has_usable_password`; validate `password_policy_details(new_password, user.email)` remapping `"field": "new_password"` -> `422 validation_error` on failure (before hashing and without touching token); `db.rollback()`; compute `new_hash = hash_password(new_password)` outside DB transaction; lock `User` then `PasswordResetToken` with `with_for_update()` (populate_existing=True), re-verify both; update `password_hash`, reset `failed_login_count=0`, `locked_until=None`, set `email_verified_at=now` if `None`, set `updated_at=now`, mark token `used_at=now` + `invalidate_open_tokens`, revoke all active `UserSession` rows (`revoked_at=now`), record `auth.password_reset_completed`, commit.

- [ ] **Step 5: Run tests to verify they pass**

Run (from `backend/`): `pytest tests/test_v3_password_reset_unit.py tests/test_v3_password_reset_pg.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/password_reset.py backend/tests/test_v3_password_reset_unit.py backend/tests/test_v3_password_reset_pg.py
git commit -m "feat(auth): implement password_reset service with token rotation and Google-only handling"
```

---

### Task 3: Change Password Service & Auth HTTP Endpoints (`forgot-password`, `reset-password`, `change-password`, `/auth/me`)

**Files:**
- Modify: `backend/app/services/auth.py`
- Modify: `backend/app/schemas/auth.py`
- Modify: `backend/app/api/v1/auth.py`
- Test: `backend/tests/test_v3_password_reset_pg.py`

**Interfaces:**
- Consumes: `password_reset.request_reset`, `password_reset.reset_password`, `password_reset.invalidate_open_tokens`, `password_reset.FORGOT_PASSWORD_MESSAGE` (Task 2); `login_slot`, `clear_session_cookie`, `CsrfAuth`, `CurrentAuth`, `Origin` (`app.api.deps`).
- Produces:
  - `app.services.auth.change_password(db: Session, *, user_id: uuid.UUID, current_session_id: uuid.UUID, current_password: str, new_password: str, now: datetime, ip_address: str | None, request_id: str | None) -> int`
  - `AuthMeOut.has_password: bool = True`
  - `POST /api/v1/auth/forgot-password` (`{ "email" }` -> `200 { "message": str }`)
  - `POST /api/v1/auth/reset-password` (`{ "token", "new_password" }` -> `200 { "reset": true }`, clears session cookie)
  - `POST /api/v1/auth/change-password` (`{ "current_password", "new_password" }` with CSRF -> `200 { "changed": true, "revoked_other_sessions": int }`)

- [ ] **Step 1: Write failing PG HTTP integration tests**

Append to `backend/tests/test_v3_password_reset_pg.py`:
- `test_api_forgot_and_reset_password_end_to_end_clears_cookie_and_revokes_sessions`:
  - Uses `new_client(IPRM_SMTP_URL="smtp://mailpit:1025", IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173")` + monkeypatches `password_reset.send_mail`.
  - Registers & logs in user on two clients (session A & session B), calls `POST /api/v1/auth/forgot-password` with uppercase/spaced email `"  ResetFlow@Example.COM  "` -> `200` neutral message; extracts raw token from captured mail.
  - Submits `POST /api/v1/auth/reset-password` with `new_password == email` -> `422 validation_error` (`field == "new_password"`); then submits valid `"mat-khau-moi-999"` on session A client -> `200 {"reset": true}`, response deletes session cookie (`Set-Cookie` max-age=0/empty), session A & session B calling `GET /api/v1/auth/me` both get `401`; logging in with old password returns `401`, logging in with `"mat-khau-moi-999"` returns `200`.
- `test_api_auth_me_reports_has_password_for_password_google_linked_and_google_only`:
  - Password-only user -> `/auth/me` has `"has_password": True`.
  - Password + Google-linked user -> `/auth/me` has `"has_password": True`.
  - Google-only user (`password_hash="!google"`) -> `/auth/me` has `"has_password": False`, and calling `POST /api/v1/auth/change-password` returns `400` with `code == "password_not_set"`.
- `test_api_change_password_keeps_current_session_revokes_others_and_invalidates_reset_tokens`:
  - User logs in on client A and client B; also requests a forgot-password token (stays unused).
  - Client A calls `POST /api/v1/auth/change-password` without CSRF -> `403 csrf_failed`.
  - Client A calls with wrong `current_password` -> `400 invalid_current_password` (both sessions stay valid).
  - Client A calls with `new_password == current_password` -> `422 validation_error` (`same_as_current`), and with `new_password == email` -> `422 validation_error` (`same_as_email`).
  - Client A calls with valid `current_password` & `new_password` -> `200 {"changed": true, "revoked_other_sessions": 1}`; client A's `GET /api/v1/auth/me` still returns `200`; client B's `GET /api/v1/auth/me` returns `401`; trying to use the earlier forgot-password token via `POST /api/v1/auth/reset-password` returns `400 invalid_or_expired_token` (review focus); audit `auth.password_changed` recorded with `details={"revoked_other_sessions": 1}`.
- `test_api_admin_can_change_password_but_cannot_reset_via_email`:
  - Admin user calling `POST /api/v1/auth/forgot-password` receives `200` neutral message with 0 emails sent; logged-in admin calling `POST /api/v1/auth/change-password` succeeds (`200`).

- [ ] **Step 2: Run new tests to verify they fail**

Run (from `backend/`): `pytest tests/test_v3_password_reset_pg.py -v`
Expected: FAIL (404 on new endpoints / missing `has_password`).

- [ ] **Step 3: Implement `change_password`, schemas, and HTTP endpoints**

1. In `backend/app/services/auth.py`, implement `change_password(...) -> int` per Spec §5.5:
   - Read user (`is_active` check -> `401 session_expired`, `has_usable_password` check -> `400 password_not_set`).
   - Save `old_hash`, `user_email`; `db.rollback()`; run `verify_password(old_hash, current_password)` -> on False raise `ApiError(400, "invalid_current_password", "Mật khẩu hiện tại không đúng.")`.
   - Validate `password_policy_details(new_password, user_email)` (remap field to `"new_password"`) + check `new_password == current_password` (`field_detail("new_password", "same_as_current", "Mật khẩu mới phải khác mật khẩu hiện tại.")`) -> `422 validation_error`.
   - Compute `new_hash = hash_password(new_password)` outside DB transaction.
   - Lock `User` `with_for_update()` (populate_existing=True), re-check `is_active` and `user.password_hash == old_hash` (if changed concurrently, raise `400 invalid_current_password`).
   - Set `user.password_hash = new_hash`, `user.updated_at = now`; call `password_reset.invalidate_open_tokens(db, user_id=user.id, now=now)`; execute `update(UserSession).where(UserSession.user_id == user.id, UserSession.id != current_session_id, UserSession.revoked_at.is_(None)).values(revoked_at=now)` and capture `result.rowcount` as `revoked_other_sessions`; record audit `auth.password_changed` with `details={"revoked_other_sessions": revoked_other_sessions}`; `db.commit()` and return `revoked_other_sessions`.
2. In `backend/app/schemas/auth.py`, add `has_password: bool = True` to `AuthMeOut`, and define `ForgotPasswordRequest`, `ForgotPasswordResponse`, `ResetPasswordRequest`, `ResetPasswordResponse`, `ChangePasswordRequest`, `ChangePasswordResponse` with `ConfigDict(extra="forbid")` and `check_text_characters` validators.
3. In `backend/app/api/v1/auth.py`:
   - Pass `has_password=auth_service.has_usable_password(auth.user)` in `get_current_user`.
   - Add `POST /forgot-password` (uses `_origin: Origin`), `POST /reset-password` (uses `_origin: Origin`, `with login_slot(settings):`, calls `clear_session_cookie(response, settings=settings)`), and `POST /change-password` (uses `auth: CsrfAuth`, `with login_slot(settings):`).

- [ ] **Step 4: Run full auth backend test suite to verify pass and zero regressions**

Run (from `backend/`): `pytest tests/test_v3_password_reset_unit.py tests/test_v3_password_reset_pg.py tests/test_v3_email_verification_unit.py tests/test_v3_email_verification_pg.py tests/test_v3_google_login_pg.py tests/test_auth_pg.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/auth.py backend/app/schemas/auth.py backend/app/api/v1/auth.py backend/tests/test_v3_password_reset_pg.py
git commit -m "feat(auth): add forgot-password, reset-password, change-password APIs and has_password"
```

---

### Task 4: Frontend API Client, Router & `LoginPage` Forgot-Password Mode

**Files:**
- Modify: `frontend/src/api/resources.ts:41-64`
- Modify: `frontend/src/v3/pages/profile-api.ts:4-8`
- Modify: `frontend/src/v3/router.ts:3-17`
- Modify: `frontend/src/v3/pages/LoginPage.tsx`
- Test: `frontend/src/v3/pages/login.test.tsx`

**Interfaces:**
- Consumes: Backend endpoints from Task 3 (`/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password`, `/auth/me.has_password`).
- Produces:
  - `frontend/src/api/resources.ts`:
    - `requestPasswordReset(email: string): Promise<{ message: string }>`
    - `resetPassword(token: string, newPassword: string): Promise<{ reset: boolean }>`
    - `changePassword(currentPassword: string, newPassword: string, csrfToken: string): Promise<{ changed: boolean; revoked_other_sessions: number }>`
  - `frontend/src/v3/pages/profile-api.ts`: `AuthMeInfo.has_password?: boolean`
  - `frontend/src/v3/router.ts`: `"dat-lai-mat-khau"` in `ROUTE_IDS` and `isPublicRoute`
  - `frontend/src/v3/pages/LoginPage.tsx`: `initialMode?: "login" | "register" | "forgot"` (removes `FORGOT_PASSWORD_NOTICE`), renders forgot-password form when `mode === "forgot"`

- [ ] **Step 1: Update `frontend/src/v3/pages/login.test.tsx` with failing tests for forgot-password mode & router**

Update `frontend/src/v3/pages/login.test.tsx`:
- Remove assertion on `FORGOT_PASSWORD_NOTICE`.
- Add test `"renders forgot-password mode in LoginPage and marks dat-lai-mat-khau as public route"`:
  - Renders `<LoginPage onSignedIn={vi.fn()} initialMode="forgot" />` and asserts HTML contains `"Quên mật khẩu"`, `"Gửi liên kết đặt lại"`, `"Quay lại đăng nhập"`, and does **not** render the password input `#pw` or Google login button (`initialGoogleEnabled` passed too).
  - Imports `isPublicRoute`, `parseRoute` from `../router` and asserts `isPublicRoute("dat-lai-mat-khau") === true` and `parseRoute("#/dat-lai-mat-khau?token=abc").id === "dat-lai-mat-khau"`.

- [ ] **Step 2: Run vitest to verify it fails**

Run (from `frontend/`): `npx vitest run src/v3/pages/login.test.tsx`
Expected: FAIL (`initialMode="forgot"` not supported / `dat-lai-mat-khau` not a valid route).

- [ ] **Step 3: Implement API client helpers, router update, and `LoginPage` forgot-password mode**

1. Add `requestPasswordReset`, `resetPassword`, `changePassword` to `frontend/src/api/resources.ts` and `has_password?: boolean` to `AuthMeInfo` in `frontend/src/v3/pages/profile-api.ts`.
2. Add `"dat-lai-mat-khau"` to `ROUTE_IDS` and `isPublicRoute` in `frontend/src/v3/router.ts`.
3. Update `frontend/src/v3/pages/LoginPage.tsx`:
   - Remove `FORGOT_PASSWORD_NOTICE`.
   - Extend `type Mode = "login" | "register" | "forgot"`.
   - Clicking **Quên mật khẩu** switches to `mode = "forgot"`, preserves current `email`, clears `password`, `confirmation`, `errorMessage`, `infoMessage`, `showResendForLogin`, and calls `onClearNotice?.()` / `onClearGoogleError?.()`.
   - When `mode === "forgot"`: hide Google button, display heading `"Quên mật khẩu"` and subtitle `"Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu."`, show Email field (`#em`), feedback `#loginErr`, primary submit button (`"Gửi liên kết đặt lại"`, `"Đang gửi..."`, or `"Gửi lại sau (${forgotCooldown}s)"` disabled during 60s cooldown), and a button/link `"Quay lại đăng nhập"` calling `switchMode("login")`.
   - On submit in `forgot` mode: validate trimmed email non-empty (`"Nhập email để đặt lại mật khẩu."`), call `requestPasswordReset(trimmedEmail)`, display `response.message` in `infoMessage`, start 60s `forgotCooldown`; on error display `messageWithRequestId(error, "Chưa thể gửi yêu cầu đặt lại mật khẩu. Vui lòng thử lại.")`.

- [ ] **Step 4: Run vitest & typecheck**

Run (from `frontend/`): `npx vitest run src/v3/pages/login.test.tsx`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api/resources.ts frontend/src/v3/pages/profile-api.ts frontend/src/v3/router.ts frontend/src/v3/pages/LoginPage.tsx frontend/src/v3/pages/login.test.tsx
git commit -m "feat(ui): add forgot-password mode in LoginPage, API helpers, and reset route"
```

---

### Task 5: `ResetPasswordPage` & `App.tsx` Route Wiring

**Files:**
- Create: `frontend/src/v3/pages/ResetPasswordPage.tsx`
- Modify: `frontend/src/v3/App.tsx:1-15,345-360`
- Test: `frontend/src/v3/pages/reset-password.test.tsx`

**Interfaces:**
- Consumes: `resetPassword` (`frontend/src/api/resources.ts`), `ApiError`, `messageWithRequestId` (`frontend/src/api/client.ts`), `drawAuthChart` (`./authChart`), `Icon` (`../design/icons`), `useSession().retry` (`frontend/src/v2/session.tsx`).
- Produces:
  - `validateNewPasswordForm(password: string, confirmation: string): string | null`
  - `ResetPasswordPage({ token, onGoToLogin, onRequestNewLink, onPasswordReset, initialStatus, initialError }: ResetPasswordPageProps)`

- [ ] **Step 1: Write failing tests in `frontend/src/v3/pages/reset-password.test.tsx`**

Create `frontend/src/v3/pages/reset-password.test.tsx`:
- `test("validates new password length bounds and confirmation match")`:
  - `validateNewPasswordForm("short", "short")` -> `"Mật khẩu mới cần tối thiểu 10 ký tự."`
  - `validateNewPasswordForm("a".repeat(129), "a".repeat(129))` -> `"Mật khẩu mới tối đa 128 ký tự."`
  - `validateNewPasswordForm("mat-khau-moi-10", "khac-nhau-10")` -> `"Mật khẩu nhập lại chưa khớp."`
  - `validateNewPasswordForm("mat-khau-moi-10", "mat-khau-moi-10")` -> `null`
- `test("renders invalid state when token is missing or empty")`:
  - Renders `<ResetPasswordPage token={null} onGoToLogin={vi.fn()} />` -> contains `"Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."` and `"Quay lại đăng nhập"`, does not render password form inputs.
- `test("renders form, success, and expired-token states cleanly")`:
  - With `token="valid-tok"` -> contains `"Đặt lại mật khẩu"`, `"Mật khẩu mới"`, `"Nhập lại mật khẩu mới"`.
  - With `initialStatus="success"` -> contains `"Đặt lại mật khẩu thành công"`, `"Đăng nhập"`.
  - With `initialStatus="error"` and `initialError="Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."` -> contains error message and `"Yêu cầu liên kết mới"`.

- [ ] **Step 2: Run vitest to verify it fails**

Run (from `frontend/`): `npx vitest run src/v3/pages/reset-password.test.tsx`
Expected: FAIL (`ResetPasswordPage.tsx` does not exist).

- [ ] **Step 3: Implement `ResetPasswordPage.tsx` and wire into `frontend/src/v3/App.tsx`**

1. Create `frontend/src/v3/pages/ResetPasswordPage.tsx` following the two-column `auth-wrap` / `auth-art` / `auth-card` layout of `VerifyEmailPage.tsx`:
   - `status: "form" | "success" | "error"` (defaults to `"form"` if trimmed `token` is non-empty, else `"error"`).
   - Export `validateNewPasswordForm(password, confirmation)`.
   - On submit: validate locally, call `resetPassword(trimmedToken, password)`, on success clear password fields, call `onPasswordReset?.()`, set `status = "success"`.
   - On error: if `error instanceof ApiError && error.code === "invalid_or_expired_token"`, set `status = "error"` and `errorMessage = error.message || INVALID_TOKEN_MESSAGE`; else stay on `"form"` and show `error instanceof ApiError && error.details[0]?.message ? error.details[0].message : messageWithRequestId(error, "Chưa thể đặt lại mật khẩu. Vui lòng thử lại.")`.
   - In `"error"` state: show primary button `"Yêu cầu liên kết mới"` (calls `onRequestNewLink ?? onGoToLogin`) and secondary button `"Quay lại đăng nhập"` (calls `onGoToLogin`).
2. In `frontend/src/v3/App.tsx`:
   - Import `ResetPasswordPage` and track a one-shot `loginStartMode: "login" | "forgot"` state (default `"login"`, reset back to `"login"` on `onSignedIn` or when leaving `dang-nhap`), passing `initialMode={loginStartMode}` (with `key={loginStartMode}` on `LoginPage` so switching from `"login"` to `"forgot"` applies cleanly).
   - Right after `if (route.id === "xac-thuc-email")`, add:
     ```tsx
     if (route.id === "dat-lai-mat-khau") {
       return (
         <ResetPasswordPage
           token={route.params.get("token")}
           onGoToLogin={() => {
             setLoginStartMode("login");
             navigate("dang-nhap");
           }}
           onRequestNewLink={() => {
             setLoginStartMode("forgot");
             navigate("dang-nhap");
           }}
           onPasswordReset={() => session.retry()}
         />
       );
     }
     ```

- [ ] **Step 4: Run vitest to verify pass**

Run (from `frontend/`): `npx vitest run src/v3/pages/reset-password.test.tsx src/v3/pages/login.test.tsx src/v3/pages/verify-email.test.tsx`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/v3/pages/ResetPasswordPage.tsx frontend/src/v3/App.tsx frontend/src/v3/pages/reset-password.test.tsx
git commit -m "feat(ui): add ResetPasswordPage and wire #/dat-lai-mat-khau route"
```

---

### Task 6: `ProfilePage` Change Password Card & E2E Test Update

**Files:**
- Modify: `frontend/src/v3/pages/ProfilePage.tsx`
- Modify: `frontend/src/v3/pages/login.test.tsx`
- Modify: `frontend/e2e/v3-ho-so.e2e.ts`

**Interfaces:**
- Consumes: `changePassword` (`frontend/src/api/resources.ts`), `AuthMeInfo.has_password` (`./profile-api.ts`), `ApiError`, `messageWithRequestId` (`frontend/src/api/client.ts`).
- Produces:
  - `validateChangePasswordForm(currentPassword: string, newPassword: string, confirmation: string): string | null` exported from `ProfilePage.tsx`
  - `<section className="card">` with heading `Mật khẩu` inside `ProfilePage.tsx`

- [ ] **Step 1: Add failing Vitest tests for `ProfilePage` password card & validation**

Append to `frontend/src/v3/pages/login.test.tsx`:
- `test("validates change password form and renders password card based on has_password")`:
  - Imports `validateChangePasswordForm` and `ProfilePage` from `./ProfilePage`.
  - Asserts `validateChangePasswordForm("", "mat-khau-moi-10", "mat-khau-moi-10")` == `"Nhập mật khẩu hiện tại."`
  - Asserts `validateChangePasswordForm("mat-khau-cu-10", "short", "short")` == `"Mật khẩu mới cần tối thiểu 10 ký tự."`
  - Asserts `validateChangePasswordForm("mat-khau-cu-10", "mat-khau-cu-10", "mat-khau-cu-10")` == `"Mật khẩu mới phải khác mật khẩu hiện tại."`
  - Asserts `validateChangePasswordForm("mat-khau-cu-10", "mat-khau-moi-10", "khac-nhau-10")` == `"Mật khẩu nhập lại chưa khớp."`
  - Asserts `validateChangePasswordForm("mat-khau-cu-10", "mat-khau-moi-10", "mat-khau-moi-10")` == `null`
  - Renders `ProfilePage` with `initialAccount: { ..., has_password: true }` -> contains `"Mật khẩu"`, `"Mật khẩu hiện tại"`, `"Mật khẩu mới"`, `"Nhập lại mật khẩu mới"`, `"Đổi mật khẩu"`.
  - Renders `ProfilePage` with `initialAccount: { ..., google_linked: true, has_password: false }` -> contains `"Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng."` and does **not** contain `"Mật khẩu hiện tại"`.

- [ ] **Step 2: Run vitest to verify it fails**

Run (from `frontend/`): `npx vitest run src/v3/pages/login.test.tsx`
Expected: FAIL (`validateChangePasswordForm` undefined / missing Mật khẩu card).

- [ ] **Step 3: Implement Change Password card in `ProfilePage.tsx` and update `v3-ho-so.e2e.ts`**

1. In `frontend/src/v3/pages/ProfilePage.tsx`:
   - Export `validateChangePasswordForm(currentPassword, newPassword, confirmation)` checking: non-empty current password, new password 10–128 chars, new password !== current password, confirmation === new password.
   - Place a new `<section className="card">` titled `Mật khẩu` directly below the `Tài khoản` card.
   - When `account?.has_password === false`: render `<p className="mut" style={{ margin: 0 }}>Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng.</p>`.
   - Otherwise render a `<form>` with inputs `#curPw` (`Mật khẩu hiện tại`, `autoComplete="current-password"`), `#newPw` (`Mật khẩu mới`, `autoComplete="new-password"`), `#confirmPw` (`Nhập lại mật khẩu mới`, `autoComplete="new-password"`), inline error alert (`role="alert"`), and submit button `"Đổi mật khẩu"` (`"Đang cập nhật..."` while submitting).
   - On submit: validate via `validateChangePasswordForm`, call `changePassword(currentPassword, newPassword, csrfToken)`; on success clear all 3 fields, clear error, call `onToast("Đã đổi mật khẩu", result.revoked_other_sessions > 0 ? "Mật khẩu đã được cập nhật và các phiên đăng nhập khác đã bị đăng xuất." : "Mật khẩu của bạn đã được cập nhật.")`; on error display `error instanceof ApiError && error.details[0]?.message ? error.details[0].message : messageWithRequestId(error, "Không thể đổi mật khẩu. Vui lòng thử lại.")`.
2. In `frontend/e2e/v3-ho-so.e2e.ts`:
   - In `mockAuthRoutes`: add `hasPassword?: boolean` option (defaults `true`, returned as `has_password` from `/api/v1/auth/me`), mock `POST /api/v1/auth/forgot-password` returning `{ message: "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (kể cả thư rác)." }`, and mock `POST /api/v1/auth/change-password` returning `400 invalid_current_password` when `current_password === "wrong-current"` else `200 { changed: true, revoked_other_sessions: 1 }`.
   - Update lines 128–131 in the login E2E test: clicking `"Quên mật khẩu"` switches to heading `"Quên mật khẩu"`, submits `"lananh@vidu.vn"`, asserts neutral confirmation text appears, then clicks `"Quay lại đăng nhập"` to return to login form and continue the rest of the test.
   - Add an E2E test verifying Change Password in `#/ho-so` (wrong current password shows inline error, valid change clears inputs and shows toast; and `hasPassword: false` hides the password form and shows the Google-only message).

- [ ] **Step 4: Run full frontend unit tests, build check, and backend suite**

Run (from `frontend/`): `npx vitest run` and `npm run build`
Run (from `backend/`): `pytest tests/test_v3_password_reset_unit.py tests/test_v3_password_reset_pg.py -v`
Expected: All Vitest tests PASS, TypeScript/Vite build succeeds with 0 errors, backend tests PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/v3/pages/ProfilePage.tsx frontend/src/v3/pages/login.test.tsx frontend/e2e/v3-ho-so.e2e.ts
git commit -m "feat(ui): add change password card in ProfilePage and update E2E tests"
```
