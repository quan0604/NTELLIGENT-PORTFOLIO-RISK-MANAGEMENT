import { afterEach, describe, expect, it, vi } from "vitest";

/** T16-IMP-2: bản build mặc định phải đọc API thật; dữ liệu mẫu chỉ bật khi cấu hình tường minh. */
async function loadFlag(value: string | undefined): Promise<boolean> {
  vi.resetModules();
  if (value === undefined) vi.stubEnv("VITE_DASHBOARD_DATA_SOURCE", "");
  else vi.stubEnv("VITE_DASHBOARD_DATA_SOURCE", value);
  const module = await import("./dashboard-source");
  return module.sampleDataSourceEnabled;
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("T16 · nguồn dữ liệu Dashboard", () => {
  it("không đặt biến thì đọc API thật", async () => {
    expect(await loadFlag(undefined)).toBe(false);
  });

  it("chỉ bật dữ liệu mẫu khi đặt đúng sample", async () => {
    expect(await loadFlag("sample")).toBe(true);
    expect(await loadFlag("api")).toBe(false);
    expect(await loadFlag("Sample")).toBe(false);
  });
});
