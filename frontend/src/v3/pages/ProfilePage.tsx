import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, apiRequest, messageWithRequestId } from "../../api/client";
import { changePassword } from "../../api/resources";
import { GoogleMark, Icon } from "../design/icons";
import { syncPills } from "../design/motion";
import type { RouteId } from "../router";
import { GOOGLE_LINKED_SUCCESS_MESSAGE, googleLinkErrorMessage } from "./google-messages";
import {
  diffProfileSettings,
  getAuthMe,
  getProfileSettings,
  listAuthSessions,
  revokeAuthSession,
  updateProfileSettings,
  type AuthMeInfo,
  type ProfileSettings,
  type ProfileSettingsValues,
  type UserSessionItem,
} from "./profile-api";

export type ThemeMode = "dark" | "light";
export type DensityMode = "compact" | "roomy";

const LEGACY_TOOLS: readonly { route: RouteId; label: string; adminOnly?: boolean }[] = [
  { route: "nhom-giay", label: "Nhóm giấy" },
  { route: "lenh-giay", label: "Lệnh giấy" },
  { route: "bo-loc", label: "Bộ lọc" },
  { route: "nhap-sao-ke", label: "Nhập sao kê" },
  { route: "so-sanh-chi-so", label: "So sánh chỉ số" },
  { route: "quan-tri", label: "Quản trị", adminOnly: true },
];

function formatSessionTime(iso?: string | null): string {
  if (!iso) return "phiên hiện tại";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "phiên hiện tại";
  return new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

function initialsOf(name: string): string {
  return (
    name
      .trim()
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toLocaleUpperCase("vi-VN") ?? "")
      .join("") || "IP"
  );
}

export function validateChangePasswordForm(
  currentPassword: string,
  newPassword: string,
  confirmation: string,
): string | null {
  if (!currentPassword) return "Nhập mật khẩu hiện tại.";
  if (newPassword.length < 10) return "Mật khẩu mới cần tối thiểu 10 ký tự.";
  if (newPassword.length > 128) return "Mật khẩu mới tối đa 128 ký tự.";
  if (newPassword === currentPassword) return "Mật khẩu mới phải khác mật khẩu hiện tại.";
  if (newPassword !== confirmation) return "Mật khẩu nhập lại chưa khớp.";
  return null;
}

export interface ProfilePageProps {
  userId: string | null;
  csrfToken: string | null;
  role: "user" | "admin" | null;
  theme: ThemeMode;
  density: DensityMode;
  onThemeChange: (theme: ThemeMode) => void;
  onDensityChange: (density: DensityMode) => void;
  onSignOut: () => Promise<void> | void;
  onNavigate: (route: RouteId) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  initialAccount?: AuthMeInfo | null;
  initialProfile?: ProfileSettings | null;
  initialSessions?: UserSessionItem[] | null;
  initialGoogleEnabled?: boolean;
  googleLinkedNotice?: boolean;
  googleError?: string | null;
  onClearGoogleParams?: () => void;
}

