import { defineConfig, devices } from "@playwright/test";

const baseUrl = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443");
const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);

if (
  baseUrl.protocol !== "https:" ||
  !loopbackHosts.has(baseUrl.hostname) ||
  baseUrl.pathname !== "/" ||
  baseUrl.search ||
  baseUrl.hash ||
  baseUrl.username ||
  baseUrl.password
) {
  throw new Error("IPRM_E2E_BASE_URL phải là origin HTTPS loopback của stack thử nghiệm.");
}

export default defineConfig({
  testDir: "./e2e",
  // Ca v2 (v2-*.e2e.ts) chỉ chạy khi IPRM_E2E_V2=on, trên stack bật VITE_UI_V2.
  // Bộ v1 cờ tắt giữ nguyên 14 ca và không có ca nào bị bỏ qua.
  testMatch: process.env.IPRM_E2E_V2 === "on" ? "**/v2-*.e2e.ts" : "**/*.e2e.ts",
  testIgnore: process.env.IPRM_E2E_V2 === "on" ? [] : "**/v2-*.e2e.ts",
  // The demo's login gateway rate-limits by IP. Use one test worker per stack.
  workers: 1,
  retries: 0,
  timeout: 45_000,
  outputDir: process.env.IPRM_E2E_OUTPUT_DIR ?? "test-results",
  reporter: [["list"], ["html", { open: "never", outputFolder: process.env.IPRM_E2E_HTML_REPORT ?? "playwright-report" }]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: baseUrl.origin,
    ignoreHTTPSErrors: true,
    serviceWorkers: "block",
    // Trace chỉ bật khi cần điều tra (IPRM_E2E_TRACE=on); sau khi chạy phải khử cookie,
    // CSRF và mật khẩu trong báo cáo/trace bằng e2e/sanitize-traces.ps1.
    trace: process.env.IPRM_E2E_TRACE === "on" ? "on" : "off",
    screenshot: "off",
    video: "off",
  },
});
