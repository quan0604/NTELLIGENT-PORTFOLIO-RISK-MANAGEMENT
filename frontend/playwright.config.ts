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
  testMatch: "**/*.e2e.ts",
  // The demo's login gateway rate-limits by IP. Use one test worker per stack.
  workers: 1,
  retries: 0,
  timeout: 45_000,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: baseUrl.origin,
    ignoreHTTPSErrors: true,
    serviceWorkers: "block",
    // Captures during auth or transaction requests can include session secrets.
    trace: "off",
    screenshot: "off",
    video: "off",
  },
});
