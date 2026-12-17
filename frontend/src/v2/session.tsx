import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  advanceSessionGeneration,
  ApiError,
  CSRF_FAILED_EVENT,
  getSessionGeneration,
  isCurrentSessionGeneration,
  SESSION_EXPIRED_EVENT,
  StaleSessionError,
  messageWithRequestId,
} from "../api/client";
import { getCurrentSession, logoutUser } from "../api/resources";
import type { AuthSession } from "../api/types";
import { refreshSessionIfCurrent } from "../features/auth/session-lifecycle";

/** Vai trò của phiên hiện tại. `null` khi chưa tải xong hoặc không có phiên: coi như không có quyền quản trị. */
export type SessionRole = "user" | "admin" | null;

export interface CurrentSession {
  role: SessionRole;
  /** Mã CSRF của phiên, cần cho mọi yêu cầu ghi. `null` khi chưa có phiên. */
  csrfToken: string | null;
  /** Mã người dùng của phiên. Đổi hoặc mất giá trị này nghĩa là đổi tài khoản hoặc đăng xuất. */
  userId: string | null;
}

/**
 * Trạng thái vòng đời phiên. `checking` là đang gọi /auth/me; `error` là chưa kiểm được phiên (có thể thử lại);
 * `signed-out` là máy chủ trả 401.
 */
export type SessionStatus = "checking" | "signed-in" | "signed-out" | "error";

export interface SessionState extends CurrentSession {
  status: SessionStatus;
  /** Thông điệp lỗi tải phiên; chỉ có khi `status` là `error`. */
  error: string | null;
  /** Ghi chú ngắn, ví dụ phiên hết hạn khi đang mở ứng dụng. */
  notice: string | null;
}

export interface SessionActions {
  /** Nhận phiên mới từ /auth/login rồi để lớp vỏ chuyển sang giao diện đã đăng nhập. */
  signIn: (session: AuthSession) => void;
  /** Gọi /auth/logout bằng CSRF hiện có rồi xóa toàn bộ trạng thái phiên. */
  signOut: () => Promise<void>;
  /** Gọi lại /auth/me sau lỗi mạng hoặc lỗi máy chủ. */
  retry: () => void;
  clearNotice: () => void;
}

export interface SessionContextValue extends SessionState, SessionActions {}

const SIGNED_OUT_STATE: SessionState = {
  status: "signed-out",
  role: null,
  csrfToken: null,
  userId: null,
  error: null,
  notice: null,
};

function signedInState(session: AuthSession): SessionState {
  return {
    status: "signed-in",
    role: session.user.role,
    csrfToken: session.csrf_token,
    userId: session.user.id,
    error: null,
    notice: null,
  };
}

const SessionContext = createContext<SessionContextValue | null>(null);

/**
 * Đọc phiên từ /auth/me bằng cùng cookie phiên như giao diện v1 và giữ trạng thái cho cả cây v2.
 * Chỉ vai trò `admin` mới thấy mục Quản trị (quy tắc giống v1).
 */
export function SessionProvider({
  children,
  initial,
}: {
  children: ReactNode;
  /** Chỉ dùng cho test SSR: cho sẵn phiên đã đăng nhập, bỏ qua /auth/me. */
  initial?: CurrentSession;
}) {
  const seeded = initial !== undefined;
  const [state, setState] = useState<SessionState>(() =>
    seeded && initial
      ? { status: "signed-in", role: initial.role, csrfToken: initial.csrfToken, userId: initial.userId, error: null, notice: null }
      : { status: "checking", role: null, csrfToken: null, userId: null, error: null, notice: null },
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (seeded) return;
    const controller = new AbortController();
    const generation = getSessionGeneration();
    setState((previous) => ({ ...previous, status: "checking", error: null }));
    getCurrentSession(controller.signal).then(
      (session) => {
        if (!controller.signal.aborted && isCurrentSessionGeneration(generation)) {
          advanceSessionGeneration();
          setState(signedInState(session));
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted || !isCurrentSessionGeneration(generation)) return;
        if (error instanceof ApiError && error.status === 401) {
          setState({
            ...SIGNED_OUT_STATE,
            notice:
              error.code === "session_expired"
                ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
                : null,
          });
        } else {
          setState({
            status: "error",
            role: null,
            csrfToken: null,
            userId: null,
            error: messageWithRequestId(error, "Không kiểm tra được phiên đăng nhập. Kiểm tra kết nối rồi thử lại."),
            notice: null,
          });
        }
      },
    );
    return () => controller.abort();
  }, [attempt, seeded]);

  const signIn = useCallback((session: AuthSession) => {
    advanceSessionGeneration();
    setState(signedInState(session));
  }, []);

  const signOut = useCallback(async () => {
    const generation = getSessionGeneration();
    const token = state.csrfToken;
    if (!token) {
      advanceSessionGeneration();
      setState(SIGNED_OUT_STATE);
      return;
    }
    try {
      await logoutUser(token);
    } catch (error) {
      if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
      if (!(error instanceof ApiError && error.status === 401)) {
        setState((previous) => ({
          ...previous,
          notice: messageWithRequestId(error, "Chưa xác nhận được đăng xuất. Vui lòng thử lại."),
        }));
        throw error;
      }
    }
    if (!isCurrentSessionGeneration(generation)) throw new StaleSessionError();
    advanceSessionGeneration();
    setState(SIGNED_OUT_STATE);
  }, [state.csrfToken]);

  const clearNotice = useCallback(() => setState((previous) => ({ ...previous, notice: null })), []);
  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    const onExpired = (event: Event) => {
      const error = (event as CustomEvent<unknown>).detail;
      advanceSessionGeneration();
      setState({
        ...SIGNED_OUT_STATE,
        notice:
          error instanceof ApiError
            ? messageWithRequestId(error, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
            : "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
      });
    };

    const onCsrfFailed = () => {
      setState((previous) => ({
        ...previous,
        notice: "Mã bảo vệ phiên không còn hợp lệ. Đang làm mới phiên; vui lòng kiểm tra rồi thử lại thao tác.",
      }));
      void refreshSessionIfCurrent(
        (session) => setState({ ...signedInState(session), notice: "Đã làm mới phiên. Vui lòng thử lại thao tác." }),
        (error) => {
          if (error instanceof ApiError && error.status === 401) {
            advanceSessionGeneration();
            setState({ ...SIGNED_OUT_STATE, notice: "Không xác nhận được phiên. Vui lòng đăng nhập lại." });
          } else {
            setState((previous) => ({ ...previous, notice: "Không thể làm mới phiên. Vui lòng thử lại." }));
          }
        },
      );
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    window.addEventListener(CSRF_FAILED_EVENT, onCsrfFailed);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
      window.removeEventListener(CSRF_FAILED_EVENT, onCsrfFailed);
    };
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({ ...state, signIn, signOut, retry, clearNotice }),
    [state, signIn, signOut, retry, clearNotice],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}

/** Dạng rút gọn giữ nguyên từ L1 để các lát L3–L5 không phải đổi cách đọc phiên. */
export function useCurrentSession(): CurrentSession {
  const { role, csrfToken, userId } = useSession();
  return { role, csrfToken, userId };
}

export function useSessionRole(): SessionRole {
  return useSession().role;
}
