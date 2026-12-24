import { useEffect, useRef, useState, type FormEvent } from "react";
import { messageWithRequestId } from "../../api/client";
import { resendVerification, verifyEmail } from "../../api/resources";
import { Icon } from "../design/icons";
import { drawAuthChart } from "./authChart";

export type VerifyStatus = "verifying" | "success" | "error";

const MISSING_TOKEN_MESSAGE = "Liên kết xác thực không hợp lệ hoặc đã hết hạn.";
const RESEND_COOLDOWN_SECONDS = 60;

export function shouldStartVerification(
  attemptedRef: { current: string | null },
  token: string | null,
): boolean {
  const cleaned = token?.trim() ?? "";
  if (!cleaned) return false;
  return attemptedRef.current !== cleaned;
}

export interface VerifyEmailPageProps {
  token: string | null;
  onGoToLogin: () => void;
  initialStatus?: VerifyStatus;
  initialError?: string | null;
}

export function VerifyEmailPage({
  token,
  onGoToLogin,
  initialStatus,
  initialError = null,
}: VerifyEmailPageProps) {
  const trimmedToken = token?.trim() ?? "";
  const resolvedInitialStatus: VerifyStatus = initialStatus ?? (trimmedToken ? "verifying" : "error");
  const resolvedInitialError = initialError ?? (trimmedToken ? null : MISSING_TOKEN_MESSAGE);

  const [status, setStatus] = useState<VerifyStatus>(resolvedInitialStatus);
  const [errorMessage, setErrorMessage] = useState<string | null>(resolvedInitialError);
  const [email, setEmail] = useState("");
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [resendError, setResendError] = useState<string | null>(null);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const attemptedTokenRef = useRef<string | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    return drawAuthChart(canvas);
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  useEffect(() => {
    if (initialStatus !== undefined) return;
    if (!shouldStartVerification(attemptedTokenRef, trimmedToken)) {
      if (!trimmedToken) {
        setStatus("error");
        setErrorMessage(MISSING_TOKEN_MESSAGE);
      }
      return;
    }
    attemptedTokenRef.current = trimmedToken;
    setStatus("verifying");
    setErrorMessage(null);

    verifyEmail(trimmedToken)
      .then(() => {
        setStatus("success");
      })
      .catch((error) => {
        setStatus("error");
        setErrorMessage(messageWithRequestId(error, MISSING_TOKEN_MESSAGE));
      });
  }, [trimmedToken, initialStatus]);

  const handleResend = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (resending || cooldown > 0) return;
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setResendError("Nhập email để gửi lại liên kết xác thực.");
      return;
    }
    setResending(true);
    setResendError(null);
    setResendMessage(null);
    try {
      const response = await resendVerification(trimmedEmail);
      setResendMessage(response.message);
      setCooldown(RESEND_COOLDOWN_SECONDS);
    } catch (error) {
      setResendError(messageWithRequestId(error, "Chưa thể gửi lại email xác thực. Vui lòng thử lại."));
    } finally {
      setResending(false);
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
          Xác thực email tài khoản
        </h2>
        <p className="tx2" style={{ maxWidth: 460, margin: 0, position: "relative", zIndex: 1 }}>
          Bước xác nhận giúp bảo vệ tài khoản và đảm bảo bạn nhận được cảnh báo giá qua email.
        </p>
        <canvas ref={canvasRef} id="authChart" aria-hidden="true" />
      </section>

      <section className="auth-form">
        <div className="auth-card" aria-live="polite">
          <div>
            <h1 style={{ fontSize: 24, margin: "0 0 4px" }}>Xác thực email</h1>
            {status === "verifying" ? (
              <p className="mut" style={{ margin: 0 }}>Đang xác thực email...</p>
            ) : status === "success" ? (
              <p className="mut" style={{ margin: 0 }}>
                Xác thực email thành công. Bạn có thể đăng nhập để bắt đầu sử dụng IPRM.
              </p>
            ) : (
              <p className="err-text" style={{ margin: "6px 0 0" }}>
                <Icon name="alert" size={14} /> {errorMessage ?? MISSING_TOKEN_MESSAGE}
              </p>
            )}
          </div>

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
            <form onSubmit={handleResend} style={{ display: "grid", gap: 12 }}>
              <div className="field">
                <label htmlFor="verifyEmailInput">Email đã đăng ký</label>
                <input
                  className="input"
                  id="verifyEmailInput"
                  type="email"
                  autoComplete="email"
                  placeholder="ban@vidu.vn"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </div>
              {resendError ? (
                <p className="err-text" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {resendError}
                </p>
              ) : null}
              {resendMessage ? (
                <p className="hint" style={{ margin: 0, color: "var(--acc)" }}>
                  {resendMessage}
                </p>
              ) : null}
              <button
                type="submit"
                className="btn primary"
                disabled={resending || cooldown > 0}
                style={{ height: 42, justifyContent: "center" }}
              >
                {resending
                  ? "Đang gửi..."
                  : cooldown > 0
                    ? `Gửi lại email xác thực (${cooldown}s)`
                    : "Gửi lại email xác thực"}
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
        </div>
      </section>
    </div>
  );
}