export function ProfilePage({
  userId,
  csrfToken,
  role,
  theme,
  density,
  onThemeChange,
  onDensityChange,
  onSignOut,
  onNavigate,
  onToast,
  initialAccount = null,
  initialProfile = null,
  initialGoogleEnabled = false,
  initialSessions = null,
  googleLinkedNotice = false,
  googleError = null,
  onClearGoogleParams,
}: ProfilePageProps) {
  const [account, setAccount] = useState<AuthMeInfo | null>(initialAccount);
  const [googleEnabled, setGoogleEnabled] = useState(initialGoogleEnabled);
  const [savedSettings, setSavedSettings] = useState<ProfileSettingsValues>(() => ({
    notify_email: initialProfile?.notify_email ?? true,
    notify_in_app: initialProfile?.notify_in_app ?? true,
    assistant_enabled: initialProfile?.assistant_enabled ?? true,
  }));
  const [draft, setDraft] = useState<ProfileSettingsValues>(() => ({
    notify_email: initialProfile?.notify_email ?? true,
    notify_in_app: initialProfile?.notify_in_app ?? true,
    assistant_enabled: initialProfile?.assistant_enabled ?? true,
  }));
  const [loadingProfile, setLoadingProfile] = useState(!initialProfile);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);
  const [sessions, setSessions] = useState<UserSessionItem[]>(initialSessions ?? []);
  const [sessionsLoading, setSessionsLoading] = useState(initialSessions === null);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [revokingSessionId, setRevokingSessionId] = useState<string | null>(null);

  const rootRef = useRef<HTMLDivElement>(null);
  const activeUserRef = useRef<string | null>(userId);
  const saveControllerRef = useRef<AbortController | null>(null);
  const revokeControllerRef = useRef<AbortController | null>(null);

  activeUserRef.current = userId;

  useEffect(() => {
    if (initialSessions !== null) return;
    const requestUserId = userId;
    const controller = new AbortController();
    setSessions([]);
    setSessionsLoading(true);
    setSessionsError(null);

    listAuthSessions(controller.signal)
      .then((list) => {
        if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
        setSessions(list.items);
        setSessionsLoading(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
        setSessionsLoading(false);
        setSessionsError(messageWithRequestId(error, "Không tải được danh sách phiên."));
      });

    return () => {
      controller.abort();
      revokeControllerRef.current?.abort();
    };
  }, [userId, initialSessions]);

  const handleRevokeSession = async (target: UserSessionItem) => {
    if (revokingSessionId !== null || !csrfToken) return;
    const requestUserId = userId;
    revokeControllerRef.current?.abort();
    const controller = new AbortController();
    revokeControllerRef.current = controller;
    setRevokingSessionId(target.id);
    setSessionsError(null);
    try {
      await revokeAuthSession(target.id, csrfToken, controller.signal);
      if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
      setSessions((prev) => prev.filter((item) => item.id !== target.id));
      onToast("Đã thu hồi phiên", target.device);
    } catch (error) {
      if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
      setSessionsError(messageWithRequestId(error, "Không thu hồi được phiên. Thử lại."));
    } finally {
      if (!controller.signal.aborted && activeUserRef.current === requestUserId) {
        setRevokingSessionId(null);
      }
    }
  };

  useEffect(() => {
    if (rootRef.current) syncPills(rootRef.current);
  }, [theme, density]);

  useEffect(() => {
    if (initialAccount && initialProfile) return;
    const requestUserId = userId;
    const controller = new AbortController();
    setLoadingProfile(true);
    setLoadError(null);

    Promise.all([
      getAuthMe(controller.signal),
      getProfileSettings(controller.signal),
    ])
      .then(([me, profile]) => {
        if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
        setAccount(me);
        const next: ProfileSettingsValues = {
          notify_email: profile.notify_email,
          notify_in_app: profile.notify_in_app,
          assistant_enabled: profile.assistant_enabled,
        };
        setSavedSettings(next);
        setDraft(next);
        setLoadingProfile(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
        setLoadingProfile(false);
        setLoadError(messageWithRequestId(error, "Không tải được hồ sơ."));
      });

    return () => {
      controller.abort();
      saveControllerRef.current?.abort();
    };
  }, [userId, initialAccount, initialProfile]);

  const handleSave = async () => {
    if (saving || loadingProfile || !csrfToken) return;
    const patch = diffProfileSettings(savedSettings, draft);
    if (Object.keys(patch).length === 0) {
      onToast("Đã lưu thay đổi", "Cài đặt thông báo đã được cập nhật.");
      return;
    }

    const requestUserId = userId;
    saveControllerRef.current?.abort();
    const controller = new AbortController();
    saveControllerRef.current = controller;

    setSaving(true);
    setSaveError(null);
    try {
      const updated = await updateProfileSettings(patch, csrfToken, controller.signal);
      if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
      const next: ProfileSettingsValues = {
        notify_email: updated.notify_email,
        notify_in_app: updated.notify_in_app,
        assistant_enabled: updated.assistant_enabled,
      };
      setSavedSettings(next);
      setDraft(next);
      onToast("Đã lưu thay đổi", "Cài đặt thông báo đã được cập nhật.");
    } catch (error) {
      if (controller.signal.aborted || activeUserRef.current !== requestUserId) return;
      setSaveError(messageWithRequestId(error, "Không lưu được cài đặt. Thử lại."));
    } finally {
      if (!controller.signal.aborted && activeUserRef.current === requestUserId) {
        setSaving(false);
      }
    }
  };

  const handleChangePassword = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (changingPassword || !csrfToken) return;
    const validationError = validateChangePasswordForm(currentPassword, newPassword, confirmPassword);
    if (validationError) {
      setPasswordError(validationError);
      return;
    }

    const requestUserId = userId;
    setChangingPassword(true);
    setPasswordError(null);
    try {
      const result = await changePassword(currentPassword, newPassword, csrfToken);
      if (activeUserRef.current !== requestUserId) return;
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPasswordError(null);
      onToast(
        "Đã đổi mật khẩu",
        result.revoked_other_sessions > 0
          ? "Mật khẩu đã được cập nhật và các phiên đăng nhập khác đã bị đăng xuất."
          : "Mật khẩu của bạn đã được cập nhật.",
      );
    } catch (error) {
      if (activeUserRef.current !== requestUserId) return;
      setPasswordError(
        error instanceof ApiError && error.details[0]?.message
          ? error.details[0].message
          : messageWithRequestId(error, "Không thể đổi mật khẩu. Vui lòng thử lại."),
      );
    } finally {
      if (activeUserRef.current === requestUserId) {
        setChangingPassword(false);
      }
    }
  };

  const displayName = account?.user.display_name ?? "IPRM";
  const email = account?.user.email ?? "";
  const googleLinked = account?.google_linked === true;
  const googleLinkErrText = googleLinkErrorMessage(googleError);

  useEffect(() => {
    if (role === "admin" || googleLinked) return;
    const controller = new AbortController();
    apiRequest<{ google?: boolean }>("/auth/providers", { signal: controller.signal })
      .then((providers) => {
        if (!controller.signal.aborted) setGoogleEnabled(providers.google === true);
      })
      .catch(() => {
        if (!controller.signal.aborted) setGoogleEnabled(false);
      });
    return () => controller.abort();
  }, [role, googleLinked]);

  return (
    <div ref={rootRef} className="profile-shell">
      <section className="card profile-hero">
        <div className="card-h"><h2>Tài khoản</h2></div>
        <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
            <span className="avatar" style={{ width: 56, height: 56, fontSize: 17 }}>
              {initialsOf(displayName)}
            </span>
            <div>
              <div style={{ fontSize: 15, fontWeight: 600 }}>{displayName}</div>
              <div className="mut">{email}</div>
            </div>
            <div className="grow" />
            {googleLinked ? (
              <span className="chip up">
                <GoogleMark /> Đã liên kết Google
              </span>
            ) : googleEnabled && role !== "admin" ? (
              <button
                type="button"
                className="gbtn"
                id="gLink"
                style={{ width: "auto", padding: "0 14px", height: 36 }}
                onClick={() => {
                  onClearGoogleParams?.();
                  window.location.assign("/api/v1/auth/google/link/start");
                }}
              >
                <GoogleMark />
                Liên kết Google
              </button>
            ) : null}
          </div>
          {googleLinkedNotice ? (
            <p className="hint" style={{ margin: 0, color: "var(--up)" }}>
              {GOOGLE_LINKED_SUCCESS_MESSAGE}
            </p>
          ) : googleLinkErrText ? (
            <p className="err-text" style={{ margin: 0 }}>
              <Icon name="alert" size={14} /> {googleLinkErrText}
            </p>
          ) : null}
        </div>
      </section>

      <div className="profile-grid">
        <div className="profile-col">
          <section className="card">
            <div className="card-h"><h2>Mật khẩu</h2></div>
            <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {account?.has_password === false ? (
                <p className="mut" style={{ margin: 0 }}>
                  Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng.
                </p>
              ) : (
                <form onSubmit={handleChangePassword} style={{ display: "grid", gap: 12 }}>
                  <div className="field">
                    <label htmlFor="curPw">Mật khẩu hiện tại</label>
                    <input
                      className="input"
                      id="curPw"
                      type="password"
                      autoComplete="current-password"
                      value={currentPassword}
                      disabled={changingPassword}
                      onChange={(event) => setCurrentPassword(event.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="newPw">Mật khẩu mới</label>
                    <input
                      className="input"
                      id="newPw"
                      type="password"
                      autoComplete="new-password"
                      placeholder="Tối thiểu 10 ký tự"
                      value={newPassword}
                      disabled={changingPassword}
                      onChange={(event) => setNewPassword(event.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="confirmPw">Nhập lại mật khẩu mới</label>
                    <input
                      className="input"
                      id="confirmPw"
                      type="password"
                      autoComplete="new-password"
                      value={confirmPassword}
                      disabled={changingPassword}
                      onChange={(event) => setConfirmPassword(event.target.value)}
                    />
                  </div>
                  {passwordError ? (
                    <p className="err-text" role="alert" style={{ margin: 0 }}>
                      <Icon name="alert" size={14} /> {passwordError}
                    </p>
                  ) : null}
                  <div>
                    <button
                      type="submit"
                      className="btn primary"
                      disabled={changingPassword}
                    >
                      {changingPassword ? "Đang cập nhật..." : "Đổi mật khẩu"}
                    </button>
                  </div>
                </form>
              )}
            </div>
          </section>

          <section className="card">
            <div className="card-h"><h2>Phiên đăng nhập</h2></div>
            <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {sessionsError ? (
                <p className="err-text" role="alert" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {sessionsError}
                </p>
              ) : null}
              {sessionsLoading ? (
                <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                  <span className="mut">Đang tải danh sách phiên...</span>
                  <div className="grow" />
                  <button type="button" className="btn" onClick={() => { void onSignOut(); }}>
                    Đăng xuất
                  </button>
                </div>
              ) : sessions.length > 0 ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {sessions.map((item) => (
                    <div
                      key={item.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 12,
                        flexWrap: "wrap",
                        paddingBottom: 10,
                        borderBottom: "1px solid var(--line)",
                      }}
                    >
                      <div>
                        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                          <b>{item.device}</b>
                          {item.is_current ? <span className="chip up">Phiên hiện tại</span> : null}
                        </div>
                        <div className="mut" style={{ fontSize: 12 }}>
                          Đăng nhập: {formatSessionTime(item.created_at)} · Hoạt động gần nhất: {formatSessionTime(item.last_seen_at)}
                        </div>
                      </div>
                      <div className="grow" />
                      {item.is_current ? (
                        <button type="button" className="btn" onClick={() => { void onSignOut(); }}>
                          Đăng xuất
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="btn sm"
                          disabled={revokingSessionId === item.id || !csrfToken}
                          onClick={() => { void handleRevokeSession(item); }}
                        >
                          {revokingSessionId === item.id ? "Đang thu hồi..." : "Thu hồi"}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                  <span className="mut">
                    Đăng nhập lúc {formatSessionTime(account?.session_created_at)} trên trình duyệt này
                  </span>
                  <div className="grow" />
                  <button type="button" className="btn" onClick={() => { void onSignOut(); }}>
                    Đăng xuất
                  </button>
                </div>
              )}
            </div>
          </section>
        </div>

        <div className="profile-col">
          <section className="card">
            <div className="card-h"><h2>Thông báo</h2></div>
            <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <label style={{ display: "flex", gap: 10, alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={draft.notify_email}
                  disabled={loadingProfile || saving}
                  onChange={(event) => setDraft((prev) => ({ ...prev, notify_email: event.target.checked }))}
                  style={{ accentColor: "var(--acc)", width: 16, height: 16 }}
                />
                Gửi email khi cảnh báo giá kích hoạt
              </label>
              <label style={{ display: "flex", gap: 10, alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={draft.notify_in_app}
                  disabled={loadingProfile || saving}
                  onChange={(event) => setDraft((prev) => ({ ...prev, notify_in_app: event.target.checked }))}
                  style={{ accentColor: "var(--acc)", width: 16, height: 16 }}
                />
                Hiện thông báo trong ứng dụng
              </label>
              <label style={{ display: "flex", gap: 10, alignItems: "center" }}>
                <input
                  type="checkbox"
                  id="aiToggle"
                  checked={draft.assistant_enabled}
                  disabled={loadingProfile || saving}
                  onChange={(event) => setDraft((prev) => ({ ...prev, assistant_enabled: event.target.checked }))}
                  style={{ accentColor: "var(--acc)", width: 16, height: 16 }}
                />
                Bật trợ lý AI (đọc danh mục và giá để trả lời, tối đa 20 lượt mỗi ngày)
              </label>
              <p className="hint" style={{ margin: 0 }}>
                Email gửi tới địa chỉ tài khoản ở trên. Cài đặt lưu khi bấm &quot;Lưu thay đổi&quot;.
              </p>
              {loadError ? (
                <p className="err-text" role="alert" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {loadError}
                </p>
              ) : null}
              {saveError ? (
                <p className="err-text" role="alert" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {saveError}
                </p>
              ) : null}
              <div>
                <button
                  type="button"
                  className="btn primary"
                  disabled={loadingProfile || saving}
                  onClick={() => { void handleSave(); }}
                >
                  {saving ? "Đang lưu..." : "Lưu thay đổi"}
                </button>
              </div>
            </div>
          </section>

          <section className="card">
            <div className="card-h"><h2>Giao diện</h2></div>
            <div className="card-b" style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
              <span>Nền</span>
              <div className="seg" role="group" aria-label="Chọn nền">
                <button type="button" aria-pressed={theme === "dark"} onClick={() => onThemeChange("dark")}>
                  Tối
                </button>
                <button type="button" aria-pressed={theme === "light"} onClick={() => onThemeChange("light")}>
                  Sáng
                </button>
              </div>
              <span style={{ marginLeft: 8 }}>Mật độ</span>
              <div className="seg" role="group" aria-label="Mật độ">
                <button type="button" aria-pressed={density === "compact"} onClick={() => onDensityChange("compact")}>
                  Gọn
                </button>
                <button type="button" aria-pressed={density === "roomy"} onClick={() => onDensityChange("roomy")}>
                  Thoáng
                </button>
              </div>
            </div>
          </section>

          <section className="card">
            <div className="card-h"><h2>Công cụ khác</h2></div>
            <div className="card-b" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {LEGACY_TOOLS.filter((item) => !item.adminOnly || role === "admin").map((item) => (
                <button
                  key={item.route}
                  type="button"
                  className="btn sm"
                  onClick={() => onNavigate(item.route)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
