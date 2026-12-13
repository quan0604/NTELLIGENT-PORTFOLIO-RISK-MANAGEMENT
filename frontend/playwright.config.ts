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

const v3Parity = process.env.IPRM_E2E_V3 === "on";
const v2Suite = process.env.IPRM_E2E_V2 === "on";

export default defineConfig({
  testDir: "./e2e",
  // Ba bộ giao diện được thu thập tách biệt để khung v3 chưa hoàn chỉnh không làm đổi suite v1/v2.
  testMatch: v3Parity ? "**/v3-parity.e2e.ts" : v2Suite ? "**/v2-*.e2e.ts" : "**/*.e2e.ts",
  testIgnore: v3Parity || v2Suite ? [] : ["**/v2-*.e2e.ts", "**/v3-parity.e2e.ts"],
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
