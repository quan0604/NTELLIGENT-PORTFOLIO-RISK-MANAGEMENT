import { useEffect, useState } from "react";
import { getCurrentSession } from "../api/resources";

/** Vai trò của phiên hiện tại. `null` khi chưa tải xong hoặc không có phiên: coi như không có quyền quản trị. */
export type SessionRole = "user" | "admin" | null;

/**
 * Đọc vai trò từ /auth/me bằng cùng cookie phiên như giao diện v1. Quy tắc phân quyền giống v1:
 * chỉ vai trò `admin` mới thấy mục Quản trị.
 */
export function useSessionRole(): SessionRole {
  const [role, setRole] = useState<SessionRole>(null);

  useEffect(() => {
    const controller = new AbortController();
    getCurrentSession(controller.signal)
      .then((session) => setRole(session.user.role))
      .catch(() => setRole(null));
    return () => controller.abort();
  }, []);

  return role;
}
