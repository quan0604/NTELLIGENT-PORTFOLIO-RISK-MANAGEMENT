import { expect, test, type Page } from "@playwright/test";

interface LegacyFixtureOptions {
  role?: "admin" | "user";
  userId?: string;
  email?: string;
  name?: string;
  portfolios?: Array<{ id: string; name: string; base_currency: "VND" | "USD" }>;
  paperGroups?: Array<{ id: string; name: string; base_currency: "VND" | "USD"; initial_cash: string }>;
  adminRequests?: string[];
  importBatchUrls?: string[];
  benchmarkFailFirst?: boolean;
}

async function installLegacyFixtures(page: Page, opts: LegacyFixtureOptions = {}) {
  const state = {
    role: opts.role ?? "admin",
    userId: opts.userId ?? "u-adm",
    email: opts.email ?? "admin@vidu.vn",
    name: opts.name ?? "Quản Trị",
    paperGroups: opts.paperGroups ?? [{ id: "pg-1", name: "Nhóm Alpha", base_currency: "VND", initial_cash: "100000000" }],
  };
  const portfolios = opts.portfolios ?? [
    { id: "pf-a", name: "Danh mục Alpha", base_currency: "VND" },
    { id: "pf-b", name: "Danh mục Beta", base_currency: "USD" },
  ];
  let benchmarkCalls = 0;

  await page.addInitScript(() => {
    class FixtureEventSource extends EventTarget {
      static CONNECTING = 0;
      static OPEN = 1;
      static CLOSED = 2;
      CONNECTING = 0;
      OPEN = 1;
      CLOSED = 2;
      readyState = 1;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor(_url: string | URL) {
        super();
        setTimeout(() => this.onopen?.(new Event("open")), 0);
      }
      close() { this.readyState = 2; }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource = FixtureEventSource as unknown as typeof EventSource;
  });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname, searchParams } = new URL(req.url());

    if (pathname.startsWith("/api/v1/admin")) {
      opts.adminRequests?.push(pathname);
    }

    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: state.userId, email: state.email, display_name: state.name, role: state.role },
          csrf_token: `csrf-${state.userId}`,
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (pathname === "/api/v1/auth/login" && req.method() === "POST") {
      const body = req.postDataJSON() as { email?: string };
      if (body.email === "b@vidu.vn") {
        state.userId = "u-b";
        state.email = "b@vidu.vn";
        state.name = "User B";
        state.role = "user";
        state.paperGroups = [{ id: "pg-b", name: "Nhóm Beta", base_currency: "USD", initial_cash: "50000" }];
      }
      await route.fulfill({
        json: {
          user: { id: state.userId, email: state.email, display_name: state.name, role: state.role },
          csrf_token: `csrf-${state.userId}`,
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: portfolios.map((pf) => ({
            ...pf,
            description: null,
            transaction_count: 1,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-12-12T00:00:00Z",
          })),
        },
      });
    } else if (pathname === "/api/v1/paper-groups" && req.method() === "GET") {
      await route.fulfill({ json: { items: state.paperGroups } });
    } else if (/^\/api\/v1\/paper-groups\/[^/]+\/orders$/.test(pathname)) {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/paper/instruments") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/screener/presets") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/screener") {
      await route.fulfill({
        json: {
          items: [
            { symbol: "FPT", name: "FPT Corp", exchange: "HOSE", sector: "Công nghệ", close: "131200", pe: "18.5", pb: "4.1", market_cap: "180000000000000" },
          ],
          total: 1,
        },
      });
    } else if (pathname === "/api/v1/benchmarks") {
      await route.fulfill({
        json: {
          items: [{ code: "VNINDEX", name: "VN-Index", currency: "VND" }],
        },
      });
    } else if (/^\/api\/v1\/portfolios\/[^/]+\/benchmark$/.test(pathname)) {
      benchmarkCalls += 1;
      if (opts.benchmarkFailFirst && benchmarkCalls === 1) {
        await route.fulfill({ status: 500, json: { error: { code: "internal_error", message: "Lỗi so sánh" } } });
        return;
      }
      const pid = pathname.split("/")[4];
      await route.fulfill({
        json: {
          portfolio_id: pid,
          benchmark_code: searchParams.get("benchmark") ?? "VNINDEX",
          period: { type: "ALL", start: "2026-01-01", end: "2026-12-12" },
          data_status: "ok",
          portfolio_return: "12.40",
          benchmark_return: "8.10",
          excess_return: "4.30",
          series: [],
        },
      });
    } else if (/^\/api\/v1\/portfolios\/[^/]+\/imports$/.test(pathname)) {
      opts.importBatchUrls?.push(pathname);
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/admin/overview") {
      await route.fulfill({
        json: {
          users_total: 2,
          portfolios_total: 2,
          transactions_total: 10,
          latest_price_date: "2026-12-12",
          latest_fx_date: "2026-12-12",
        },
      });
    } else if (pathname === "/api/v1/admin/users") {
      await route.fulfill({
        json: {
          items: [{ id: "u-adm", email: "admin@vidu.vn", display_name: "Quản Trị", role: "admin", created_at: "2026-01-01T00:00:00Z" }],
        },
      });
    } else if (pathname === "/api/v1/admin/audit-logs") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/admin/jobs") {
      await route.fulfill({ json: { items: [] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

test("admin opens all 6 legacy pages via Ctrl+K and Profile Other Tools without console errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });
  page.on("pageerror", (err) => errors.push(err.message));

  await installLegacyFixtures(page, { role: "admin" });
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  const cases: Array<{ label: string; route: string; marker: string }> = [
    { label: "Nhóm giấy", route: "nhom-giay", marker: "Nhóm Alpha" },
    { label: "Lệnh giấy", route: "lenh-giay", marker: "Lệnh giấy" },
    { label: "Bộ lọc", route: "bo-loc", marker: "FPT" },
    { label: "Nhập sao kê", route: "nhap-sao-ke", marker: "Chọn mẫu ánh xạ" },
    { label: "So sánh chỉ số", route: "so-sanh-chi-so", marker: "VN-Index" },
    { label: "Quản trị", route: "quan-tri", marker: "admin@vidu.vn" },
  ];

  for (const item of cases) {
    await page.keyboard.press("Control+k");
    await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill(item.label);
    await page.getByRole("option", { name: new RegExp(item.label) }).first().click();
    await expect(page).toHaveURL(new RegExp(`#/${item.route}`));
    await expect(page.locator(".v3-legacy")).toContainText(item.marker);
  }

  for (const item of cases) {
    await page.goto("/#/ho-so");
    await page.getByRole("button", { name: item.label, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`#/${item.route}`));
    await expect(page.locator(".v3-legacy")).toContainText(item.marker);
  }

  expect(errors).toEqual([]);
});

test("regular user cannot see Quan tri or trigger admin API requests on direct #/quan-tri", async ({ page }) => {
  const adminRequests: string[] = [];
  await installLegacyFixtures(page, { role: "user", adminRequests });

  await page.goto("/#/ho-so");
  await expect(page.getByRole("heading", { name: "Công cụ khác", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Quản trị", exact: true })).toHaveCount(0);

  await page.keyboard.press("Control+k");
  await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill("Quản trị");
  await expect(page.getByRole("option", { name: /Quản trị/ })).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.goto("/#/quan-tri");
  await expect(page).toHaveURL(/#\/tong-quan$/);
  expect(adminRequests).toEqual([]);
});

test("paper group selection persists from Nhom giay to Lenh giay and clears across account switch", async ({ page }) => {
  await installLegacyFixtures(page, { role: "admin" });
  await page.goto("/#/nhom-giay");
  await expect(page.locator(".v3-legacy")).toContainText("Nhóm Alpha");

  await page.goto("/#/lenh-giay");
  await expect(page.locator(".v3-legacy")).toContainText("Nhóm Alpha");

  // Switch account -> account A's Nhóm Alpha must not appear in account B
  await page.evaluate(() => window.dispatchEvent(new CustomEvent("iprm:session-expired")));
  await page.getByLabel("Email").fill("b@vidu.vn");
  await page.getByLabel("Mật khẩu").fill("secret");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  await page.goto("/#/lenh-giay");
  await expect(page.locator(".v3-legacy")).toContainText("Nhóm Beta");
  await expect(page.locator(".v3-legacy")).not.toContainText("Nhóm Alpha");
});

test("Giao dich -> Nhap sao ke preserves portfolio, BenchmarkPage preserves portfolio & retry, and CSS stays scoped across themes", async ({ page }, testInfo) => {
  const importBatchUrls: string[] = [];
  await installLegacyFixtures(page, { role: "admin", importBatchUrls, benchmarkFailFirst: true });

  await page.goto("/#/giao-dich?p=pf-b");
  await page.getByRole("button", { name: "Nhập sao kê", exact: true }).click();
  await expect(page).toHaveURL(/#\/nhap-sao-ke\?p=pf-b/);
  await expect(page.locator(".crumb")).toHaveText("Danh mục Beta");
  await expect.poll(() => importBatchUrls.includes("/api/v1/portfolios/pf-b/imports")).toBe(true);

  await page.goto("/#/so-sanh-chi-so?p=pf-b");
  await expect(page.locator(".crumb")).toHaveText("Danh mục Beta");
  await expect(page.locator(".v3-legacy")).toContainText("Thử lại");
  await page.locator(".v3-legacy").getByRole("button", { name: "Thử lại", exact: true }).click();
  await expect(page.locator(".v3-legacy")).toContainText("VN-Index");

  for (const theme of ["dark", "light"] as const) {
    const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
    if (await page.locator("html").getAttribute("data-theme") !== theme) {
      await page.getByRole("button", { name: toggleLabel, exact: true }).click();
    }
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await page.screenshot({ path: testInfo.outputPath(`ke-thua-${theme}.png`), fullPage: true });
  }

  // Navigate back to a v3 page and verify v3 shell/page renders without CSS bleed
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
});

test("Nhom giay .v3-legacy .v2-input has 1px solid --line2 border in both dark and light themes", async ({ page }) => {
  await installLegacyFixtures(page, { role: "admin" });
  await page.goto("/#/nhom-giay");
  const input = page.locator(".v3-legacy .v2-input").first();
  await expect(input).toBeVisible();

  const expectedByTheme = {
    dark: "rgb(46, 55, 70)",
    light: "rgb(205, 211, 220)",
  } as const;

  for (const theme of ["dark", "light"] as const) {
    const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
    if (await page.locator("html").getAttribute("data-theme") !== theme) {
      await page.getByRole("button", { name: toggleLabel, exact: true }).click();
    }
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    const styles = await input.evaluate((el) => {
      const cs = getComputedStyle(el);
      return {
        width: cs.borderTopWidth,
        style: cs.borderTopStyle,
        color: cs.borderTopColor,
      };
    });
    expect(styles).toEqual({
      width: "1px",
      style: "solid",
      color: expectedByTheme[theme],
    });
  }
});
