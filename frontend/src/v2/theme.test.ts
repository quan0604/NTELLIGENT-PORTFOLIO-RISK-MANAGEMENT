import { describe, expect, it } from "vitest";
import {
  THEME_STORAGE_KEY,
  readThemePreference,
  resolveTheme,
  writeThemePreference,
  type StorageLike,
} from "./theme";

function memoryStorage(initial: Record<string, string> = {}): StorageLike & { data: Record<string, string> } {
  const data = { ...initial };
  return {
    data,
    getItem: (key) => (key in data ? data[key] : null),
    setItem: (key, value) => {
      data[key] = value;
    },
  };
}

function refusingStorage(): StorageLike {
  return {
    getItem: () => {
      throw new DOMException("Bị từ chối", "SecurityError");
    },
    setItem: () => {
      throw new DOMException("Bị từ chối", "QuotaExceededError");
    },
  };
}

describe("chủ đề mặc định theo hệ điều hành", () => {
  it("theo hệ điều hành tối thì ra tối, sáng thì ra sáng", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
  });

  it("lựa chọn tường minh thắng hệ điều hành", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });

  it("chưa có lựa chọn đã lưu thì là theo hệ điều hành", () => {
    expect(readThemePreference(memoryStorage())).toBe("system");
    expect(readThemePreference(null)).toBe("system");
  });
});

describe("ghi nhớ lựa chọn", () => {
  it("đọc lại đúng lựa chọn đã ghi", () => {
    const storage = memoryStorage();
    expect(writeThemePreference(storage, "dark")).toBe(true);
    expect(storage.data[THEME_STORAGE_KEY]).toBe("dark");
    expect(readThemePreference(storage)).toBe("dark");
  });

  it("giá trị lưu sai bị bỏ qua, về theo hệ điều hành", () => {
    expect(readThemePreference(memoryStorage({ [THEME_STORAGE_KEY]: "xanh" }))).toBe("system");
  });
});

describe("trình duyệt từ chối lưu trữ", () => {
  it("đọc khi bị chặn vẫn trả về theo hệ điều hành, không ném lỗi", () => {
    expect(readThemePreference(refusingStorage())).toBe("system");
  });

  it("ghi khi bị chặn trả về false, không ném lỗi, lựa chọn vẫn dùng được trong phiên", () => {
    expect(writeThemePreference(refusingStorage(), "light")).toBe(false);
    expect(resolveTheme("light", true)).toBe("light");
  });

  it("không có storage (null) cũng không ném lỗi", () => {
    expect(writeThemePreference(null, "dark")).toBe(false);
  });
});
