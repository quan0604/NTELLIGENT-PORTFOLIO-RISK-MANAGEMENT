// SEC-02: thu vi phạm CSP của V3 bằng sự kiện securitypolicyviolation trong Chromium.
// Chạy từ frontend/ (có @playwright/test):
//   $env:SEC02_BASE_URL='https://localhost:19622'; node e2e/sec02-csp-probe.mjs
// Ghi JSON ra SEC02_CSP_OUT (mặc định csp-probe.json). Không in cookie/mật khẩu.
import { writeFileSync } from "node:fs";
import { chromium } from "@playwright/test";

const base = process.env.SEC02_BASE_URL ?? "https://localhost:19622";
const out = process.env.SEC02_CSP_OUT ?? "csp-probe.json";
const email = process.env.SEC02_EMAIL ?? "";
const password = process.env.SEC02_PASSWORD ?? "";
const routes = (process.env.SEC02_ROUTES ?? [
  "dang-nhap", "tong-quan", "bieu-do", "phan-tich", "danh-muc", "giao-dich",
  "rui-ro", "canh-bao", "bao-cao", "ho-so", "nhom-giay", "lenh-giay", "quan-tri",
].join(",")).split(",").filter(Boolean);

const browser = await chromium.launch();
const result = { base, pages: [], violations: [], consoleErrors: [], ok: false };
try {
  const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 900 } });
  await context.addInitScript(() => {
    window.__cspViolations = [];
    document.addEventListener("securitypolicyviolation", (event) => {
      window.__cspViolations.push({
        directive: event.violatedDirective,
        blockedURI: event.blockedURI,
        sourceFile: event.sourceFile,
        line: event.lineNumber,
        disposition: event.disposition,
      });
    });
  });
  const page = await context.newPage();
  page.on("console", (message) => {
    if (message.type() === "error") result.consoleErrors.push(message.text().slice(0, 300));
  });
  page.on("pageerror", (error) => result.consoleErrors.push(String(error).slice(0, 300)));

  if (email && password) {
    const login = await context.request.post(`${base}/api/v1/auth/login`, {
      data: { email, password },
      headers: { Origin: base },
    });
    result.loginStatus = login.status();
  }

  const response = await page.goto(`${base}/`, { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForTimeout(800);
  for (const route of routes) {
    const target = route === "dang-nhap" ? `${base}/#/${route}` : `${base}/#/${route}`;
    const pageResponse = route === "dang-nhap" ? response : await page.goto(target, { waitUntil: "networkidle", timeout: 60000 });
    await page.waitForTimeout(800);
    const violations = await page.evaluate(() => {
      const found = window.__cspViolations ?? [];
      window.__cspViolations = [];
      return found;
    });
    const snapshot = {
      path: `#/${route}`,
      status: pageResponse?.status() ?? 0,
      title: await page.title(),
      rootChildren: await page.locator("#root").evaluate((element) => element.children.length),
      violations,
    };
    result.pages.push(snapshot);
    result.violations.push(...violations);
  }
  // Hash navigation không tạo document response mới nên status có thể là 0; điều kiện CSP là app vẫn render.
  result.ok = result.pages.every((page) => page.rootChildren > 0) && result.violations.length === 0;
} finally {
  await browser.close();
  writeFileSync(out, JSON.stringify(result, null, 2) + "\n", "utf8");
}
console.log(JSON.stringify({ ok: result.ok, pages: result.pages.length, violations: result.violations.length, consoleErrors: result.consoleErrors.length }));
process.exit(result.ok ? 0 : 1);
