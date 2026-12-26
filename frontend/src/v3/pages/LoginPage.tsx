import { useEffect, useRef, useState, type FormEvent } from "react";
import { apiRequest, ApiError, messageWithRequestId } from "../../api/client";
import type { AuthProvidersResponse, PhoneProviders } from "../../api/phoneAuth";
import { loginUser, registerUser, requestPasswordReset, resendVerification } from "../../api/resources";
import type { AuthSession } from "../../api/types";
import { GoogleMark, Icon } from "../design/icons";
import { drawAuthChart } from "./authChart";
import { googleLoginErrorMessage } from "./google-messages";
import { PhoneAuthForm } from "./PhoneAuthForm";

type Mode = "login" | "register" | "forgot";
type AuthMethod = "email" | "phone";

const RESEND_COOLDOWN_SECONDS = 60;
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
  initialPhoneProviders?: PhoneProviders;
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
  initialPhoneProviders = { phone_login: false, phone_registration: false, phone_password_reset: false },
  initialMode = "login",
  initialPendingVerificationEmail = null,
  initialError = null,
  initialShowResendForLogin = false,
  googleError = null,
  onClearGoogleError,
}: LoginPageProps) {
  const [googleEnabled, setGoogleEnabled] = useState(initialGoogleEnabled);
  const [phoneProviders, setPhoneProviders] = useState<PhoneProviders>(initialPhoneProviders);
  const [method, setMethod] = useState<AuthMethod>("email");
  const [mode, setMode] = useState<Mode>(initialMode);
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(initialError);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [pendingVerificationEmail, setPendingVerificationEmail] = useState<string | null>(
    initialPendingVerificationEmail,
  );
  const [showResendForLogin, setShowResendForLogin] = useState(initialShowResendForLogin);
  const [resending, setResending] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [forgotCooldown, setForgotCooldown] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [googleStarting, setGoogleStarting] = useState(false);
  const [googleRetryUsed, setGoogleRetryUsed] = useState(false);

  const googleStartRequestedRef = useRef(false);
  const googleRetryUsedRef = useRef(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmationRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<AuthProvidersResponse>("/auth/providers", { signal: controller.signal })
      .then((providers) => {
        if (controller.signal.aborted) return;
        setGoogleEnabled(providers.google === true);
        setPhoneProviders({
          phone_login: providers.phone_login === true,
          phone_registration: providers.phone_registration === true,
          phone_password_reset: providers.phone_password_reset === true,
        });
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setGoogleEnabled(false);
        setPhoneProviders({ phone_login: false, phone_registration: false, phone_password_reset: false });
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

  useEffect(() => {
    const resetGoogleStart = () => {
      googleStartRequestedRef.current = false;
      googleRetryUsedRef.current = false;
      setGoogleStarting(false);
      setGoogleRetryUsed(false);
    };
    window.addEventListener("pageshow", resetGoogleStart);
    return () => window.removeEventListener("pageshow", resetGoogleStart);
  }, []);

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
    if (googleRetryUsedRef.current) return;
    googleRetryUsedRef.current = true;
    setGoogleRetryUsed(true);
    googleStartRequestedRef.current = false;
    setGoogleStarting(false);
    startGoogleLogin(true);
  };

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

  const phoneAvailableForMode =
    mode === "login"
      ? phoneProviders.phone_login
      : mode === "register"
        ? phoneProviders.phone_registration
        : phoneProviders.phone_password_reset;
  const activeMethod: AuthMethod = phoneAvailableForMode ? method : "email";

  const switchMode = (nextMode: Mode) => {
    setMode(nextMode);
    setPassword("");
    setConfirmation("");
    setErrorMessage(null);
    setInfoMessage(null);
    setPendingVerificationEmail(null);
    setShowResendForLogin(false);
    onClearNotice?.();
    onClearGoogleError?.();
  };

  const handlePhoneBackToLogin = (message?: string) => {
    setMode("login");
    setMethod("email");
    setPassword("");
    setConfirmation("");
    setErrorMessage(null);
    setInfoMessage(message ?? null);
    setPendingVerificationEmail(null);
    setShowResendForLogin(false);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    setErrorMessage(null);
    setInfoMessage(null);
    setShowResendForLogin(false);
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
      if (forgotCooldown > 0) return;
      const trimmedEmail = email.trim();
      if (!trimmedEmail) {
        setErrorMessage("Nhập email để đặt lại mật khẩu.");
        emailRef.current?.focus();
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
        if (registered.verification_required) {
          setPendingVerificationEmail(trimmedEmail);
          setResendCooldown(RESEND_COOLDOWN_SECONDS);
        } else {
          setMode("login");
          setInfoMessage("Tạo tài khoản thành công. Đăng nhập để tiếp tục.");
        }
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

  const feedbackText = errorMessage ?? googleLoginErrorMessage(googleError) ?? notice;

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
        <div className="auth-card">
          <div>
            <h1 style={{ fontSize: 24, margin: "0 0 4px" }}>
              {mode === "login" ? "Đăng nhập" : mode === "forgot" ? "Quên mật khẩu" : "Đăng ký"}
            </h1>
            <p className="mut" style={{ margin: 0 }}>
              {mode === "login"
                ? "Chào mừng trở lại. Đăng nhập để theo dõi danh mục và rủi ro của bạn."
                : mode === "forgot"
                  ? activeMethod === "phone"
                    ? "Nhập số điện thoại Việt Nam đã xác minh để nhận mã SMS đặt lại mật khẩu."
                    : "Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu."
                  : activeMethod === "phone"
                    ? "Đăng ký bằng số điện thoại Việt Nam và xác minh cùng email."
                    : "Tạo tài khoản mới để theo dõi danh mục và cảnh báo giá."}
            </p>
          </div>

          {phoneAvailableForMode ? (
            <div role="tablist" aria-label="Phương thức xác thực" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
              <button
                type="button"
                role="tab"
                aria-selected={activeMethod === "email"}
                className={activeMethod === "email" ? "btn primary" : "btn"}
                style={{ height: 34, justifyContent: "center" }}
                onClick={() => setMethod("email")}
              >
                Email
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeMethod === "phone"}
                className={activeMethod === "phone" ? "btn primary" : "btn"}
                style={{ height: 34, justifyContent: "center" }}
                onClick={() => setMethod("phone")}
              >
                {mode === "forgot" ? "SMS" : "Số điện thoại"}
              </button>
            </div>
          ) : null}

          {activeMethod === "phone" ? (
            <>
              <PhoneAuthForm
                key={mode}
                mode={mode}
                onSignedIn={onSignedIn}
                onBackToLogin={handlePhoneBackToLogin}
                onForgotPassword={() => switchMode("forgot")}
              />
              {mode !== "forgot" ? (
                <p className="mut" style={{ margin: 0, fontSize: 13, textAlign: "center" }}>
                  {mode === "login" ? "Chưa có tài khoản? " : "Đã có tài khoản? "}
                  <a
                    href="#"
                    style={{ color: "var(--acc)" }}
                    onClick={(event) => {
                      event.preventDefault();
                      switchMode(mode === "login" ? "register" : "login");
                    }}
                  >
                    {mode === "login" ? "Đăng ký" : "Đăng nhập"}
                  </a>
                </p>
              ) : null}
            </>
          ) : (
        <form id="loginForm" noValidate onSubmit={handleSubmit} style={{ display: "grid", gap: 14 }}>

          {googleEnabled && mode !== "forgot" ? (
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
                  {googleRetryUsed ? "Đã thử lại." : "Không được chuyển hướng? Thử lại"}
                </button>
              ) : null}
              <div className="or">hoặc dùng email</div>
            </>
          ) : null}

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
            {mode === "forgot" ? (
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
              <label htmlFor="pw">Mật khẩu</label>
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
            ) : null}
          </div>
          ) : null}

          {mode === "register" ? (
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

          <button
            className="btn primary"
            type="submit"
            disabled={submitting || (mode === "forgot" && forgotCooldown > 0)}
            style={{ height: 42, justifyContent: "center" }}
          >
            {mode === "forgot"
              ? submitting
                ? "Đang gửi..."
                : forgotCooldown > 0
                  ? `Gửi lại sau (${forgotCooldown}s)`
                  : "Gửi liên kết đặt lại"
              : submitting
                ? (mode === "login" ? "Đang đăng nhập..." : "Đang đăng ký...")
                : (mode === "login" ? "Đăng nhập" : "Đăng ký")}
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
            {mode === "login" ? "Chưa có tài khoản? " : "Đã có tài khoản? "}
            <a
              href="#"
              style={{ color: "var(--acc)" }}
              onClick={(event) => {
                event.preventDefault();
                switchMode(mode === "login" ? "register" : "login");
              }}
            >
              {mode === "login" ? "Đăng ký" : "Đăng nhập"}
            </a>
          </p>
          )}
        </form>
          )}
        </div>
        )}
      </section>
    </div>
  );
}
