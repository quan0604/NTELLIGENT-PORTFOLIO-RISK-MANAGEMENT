import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { resetPassword } from "../../api/resources";
import { Icon } from "../design/icons";
import { drawAuthChart } from "./authChart";

export type ResetPasswordStatus = "form" | "success" | "error";

const INVALID_TOKEN_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.";

export function validateNewPasswordForm(password: string, confirmation: string): string | null {
  if (password.length < 10) return "Mật khẩu mới cần tối thiểu 10 ký tự.";
  if (password.length > 128) return "Mật khẩu mới tối đa 128 ký tự.";
  if (password !== confirmation) return "Mật khẩu nhập lại chưa khớp.";
  return null;
}

export interface ResetPasswordPageProps {
  token: string | null;
  onGoToLogin: () => void;
  onRequestNewLink?: () => void;
  onPasswordReset?: () => void;
  initialStatus?: ResetPasswordStatus;
  initialError?: string | null;
}

export function ResetPasswordPage({
  token,
  onGoToLogin,
  onRequestNewLink,
  onPasswordReset,
  initialStatus,
  initialError = null,
}: ResetPasswordPageProps) {
  const trimmedToken = token?.trim() ?? "";
  const resolvedInitialStatus: ResetPasswordStatus =
    initialStatus ?? (trimmedToken ? "form" : "error");
  const resolvedInitialError = initialError ?? (trimmedToken ? null : INVALID_TOKEN_MESSAGE);

  const [status, setStatus] = useState<ResetPasswordStatus>(resolvedInitialStatus);
  const [errorMessage, setErrorMessage] = useState<string | null>(resolvedInitialError);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    return drawAuthChart(canvas);
  }, []);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    const validationError = validateNewPasswordForm(password, confirmation);
    if (validationError) {
      setFormError(validationError);
      return;
    }
    setSubmitting(true);
    setFormError(null);
    try {
      await resetPassword(trimmedToken, password);
      setPassword("");
      setConfirmation("");
      onPasswordReset?.();
      setStatus("success");
    } catch (error) {
      if (error instanceof ApiError && error.code === "invalid_or_expired_token") {
        setStatus("error");
        setErrorMessage(error.message || INVALID_TOKEN_MESSAGE);
      } else {
        setFormError(
          error instanceof ApiError && error.details[0]?.message
            ? error.details[0].message
            : messageWithRequestId(error, "Chưa thể đặt lại mật khẩu. Vui lòng thử lại."),
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-wrap">
      <section className="auth-art" aria-label="Giới thiệu">
        <div style={{ display: "flex", alignItems: "center", gap: 10, position: "relative", zIndex: 1 }}>
          <div className="logo" style={{ margin: 0 }}>IP</div>
          <b style={{ fontSize: 16 }}>IPRM</b>
        </div>
        <h2 style={{ fontSize: 40, lineHeight: 1.1, margin: "72px 0 12px", maxWidth: 520, position: "relative", zIndex: 1, letterSpacing: "-0.02em" }}>
          Đặt lại mật khẩu
        </h2>
        <p className="tx2" style={{ maxWidth: 460, margin: 0, position: "relative", zIndex: 1 }}>
          Chọn mật khẩu mới tối thiểu 10 ký tự để bảo vệ tài khoản và khôi phục quyền truy cập IPRM.
        </p>
        <canvas ref={canvasRef} id="authChart" aria-hidden="true" />
      </section>

      <section className="auth-form">
        <div className="auth-card" aria-live="polite">
          <div>
            <h1 style={{ fontSize: 24, margin: "0 0 4px" }}>Đặt lại mật khẩu</h1>
            {status === "form" ? (
              <p className="mut" style={{ margin: 0 }}>
                Nhập mật khẩu mới cho tài khoản của bạn.
              </p>
            ) : status === "success" ? (
              <p className="mut" style={{ margin: 0 }}>
                Đặt lại mật khẩu thành công. Bạn có thể đăng nhập bằng mật khẩu mới ngay bây giờ.
              </p>
            ) : (
              <p className="err-text" style={{ margin: "6px 0 0" }}>
                <Icon name="alert" size={14} /> {errorMessage ?? INVALID_TOKEN_MESSAGE}
              </p>
            )}
          </div>

          {status === "form" ? (
            <form onSubmit={handleSubmit} style={{ display: "grid", gap: 12 }}>
              <div className="field">
                <label htmlFor="resetPasswordInput">Mật khẩu mới</label>
                <input
                  className="input"
                  id="resetPasswordInput"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Tối thiểu 10 ký tự"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="resetPasswordConfirmInput">Nhập lại mật khẩu mới</label>
                <input
                  className="input"
                  id="resetPasswordConfirmInput"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Nhập lại mật khẩu mới"
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)}
                />
              </div>
              {formError ? (
                <p className="err-text" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {formError}
                </p>
              ) : null}
              <button
                type="submit"
                className="btn primary"
                disabled={submitting}
                style={{ height: 42, justifyContent: "center" }}
              >
                {submitting ? "Đang cập nhật..." : "Đặt lại mật khẩu"}
              </button>
              <button
                type="button"
                className="btn"
                style={{ height: 40, justifyContent: "center" }}
                onClick={onGoToLogin}
              >
                Quay lại đăng nhập
              </button>
            </form>
          ) : null}

          {status === "success" ? (
            <button
              type="button"
              className="btn primary"
              style={{ height: 42, justifyContent: "center" }}
              onClick={onGoToLogin}
            >
              Đăng nhập
            </button>
          ) : null}

          {status === "error" ? (
            <div style={{ display: "grid", gap: 10 }}>
              <button
                type="button"
                className="btn primary"
                style={{ height: 42, justifyContent: "center" }}
                onClick={() => (onRequestNewLink ? onRequestNewLink() : onGoToLogin())}
              >
                Yêu cầu liên kết mới
              </button>
              <button
                type="button"
                className="btn"
                style={{ height: 40, justifyContent: "center" }}
                onClick={onGoToLogin}
              >
                Quay lại đăng nhập
              </button>
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
}
