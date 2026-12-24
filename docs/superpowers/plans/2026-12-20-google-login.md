# Google Login & Account Linking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable Google OAuth for both local HTTP (`COOKIE_SECURE=false` + loopback) and production HTTPS, redirect `v3` login/error flows cleanly with Vietnamese messages, show the Google button on both login and register tabs, and add explicit same-email Google account linking in `ProfilePage`.

**Architecture:** Extend `google_oauth.FlowState` with an HMAC-signed `intent` (`"login" | "link"`) and `link_user_id`, add `link_google_account` in `app/services/auth.py`, relax `_google_enabled` only for loopback HTTP when `cookie_secure=False`, add `GET /api/v1/auth/google/link/start`, and update `GET /api/v1/auth/google/callback` to redirect to `/#/tong-quan`, `/#/ho-so`, or `/#/dang-nhap?google_error=<code>` (with `secure=settings.cookie_secure` on `ipr_google_flow`). On `v3` frontend, `LoginPage` displays the Google button on both tabs plus error banners, `ProfilePage` adds a **Liên kết Google** button and link feedback, and `App.tsx` passes & clears URL query params.

**Tech Stack:** FastAPI, SQLAlchemy 2, PostgreSQL, React 18 + TypeScript + Vite (`v3`), pytest, vitest.

