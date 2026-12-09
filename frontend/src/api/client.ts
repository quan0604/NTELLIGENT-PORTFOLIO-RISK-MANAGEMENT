export interface ApiErrorDetail {
  field?: string;
  code: string;
  message: string;
  currency?: string;
  transaction_id?: string | null;
  sequence?: number | null;
  trade_date?: string;
  shortfall?: string;
  symbol?: string;
}

interface ApiErrorPayload {
  code?: string;
  message?: string;
  details?: ApiErrorDetail[];
  request_id?: string;
  retry_after_seconds?: number;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];
  readonly requestId?: string;
  readonly retryAfterSeconds?: number;

  constructor(status: number, payload?: ApiErrorPayload) {
    super(payload?.message ?? "Không thể hoàn tất yêu cầu. Vui lòng thử lại.");
    this.name = "ApiError";
    this.status = status;
    this.code = payload?.code ?? "request_failed";
    this.details = payload?.details ?? [];
    this.requestId = payload?.request_id;
    this.retryAfterSeconds = payload?.retry_after_seconds;
  }
}

export const SESSION_EXPIRED_EVENT = "iprm:session-expired";
export const CSRF_FAILED_EVENT = "iprm:csrf-failed";

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Gửi multipart; trình duyệt tự đặt `Content-Type` kèm boundary, nên không gửi JSON. */
  formData?: FormData;
  csrfToken?: string | null;
  signal?: AbortSignal;
  idempotencyKey?: string;
}

export interface ApiResponseMetadata<T> {
  data: T;
  headers: Headers;
}

function dispatch(name: string, detail: unknown): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(name, { detail }));
  }
}

async function readError(response: Response): Promise<ApiError> {
  let payload: { error?: ApiErrorPayload } | undefined;
  try {
    payload = (await response.json()) as { error?: ApiErrorPayload };
  } catch {
    payload = undefined;
  }
  const error = payload?.error;
  const header = response.headers.get("Retry-After");
  const seconds = header !== null && /^\d+$/.test(header) ? Number(header) : undefined;
  if (error?.retry_after_seconds === undefined && seconds !== undefined && Number.isSafeInteger(seconds)) {
    return new ApiError(response.status, { ...error, retry_after_seconds: seconds });
  }
  return new ApiError(response.status, error);
}

export async function apiRequestWithMetadata<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<ApiResponseMetadata<T>> {
  const method = options.method ?? "GET";
  const headers = new Headers();
  if (options.body !== undefined && options.formData === undefined) {
    headers.set("Content-Type", "application/json; charset=utf-8");
  }
  if (options.csrfToken) {
    headers.set("X-CSRF-Token", options.csrfToken);
  }
  if (options.idempotencyKey) {
    headers.set("Idempotency-Key", options.idempotencyKey);
  }

  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: "include",
    body:
      options.formData !== undefined
        ? options.formData
        : options.body === undefined
          ? undefined
          : JSON.stringify(options.body),
    signal: options.signal,
  });

  if (!response.ok) {
    const error = await readError(response);
    if (
      response.status === 401 &&
      (error.code === "session_expired" ||
        (error.code === "unauthenticated" && path !== "/auth/me"))
    ) {
      dispatch(SESSION_EXPIRED_EVENT, error);
    }
    if (response.status === 403 && error.code === "csrf_failed") {
      dispatch(CSRF_FAILED_EVENT, error);
    }
    throw error;
  }

  if (response.status === 204) {
    return { data: undefined as T, headers: response.headers };
  }
  return { data: (await response.json()) as T, headers: response.headers };
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const response = await apiRequestWithMetadata<T>(path, options);
  return response.data;
}

export function fieldErrorsFrom(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  return error.details.reduce<Record<string, string>>((errors, detail) => {
    if (detail.field) errors[detail.field] = detail.message;
    return errors;
  }, {});
}

export function messageWithRequestId(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) {
    return error instanceof Error ? error.message : fallback;
  }
  return error.requestId ? `${error.message} (Mã yêu cầu: ${error.requestId})` : error.message;
}

/** Tải blob đã xác thực qua cookie phiên; dùng cho tệp riêng tư như báo cáo. */
export async function apiDownloadBlob(path: string, signal?: AbortSignal): Promise<Blob> {
  const response = await fetch("/api/v1" + path, {
    method: "GET",
    credentials: "include",
    signal,
  });

  if (!response.ok) {
    const error = await readError(response);
    if (
      response.status === 401 &&
      (error.code === "session_expired" ||
        (error.code === "unauthenticated" && path !== "/auth/me"))
    ) {
      dispatch(SESSION_EXPIRED_EVENT, error);
    }
    if (response.status === 403 && error.code === "csrf_failed") {
      dispatch(CSRF_FAILED_EVENT, error);
    }
    throw error;
  }

  return response.blob();
}
