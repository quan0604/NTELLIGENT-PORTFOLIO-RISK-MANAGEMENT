import { useEffect, useRef, useState, type FormEvent } from "react";
import { apiRequest, ApiError, messageWithRequestId } from "../../api/client";
import { loginUser, registerUser, requestPasswordReset, resendVerification } from "../../api/resources";
import type { AuthSession } from "../../api/types";
import { GoogleMark, Icon } from "../design/icons";
import { drawAuthChart } from "./authChart";
import { googleLoginErrorMessage } from "./google-messages";

type Mode = "login" | "register" | "forgot" | "reset";

export const FORGOT_PASSWORD_NOTICE = "Liên hệ quản trị viên để đặt lại mật khẩu.";

export function readResetTokenFromHash(hash: string): { token: string | null; cleanedHash: string | null } {
  const [path, query = ""] = hash.startsWith("#") ? hash.slice(1).split("?", 2) : [""];
  if (path !== "/dang-nhap" && path !== "/dang-nhap/") return { token: null, cleanedHash: null };

  const params = new URLSearchParams(query);
  const values = params.getAll("reset_token");
  if (values.length === 0) return { token: null, cleanedHash: null };

  const raw = values.length === 1 ? values[0].trim() : "";
  params.delete("reset_token");
  const rest = params.toString();
  return { token: raw || null, cleanedHash: `#${path}${rest ? `?${rest}` : ""}` };
}

const GOOGLE_ERROR_MESSAGES = new Map<string, string>([
  ["cancelled", "Bạn đã hủy đăng nhập Google. Bạn có thể thử lại hoặc đăng nhập bằng email."],
  ["email_conflict", "Google không thể xác nhận phiên đăng nhập này. Hãy dùng phương thức đăng nhập đã đăng ký hoặc liên hệ quản trị viên."],
  ["provider_error", "Google không thể hoàn tất đăng nhập. Hãy thử lại sau."],
  ["login_failed", "Không thể xác minh luồng đăng nhập Google. Hãy bắt đầu lại từ nút Google."],
]);
const UNKNOWN_GOOGLE_ERROR = "Không thể hoàn tất đăng nhập Google. Hãy thử lại.";

export function readGoogleErrorFromHash(hash: string): { message: string | null; cleanedHash: string | null } {
  const [path, query = ""] = hash.startsWith("#") ? hash.slice(1).split("?", 2) : [""];
  if (path !== "/dang-nhap" && path !== "/dang-nhap/") return { message: null, cleanedHash: null };

  const params = new URLSearchParams(query);
  const values = params.getAll("google_error");
  if (values.length === 0) return { message: null, cleanedHash: null };

  const message = values.length === 1
    ? GOOGLE_ERROR_MESSAGES.get(values[0]) ?? UNKNOWN_GOOGLE_ERROR
    : UNKNOWN_GOOGLE_ERROR;
  params.delete("google_error");
  const rest = params.toString();
  return { message, cleanedHash: `#${path}${rest ? `?${rest}` : ""}` };
}

export function consumeGoogleErrorHash(
  hash: string,
  lastConsumedHash: string | null,
): { message: string | null | undefined; cleanedHash: string | null; lastConsumedHash: string | null } {
  const result = readGoogleErrorFromHash(hash);
  if (result.message !== null) {
    return { ...result, lastConsumedHash: result.cleanedHash };
  }
  if (hash === lastConsumedHash) {
    return { message: undefined, cleanedHash: null, lastConsumedHash };
  }
  return { message: null, cleanedHash: null, lastConsumedHash: null };
}

const GUEST_TICKER_SYMBOLS = ["BTCUSDT", "ETHUSDT", "XAUUSD", "EURUSD", "SPX"] as const;

export interface LoginValidationError {
  message: string;
  focusField: "email" | "password";
}

export function validateLoginForm(email: string, password: string): LoginValidationError | null {
  const trimmedEmail = email.trim();
  if (!trimmedEmail || !password) {
    return {
      message: "Nhập email và mật khẩu để đăng nhập.",
      focusField: trimmedEmail ? "password" : "email",
    };
  }
  return null;
}

export interface LoginPageProps {
  onSignedIn: (session: AuthSession) => void;
  notice?: string | null;
  onClearNotice?: () => void;
  initialGoogleEnabled?: boolean;
  initialMode?: Mode;
  initialPendingVerificationEmail?: string | null;
  initialError?: string | null;
  initialShowResendForLogin?: boolean;
  googleError?: string | null;
  onClearGoogleError?: () => void;
}