**Spec:** [2026-12-20-google-login-design.md](file:///d:/projectcode/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/docs/superpowers/specs/2026-12-20-google-login-design.md)

## Global Constraints

- No new database migration (reuse `users.google_sub` and `users.email_verified_at`).
- When `COOKIE_SECURE=true` (production default), strictly require `https://` for `PUBLIC_BASE_URL` and `secure=True` on `ipr_google_flow`.
- When `COOKIE_SECURE=false` (local dev), allow `http://localhost` and `http://127.0.0.1` ONLY — reject non-loopback `http://` hosts, paths other than `""`/`"/"`, queries, fragments, or userinfo.
- Never auto-link a password account during `login_with_google`.
- Block `admin` from both Google login and Google linking.
- In `link` flow, require both an active session matching `flow.link_user_id` AND `normalize_email(identity.email) == user.email`.
- Keep `/api/v1/auth/google/callback/` returning `404` without redirect.
- All user-facing messages in Vietnamese; never expose internal details/tokens in `google_error` query params.

## Review Focus

1. **Non-loopback HTTP URL when `COOKIE_SECURE=false`** (e.g., `http://example.com` or `http://localhost.evil.com`) — `_google_enabled` must reject it, allowing only exact `localhost` or `127.0.0.1`. (Pinned in Task 1.)
2. **Session switched or logged out mid-link OAuth round-trip** — callback with `intent="link"` must check the live `ipr_session` cookie matches `flow.link_user_id`; mismatch or missing session must reject without mutating either user and redirect to `/#/dang-nhap?google_error=failed`. (Pinned in Task 3.)
3. **Callback `error=access_denied` with missing or tampered `ipr_google_flow` cookie** — must NOT call `exchange_code`, must still delete `ipr_google_flow`, and redirect cleanly to `/#/dang-nhap?google_error=cancelled` (or `/#/ho-so?google_error=cancelled` when a valid `link` flow cookie is present). (Pinned in Task 3.)
4. **Already-authenticated `admin` navigating directly to `/api/v1/auth/google/link/start`** — must NOT issue a flow cookie or redirect to Google; must redirect to `/#/ho-so?google_error=failed`. (Pinned in Task 3.)
5. **Switching between `login` and `register` mode or reloading `#/dang-nhap?google_error=...` / `#/ho-so?google_linked=1`** — `App.tsx` must pass the param once and clean the hash URL so a page refresh doesn't replay stale notices/errors. (Pinned in Task 4 & Task 5.)

---

## File Structure

- Modify: `backend/app/services/google_oauth.py` — add `intent` and `link_user_id` to `FlowState`, `new_flow`, `sign_flow`, `read_flow`.
- Modify: `backend/app/services/audit.py` — add `"auth.google_linked"` to `AUDIT_ACTIONS`.
- Modify: `backend/app/services/auth.py` — differentiate `google_email_conflict` in `login_with_google` for password accounts (non-admin) and add `link_google_account`.
- Modify: `backend/app/api/v1/auth.py` — update `_google_enabled`, `secure=settings.cookie_secure`, add `GET /google/link/start`, update `GET /google/callback` for login/link intents and friendly redirects.
- Modify: `backend/.env.example` — document `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET`, `IPRM_PUBLIC_BASE_URL`.
- Create: `frontend/src/v3/pages/google-messages.ts` — pure Vietnamese message mappers for login and profile `google_error` / `google_linked` codes.
- Modify: `frontend/src/v3/pages/LoginPage.tsx` — show Google button in both `login` and `register` modes, update v2 subtitle, show `googleError` notice.
- Modify: `frontend/src/v3/pages/ProfilePage.tsx` — fetch `/auth/providers`, render **Liên kết Google** button when eligible (`!googleLinked && googleEnabled && role !== "admin"`), display link success/error feedback.
- Modify: `frontend/src/v3/App.tsx` — read `google_error` / `google_linked` from `route.params`, pass to `LoginPage` / `ProfilePage`, and clean query params from hash URL.
- Test: `backend/tests/test_v3_google_oauth.py`, `backend/tests/test_v3_google_login_pg.py`, `frontend/src/v3/pages/login.test.tsx`.

---

### Task 1: `FlowState` intent support, `_google_enabled` local/prod rules, audit & `.env.example`

**Files:**
- Modify: `backend/app/services/google_oauth.py`
- Modify: `backend/app/api/v1/auth.py` (`_google_enabled` only)
- Modify: `backend/app/services/audit.py`
- Modify: `backend/.env.example`
- Test: `backend/tests/test_v3_google_oauth.py`

**Interfaces:**
- Produces in `google_oauth`:
  - `FlowState(state: str, nonce: str, verifier: str, intent: Literal["login", "link"] = "login", link_user_id: str | None = None)`
  - `new_flow(*, intent: Literal["login", "link"] = "login", link_user_id: str | None = None) -> FlowState`
  - `sign_flow(flow: FlowState, *, secret: str, now: datetime) -> str`
  - `read_flow(cookie: str | None, *, secret: str, now: datetime) -> FlowState`
- Produces in `api/v1/auth.py`:
  - `_google_enabled(settings: Settings) -> bool`: allows `http` iff `not settings.cookie_secure and base.hostname in ("localhost", "127.0.0.1")`.
- Produces in `audit.py`:
  - `"auth.google_linked"` in `AUDIT_ACTIONS`.

- [ ] **Step 1: Write failing unit tests in `backend/tests/test_v3_google_oauth.py`**

Add tests:
- `test_flow_sign_and_read_supports_login_and_link_intents()` (round-trip login & link; rejects `intent="link"` with missing `link_user_id`, `intent="login"` with non-None `link_user_id`, and unknown intent).
- `test_google_enabled_allows_loopback_http_only_when_cookie_insecure()` (Review Focus #1: `cookie_secure=True` rejects `http://localhost:5173`; `cookie_secure=False` allows `http://localhost:5173` and `http://127.0.0.1:5173` but rejects `http://example.com`, `http://localhost.evil.com`, and `http://localhost:5173/path`).
- `test_audit_actions_include_google_linked()`.

- [ ] **Step 2: Run tests to verify failure**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py -v; Pop-Location`
Expected: FAIL.

- [ ] **Step 3: Implement changes in `google_oauth.py`, `api/v1/auth.py`, `audit.py`, and `.env.example`**

- Update `FlowState`, `new_flow`, `sign_flow`, `read_flow` in `google_oauth.py` (keeping backward compatibility if a signed cookie omits `intent`, defaulting to `"login"`).
- Update `_google_enabled` in `backend/app/api/v1/auth.py`.
- Add `"auth.google_linked"` to `AUDIT_ACTIONS` in `backend/app/services/audit.py`.
- Document `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET`, `IPRM_PUBLIC_BASE_URL` in `backend/.env.example`.

- [ ] **Step 4: Run tests to verify pass**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py -v; Pop-Location`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/google_oauth.py backend/app/api/v1/auth.py backend/app/services/audit.py backend/.env.example backend/tests/test_v3_google_oauth.py
git commit -m "feat(auth): support local loopback Google OAuth and link flow state"
```

---

### Task 2: `login_with_google` conflict code and `link_google_account` service

**Files:**
- Modify: `backend/app/services/auth.py`
- Test: `backend/tests/test_v3_google_oauth.py` (unit tests with mock Session for runnable local verification)

**Interfaces:**
- Consumes: `GoogleIdentity` from `google_oauth`, `audit.record` (`"auth.google_linked"`).
- Produces in `app/services/auth.py`:
  - `login_with_google(...)`: raises `ApiError(409, "google_email_conflict", ...)` when `user is None` after insert conflict AND an existing non-admin user with `lower(email) == email` has `google_sub is None`; raises `google_oauth._failure()` for all other blocked cases (`admin`, `inactive`, `locked`, `different_sub`).
  - `link_google_account(db: Session, *, user_id: uuid.UUID, identity: GoogleIdentity, now: datetime, ip_address: str | None, request_id: str | None) -> User`:
    - Locks user by `user_id` (`with_for_update()`), checks active, `role != "admin"`, not locked.
    - Checks `normalize_email(identity.email) == user.email` → else `ApiError(400, "google_email_mismatch", ...)`.
    - Checks `user.google_sub`: if equal to `identity.sub`, returns `user` idempotently; if different, raises `ApiError(409, "google_already_used", ...)`.
    - Checks no other user owns `identity.sub` (and catches `IntegrityError` on `uq_users_google_sub`) → `ApiError(409, "google_already_used", ...)`.
    - Sets `user.google_sub = identity.sub`, sets `user.email_verified_at = now` if `None`, updates `user.updated_at = now`, records `auth.google_linked`, commits, returns `user`.

- [ ] **Step 1: Write failing unit tests in `backend/tests/test_v3_google_oauth.py`**

Add unit tests covering `link_google_account`:
- `test_link_google_account_succeeds_on_same_email_and_sets_verified_at()`
- `test_link_google_account_rejects_email_mismatch()`
- `test_link_google_account_rejects_google_sub_already_used_or_different()`
- `test_link_google_account_rejects_admin_inactive_or_locked()`
- `test_link_google_account_is_idempotent_for_same_sub()`

- [ ] **Step 2: Run tests to verify failure**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py -v; Pop-Location`
Expected: FAIL (`ImportError: cannot import name 'link_google_account'`).

- [ ] **Step 3: Implement `login_with_google` conflict differentiation and `link_google_account` in `backend/app/services/auth.py`**

- [ ] **Step 4: Run tests to verify pass**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py -v; Pop-Location`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/auth.py backend/tests/test_v3_google_oauth.py
git commit -m "feat(auth): add link_google_account and conflict error code"
```

---

### Task 3: `/google/link/start` and updated `/google/callback` redirects + PG tests

**Files:**
- Modify: `backend/app/api/v1/auth.py`
- Modify: `backend/tests/test_v3_google_oauth.py` (unit tests for callback redirect behavior via FastAPI TestClient / helpers)
- Modify: `backend/tests/test_v3_google_login_pg.py`

**Interfaces:**
- Consumes: `FlowState`, `new_flow`, `sign_flow`, `read_flow` from Task 1; `login_with_google`, `link_google_account` from Task 2; `SESSION_COOKIE_NAME` and `resolve_session` from `deps.py` / `services/auth.py`.
- Produces in `backend/app/api/v1/auth.py`:
  - `GET /api/v1/auth/google/start`: sets `ipr_google_flow` with `secure=settings.cookie_secure`.
  - `GET /api/v1/auth/google/link/start` (requires `CurrentAuth`): returns `404` if Google disabled; redirects to `/#/ho-so?google_error=failed` if `admin` (Review Focus #4), `/#/ho-so?google_error=google_already_used` if already `google_sub is not None`; otherwise signs `new_flow(intent="link", link_user_id=str(auth.user.id))`, sets `ipr_google_flow` with `secure=settings.cookie_secure`, redirects `302` to Google with `Cache-Control: no-store`.
  - `GET /api/v1/auth/google/callback`:
    - Helper `_google_error_redirect(settings, *, target_route: str, code: str) -> RedirectResponse`: `302` to `/#/{target_route}?google_error={code}`, deletes `ipr_google_flow` with `secure=settings.cookie_secure`, sets `Cache-Control: no-store`.
    - Handles `?error=access_denied` → `cancelled` without calling `exchange_code` (Review Focus #3).
    - On `intent == "login"`: success → `302 /#/tong-quan` + session cookie; `google_email_conflict` → `/#/dang-nhap?google_error=email_registered_with_password`; other errors → `/#/dang-nhap?google_error=failed`.
    - On `intent == "link"`: verifies current `ipr_session` cookie resolves to `flow.link_user_id` (Review Focus #2) → else `/#/dang-nhap?google_error=failed`; success → `302 /#/ho-so?google_linked=1`; `google_email_mismatch` → `/#/ho-so?google_error=email_mismatch`; `google_already_used` → `/#/ho-so?google_error=google_already_used`; other errors → `/#/ho-so?google_error=failed`.

- [ ] **Step 1: Write failing unit tests in `backend/tests/test_v3_google_oauth.py` for `/google/start`, `/google/link/start`, and `/google/callback` redirects**

Add runnable FastAPI `TestClient` tests (no PG needed, overriding `get_db`, `get_settings`, `get_now`, `get_current_auth` where needed):
- `test_google_callback_access_denied_redirects_cancelled_without_exchange()` (Review Focus #3)
- `test_google_callback_bad_cookie_redirects_failed_and_clears_cookie()`
- `test_google_link_start_rejects_admin_with_redirect()` (Review Focus #4)
- `test_google_callback_link_rejects_missing_or_mismatched_session()` (Review Focus #2)
- `test_google_start_sets_cookie_secure_from_settings()`

- [ ] **Step 2: Run tests to verify failure**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py -v; Pop-Location`
Expected: FAIL.

- [ ] **Step 3: Implement `/google/start`, `/google/link/start`, and `/google/callback` updates in `backend/app/api/v1/auth.py` and update `backend/tests/test_v3_google_login_pg.py`**

- Update `test_v3_google_login_pg.py`:
  - Update success redirect assertion to `/#/tong-quan`.
  - Update error assertions (`test_callback_rejects_restricted_accounts`, `test_bad_flow_never_exchanges`) to expect `302` redirect to `/#/dang-nhap?google_error=email_registered_with_password` (for `password_email`) or `google_error=failed` (other cases) with no session created.
  - Add PG tests for `/google/link/start` → `/google/callback` (same-email success, email mismatch, `google_already_used`, session mismatch, admin blocked).

- [ ] **Step 4: Run backend unit test suite to verify pass**

Run: `Push-Location backend; .\.venv\Scripts\pytest.exe tests/test_v3_google_oauth.py tests/test_v3_email_verification_unit.py tests/test_v3_mailer_auth.py tests/test_login_attempt_key.py -v; Pop-Location`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/v1/auth.py backend/tests/test_v3_google_oauth.py backend/tests/test_v3_google_login_pg.py
git commit -m "feat(auth): add Google link endpoint and v3 callback redirects"
```

---

### Task 4: Frontend `LoginPage.tsx` (Google button on both tabs + error messages)

**Files:**
- Create: `frontend/src/v3/pages/google-messages.ts`
- Modify: `frontend/src/v3/pages/LoginPage.tsx`
- Test: `frontend/src/v3/pages/login.test.tsx`

**Interfaces:**
- Produces in `google-messages.ts`:
  - `googleLoginErrorMessage(code: string | null | undefined): string | null`
  - `googleLinkErrorMessage(code: string | null | undefined): string | null`
  - `GOOGLE_LINKED_SUCCESS_MESSAGE = "Đã liên kết tài khoản Google thành công."`
- Produces on `LoginPageProps`:
  - `initialMode?: "login" | "register"` (default `"login"`, helpful for tests)
  - `googleError?: string | null`
  - `onClearGoogleError?: () => void`

- [ ] **Step 1: Write failing tests in `frontend/src/v3/pages/login.test.tsx`**

- Verify `LoginPage` with `initialGoogleEnabled` and `initialMode="register"` renders `"Tiếp tục với Google"`.
- Verify `LoginPage` subtitle no longer mentions `"v2"`.
- Verify `LoginPage` renders the exact Vietnamese error messages for `googleError="cancelled"`, `"email_registered_with_password"`, and `"failed"`.
- Verify `googleLoginErrorMessage` and `googleLinkErrorMessage` mappings.

- [ ] **Step 2: Run tests to verify failure**

Run: `Push-Location frontend; npx vitest run src/v3/pages/login.test.tsx; Pop-Location`
Expected: FAIL.

- [ ] **Step 3: Create `google-messages.ts` and update `LoginPage.tsx`**

- Show `#gLogin` button whenever `googleEnabled` is `true` (both `login` and `register` modes).
- Update login subtitle to `"Chào mừng trở lại. Đăng nhập để theo dõi danh mục và rủi ro của bạn."`.
- Display mapped `googleError` in `#loginErr` when present, and call `onClearGoogleError?.()` when switching mode or submitting.

- [ ] **Step 4: Run tests to verify pass**

Run: `Push-Location frontend; npx vitest run src/v3/pages/login.test.tsx; Pop-Location`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/v3/pages/google-messages.ts frontend/src/v3/pages/LoginPage.tsx frontend/src/v3/pages/login.test.tsx
git commit -m "feat(ui): show Google button on register tab and display OAuth errors"
```

---

### Task 5: Frontend `ProfilePage.tsx` (Link Google button + notices) and `App.tsx` query param handoff

**Files:**
- Modify: `frontend/src/v3/pages/ProfilePage.tsx`
- Modify: `frontend/src/v3/App.tsx`
- Test: `frontend/src/v3/pages/login.test.tsx`

**Interfaces:**
- Consumes: `googleLinkErrorMessage`, `GOOGLE_LINKED_SUCCESS_MESSAGE` from Task 4.
- Produces on `ProfilePageProps`:
  - `initialGoogleEnabled?: boolean`
  - `googleLinkedNotice?: boolean`
  - `googleError?: string | null`
  - `onClearGoogleParams?: () => void`

- [ ] **Step 1: Write failing tests in `frontend/src/v3/pages/login.test.tsx`**

- Verify `ProfilePage` renders **Liên kết Google** button when `initialGoogleEnabled` is `true`, `google_linked` is `false`, and `role === "user"`.
- Verify `ProfilePage` hides **Liên kết Google** for `role === "admin"` or when `google_linked` is `true` or `initialGoogleEnabled` is `false`.
- Verify `ProfilePage` renders success notice when `googleLinkedNotice` is `true` and Vietnamese error text when `googleError="email_mismatch"` or `"google_already_used"`.

- [ ] **Step 2: Run tests to verify failure**

Run: `Push-Location frontend; npx vitest run src/v3/pages/login.test.tsx; Pop-Location`
Expected: FAIL.

- [ ] **Step 3: Implement `ProfilePage.tsx` and `App.tsx` wiring**

- In `ProfilePage.tsx`:
  - Fetch `/auth/providers` on mount (like `LoginPage`) when `role !== "admin"` and `!googleLinked` to update `googleEnabled`.
  - Render `<button type="button" className="gbtn" onClick={() => window.location.assign("/api/v1/auth/google/link/start")}>` with `<GoogleMark /> Liên kết Google` when `googleEnabled && !googleLinked && role !== "admin"`.
  - Render success/error banner inside the Account card when `googleLinkedNotice` or `googleError` is set.
- In `App.tsx`:
  - Capture `google_error` when on `"dang-nhap"` (and clean URL via `navigate("dang-nhap")` in an effect so refresh doesn't replay it — Review Focus #5).
  - Capture `google_linked=1` / `google_error` when on `"ho-so"` (and clean URL via `navigate("ho-so")` in an effect — Review Focus #5).

- [ ] **Step 4: Run frontend tests and TypeScript typecheck**

Run: `Push-Location frontend; npx vitest run src/v3/pages/login.test.tsx src/v3/pages/verify-email.test.tsx src/v3/router.test.ts src/v3/shell/shell.test.tsx; npx tsc --noEmit; Pop-Location`
Expected: PASS and `tsc` exit 0.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/v3/pages/ProfilePage.tsx frontend/src/v3/App.tsx frontend/src/v3/pages/login.test.tsx
git commit -m "feat(ui): add Google account linking button and callback notices in ProfilePage"
```

---

## Self-Review Checklist

- **Spec coverage:** `_google_enabled` loopback rule + `secure=settings.cookie_secure` + `.env.example` + audit `auth.google_linked` (Task 1); `login_with_google` conflict code + `link_google_account` same-email rule (Task 2); `/google/link/start` + `/google/callback` v3 redirects + PG tests (Task 3); `LoginPage` button on both tabs + subtitle + error notices (Task 4); `ProfilePage` link button + feedback + `App.tsx` URL cleanup (Task 5).
- **Type consistency:** `FlowState.intent`, `FlowState.link_user_id`, `link_google_account`, `googleLoginErrorMessage`, `googleLinkErrorMessage`, `googleError`, `googleLinkedNotice` match across all tasks.
- **Review Focus:** All 5 edge cases pinned to tests in Tasks 1, 3, 4, and 5.
- **Out of scope respected:** No DB migration, no unlink flow, no admin Google access, no auto-linking during login.
