import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  advanceSessionGeneration, ApiError, CSRF_FAILED_EVENT, getSessionGeneration,
  isCurrentSessionGeneration, SESSION_EXPIRED_EVENT, StaleSessionError, messageWithRequestId,
} from "../../api/client";
import { getCurrentSession, logoutUser } from "../../api/resources";
import type { AuthSession, User } from "../../api/types";
import { refreshSessionIfCurrent } from "./session-lifecycle";

type AuthStatus = "checking" | "signed-in" | "signed-out";

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  csrfToken: string | null;
  notice: string | null;
  setSession: (session: AuthSession) => void;
  clearNotice: () => void;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("checking");
  const [user, setUser] = useState<User | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const applySession = useCallback((session: AuthSession) => {
    setUser(session.user);
    setCsrfToken(session.csrf_token);
    setStatus("signed-in");
    setNotice(null);
  }, []);

  const setSession = useCallback((session: AuthSession) => {
    advanceSessionGeneration();
    applySession(session);
  }, [applySession]);

  const clearSession = useCallback((message?: string) => {
    advanceSessionGeneration();
    setUser(null);
    setCsrfToken(null);
    setStatus("signed-out");
    setNotice(message ?? null);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const generation = getSessionGeneration();
    getCurrentSession(controller.signal).then(
      (session) => {
        if (!controller.signal.aborted && isCurrentSessionGeneration(generation)) setSession(session);
      },
      (error: unknown) => {
        if (controller.signal.aborted || !isCurrentSessionGeneration(generation)) return;
        if (error instanceof ApiError && error.status === 401) {
          clearSession(
            error.code === "session_expired"
              ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
              : undefined,
          );
        } else {
          clearSession("Chưa kiểm tra được phiên đăng nhập. Bạn có thể thử đăng nhập lại.");
        }
      },
    );
    return () => controller.abort();
  }, [clearSession, setSession]);

  useEffect(() => {
    const onExpired = (event: Event) => {
      const error = (event as CustomEvent<unknown>).detail;
      clearSession(
        error instanceof ApiError
          ? messageWithRequestId(error, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
          : "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
      );
    };

    const onCsrfFailed = () => {
      setNotice("Mã bảo vệ phiên không còn hợp lệ. Đang làm mới phiên; vui lòng kiểm tra rồi thử lại thao tác.");
      void refreshSessionIfCurrent(
        (session) => {
          applySession(session);
          setNotice("Đã làm mới phiên. Vui lòng kiểm tra thông tin rồi thử lại thao tác.");
        },
        (error) => {
          if (error instanceof ApiError && error.status === 401) clearSession("Không xác nhận được phiên. Vui lòng đăng nhập lại.");
          else setNotice("Không thể làm mới phiên. Vui lòng thử lại.");
        },
      );
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    window.addEventListener(CSRF_FAILED_EVENT, onCsrfFailed);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
      window.removeEventListener(CSRF_FAILED_EVENT, onCsrfFailed);
    };
  }, [applySession, clearSession]);

  const signOut = useCallback(async () => {
    const generation = getSessionGeneration();
    if (!csrfToken) {
      setNotice("Chưa có mã bảo vệ phiên. Đang kiểm tra lại phiên trước khi đăng xuất.");
      try {
        const session = await getCurrentSession();
        if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
        setSession(session);
      } catch (error) {
        if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
        if (error instanceof ApiError && error.status === 401) {
          clearSession("Phiên không còn hợp lệ. Vui lòng đăng nhập lại.");
        } else {
          setNotice("Không thể kiểm tra phiên. Vui lòng thử lại.");
        }
      }
      return;
    }
    try {
      await logoutUser(csrfToken);
      if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
      clearSession();
    } catch (error) {
      if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
      if (!(error instanceof ApiError && error.status === 401)) {
        setNotice(messageWithRequestId(error, "Chưa xác nhận được đăng xuất. Vui lòng thử lại."));
      }
      throw error;
    }
  }, [clearSession, csrfToken, setSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      csrfToken,
      notice,
      setSession,
      clearNotice: () => setNotice(null),
      signOut,
    }),
    [status, user, csrfToken, notice, setSession, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
