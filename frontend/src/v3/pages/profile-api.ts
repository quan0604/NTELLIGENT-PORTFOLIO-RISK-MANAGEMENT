import { apiRequest } from "../../api/client";
import type { AuthSession } from "../../api/types";

export interface AuthMeInfo extends AuthSession {
  session_created_at?: string | null;
  google_linked?: boolean;
  has_password?: boolean;
}

export interface ProfileSettings {
  notify_email: boolean;
  notify_in_app: boolean;
  assistant_enabled: boolean;
  assistant_enabled_at?: string | null;
}

export type ProfileSettingsValues = Pick<
  ProfileSettings,
  "notify_email" | "notify_in_app" | "assistant_enabled"
>;

export type ProfileSettingsPatch = Partial<ProfileSettingsValues>;

export interface UserSessionItem {
  id: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  device: string;
  is_current: boolean;
}

export interface UserSessionList {
  items: UserSessionItem[];
}

export function getAuthMe(signal?: AbortSignal): Promise<AuthMeInfo> {
  return apiRequest<AuthMeInfo>("/auth/me", { signal });
}

export function listAuthSessions(signal?: AbortSignal): Promise<UserSessionList> {
  return apiRequest<UserSessionList>("/auth/sessions", { signal });
}

export function revokeAuthSession(
  sessionId: string,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<void> {
  return apiRequest<void>(`/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    csrfToken,
    signal,
  });
}

export function getProfileSettings(signal?: AbortSignal): Promise<ProfileSettings> {
  return apiRequest<ProfileSettings>("/profile", { signal });
}

export function updateProfileSettings(
  patch: ProfileSettingsPatch,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<ProfileSettings> {
  return apiRequest<ProfileSettings>("/profile", {
    method: "PATCH",
    body: patch,
    csrfToken,
    signal,
  });
}

/** Chỉ gửi những trường người dùng đã thay đổi, giữ nguyên giá trị false. */
export function diffProfileSettings(
  saved: ProfileSettingsValues,
  draft: ProfileSettingsValues,
): ProfileSettingsPatch {
  const patch: ProfileSettingsPatch = {};
  if (draft.notify_email !== saved.notify_email) patch.notify_email = draft.notify_email;
  if (draft.notify_in_app !== saved.notify_in_app) patch.notify_in_app = draft.notify_in_app;
  if (draft.assistant_enabled !== saved.assistant_enabled) patch.assistant_enabled = draft.assistant_enabled;
  return patch;
}
