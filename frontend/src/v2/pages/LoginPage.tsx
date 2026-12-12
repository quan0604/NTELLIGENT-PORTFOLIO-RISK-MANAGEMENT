import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { loginUser, registerUser } from "../../api/resources";
import type { AuthSession } from "../../api/types";
import "./login.css";

type Mode = "login" | "register";
type FieldErrors = Record<string, string>;

export interface LoginPageProps {
  /** Nhận phiên mới sau /auth/login; lớp vỏ chuyển sang giao diện đã đăng nhập. */
  onSignedIn: (session: AuthSession) => void;
  /** Ghi chú của phiên, ví dụ phiên đã hết hạn khi đang mở ứng dụng. */
  notice?: string | null;
  onClearNotice?: () => void;
}

function validateEmail(email: string): string | undefined {
  if (!email.trim()) return "Nhập địa chỉ email.";
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
    return "Email không đúng định dạng.";
  }
  return undefined;
}

function focusFirstInvalid(): void {
  if (typeof document === "undefined") return;
  document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
}

export function LoginPage({ onSignedIn, notice = null, onClearNotice }: LoginPageProps) {
  const [googleEnabled, setGoogleEnabled] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ google: boolean }>("/auth/providers", { signal: controller.signal })
      .then((providers) => { if (!controller.signal.aborted) setGoogleEnabled(providers.google === true); })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const changeMode = (nextMode: Mode) => {
    setMode(nextMode);
    setFieldErrors({});
    setErrorMessage(null);
    setSuccessMessage(null);
    setPassword("");
    setConfirmation("");
    onClearNotice?.();
  };

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {};
    const emailError = validateEmail(email);
    if (emailError) errors.email = emailError;
    if (!password) errors.password = "Nhập mật khẩu.";
    if (mode === "register") {
      if (password.length < 10) errors.password = "Mật khẩu cần tối thiểu 10 ký tự.";
      if (password.length > 128) errors.password = "Mật khẩu không được vượt quá 128 ký tự.";
      if (displayName.trim().length > 100) errors.display_name = "Tên hiển thị tối đa 100 ký tự.";
      if (!confirmation) errors.confirmation = "Nhập lại mật khẩu.";
      else if (confirmation !== password) errors.confirmation = "Mật khẩu nhập lại chưa khớp.";
    }
    return errors;
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFieldErrors({});
    setErrorMessage(null);
    setSuccessMessage(null);
    onClearNotice?.();
    const errors = validate();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      focusFirstInvalid();
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "register") {
        await registerUser({
          email: email.trim(),
          password,
          ...(displayName.trim() ? { display_name: displayName.trim() } : {}),
        });
        setMode("login");
        setPassword("");
        setConfirmation("");
        setSuccessMessage("Tạo tài khoản thành công. Đăng nhập để tiếp tục.");
      } else {
        const session = await loginUser({ email: email.trim(), password });
        setPassword("");
        onSignedIn(session);
      }
    } catch (error) {
      const serverFieldErrors = fieldErrorsFrom(error);
      setFieldErrors(serverFieldErrors);
      if (Object.keys(serverFieldErrors).length > 0) focusFirstInvalid();
      if (error instanceof ApiError && error.code === "too_many_attempts") {
        const seconds = error.retryAfterSeconds;
        setErrorMessage(
          seconds
            ? `Đăng nhập sai quá nhiều lần. Thử lại sau ${Math.ceil(seconds / 60)} phút.`
            : error.message,
        );
      } else if (error instanceof ApiError && error.code === "email_already_registered") {
        setErrorMessage("Email này đã được đăng ký. Hãy đăng nhập hoặc dùng email khác.");
      } else {
        setErrorMessage(messageWithRequestId(error, "Chưa thể hoàn tất. Vui lòng thử lại."));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="v2-login">
      <section className="v2-login-aside" aria-label="Giới thiệu">
        <div className="v2-login-brand">
          <span className="v2-brand-mark" aria-hidden="true">IP</span>
          <div className="v2-brand-text">
            <strong>IPRM</strong>
            <small>Không gian đầu tư</small>
          </div>
        </div>
        <p className="v2-login-eyebrow">INTELLIGENT PORTFOLIO</p>
        <h1>Rõ ràng trong từng quyết định đầu tư.</h1>
        <p className="v2-login-copy">
          Tổ chức danh mục và hồ sơ rủi ro của bạn trong một không gian riêng tư.
        </p>
      </section>

      <section className="v2-login-panel">
        <div className="v2-login-card">
          <p className="v2-login-eyebrow v2-muted">KHÔNG GIAN CỦA BẠN</p>
          <h2>{mode === "login" ? "Chào mừng trở lại" : "Tạo tài khoản"}</h2>
          <p className="v2-muted">
            {mode === "login"
              ? "Đăng nhập để tiếp tục quản lý danh mục của bạn."
              : "Bắt đầu với email và mật khẩu của bạn."}
          </p>

          {notice ? (
            <div className="v2-notice v2-notice-warn" role="status">{notice}</div>
          ) : null}
          {successMessage ? (
            <div className="v2-notice v2-notice-ok" role="status">{successMessage}</div>
          ) : null}
          {errorMessage ? (
            <div className="v2-notice v2-notice-err" role="alert">{errorMessage}</div>
          ) : null}

          <form className="v2-login-form" onSubmit={submit} noValidate>
            <label className="v2-field" htmlFor="v2-auth-email">
              <span>Email</span>
              <input
                id="v2-auth-email"
                className="v2-input"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.currentTarget.value)}
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={fieldErrors.email ? "v2-auth-email-error" : undefined}
              />
              {fieldErrors.email ? (
                <small className="v2-field-error" id="v2-auth-email-error">{fieldErrors.email}</small>
              ) : null}
            </label>

            {mode === "register" ? (
              <label className="v2-field" htmlFor="v2-auth-display-name">
                <span>Tên hiển thị <span className="v2-muted">· không bắt buộc</span></span>
                <input
                  id="v2-auth-display-name"
                  className="v2-input"
                  type="text"
                  autoComplete="name"
                  maxLength={100}
                  value={displayName}
                  onChange={(event) => setDisplayName(event.currentTarget.value)}
                  aria-invalid={Boolean(fieldErrors.display_name)}
                  aria-describedby={fieldErrors.display_name ? "v2-auth-display-name-error" : undefined}
                />
                {fieldErrors.display_name ? (
                  <small className="v2-field-error" id="v2-auth-display-name-error">
                    {fieldErrors.display_name}
                  </small>
                ) : null}
              </label>
            ) : null}

            <label className="v2-field" htmlFor="v2-auth-password">
              <span>Mật khẩu</span>
              <input
                id="v2-auth-password"
                className="v2-input"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(event) => setPassword(event.currentTarget.value)}
                aria-invalid={Boolean(fieldErrors.password)}
                aria-describedby={
                  fieldErrors.password ? "v2-auth-password-error" : mode === "register" ? "v2-auth-password-hint" : undefined
                }
              />
              {mode === "register" ? (
                <small className="v2-field-help" id="v2-auth-password-hint">Từ 10 đến 128 ký tự.</small>
              ) : null}
              {fieldErrors.password ? (
                <small className="v2-field-error" id="v2-auth-password-error">{fieldErrors.password}</small>
              ) : null}
            </label>

            {mode === "register" ? (
              <label className="v2-field" htmlFor="v2-auth-confirmation">
                <span>Xác nhận mật khẩu</span>
                <input
                  id="v2-auth-confirmation"
                  className="v2-input"
                  type="password"
                  autoComplete="new-password"
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.currentTarget.value)}
                  aria-invalid={Boolean(fieldErrors.confirmation)}
                  aria-describedby={fieldErrors.confirmation ? "v2-auth-confirmation-error" : undefined}
                />
                {fieldErrors.confirmation ? (
                  <small className="v2-field-error" id="v2-auth-confirmation-error">
                    {fieldErrors.confirmation}
                  </small>
                ) : null}
              </label>
            ) : null}

            <button className="v2-button v2-login-submit" type="submit" disabled={submitting}>
              {submitting
                ? mode === "login" ? "Đang đăng nhập…" : "Đang tạo tài khoản…"
                : mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
            </button>
          </form>

          {mode === "login" && googleEnabled ? (
            <a className="v2-button v2-login-submit" href="/api/v1/auth/google/start">Đăng nhập với Google</a>
          ) : null}
          <p className="v2-login-switch">
            {mode === "login" ? "Chưa có tài khoản?" : "Đã có tài khoản?"}{" "}
            <button
              className="v2-link-button"
              type="button"
              onClick={() => changeMode(mode === "login" ? "register" : "login")}
            >
              {mode === "login" ? "Đăng ký" : "Đăng nhập"}
            </button>
          </p>
          <p className="v2-login-footnote">Phiên đăng nhập được lưu bằng cookie HttpOnly.</p>
        </div>
      </section>
    </main>
  );
}
