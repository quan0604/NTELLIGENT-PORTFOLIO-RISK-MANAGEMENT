import { useEffect, useState } from "react";
import { getCurrentSession } from "../api/resources";

/** Vai trò của phiên hiện tại. `null` khi chưa tải xong hoặc không có phiên: coi như không có quyền quản trị. */
export type SessionRole = "user" | "admin" | null;

export interface CurrentSession {
  role: SessionRole;
  /** Mã CSRF của phiên, cần cho mọi yêu cầu ghi. `null` khi chưa có phiên. */
  csrfToken: string | null;
}

/**
 * Đọc phiên từ /auth/me bằng cùng cookie phiên như giao diện v1. Quy tắc phân quyền giống v1:
 * chỉ vai trò `admin` mới thấy mục Quản trị.
 */
export function useCurrentSession(): CurrentSession {
  const [session, setSession] = useState<CurrentSession>({ role: null, csrfToken: null });

  useEffect(() => {
    const controller = new AbortController();
    getCurrentSession(controller.signal)
      .then((result) => setSession({ role: result.user.role, csrfToken: result.csrf_token }))
      .catch(() => setSession({ role: null, csrfToken: null }));
    return () => controller.abort();
  }, []);

  return session;
}

export function useSessionRole(): SessionRole {
  return useCurrentSession().role;
}
