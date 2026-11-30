/**
 * Chủ đề của v2 (G-UI1-IMP-1, L1): mặc định theo hệ điều hành, ghi nhớ lựa chọn.
 *
 * Mọi truy cập lưu trữ trình duyệt đi qua try/catch: khi trình duyệt từ chối (chế độ riêng tư,
 * chính sách trang, cookie bị chặn), lựa chọn vẫn áp dụng cho phiên hiện tại và chỉ không được ghi nhớ.
 */

export const THEME_STORAGE_KEY = "iprm.v2.theme";

export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export const THEME_PREFERENCES: readonly ThemePreference[] = ["system", "light", "dark"];

export const THEME_LABELS: Record<ThemePreference, string> = {
  system: "Theo hệ điều hành",
  light: "Sáng",
  dark: "Tối",
};

/** Lấy localStorage an toàn. Truy cập có thể ném lỗi (SecurityError) hoặc không tồn tại. */
export function getThemeStorage(): StorageLike | null {
  try {
    if (typeof window === "undefined") return null;
    const storage = window.localStorage;
    return storage ?? null;
  } catch {
    return null;
  }
}

export function isThemePreference(value: unknown): value is ThemePreference {
  return typeof value === "string" && (THEME_PREFERENCES as readonly string[]).includes(value);
}

/** Đọc lựa chọn đã lưu; thiếu, sai giá trị hoặc lỗi lưu trữ đều trả về "system". */
export function readThemePreference(storage: StorageLike | null): ThemePreference {
  if (!storage) return "system";
  try {
    const saved = storage.getItem(THEME_STORAGE_KEY);
    return isThemePreference(saved) ? saved : "system";
  } catch {
    return "system";
  }
}

/** Ghi lựa chọn. Trả về false khi không ghi được (trình duyệt từ chối), không ném lỗi. */
export function writeThemePreference(storage: StorageLike | null, preference: ThemePreference): boolean {
  if (!storage) return false;
  try {
    storage.setItem(THEME_STORAGE_KEY, preference);
    return true;
  } catch {
    return false;
  }
}

export function resolveTheme(preference: ThemePreference, systemPrefersDark: boolean): ResolvedTheme {
  if (preference === "light" || preference === "dark") return preference;
  return systemPrefersDark ? "dark" : "light";
}

export function systemPrefersDark(): boolean {
  try {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  } catch {
    return false;
  }
}

/** Gắn chủ đề lên thẻ gốc để token [data-theme] áp dụng. */
export function applyTheme(root: { setAttribute(name: string, value: string): void }, theme: ResolvedTheme): void {
  root.setAttribute("data-theme", theme);
}
