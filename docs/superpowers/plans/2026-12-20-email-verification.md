# Email Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add email verification on registration (gated by `IPRM_EMAIL_VERIFICATION_REQUIRED`, default `false`) using the existing SMTP mailer, creating a shared `users.email_verified_at` foundation ready for Google login in the next session.

**Architecture:** A new Alembic migration (`0021_email_verification`) adds `users.email_verified_at` (backfilled for existing users) and `email_verification_tokens` (SHA-256 hashed, single-use, expiring). A focused `app/services/email_verification.py` service issues tokens, sends plain-text Vietnamese emails via `app/services/mailer.py` (`max_attempts=1`), verifies tokens via `POST`, and handles neutral resend with per-email cooldown. On the frontend (`v3`), `LoginPage` handles the post-registration verification screen and `email_not_verified` resend UX, while a new `VerifyEmailPage` at `#/xac-thuc-email` consumes the token once via `POST`.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic v2, React 18 + TypeScript + Vite (`v3`), pytest, vitest.

**Spec:** [2026-12-20-email-verification-design.md](file:///d:/projectcode/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/docs/superpowers/specs/2026-12-20-email-verification-design.md)

## Global Constraints

- Do not break existing auth tests (`test_auth_pg.py`, `test_v3_google_login_pg.py`) when `IPRM_EMAIL_VERIFICATION_REQUIRED=false`.
- Never store raw verification tokens in the database or logs; store only 64-char hex SHA-256.
- Never consume verification tokens via `GET`; use `POST /api/v1/auth/verify-email`.
- Keep `POST /api/v1/auth/resend-verification` response neutral for unknown, inactive, already-verified, or cooling-down emails.
- Fail fast on SMTP during synchronous requests (`max_attempts=1`).
- Leave `IPRM_EMAIL_VERIFICATION_REQUIRED` unset/false in `deploy/compose*.yaml`; document it in `backend/.env.example`.
- All user-facing copy in Vietnamese; all errors follow existing `ApiError` shape.
- Reuse `app.services.mailer.send_mail` and `app.services.price_alert_mail.config_problem`; add no new dependencies.
- Out of scope: changing `_google_enabled`, `ipr_google_flow` cookie flags, Google callback redirect, Google button UI, or auto-linking Google accounts.

## Review Focus

1. **Duplicate/empty/whitespace token passed to `POST /api/v1/auth/verify-email`** — must return `400 invalid_or_expired_token` (or `422` if schema rejects) cleanly, never a `500`. (Pinned in Task 3.)
2. **Checking `email_not_verified` before password verification** — would leak whether an email is verified to someone guessing a wrong password; wrong password must still return `401`, and `403 email_not_verified` only after password matches. (Pinned in Task 4.)
3. **Registration when `IPRM_EMAIL_VERIFICATION_REQUIRED=true` and SMTP fails mid-send** — must roll back the new `users` row and return `503 email_delivery_failed` so the user isn't trapped unable to register or verify. (Pinned in Task 4.)
4. **React StrictMode double-mounting `#/xac-thuc-email?token=...`** — calling `POST /api/v1/auth/verify-email` twice would mark the token used on call 1 and show an error on call 2; a ref guard must ensure exactly one call per token. (Pinned in Task 6.)
5. **Re-registering or resending multiple times before clicking any link** — only the newest verification link must remain valid; issuing a new token must mark prior unused tokens as used (`used_at = now`). (Pinned in Task 3.)

---

## File Structure

- Create: `backend/migrations/versions/0021_email_verification.py` — adds `users.email_verified_at` (with backfill) and `email_verification_tokens`.
- Modify: `backend/app/db/models.py` — add `User.email_verified_at` and `EmailVerificationToken` model.
- Modify: `backend/app/core/config.py` — add `email_verification_required`, `email_verification_ttl_hours`, `email_verification_resend_cooldown_seconds`.
- Modify: `backend/.env.example` — document the 3 new env vars (if file exists; create/skip note if missing).
- Modify: `backend/app/services/audit.py` — add `auth.email_verified` and `auth.verification_email_resent` to `AUDIT_ACTIONS`.
- Create: `backend/app/services/email_verification.py` — token generation, URL builder, `issue_and_send`, `verify_token`, `resend_for_email`.
- Modify: `backend/app/schemas/auth.py` — add `VerifyEmailRequest`, `VerifyEmailResponse`, `ResendVerificationRequest`, `ResendVerificationResponse`; add optional `verification_required: bool = False` on `RegisterResponse` and `email_verified: bool = False` on `AuthMeOut`.
- Modify: `backend/app/services/auth.py` — wire `email_verification` into `register_user`, check `email_verified_at` in `login` (exempt `admin`), set `email_verified_at = now` in `login_with_google`.
- Modify: `backend/app/api/v1/auth.py` — add `POST /verify-email`, `POST /resend-verification`, pass `settings` and `verification_required` in `/register`, return `email_verified` in `/me`.
- Modify: `frontend/src/api/types.ts` & `frontend/src/api/resources.ts` — add `verifyEmail`, `resendVerification`, update `RegisterResponse` / `AuthSession` types.
- Modify: `frontend/src/v3/router.ts` — add `"xac-thuc-email"` to `ROUTE_IDS`.
- Create: `frontend/src/v3/pages/VerifyEmailPage.tsx` — handles `#/xac-thuc-email?token=...` (loading, success, invalid/expired + resend).
- Modify: `frontend/src/v3/pages/LoginPage.tsx` — post-register waiting view with resend cooldown + `email_not_verified` inline resend button.
- Modify: `frontend/src/v3/App.tsx` — render `VerifyEmailPage` whenever `route.id === "xac-thuc-email"` (signed-out or signed-in).
- Test: `backend/tests/test_v3_email_verification_pg.py`, `backend/tests/test_v3_email_verification_unit.py`, `frontend/src/v3/pages/login.test.tsx`, `frontend/src/v3/pages/verify-email.test.tsx`.

---

### Task 1: Database migration `0021_email_verification` and ORM models

**Files:**
- Create: `backend/migrations/versions/0021_email_verification.py`
- Modify: `backend/app/db/models.py`
- Test: `backend/tests/test_v3_email_verification_pg.py`

**Interfaces:**
- Produces:
  - `User.email_verified_at: Mapped[datetime | None]` (column `email_verified_at TIMESTAMPTZ NULL`)
  - `EmailVerificationToken` model mapping table `email_verification_tokens`: `id`, `user_id` (FK `users.id` ON DELETE CASCADE, indexed), `token_hash` (`String(64)`, unique, not null), `expires_at` (`TIMESTAMPTZ`, not null), `used_at` (`TIMESTAMPTZ`, nullable), `created_at` (`TIMESTAMPTZ`, not null, `server_default=now()`).

- [ ] **Step 1: Write failing schema test**

In `backend/tests/test_v3_email_verification_pg.py`, write `test_email_verification_schema_and_user_column(db_session)`:
- Verify `users.email_verified_at` exists and is nullable.
- Verify inserting an `EmailVerificationToken` row works and duplicate `token_hash` raises `IntegrityError`.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_v3_email_verification_pg.py::test_email_verification_schema_and_user_column -v`
Expected: FAIL (`ImportError` / missing `EmailVerificationToken` or column).

- [ ] **Step 3: Create migration `0021_email_verification.py` and update `backend/app/db/models.py`**

- In `0021_email_verification.py`: `revision = "0021_email_verification"`, `down_revision = "0020_user_scripts"`.
  - Add `users.email_verified_at` nullable `DateTime(timezone=True)`.
  - Run `UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;` so all existing users (including Google users) stay unlocked.
  - Create `email_verification_tokens` with columns and index `ix_email_verification_tokens_user_id` on `user_id` and unique constraint on `token_hash`.
  - `downgrade()`: drop table `email_verification_tokens`, drop column `users.email_verified_at`.
- Add `email_verified_at` to `User` and add `EmailVerificationToken` class in `backend/app/db/models.py`.

- [ ] **Step 4: Run migration and test to verify pass**

Run: `pytest backend/tests/test_v3_email_verification_pg.py::test_email_verification_schema_and_user_column -v`
Expected: PASS (note: run `alembic upgrade head` in test DB if the fixture doesn't run migrations automatically).

- [ ] **Step 5: Commit**

```bash
git add backend/migrations/versions/0021_email_verification.py backend/app/db/models.py backend/tests/test_v3_email_verification_pg.py
git commit -m "feat(auth): add email_verified_at column and verification tokens table"
```

---

### Task 2: Config settings, audit allowlist, and `.env.example`

**Files:**
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/services/audit.py`
- Modify: `backend/.env.example` (if present)
- Test: `backend/tests/test_v3_email_verification_unit.py`

**Interfaces:**
- Produces on `Settings`:
  - `email_verification_required: bool = False` (env: `IPRM_EMAIL_VERIFICATION_REQUIRED`)
  - `email_verification_ttl_hours: int = 24` (ge=1, le=168, env: `IPRM_EMAIL_VERIFICATION_TTL_HOURS`)
  - `email_verification_resend_cooldown_seconds: int = 60` (ge=10, le=3600, env: `IPRM_EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS`)
- Produces in `audit.AUDIT_ACTIONS`:
  - `"auth.email_verified"`
  - `"auth.verification_email_resent"`

- [ ] **Step 1: Write failing unit tests**

In `backend/tests/test_v3_email_verification_unit.py`:
- `test_settings_email_verification_defaults_and_aliases()`: assert defaults (`False`, `24`, `60`) and `IPRM_*` env overrides work.
- `test_audit_actions_include_email_verification()`: assert `"auth.email_verified"` and `"auth.verification_email_resent"` are in `AUDIT_ACTIONS`.

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_v3_email_verification_unit.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement config fields, audit actions, and document in `backend/.env.example`**

- Add the 3 `Field`s in `Settings` following the exact `AliasChoices` pattern used by `smtp_url`.
- Add the 2 actions to `AUDIT_ACTIONS` in `backend/app/services/audit.py`.
- Document the 3 `IPRM_EMAIL_VERIFICATION_*` variables as commented defaults in `backend/.env.example` if that file exists.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest backend/tests/test_v3_email_verification_unit.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/config.py backend/app/services/audit.py backend/.env.example backend/tests/test_v3_email_verification_unit.py
git commit -m "feat(auth): add email verification settings and audit actions"
```

---

### Task 3: `email_verification.py` service

**Files:**
- Create: `backend/app/services/email_verification.py`
- Test: `backend/tests/test_v3_email_verification_unit.py`
- Test: `backend/tests/test_v3_email_verification_pg.py`

**Interfaces:**
- Consumes: `Settings`, `User`, `EmailVerificationToken`, `mailer.send_mail`, `mailer.MailError`, `price_alert_mail.config_problem`, `audit.record`.
- Produces:
  - `hash_token(raw_token: str) -> str`
  - `generate_token() -> tuple[str, str]` (returns `(raw_token, token_hash)`)
  - `build_verification_url(settings: Settings, raw_token: str) -> str` → `{public_base_url.rstrip('/')}/#/xac-thuc-email?token={raw_token}`
  - `require_smtp_ready(settings: Settings) -> None` (raises `ApiError(503, "email_provider_not_configured", ...)` if `not settings.smtp_url` or `config_problem(settings) is not None`)
  - `issue_and_send(db: Session, *, user: User, settings: Settings, now: datetime, send: Callable[..., int] = send_mail) -> EmailVerificationToken` (invalidates prior unused tokens for `user`, inserts new hashed token with `expires_at = now + timedelta(hours=ttl_hours)`, calls `send(..., max_attempts=1)`, translates `MailError` to `ApiError(503, "email_delivery_failed", ...)`)
  - `verify_token(db: Session, *, raw_token: str, now: datetime, ip_address: str | None, request_id: str | None) -> User` (raises `ApiError(400, "invalid_or_expired_token", "Liên kết xác thực không hợp lệ hoặc đã hết hạn.")` on blank/missing/used/expired token; sets `used_at`, sets `user.email_verified_at` if null, invalidates other unused tokens for user, records `auth.email_verified`, commits)
  - `resend_for_email(db: Session, *, email: str, settings: Settings, now: datetime, ip_address: str | None, request_id: str | None, send: Callable[..., int] = send_mail) -> None` (returns silently for unknown/inactive/already-verified/within-cooldown; otherwise calls `require_smtp_ready`, `issue_and_send`, records `auth.verification_email_resent`, commits)

- [ ] **Step 1: Write failing unit & PG tests**

- Unit (`test_v3_email_verification_unit.py`):
  - `test_generate_token_hashes_with_sha256()`
  - `test_build_verification_url_strips_trailing_slash()`
  - `test_require_smtp_ready_rejects_missing_or_invalid_config()`
- PG (`test_v3_email_verification_pg.py`):
  - `test_verify_token_marks_user_verified_and_rejects_reuse()`
  - `test_verify_token_rejects_empty_whitespace_and_expired_tokens()` (Review Focus #1)
  - `test_issue_and_send_invalidates_prior_unused_tokens()` (Review Focus #5)
  - `test_resend_is_silent_for_unknown_verified_and_cooldown()`

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_v3_email_verification_unit.py backend/tests/test_v3_email_verification_pg.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `backend/app/services/email_verification.py`**

Reuse `config_problem(settings)` from `app.services.price_alert_mail` and `send_mail` / `MailError` from `app.services.mailer` with `max_attempts=1`. Normalize email using `normalize_email` from `app.services.auth`. Lock token row `FOR UPDATE` in `verify_token`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest backend/tests/test_v3_email_verification_unit.py backend/tests/test_v3_email_verification_pg.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/email_verification.py backend/tests/test_v3_email_verification_unit.py backend/tests/test_v3_email_verification_pg.py
git commit -m "feat(auth): implement email verification token service"
```

---

### Task 4: Schemas, `auth` service integration, and API endpoints

**Files:**
- Modify: `backend/app/schemas/auth.py`
- Modify: `backend/app/services/auth.py`
- Modify: `backend/app/api/v1/auth.py`
- Test: `backend/tests/test_v3_email_verification_pg.py`

**Interfaces:**
- Consumes: `email_verification.{require_smtp_ready, issue_and_send, verify_token, resend_for_email}` from Task 3.
- Produces:
  - `RegisterResponse`: `{ user: UserOut, verification_required: bool = False }`
  - `AuthMeOut`: adds `email_verified: bool = False`
  - `VerifyEmailRequest`: `{ token: str }` (`min_length=1, max_length=256`, stripped)
  - `VerifyEmailResponse`: `{ verified: bool }`
  - `ResendVerificationRequest`: `{ email: EmailStr }` (normalized like `LoginRequest`)
  - `ResendVerificationResponse`: `{ message: str }`
  - Endpoints (both with `Origin = Depends(enforce_allowed_origin)`):
    - `POST /api/v1/auth/verify-email` → `200 VerifyEmailResponse`
    - `POST /api/v1/auth/resend-verification` → `200 ResendVerificationResponse` with neutral message `"Nếu email tồn tại và chưa được xác thực, chúng tôi đã gửi lại liên kết xác thực."`
  - `login_with_google`: sets `email_verified_at=now` when inserting a new Google user.
  - `login`: after password verification passes, if `settings.email_verification_required and user.role != "admin" and user.email_verified_at is None`, raises `ApiError(403, "email_not_verified", "Email chưa được xác thực. Vui lòng kiểm tra hộp thư hoặc yêu cầu gửi lại email xác thực.")`.

- [ ] **Step 1: Write failing API integration tests**

In `backend/tests/test_v3_email_verification_pg.py`:
- `test_register_missing_smtp_returns_503_and_creates_no_user()`
- `test_register_smtp_failure_rolls_back_user_and_returns_503()` (Review Focus #3)
- `test_register_with_verification_required_sends_hashed_token_and_returns_flag()`
- `test_login_wrong_password_returns_401_before_unverified_check()` (Review Focus #2)
- `test_login_unverified_user_returns_403_and_admin_is_exempt()`
- `test_verify_email_endpoint_allows_subsequent_login_and_auth_me_reports_verified()`
- `test_resend_verification_endpoint_returns_neutral_message()`
- `test_google_login_creates_user_with_email_verified_at()`

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest backend/tests/test_v3_email_verification_pg.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement schema, service, and router changes**

- In `register_user`: accept optional `settings: Settings | None = None`; when `settings and settings.email_verification_required`, call `require_smtp_ready(settings)` before inserting user and `issue_and_send(db, user=user, settings=settings, now=now)` before committing (rolling back on `ApiError` from `MailError`).
- In `login`: enforce `email_not_verified` only after password check succeeds and `user.role != "admin"`.
- In `login_with_google`: set `email_verified_at=now` on insert.
- In `api/v1/auth.py`: pass `settings` in `register_user`, return `verification_required`, return `email_verified` in `get_current_user`, add `/verify-email` and `/resend-verification`.

- [ ] **Step 4: Run new and existing auth tests to verify pass**

Run: `pytest backend/tests/test_v3_email_verification_pg.py backend/tests/test_v3_email_verification_unit.py backend/tests/test_auth_pg.py backend/tests/test_v3_google_login_pg.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas/auth.py backend/app/services/auth.py backend/app/api/v1/auth.py backend/tests/test_v3_email_verification_pg.py
git commit -m "feat(auth): wire email verification endpoints into auth flow"
```

---

### Task 5: Frontend API types, helpers, and route

**Files:**
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/resources.ts`
- Modify: `frontend/src/v3/router.ts`

**Interfaces:**
- Produces:
  - `RegisterResponse`: `{ user: User; verification_required?: boolean }`
  - `AuthSession`: optional `email_verified?: boolean`
  - `verifyEmail(token: string): Promise<{ verified: boolean }>` (`POST /auth/verify-email`)
  - `resendVerification(email: string): Promise<{ message: string }>` (`POST /auth/resend-verification`)
  - `ROUTE_IDS` includes `"xac-thuc-email"`

- [ ] **Step 1: Update `types.ts`, `resources.ts`, and `router.ts`**

Add `RegisterResponse`, `email_verified?` on `AuthSession`, `verifyEmail`, `resendVerification`, and `"xac-thuc-email"` in `ROUTE_IDS`.

- [ ] **Step 2: Run existing frontend router tests / typecheck**

Run: `cd frontend; npx vitest run src/v3/router.test.ts`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/api/types.ts frontend/src/api/resources.ts frontend/src/v3/router.ts
git commit -m "feat(ui): add email verification api helpers and route"
```

---

### Task 6: `VerifyEmailPage.tsx` and `App.tsx` routing

**Files:**
- Create: `frontend/src/v3/pages/VerifyEmailPage.tsx`
- Modify: `frontend/src/v3/App.tsx`
- Test: `frontend/src/v3/pages/verify-email.test.tsx`

**Interfaces:**
- Consumes: `verifyEmail`, `resendVerification` from Task 5.
- Produces: `VerifyEmailPage({ token, onGoToLogin }: { token: string | null; onGoToLogin: () => void })`.

- [ ] **Step 1: Write failing component tests**

In `frontend/src/v3/pages/verify-email.test.tsx`:
- Renders missing/invalid message with resend form when `token` is empty.
- Renders verifying state while request is pending.
- Renders success message and **Đăng nhập** button after `verifyEmail` resolves.
- Calls `verifyEmail` only once even under React StrictMode double-effect (Review Focus #4).

- [ ] **Step 2: Run test to verify failure**

Run: `cd frontend; npx vitest run src/v3/pages/verify-email.test.tsx`
Expected: FAIL.

- [ ] **Step 3: Create `VerifyEmailPage.tsx` and wire it in `App.tsx`**

- Use a `useRef<string | null>(null)` guard keyed by `token` so StrictMode double-invocation only calls `verifyEmail(token)` once.
- Match existing `auth-wrap` / `auth-card` styles from `LoginPage.tsx`.
- In `App.tsx`, check `if (route.id === "xac-thuc-email")` before the signed-out `LoginPage` branch so both signed-out and signed-in users opening the link see `VerifyEmailPage`.

- [ ] **Step 4: Run test to verify pass**

Run: `cd frontend; npx vitest run src/v3/pages/verify-email.test.tsx`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/v3/pages/VerifyEmailPage.tsx frontend/src/v3/App.tsx frontend/src/v3/pages/verify-email.test.tsx
git commit -m "feat(ui): add VerifyEmailPage for xac-thuc-email route"
```

---

### Task 7: `LoginPage.tsx` verification waiting & resend UX

**Files:**
- Modify: `frontend/src/v3/pages/LoginPage.tsx`
- Test: `frontend/src/v3/pages/login.test.tsx`

**Interfaces:**
- Consumes: `registerUser` returning `verification_required?: boolean`, `resendVerification(email)` from Task 5.

- [ ] **Step 1: Write failing tests in `frontend/src/v3/pages/login.test.tsx`**

- When `registerUser` resolves with `{ user, verification_required: true }`, `LoginPage` shows the verification notice referencing the submitted email and a **Gửi lại email** button (not just the silent redirect to login).
- When `loginUser` rejects with `ApiError(403, "email_not_verified", ...)`, `LoginPage` shows the error message and a **Gửi lại email xác thực** button that calls `resendVerification(email.trim())` with a 60s countdown cooldown.
- Existing `LoginPage` tests (Google button hidden/shown, forgot password, etc.) continue to pass.

- [ ] **Step 2: Run tests to verify failure**

Run: `cd frontend; npx vitest run src/v3/pages/login.test.tsx`
Expected: FAIL.

- [ ] **Step 3: Update `LoginPage.tsx`**

- Add state for `pendingVerificationEmail: string | null`, `showResendForLogin: boolean`, and `resendCooldown: number` (with `setInterval` decrementing to `0`).
- On `registerUser` returning `verification_required === true`, set `pendingVerificationEmail = email.trim()`, clear password fields, show confirmation message + resend button + button to switch back to login.
- On `loginUser` catching `ApiError` with `code === "email_not_verified"`, set `showResendForLogin = true` and show inline **Gửi lại email xác thực** button.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd frontend; npx vitest run src/v3/pages/login.test.tsx src/v3/pages/verify-email.test.tsx`
Expected: PASS.

- [ ] **Step 5: Run frontend typecheck/build verification**

Run: `cd frontend; npx tsc --noEmit`
Expected: EXIT 0 with no TypeScript errors.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/v3/pages/LoginPage.tsx frontend/src/v3/pages/login.test.tsx
git commit -m "feat(ui): handle email verification notice and resend in LoginPage"
```

---

## Self-Review Checklist

- **Spec coverage:** DB migration `0021` + backfill (Task 1), config + audit + `.env.example` (Task 2), `email_verification.py` service (Task 3), schemas + `auth.py` service/router + `login_with_google` setting `email_verified_at` (Task 4), API client + router (Task 5), `VerifyEmailPage` + `App.tsx` (Task 6), `LoginPage` UX (Task 7). All spec requirements covered.
- **Type consistency:** `RegisterResponse.verification_required`, `AuthMeOut.email_verified`, `verify_token`, `resend_for_email`, `issue_and_send`, `require_smtp_ready`, `VerifyEmailPage`, `verifyEmail`, `resendVerification`, `xac-thuc-email` match across all tasks.
- **Review Focus:** All 5 edge cases are pinned to tests in Tasks 3, 4, and 6.
- **Out of scope respected:** No changes to Google OAuth enablement, cookie flags, callback redirect, or Nginx config.