export function LoginPage({
  onSignedIn,
  notice = null,
  onClearNotice,
  initialGoogleEnabled = false,
  initialMode = "login",
  initialPendingVerificationEmail = null,
  initialError = null,
  initialShowResendForLogin = false,
  googleError = null,
  onClearGoogleError,
}: LoginPageProps) {
  const [googleEnabled, setGoogleEnabled] = useState(initialGoogleEnabled);
  const [mode, setMode] = useState<Mode>(initialMode);
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [resetToken, setResetToken] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [googleErrorMessage, setGoogleErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [googleStarting, setGoogleStarting] = useState(false);
  const [googleRetryUsed, setGoogleRetryUsed] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmationRef = useRef<HTMLInputElement>(null);
  const googleStartRequestedRef = useRef(false);
  const googleRetryUsedRef = useRef(false);
  const lastConsumedGoogleErrorHashRef = useRef<string | null>(null);

  useEffect(() => {
    const consume = () => {
      const result = consumeGoogleErrorHash(window.location.hash, lastConsumedGoogleErrorHashRef.current);
      if (result.message !== undefined) setGoogleErrorMessage(result.message);
      lastConsumedGoogleErrorHashRef.current = result.lastConsumedHash;
      if (result.cleanedHash && result.cleanedHash !== window.location.hash) {
        window.history.replaceState(
          window.history.state,
          "",
          `${window.location.pathname}${window.location.search}${result.cleanedHash}`,
        );
      }
      const resetResult = readResetTokenFromHash(window.location.hash);
      if (resetResult.token) {
        setResetToken(resetResult.token);
        setMode("reset");
        setPassword("");
        setConfirmation("");
        setErrorMessage(null);
        setInfoMessage(null);
      }
      if (resetResult.cleanedHash && resetResult.cleanedHash !== window.location.hash) {
        window.history.replaceState(
          window.history.state,
          "",
          `${window.location.pathname}${window.location.search}${resetResult.cleanedHash}`,
        );
      }
    };
    const resetGoogleStart = () => {
      googleStartRequestedRef.current = false;
      googleRetryUsedRef.current = false;
      setGoogleStarting(false);
      setGoogleRetryUsed(false);
    };
    consume();
    window.addEventListener("hashchange", consume);
    window.addEventListener("pageshow", resetGoogleStart);
    return () => {
      window.removeEventListener("hashchange", consume);
      window.removeEventListener("pageshow", resetGoogleStart);
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ google?: boolean }>("/auth/providers", { signal: controller.signal })
      .then((providers) => {
        if (!controller.signal.aborted) setGoogleEnabled(providers.google === true);
      })
      .catch(() => {
        if (!controller.signal.aborted) setGoogleEnabled(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    return drawAuthChart(canvas);
  }, []);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setInterval(() => {
      setResendCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [resendCooldown]);

  useEffect(() => {
    if (forgotCooldown <= 0) return;
    const timer = window.setInterval(() => {
      setForgotCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [forgotCooldown]);

  const handleResend = async (targetEmail: string) => {
    const trimmed = targetEmail.trim();
    if (!trimmed || resending || resendCooldown > 0) return;
    setResending(true);
    setErrorMessage(null);
    setInfoMessage(null);
    try {
      const response = await resendVerification(trimmed);
      setInfoMessage(response.message);
      setResendCooldown(RESEND_COOLDOWN_SECONDS);
    } catch (error) {
      setErrorMessage(messageWithRequestId(error, "Chưa thể gửi lại email xác thực. Vui lòng thử lại."));
    } finally {
      setResending(false);
    }
  };

  const switchMode = (nextMode: Mode) => {
    setMode(nextMode);
    setPassword("");
    setConfirmation("");
    setErrorMessage(null);
    setInfoMessage(null);
    setGoogleErrorMessage(null);
    onClearNotice?.();
    onClearGoogleError?.();
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    setErrorMessage(null);
    setInfoMessage(null);
    setGoogleErrorMessage(null);
    onClearNotice?.();
    onClearGoogleError?.();

    if (mode === "login") {
      const validation = validateLoginForm(email, password);
      if (validation) {
        setErrorMessage(validation.message);
        (validation.focusField === "email" ? emailRef.current : passwordRef.current)?.focus();
        return;
      }
    } else if (mode === "forgot") {
      if (!email.trim()) {
        setErrorMessage("Nhập email để nhận liên kết đặt lại mật khẩu.");
        emailRef.current?.focus();
        return;
      }
    } else if (mode === "reset") {
      if (!resetToken) {
        setErrorMessage("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.");
        return;
      }
      if (!password || password.length < 10) {
        setErrorMessage("Mật khẩu cần tối thiểu 10 ký tự.");
        passwordRef.current?.focus();
        return;
      }
      if (confirmation !== password) {
        setErrorMessage("Mật khẩu nhập lại chưa khớp.");
        confirmationRef.current?.focus();
        return;
      }
    } else {
      const trimmedEmail = email.trim();
      if (!trimmedEmail) {
        setErrorMessage("Nhập email để đăng ký.");
        emailRef.current?.focus();
        return;
      }
      if (!password || password.length < 10) {
        setErrorMessage("Mật khẩu cần tối thiểu 10 ký tự.");
        passwordRef.current?.focus();
        return;
      }
      if (confirmation !== password) {
        setErrorMessage("Mật khẩu nhập lại chưa khớp.");
        confirmationRef.current?.focus();
        return;
      }
    }

    setSubmitting(true);
    try {
      if (mode === "forgot") {
        const response = await requestPasswordReset(email.trim());
        setInfoMessage(response.message);
        setForgotCooldown(RESEND_COOLDOWN_SECONDS);
      } else if (mode === "register") {
        const trimmedEmail = email.trim();
        const registered = await registerUser({
          email: trimmedEmail,
          password,
          ...(displayName.trim() ? { display_name: displayName.trim() } : {}),
        });
        setPassword("");
        setConfirmation("");
        setInfoMessage("Tạo tài khoản thành công. Đăng nhập để tiếp tục.");
      } else if (mode === "forgot") {
        const res = await apiRequest<{ message: string }>("/auth/password-reset/request", {
          method: "POST",
          body: { email: email.trim() },
        });
        setInfoMessage(res.message);
      } else if (mode === "reset") {
        const res = await apiRequest<{ message: string }>("/auth/password-reset/confirm", {
          method: "POST",
          body: { token: resetToken, password },
        });
        setResetToken(null);
        setPassword("");
        setConfirmation("");
        setMode("login");
        setInfoMessage(res.message);
      } else {
        const session = await loginUser({ email: email.trim(), password });
        setPassword("");
        onSignedIn(session);
      }
    } catch (error) {
      if (mode === "forgot") {
        setErrorMessage(
          messageWithRequestId(error, "Chưa thể gửi yêu cầu đặt lại mật khẩu. Vui lòng thử lại."),
        );
      } else if (error instanceof ApiError && error.code === "too_many_attempts") {
        const seconds = error.retryAfterSeconds;
        setErrorMessage(
          seconds
            ? `Đăng nhập sai quá nhiều lần. Thử lại sau ${Math.ceil(seconds / 60)} phút.`
            : error.message,
        );
      } else if (error instanceof ApiError && error.code === "email_already_registered") {
        setErrorMessage("Email này đã được đăng ký. Hãy đăng nhập hoặc dùng email khác.");
      } else if (error instanceof ApiError && error.code === "email_not_verified") {
        setShowResendForLogin(true);
        setErrorMessage(error.message || "Email chưa được xác thực. Vui lòng kiểm tra hộp thư hoặc yêu cầu gửi lại email xác thực.");
      } else {
        setErrorMessage(messageWithRequestId(error, "Chưa thể hoàn tất. Vui lòng thử lại."));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const startGoogleLogin = (isRetry = false) => {
    if (googleStartRequestedRef.current) return;
    if (!isRetry) {
      googleRetryUsedRef.current = false;
      setGoogleRetryUsed(false);
    }
    googleStartRequestedRef.current = true;
    setGoogleStarting(true);
    try {
      window.location.assign("/api/v1/auth/google/start?ui=v3");
    } catch {
      googleStartRequestedRef.current = false;
      setGoogleStarting(false);
      setErrorMessage("Không thể bắt đầu đăng nhập Google. Hãy thử lại.");
    }
  };

  const retryGoogleLogin = () => {
    if (!googleStartRequestedRef.current || googleRetryUsedRef.current) return;
    googleRetryUsedRef.current = true;
    setGoogleRetryUsed(true);
    googleStartRequestedRef.current = false;
    setGoogleStarting(false);
    startGoogleLogin(true);
  };

  const feedbackText = errorMessage ?? googleErrorMessage ?? notice;

  return (
    <div className="auth-wrap">
      <section className="auth-art" aria-label="Giới thiệu">
        <div style={{ display: "flex", alignItems: "center", gap: 10, position: "relative", zIndex: 1 }}>
          <div className="logo" style={{ margin: 0 }}>IP</div>
          <b style={{ fontSize: 16 }}>IPRM</b>
        </div>
        <h2 style={{ fontSize: 40, lineHeight: 1.1, margin: "72px 0 12px", maxWidth: 520, position: "relative", zIndex: 1, letterSpacing: "-0.02em" }}>
          Theo dõi giá, danh mục và rủi ro trên một màn hình
        </h2>
        <p className="tx2" style={{ maxWidth: 460, margin: 0, position: "relative", zIndex: 1 }}>
          Nến vàng và crypto cập nhật trực tiếp, cảnh báo giá gửi về email, phân tích rủi ro cho danh mục của bạn.
        </p>
        <canvas ref={canvasRef} id="authChart" aria-hidden="true" />
        <div className="ticker">
          {GUEST_TICKER_SYMBOLS.map((symbol) => (
            <span key={symbol}>
              <b>{symbol}</b>
            </span>
          ))}
        </div>
      </section>

      <section className="auth-form">
        {pendingVerificationEmail ? (
          <div className="auth-card" aria-live="polite">
            <div>
              <h1 style={{ fontSize: 24, margin: "0 0 4px" }}>Kiểm tra email của bạn</h1>
              <p className="mut" style={{ margin: 0 }}>
                Đã gửi liên kết xác thực tới <b>{pendingVerificationEmail}</b>. Vui lòng kiểm tra hộp thư (kể cả thư rác).
              </p>
            </div>
            {errorMessage ? (
              <p className="err-text" style={{ margin: 0 }}>
                <Icon name="alert" size={14} /> {errorMessage}
              </p>
            ) : null}
            {infoMessage ? (
              <p className="hint" style={{ margin: 0, color: "var(--acc)" }}>
                {infoMessage}
              </p>
            ) : null}
            <button
              type="button"
              className="btn primary"
              disabled={resending || resendCooldown > 0}
              style={{ height: 42, justifyContent: "center" }}
              onClick={() => void handleResend(pendingVerificationEmail)}
            >
              {resending
                ? "Đang gửi..."
                : resendCooldown > 0
                  ? `Gửi lại email (${resendCooldown}s)`
                  : "Gửi lại email"}
            </button>
            <button
              type="button"
              className="btn"
              style={{ height: 40, justifyContent: "center" }}
              onClick={() => switchMode("login")}
            >
              Quay lại đăng nhập
            </button>
          </div>
        ) : (
        <form className="auth-card" id="loginForm" noValidate onSubmit={handleSubmit}>
          <div>
            <h1 style={{ fontSize: 24, margin: "0 0 4px" }}>
              {mode === "login" ? "Đăng nhập" : mode === "register" ? "Đăng ký" : mode === "forgot" ? "Quên mật khẩu" : "Đặt lại mật khẩu"}
            </h1>
            <p className="mut" style={{ margin: 0 }}>
              {mode === "login"
                ? "Chào mừng trở lại. Dữ liệu của bạn được giữ nguyên từ v2."
                : mode === "register"
                  ? (googleEnabled
                    ? "Tạo tài khoản mới để theo dõi danh mục và cảnh báo giá. Nút Google dùng cho cả tài khoản hiện có và đăng nhập lần đầu."
                    : "Tạo tài khoản mới để theo dõi danh mục và cảnh báo giá.")
                  : mode === "forgot"
                    ? "Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu."
                    : "Nhập mật khẩu mới cho tài khoản của bạn."}
            </p>
          </div>

          {googleEnabled && (mode === "login" || mode === "register") ? (
            <>
              <button
                type="button"
                className="gbtn"
                id="gLogin"
                onClick={() => startGoogleLogin()}
                disabled={googleStarting}
                aria-busy={googleStarting}
              >
                <GoogleMark />
                {googleStarting ? "Đang kết nối với Google..." : "Tiếp tục với Google"}
              </button>
              {googleStarting ? (
                <button
                  type="button"
                  id="gLoginRetry"
                  onClick={retryGoogleLogin}
                  disabled={googleRetryUsed}
                  aria-live="polite"
                  style={{ border: 0, background: "transparent", color: "var(--accent)", cursor: googleRetryUsed ? "default" : "pointer", padding: 4, textDecoration: "underline" }}
                >
                  {googleRetryUsed ? "Đã thử lại. Nếu chưa chuyển hướng, tải lại trang để bắt đầu lần khác." : "Không được chuyển hướng? Thử lại"}
                </button>
              ) : null}
              <div className="or">hoặc dùng email</div>
            </>
          ) : null}

          {mode !== "reset" ? (
            <div className="field">
              <label htmlFor="em">Email</label>
              <input
                ref={emailRef}
                className="input"
                id="em"
                type="email"
                autoComplete="email"
                placeholder="ban@vidu.vn"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </div>
          ) : null}

          {mode === "register" ? (
            <div className="field">
              <label htmlFor="dn">Tên hiển thị (tùy chọn)</label>
              <input
                className="input"
                id="dn"
                type="text"
                autoComplete="name"
                placeholder="Lan Anh"
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
              />
            </div>
          ) : null}

          {mode !== "forgot" ? (
            <div className="field">
              <div style={{ display: "flex" }}>
                <label htmlFor="pw">{mode === "reset" ? "Mật khẩu mới" : "Mật khẩu"}</label>
                {mode === "login" ? (
                  <a
                    href="#"
                    className="hint"
                    style={{ marginLeft: "auto", color: "var(--acc)" }}
                    onClick={(event) => {
                      event.preventDefault();
                      switchMode("forgot");
                    }}
                  >
                    Quên mật khẩu
                  </a>
                ) : null}
                {showResendForLogin ? (
                  <button
                    type="button"
                    className="btn"
                    disabled={resending || resendCooldown > 0}
                    style={{ marginTop: 8, height: 34, justifyContent: "center", width: "100%" }}
                    onClick={() => void handleResend(email)}
                  >
                    {resending
                      ? "Đang gửi..."
                      : resendCooldown > 0
                        ? `Gửi lại email xác thực (${resendCooldown}s)`
                        : "Gửi lại email xác thực"}
                  </button>
                ) : null}
              </div>
              <input
                ref={passwordRef}
                className="input"
                id="pw"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              {mode === "login" ? (
                <div id="loginErr" aria-live="polite">
                  {feedbackText ? (
                    <p className="err-text" style={{ margin: "6px 0 0" }}>
                      <Icon name="alert" size={14} /> {feedbackText}
                    </p>
                  ) : infoMessage ? (
                    <p className="hint" style={{ margin: "6px 0 0", color: "var(--acc)" }}>
                      {infoMessage}
                    </p>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : (
            <div id="loginErr" aria-live="polite">
              {feedbackText ? (
                <p className="err-text" style={{ margin: "6px 0 0" }}>
                  <Icon name="alert" size={14} /> {feedbackText}
                </p>
              ) : infoMessage ? (
                <p className="hint" style={{ margin: "6px 0 0", color: "var(--acc)" }}>
                  {infoMessage}
                </p>
              ) : null}
            </div>
          )}

          {mode === "register" || mode === "reset" ? (
            <div className="field">
              <label htmlFor="pw2">Nhập lại mật khẩu</label>
              <input
                ref={confirmationRef}
                className="input"
                id="pw2"
                type="password"
                autoComplete="new-password"
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
              />
              <div id="loginErr" aria-live="polite">
                {feedbackText ? (
                  <p className="err-text" style={{ margin: "6px 0 0" }}>
                    <Icon name="alert" size={14} /> {feedbackText}
                  </p>
                ) : infoMessage ? (
                  <p className="hint" style={{ margin: "6px 0 0", color: "var(--acc)" }}>
                    {infoMessage}
                  </p>
                ) : null}
              </div>
            </div>
          ) : null}

          <button className="btn primary" type="submit" disabled={submitting} style={{ height: 42, justifyContent: "center" }}>
            {submitting
              ? (mode === "login"
                ? "Đang đăng nhập..."
                : mode === "register"
                  ? "Đang đăng ký..."
                  : mode === "forgot"
                    ? "Đang gửi..."
                    : "Đang cập nhật...")
              : (mode === "login"
                ? "Đăng nhập"
                : mode === "register"
                  ? "Đăng ký"
                  : mode === "forgot"
                    ? "Gửi liên kết đặt lại"
                    : "Đặt lại mật khẩu")}
          </button>

          {mode === "forgot" ? (
            <button
              type="button"
              className="btn"
              style={{ height: 40, justifyContent: "center" }}
              onClick={() => switchMode("login")}
            >
              Quay lại đăng nhập
            </button>
          ) : (
          <p className="mut" style={{ margin: 0, fontSize: 13, textAlign: "center" }}>
            {mode === "login" ? "Chưa có tài khoản? " : mode === "register" ? "Đã có tài khoản? " : "Quay lại "}
            <a
              href="#"
              style={{ color: "var(--acc)" }}
              onClick={(event) => {
                event.preventDefault();
                if (mode === "reset") setResetToken(null);
                switchMode(mode === "login" ? "register" : "login");
              }}
            >
              {mode === "login" ? "Đăng ký" : "Đăng nhập"}
            </a>
          </p>
          )}
        </form>
        )}
      </section>
    </div>
  );
}
