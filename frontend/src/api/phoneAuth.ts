import { apiRequest } from "./client";
import type { AuthSession, RegisterResponse } from "./types";

export interface AuthProvidersResponse {
  google?: boolean;
  phone_login?: boolean;
  phone_registration?: boolean;
  phone_password_reset?: boolean;
}

export interface PhoneProviders {
  phone_login: boolean;
  phone_registration: boolean;
  phone_password_reset: boolean;
}

export interface PhoneChallengeAccepted {
  challenge_id: string;
  message: string;
}

export interface PhoneRegistrationRequest {
  email: string;
  phone: string;
}

export interface PhoneRegistrationConfirm {
  email: string;
  phone: string;
  challenge_id: string;
  sms_code: string;
  email_code: string;
  password: string;
  display_name?: string;
}

export interface PhoneLoginRequest {
  phone: string;
  password: string;
}

export interface PhonePasswordResetRequest {
  phone: string;
}

export interface PhonePasswordResetConfirm {
  phone: string;
  challenge_id: string;
  sms_code: string;
  new_password: string;
}

export interface PhonePasswordResetResponse {
  reset: boolean;
}

const VN_PHONE_INPUT_RE = /^(?:0|\+84)[0-9 \-]*[0-9]$/;
const OTP_SIX_DIGITS_RE = /^[0-9]{6}$/;

export function validatePhoneInput(phone: string): string | null {
  const cleaned = phone.trim();
  if (!cleaned) {
    return "Nhập số di động Việt Nam (ví dụ: 0912345678 hoặc +84912345678).";
  }
  if (!VN_PHONE_INPUT_RE.test(cleaned)) {
    return "Số điện thoại di động Việt Nam không hợp lệ (dùng dạng 0... hoặc +84...).";
  }
  const digits = cleaned.replace(/[ \-]/g, "");
  const domestic = digits.startsWith("+84") ? `0${digits.slice(3)}` : digits;
  if (domestic.length !== 10 || !domestic.startsWith("0")) {
    return "Số di động Việt Nam cần đủ 10 chữ số (ví dụ: 0912345678).";
  }
  return null;
}

export function validateOtpCode(code: string, channelLabel: string): string | null {
  const cleaned = code.trim();
  if (!OTP_SIX_DIGITS_RE.test(cleaned)) {
    return `Mã xác minh ${channelLabel} cần gồm đúng 6 chữ số.`;
  }
  return null;
}

export function shouldClearChallengeOnChange(
  previous: { email: string; phone: string },
  next: { email: string; phone: string },
): boolean {
  return (
    previous.email.trim().toLowerCase() !== next.email.trim().toLowerCase() ||
    previous.phone.trim() !== next.phone.trim()
  );
}

export function isChallengeResponseCurrent(
  submitted: { seq: number; target: { email: string; phone: string } },
  currentSeq: number,
  liveTarget: { email: string; phone: string },
): boolean {
  return (
    submitted.seq === currentSeq &&
    !shouldClearChallengeOnChange(submitted.target, liveTarget)
  );
}

export function formatCooldownDuration(seconds: number): string {
  const safe = Math.max(0, Math.ceil(seconds));
  if (safe >= 60) {
    return `${Math.ceil(safe / 60)} phút`;
  }
  return `${safe}s`;
}

export function requestPhoneRegistration(body: PhoneRegistrationRequest): Promise<PhoneChallengeAccepted> {
  return apiRequest<PhoneChallengeAccepted>("/auth/phone/registration/request", {
    method: "POST",
    body: {
      email: body.email.trim().toLowerCase(),
      phone: body.phone.trim(),
    },
  });
}

export function confirmPhoneRegistration(body: PhoneRegistrationConfirm): Promise<RegisterResponse> {
  return apiRequest<RegisterResponse>("/auth/phone/registration/confirm", {
    method: "POST",
    body: {
      email: body.email.trim().toLowerCase(),
      phone: body.phone.trim(),
      challenge_id: body.challenge_id,
      sms_code: body.sms_code.trim(),
      email_code: body.email_code.trim(),
      password: body.password,
      ...(body.display_name?.trim() ? { display_name: body.display_name.trim() } : {}),
    },
  });
}

export function loginByPhone(body: PhoneLoginRequest): Promise<AuthSession> {
  return apiRequest<AuthSession>("/auth/phone/login", {
    method: "POST",
    body: {
      phone: body.phone.trim(),
      password: body.password,
    },
  });
}

export function requestPhonePasswordReset(body: PhonePasswordResetRequest): Promise<PhoneChallengeAccepted> {
  return apiRequest<PhoneChallengeAccepted>("/auth/phone/password-reset/request", {
    method: "POST",
    body: {
      phone: body.phone.trim(),
    },
  });
}

export function confirmPhonePasswordReset(body: PhonePasswordResetConfirm): Promise<PhonePasswordResetResponse> {
  return apiRequest<PhonePasswordResetResponse>("/auth/phone/password-reset/confirm", {
    method: "POST",
    body: {
      phone: body.phone.trim(),
      challenge_id: body.challenge_id,
      sms_code: body.sms_code.trim(),
      new_password: body.new_password,
    },
  });
}
