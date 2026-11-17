import { FormEvent, useState } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { loginUser, registerUser } from "../../api/resources";
import type { AuthSession } from "../../api/types";
import { focusFirstInvalid } from "../shared/forms";

type Mode = "login" | "register";
type FieldErrors = Record<string, string>;

interface AuthPageProps {
  notice: string | null;
  onAuthenticated: (session: AuthSession) => void;
  onClearNotice: () => void;
}

function validateEmail(email: string): string | undefined {
  if (!email.trim()) return "Nhập địa chỉ email.";
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
    return "Email không đúng định dạng.";
  }
  return undefined;
}

export function AuthPage({ notice, onAuthenticated, onClearNotice }: AuthPageProps) {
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
    onClearNotice();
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
    onClearNotice();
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
        onAuthenticated(session);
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
    <main className="auth-layout">
      <section className="auth-aside" aria-label="Giới thiệu">
        <div className="brand-mark" aria-hidden="true">IP</div>
        <p className="eyebrow">INTELLIGENT PORTFOLIO</p>
        <h1>Rõ ràng trong từng quyết định đầu tư.</h1>
        <p className="auth-aside-copy">
          Tổ chức danh mục và hồ sơ rủi ro của bạn trong một không gian riêng tư.
        </p>
        <div className="aside-orbit aside-orbit-one" aria-hidden="true" />
        <div className="aside-orbit aside-orbit-two" aria-hidden="true" />
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <p className="eyebrow muted">KHÔNG GIAN CỦA BẠN</p>
          <h2>{mode === "login" ? "Chào mừng trở lại" : "Tạo tài khoản"}</h2>
          <p className="muted auth-intro">
            {mode === "login"
              ? "Đăng nhập để tiếp tục quản lý danh mục của bạn."
              : "Bắt đầu với email và mật khẩu của bạn."}
          </p>

          {notice && <div className="notice notice-warning" role="status">{notice}</div>}
          {successMessage && <div className="notice notice-success" role="status">{successMessage}</div>}
          {errorMessage && <div className="notice notice-error" role="alert">{errorMessage}</div>}

          <form className="form-stack" onSubmit={submit} noValidate>
            <label className="field" htmlFor="auth-email">
              <span>Email</span>
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={fieldErrors.email ? "auth-email-error" : undefined}
              />
              {fieldErrors.email && <span className="field-error" id="auth-email-error">{fieldErrors.email}</span>}
            </label>

            {mode === "register" && (
              <label className="field" htmlFor="auth-display-name">
                <span>Tên hiển thị <span className="optional">· không bắt buộc</span></span>
                <input
                  id="auth-display-name"
                  type="text"
                  autoComplete="name"
                  maxLength={100}
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  aria-invalid={Boolean(fieldErrors.display_name)}
                  aria-describedby={fieldErrors.display_name ? "auth-display-name-error" : undefined}
                />
                {fieldErrors.display_name && <span className="field-error" id="auth-display-name-error">{fieldErrors.display_name}</span>}
              </label>
            )}

            <label className="field" htmlFor="auth-password">
              <span>Mật khẩu</span>
              <input
                id="auth-password"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                aria-invalid={Boolean(fieldErrors.password)}
                aria-describedby={fieldErrors.password ? "auth-password-error" : "auth-password-hint"}
              />
              {mode === "register" && <span className="field-hint" id="auth-password-hint">Từ 10 đến 128 ký tự.</span>}
              {fieldErrors.password && <span className="field-error" id="auth-password-error">{fieldErrors.password}</span>}
            </label>

            {mode === "register" && (
              <label className="field" htmlFor="auth-confirmation">
                <span>Xác nhận mật khẩu</span>
                <input
                  id="auth-confirmation"
                  type="password"
                  autoComplete="new-password"
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)}
                  aria-invalid={Boolean(fieldErrors.confirmation)}
                  aria-describedby={fieldErrors.confirmation ? "auth-confirmation-error" : undefined}
                />
                {fieldErrors.confirmation && <span className="field-error" id="auth-confirmation-error">{fieldErrors.confirmation}</span>}
              </label>
            )}

            <button className="button button-primary button-wide" type="submit" disabled={submitting}>
              {submitting
                ? mode === "login" ? "Đang đăng nhập…" : "Đang tạo tài khoản…"
                : mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
            </button>
          </form>

          <p className="auth-switch">
            {mode === "login" ? "Chưa có tài khoản?" : "Đã có tài khoản?"}{" "}
            <button className="text-button" type="button" onClick={() => changeMode(mode === "login" ? "register" : "login")}>
              {mode === "login" ? "Đăng ký" : "Đăng nhập"}
            </button>
          </p>
          <p className="auth-footnote">Phiên đăng nhập được lưu bằng cookie HttpOnly.</p>
        </div>
      </section>
    </main>
  );
}
