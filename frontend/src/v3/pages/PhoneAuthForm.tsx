import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import {
  confirmPhonePasswordReset,
  confirmPhoneRegistration,
  formatCooldownDuration,
  isChallengeResponseCurrent,
  loginByPhone,
  requestPhonePasswordReset,
  requestPhoneRegistration,
  shouldClearChallengeOnChange,
  validateOtpCode,
  validatePhoneInput,
} from "../../api/phoneAuth";
import type { AuthSession } from "../../api/types";
import { Icon } from "../design/icons";

const RESEND_COOLDOWN_SECONDS = 60;

export interface PhoneAuthFormProps {
  mode: "login" | "register" | "forgot";
  onSignedIn: (session: AuthSession) => void;
  onBackToLogin: (message?: string) => void;
  onForgotPassword?: () => void;
  initialPhone?: string;
  initialEmail?: string;
  initialChallengeId?: string | null;
}

export function PhoneAuthForm({
  mode,
  onSignedIn,
  onBackToLogin,
  onForgotPassword,
  initialPhone = "",
  initialEmail = "",
  initialChallengeId = null,
}: PhoneAuthFormProps) {
  const [phone, setPhone] = useState(initialPhone);
  const [email, setEmail] = useState(initialEmail);
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [challengeId, setChallengeId] = useState<string | null>(initialChallengeId);
  const [challengeTarget, setChallengeTarget] = useState<{ email: string; phone: string } | null>(
    initialChallengeId ? { email: initialEmail, phone: initialPhone } : null,
  );
  const [smsCode, setSmsCode] = useState("");
  const [emailCode, setEmailCode] = useState("");
  const [cooldownsByTarget, setCooldownsByTarget] = useState<Record<string, number>>({});
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  const liveTargetRef = useRef<{ email: string; phone: string }>({ email: initialEmail, phone: initialPhone });
  const requestSeqRef = useRef(0);
  const phoneRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const smsCodeRef = useRef<HTMLInputElement>(null);
  const emailCodeRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmationRef = useRef<HTMLInputElement>(null);

  const activeTargetKey = `${mode}:${email.trim().toLowerCase()}:${phone.trim()}`;
  const cooldown = cooldownsByTarget[activeTargetKey] ?? 0;

  useEffect(() => {
    const hasAny = Object.values(cooldownsByTarget).some((v) => v > 0);
    if (!hasAny) return;
    const timer = window.setInterval(() => {
      setCooldownsByTarget((prev) => {
        const next: Record<string, number> = {};
        for (const [k, v] of Object.entries(prev)) {
          if (v > 1) next[k] = v - 1;
        }
        return next;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldownsByTarget]);

  const setCooldownForTarget = (targetKey: string, seconds: number) => {
    setCooldownsByTarget((prev) => ({ ...prev, [targetKey]: Math.max(1, Math.ceil(seconds)) }));
  };

  const clearChallengeStateIfChanged = (nextEmail: string, nextPhone: string) => {
    liveTargetRef.current = { email: nextEmail, phone: nextPhone };
    if (!challengeId || !challengeTarget) return;
    if (shouldClearChallengeOnChange(challengeTarget, { email: nextEmail, phone: nextPhone })) {
      setChallengeId(null);
      setChallengeTarget(null);
      setSmsCode("");
      setEmailCode("");
      setErrorMessage(null);
      setInfoMessage("Thông tin liên hệ đã thay đổi. Vui lòng gửi lại mã xác minh mới.");
    }
  };

  const handlePhoneChange = (nextPhone: string) => {
    setPhone(nextPhone);
    clearChallengeStateIfChanged(email, nextPhone);
  };

  const handleEmailChange = (nextEmail: string) => {
    setEmail(nextEmail);
    clearChallengeStateIfChanged(nextEmail, phone);
  };

  const mapBackendError = (error: unknown): string => {
    if (error instanceof ApiError) {
      if (error.code === "too_many_attempts") {
        const seconds = error.retryAfterSeconds;
        return seconds
          ? `Đăng nhập sai quá nhiều lần. Thử lại sau ${Math.ceil(seconds / 60)} phút.`
          : error.message;
      }
      if (error.code === "email_already_registered") {
        return "Email này đã được đăng ký. Hãy đăng nhập hoặc quên mật khẩu qua email.";
      }
      if (error.code === "phone_already_registered") {
        return "Số điện thoại này đã được đăng ký. Hãy đăng nhập hoặc đặt lại mật khẩu.";
      }
      if (error.code === "otp_cooldown" || error.code === "otp_rate_limited") {
        if (error.retryAfterSeconds) {
          setCooldownForTarget(activeTargetKey, error.retryAfterSeconds);
        }
        return error.message || "Vui lòng chờ trước khi yêu cầu mã mới.";
      }
    }
    return messageWithRequestId(error, "Chưa thể hoàn tất yêu cầu. Vui lòng thử lại.");
  };

  const handleSendCodes = async () => {
    if (submitting || cooldown > 0) return;
    setErrorMessage(null);
    setInfoMessage(null);

    const phoneErr = validatePhoneInput(phone);
    if (phoneErr) {
      setErrorMessage(phoneErr);
      phoneRef.current?.focus();
      return;
    }

    if (mode === "register") {
      if (!email.trim()) {
        setErrorMessage("Nhập email để nhận mã xác minh email.");
        emailRef.current?.focus();
        return;
      }
    }

    const submittedTarget = { email, phone };
    const submittedKey = activeTargetKey;
    const seq = requestSeqRef.current + 1;
    requestSeqRef.current = seq;
    setSubmitting(true);
    try {
      const response =
        mode === "register"
          ? await requestPhoneRegistration({ email, phone })
          : await requestPhonePasswordReset({ phone });
      setCooldownForTarget(submittedKey, RESEND_COOLDOWN_SECONDS);
      // Discard stale response if user edited contact fields while the request was in flight.
      if (!isChallengeResponseCurrent({ seq, target: submittedTarget }, requestSeqRef.current, liveTargetRef.current)) {
        return;
      }
      setChallengeId(response.challenge_id);
      setChallengeTarget(submittedTarget);
      setSmsCode("");
      setEmailCode("");
      setInfoMessage(response.message);
    } catch (error) {
      if (!isChallengeResponseCurrent({ seq, target: submittedTarget }, requestSeqRef.current, liveTargetRef.current)) {
        return;
      }
      setErrorMessage(mapBackendError(error));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    setErrorMessage(null);
    setInfoMessage(null);

    const phoneErr = validatePhoneInput(phone);
    if (phoneErr) {
      setErrorMessage(phoneErr);
      phoneRef.current?.focus();
      return;
    }

    if (mode === "login") {
      if (!password) {
        setErrorMessage("Nhập mật khẩu để đăng nhập.");
        passwordRef.current?.focus();
        return;
      }
      setSubmitting(true);
      try {
        const session = await loginByPhone({ phone, password });
        setPassword("");
        onSignedIn(session);
      } catch (error) {
        setErrorMessage(mapBackendError(error));
      } finally {
        setSubmitting(false);
      }
      return;
    }

    // In register/forgot mode, before a challenge exists, submitting requests codes.
    if (!challengeId) {
      await handleSendCodes();
      return;
    }

    const smsErr = validateOtpCode(smsCode, "SMS");
    if (smsErr) {
      setErrorMessage(smsErr);
      smsCodeRef.current?.focus();
      return;
    }

    if (mode === "register") {
      const emailCodeErr = validateOtpCode(emailCode, "email");
      if (emailCodeErr) {
        setErrorMessage(emailCodeErr);
        emailCodeRef.current?.focus();
        return;
      }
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

    setSubmitting(true);
    try {
      if (mode === "register") {
        await confirmPhoneRegistration({
          email,
          phone,
          challenge_id: challengeId,
          sms_code: smsCode,
          email_code: emailCode,
          password,
          display_name: displayName,
        });
        setPassword("");
        setConfirmation("");
        setSmsCode("");
        setEmailCode("");
        onBackToLogin("Tạo tài khoản thành công. Đăng nhập để tiếp tục.");
      } else {
        await confirmPhonePasswordReset({
          phone,
          challenge_id: challengeId,
          sms_code: smsCode,
          new_password: password,
        });
        setPassword("");
        setConfirmation("");
        setSmsCode("");
        onBackToLogin("Đặt lại mật khẩu thành công. Đăng nhập bằng mật khẩu mới.");
      }
    } catch (error) {
      setErrorMessage(mapBackendError(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="phone-auth-fields" noValidate onSubmit={handleSubmit} style={{ display: "grid", gap: 14 }}>
      <div className="field">
        <label htmlFor="phoneInput">Số điện thoại Việt Nam</label>
        <input
          ref={phoneRef}
          className="input"
          id="phoneInput"
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          placeholder="0912345678 hoặc +84912345678"
          value={phone}
          onChange={(event) => handlePhoneChange(event.target.value)}
        />
      </div>

      {mode === "register" ? (
        <>
          <div className="field">
            <label htmlFor="phoneEmailInput">Email</label>
            <input
              ref={emailRef}
              className="input"
              id="phoneEmailInput"
              type="email"
              autoComplete="email"
              placeholder="ban@vidu.vn"
              value={email}
              onChange={(event) => handleEmailChange(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="phoneDisplayName">Tên hiển thị (tùy chọn)</label>
            <input
              className="input"
              id="phoneDisplayName"
              type="text"
              autoComplete="name"
              placeholder="Lan Anh"
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
            />
          </div>
        </>
      ) : null}

      {mode === "login" ? (
        <div className="field">
          <div style={{ display: "flex" }}>
            <label htmlFor="phonePw">Mật khẩu</label>
            {onForgotPassword ? (
              <a
                href="#"
                className="hint"
                style={{ marginLeft: "auto", color: "var(--acc)" }}
                onClick={(event) => {
                  event.preventDefault();
                  onForgotPassword();
                }}
              >
                Quên mật khẩu
              </a>
            ) : null}
          </div>
          <input
            ref={passwordRef}
            className="input"
            id="phonePw"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
      ) : null}

      {mode !== "login" && challengeId ? (
        <>
          <div className="field">
            <label htmlFor="smsCodeInput">Mã xác minh SMS</label>
            <input
              ref={smsCodeRef}
              className="input"
              id="smsCodeInput"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              placeholder="6 chữ số"
              value={smsCode}
              onChange={(event) => setSmsCode(event.target.value)}
            />
          </div>

          {mode === "register" ? (
            <div className="field">
              <label htmlFor="emailCodeInput">Mã xác minh email</label>
              <input
                ref={emailCodeRef}
                className="input"
                id="emailCodeInput"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                placeholder="6 chữ số"
                value={emailCode}
                onChange={(event) => setEmailCode(event.target.value)}
              />
            </div>
          ) : null}

          <div className="field">
            <label htmlFor="phoneNewPw">{mode === "register" ? "Mật khẩu" : "Mật khẩu mới"}</label>
            <input
              ref={passwordRef}
              className="input"
              id="phoneNewPw"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="phonePwConfirm">{mode === "register" ? "Nhập lại mật khẩu" : "Xác nhận mật khẩu mới"}</label>
            <input
              ref={confirmationRef}
              className="input"
              id="phonePwConfirm"
              type="password"
              autoComplete="new-password"
              value={confirmation}
              onChange={(event) => setConfirmation(event.target.value)}
            />
          </div>
        </>
      ) : null}

      <div id="phoneAuthFeedback" aria-live="polite">
        {errorMessage ? (
          <p className="err-text" style={{ margin: 0 }}>
            <Icon name="alert" size={14} /> {errorMessage}
          </p>
        ) : infoMessage ? (
          <p className="hint" style={{ margin: 0, color: "var(--acc)" }}>
            {infoMessage}
          </p>
        ) : null}
      </div>

      {mode === "login" ? (
        <button
          className="btn primary"
          type="submit"
          disabled={submitting}
          style={{ height: 42, justifyContent: "center" }}
        >
          {submitting ? "Đang đăng nhập..." : "Đăng nhập bằng số điện thoại"}
        </button>
      ) : !challengeId ? (
        <button
          className="btn primary"
          type="submit"
          disabled={submitting || cooldown > 0}
          style={{ height: 42, justifyContent: "center" }}
        >
          {submitting
            ? "Đang gửi mã..."
            : cooldown > 0
              ? `Gửi lại sau (${formatCooldownDuration(cooldown)})`
              : mode === "register"
                ? "Gửi mã xác minh"
                : "Gửi mã SMS"}
        </button>
      ) : (
        <>
          <button
            className="btn primary"
            type="submit"
            disabled={submitting}
            style={{ height: 42, justifyContent: "center" }}
          >
            {submitting
              ? "Đang xác nhận..."
              : mode === "register"
                ? "Tạo tài khoản"
                : "Đặt lại mật khẩu"}
          </button>
          <button
            className="btn"
            type="button"
            disabled={submitting || cooldown > 0}
            style={{ height: 38, justifyContent: "center" }}
            onClick={() => void handleSendCodes()}
          >
            {cooldown > 0 ? `Gửi lại mã (${formatCooldownDuration(cooldown)})` : "Gửi lại mã"}
          </button>
        </>
      )}

      {mode === "forgot" ? (
        <button
          type="button"
          className="btn"
          style={{ height: 40, justifyContent: "center" }}
          onClick={() => onBackToLogin()}
        >
          Quay lại đăng nhập
        </button>
      ) : null}
    </form>
  );
}
