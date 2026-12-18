import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const screens = [
  ["dang-nhap", "Đăng nhập"], ["tong-quan", "Tổng quan"], ["bieu-do", "Bàn biểu đồ"],
  ["phan-tich", "Phân tích mã"], ["danh-muc", "Danh mục"], ["giao-dich", "Giao dịch"],
  ["rui-ro", "Rủi ro"], ["canh-bao", "Cảnh báo"], ["bao-cao", "Báo cáo"], ["ho-so", "Hồ sơ và cài đặt"],
] as const;
const widths = [1440, 1180, 900, 640, 375] as const;
const themes = ["dark", "light"] as const;
const evidenceRoot = process.env.IPRM_F06_EVIDENCE;
const instrument = {
  id: 1, symbol: "XAUUSD", name: "Vàng / Đô la Mỹ", kind: "commodity",
  source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 1,
  asset_id: 1, is_live: false, last: "3032.50", day_change_pct: "-0.75", flagged: true,
  spark: [3020, 3025, 3030, 3032.5],
};
const portfolio = {
  id: "pf-1", name: "Danh mục thử", description: null, base_currency: "VND",
  transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z",
};

async function installFixtures(page: Page, signedIn: boolean, theme: typeof themes[number]) {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript((value) => {
    localStorage.setItem("v3-theme", value);
    // Keep the fixture independent of a live event stream.
    class FixtureEventSource {
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      addEventListener() {}
      removeEventListener() {}
      close() {}
    }
    Object.defineProperty(window, "EventSource", { value: FixtureEventSource, configurable: true });
  }, theme);
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    let json: unknown = { items: [], unread_count: 0 };
    if (path === "/api/v1/auth/me") {
      if (!signedIn) {
        await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } } });
        return;
      }
      json = {
        user: { id: "f06-user", email: "lananh.demo@example.test", display_name: "Lan Anh", role: "user" },
        csrf_token: "fixture-csrf", session_expires_at: "2030-01-01T00:00:00Z",
        session_created_at: "2026-12-12T08:00:00Z", google_linked: true,
      };
    } else if (path === "/api/v1/auth/providers") json = { google: true };
    else if (path === "/api/v1/instruments") json = { items: [instrument] };
    else if (path.endsWith("/drawings")) json = { version: 0, drawings: [] };
    else if (path === "/api/v1/price-alerts") json = { items: [{
      id: 1, instrument_id: 1, symbol: "XAUUSD", source: "simulated", direction: "cross_up",
      status: "active", target_price: "3100.00", created_at: "2026-12-12T08:00:00Z",
      triggered_at: null, triggered_price: null, email_status: null,
    }] };
    else if (path.endsWith("/transactions")) json = {
      total: 1, limit: 500, offset: 0, items: [{
        id: "tx-1", sequence: 1, trade_date: "2026-12-12", type: "buy", symbol: "FPT",
        quantity: "10000", price: "188000", amount: "1880000000", fee: "1000000",
        tax: "100000", note: "Giao dịch thử", created_at: "2026-12-12T08:00:00Z",
      }],
    };
    else if (path.endsWith("/reports")) json = { items: [{
      id: "report-1", portfolio_id: "pf-1", period_kind: "year", period_start: "2026-01-01",
      period_end: "2026-12-12", format: "pdf", status: "done", file_sha256: null,
      created_at: "2026-12-12T08:00:00Z",
    }] };
    else if (path.endsWith("/candles")) {
      const end = Math.floor(Date.UTC(2026, 11, 12, 12) / 1000);
      json = {
        instrument_id: 1, interval: "5m", source: "simulated",
        bars: Array.from({ length: 80 }, (_, i) => ({
          open_time: end - (80 - i) * 300, open: String(3000 + i * 0.25),
          high: String(3002 + i * 0.25), low: String(2999 + i * 0.25),
          close: String(3001 + i * 0.25), volume: String(100 + i), source: "simulated",
        })),
      };
    } else if (path === "/api/v1/portfolios") json = { items: [portfolio] };
    else if (path.endsWith("/valuation")) json = {
      portfolio_id: "pf-1", base_currency: "VND", as_of: "2026-12-12",
      data_status: "ok", nav: "2400000000", unrealized_pnl: "89500000",
    };
    else if (path.endsWith("/holdings")) json = {
      portfolio_id: "pf-1", currency: "VND", base_currency: "VND", as_of: "2026-12-12",
      cash: "432000000", realized_pnl: "0",
      positions: [{ symbol: "FPT", quantity: "10000", average_cost: "188000", cost_basis: "1880000000", realized_pnl: "0" }],
    };
    else if (path.endsWith("/performance")) json = {
      portfolio_id: "pf-1", as_of: "2026-12-12", period: { type: "YTD", start: "2026-01-01", end: "2026-12-12" },
      data_status: "ok", twr: { value: "18.42", status: "ok" },
      series: Array.from({ length: 20 }, (_, i) => ({
        date: `2026-11-${String(i + 1).padStart(2, "0")}`, nav: String(2000000000 + i * 10000000),
        net_cash_flow: "0", daily_return: "0.4",
      })),
    };
    else if (path.endsWith("/allocation")) json = {
      portfolio_id: "pf-1", as_of: "2026-12-12", data_status: "ok", nav: "2400000000",
      items: [{ key: "Công nghệ", label: "Công nghệ", value: "1968000000", weight: { value: "82" } }],
      cash: { value: "432000000", weight: { value: "18" } },
    };
    else if (path.endsWith("/risk")) json = {
      portfolio_id: "pf-1", as_of: "2026-12-12", data_status: "ok", benchmark_code: "VNINDEX",
      metrics: { var_95_1d: { value: "0.0186", status: "ok" }, beta_benchmark: { value: "1.12", status: "ok" } },
    };
    else if (path === "/api/v1/profile") json = { notify_email: true, notify_in_app: true, assistant_enabled: true };
    await route.fulfill({ json });
  });
}

async function measure(page: Page) {
  return page.evaluate(() => {
    const rect = (element: Element) => {
      const r = element.getBoundingClientRect();
      return { x: Math.round(r.x), y: Math.round(r.y), width: Math.round(r.width), height: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) };
    };
    const region = document.querySelector(".page, .ws, .auth-wrap");
    const alert = document.querySelector(".ws-bar > button:last-child");
    const chart = document.querySelector(".chart-wrap");
    const nav = document.querySelector(".rail");
    return {
      document: { scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth },
      region: region ? { scrollWidth: region.scrollWidth, clientWidth: region.clientWidth, ...rect(region) } : null,
      alert: alert ? rect(alert) : null,
      chart: chart ? rect(chart) : null,
      nav: nav ? rect(nav) : null,
      buttons: Array.from(document.querySelectorAll(".topbar button, .rail button, .page button, .ws-bar button, .auth-card button"))
        .filter((button) => button.getClientRects().length && getComputedStyle(button).visibility !== "hidden")
        .map((button) => ({ name: button.getAttribute("aria-label") || button.textContent?.trim().slice(0, 50) || "", ...rect(button) })),
    };
  });
}

for (const width of [375, 640, 720, 900, 1180, 1440]) {
  for (const theme of themes) {
    test(`Nhãn giá và chỉ báo không che nhau ở ${width}px · ${theme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 875 });
      await installFixtures(page, true, theme);
      await page.goto("/#/bieu-do");
      await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
      await expect(page.locator(".legend .num")).toHaveCount(5);
      await expect(page.locator(".ind-legend .ichip")).toHaveCount(3);
      for (const phase of ["initial", "resize"] as const) {
        if (phase === "resize") {
          await page.setViewportSize({ width: width === 1440 ? 375 : 1440, height: 875 });
          await page.setViewportSize({ width, height: 875 });
        }
        await page.waitForLoadState("networkidle");
        await page.evaluate(() => document.fonts.ready);
        const measurement = await page.evaluate(() => {
          const rect = (element: Element) => {
            const r = element.getBoundingClientRect();
            return { x: r.x, y: r.y, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
          };
          const labels = Array.from(document.querySelectorAll(".legend .num"), (element) => ({ text: element.textContent?.trim(), rect: rect(element) }));
          const chips = Array.from(document.querySelectorAll(".ind-legend .ichip"), (element) => ({ text: element.textContent?.trim(), rect: rect(element) }));
          const overlaps = labels.flatMap((label) => chips.flatMap((chip) => {
            const width = Math.min(label.rect.right, chip.rect.right) - Math.max(label.rect.x, chip.rect.x);
            const height = Math.min(label.rect.bottom, chip.rect.bottom) - Math.max(label.rect.y, chip.rect.y);
            return width > 0 && height > 0 ? [{ label, chip, width, height }] : [];
          }));
          const chart = document.querySelector(".chart-wrap")!;
          return { labels, chips, overlaps, chart: rect(chart), documentWidth: document.documentElement.scrollWidth, viewportWidth: document.documentElement.clientWidth, regionWidth: document.querySelector(".ws")?.scrollWidth, regionClientWidth: document.querySelector(".ws")?.clientWidth };
        });
        await saveEvidence(`chart-overlap-${width}-${theme}`, phase, page, measurement);
        if (evidenceRoot && phase === "initial" && (width === 375 || width === 640)) {
          await page.screenshot({ path: join(evidenceRoot, `chart-overlap-${width}-${theme}.png`) });
        }
        expect.soft(measurement.labels.map((label) => label.text).slice(0, 4), phase).toEqual(["O", "H", "L", "C"].map((key) => expect.stringMatching(new RegExp(`^${key}\\s+.+`))));
        expect.soft(measurement.labels[4]?.text, phase).toMatch(/%/);
        expect.soft(measurement.chips.map((chip) => chip.text), phase).toEqual(["SMA 20", "SMA 50", "RSI 14"]);
        for (const item of [...measurement.labels, ...measurement.chips]) {
          expect.soft(item.rect.width, `${phase} ${item.text}`).toBeGreaterThan(0);
          expect.soft(item.rect.x, `${phase} ${item.text}`).toBeGreaterThanOrEqual(measurement.chart.x);
          expect.soft(item.rect.right, `${phase} ${item.text}`).toBeLessThanOrEqual(measurement.chart.right + 1);
        }
        expect.soft(measurement.overlaps, `${phase} ${width}px ${theme}`).toEqual([]);
        expect.soft(measurement.documentWidth, phase).toBeLessThanOrEqual(measurement.viewportWidth);
        expect.soft(measurement.regionWidth ?? 0, phase).toBeLessThanOrEqual((measurement.regionClientWidth ?? 0) + 1);
      }
    });
  }
}

for (const width of [375, 640, 720]) {
  for (const theme of themes) {
    test(`Canvas không tràn khi observer chưa cập nhật ở ${width}px · ${theme}`, async ({ page }) => {
      // Giữ callback của riêng biểu đồ để kiểm tra bố cục trong lúc chờ ResizeObserver.
      await page.addInitScript(() => {
        const NativeResizeObserver = window.ResizeObserver;
        let hold = false;
        const pending: Array<() => void> = [];
        window.addEventListener("f09-hold-chart-resize", () => { hold = true; });
        window.addEventListener("f09-release-chart-resize", () => {
          hold = false;
          pending.splice(0).forEach((callback) => callback());
        });
        window.ResizeObserver = class extends NativeResizeObserver {
          constructor(callback: ResizeObserverCallback) {
            super((entries, observer) => {
              if (hold && entries.some((entry) => entry.target.matches(".chart-wrap"))) {
                pending.push(() => callback(entries, observer));
                document.documentElement.dataset.f09ChartResizePending = String(pending.length);
              } else {
                callback(entries, observer);
              }
            });
          }
        };
      });
      await page.setViewportSize({ width: 1440, height: 875 });
      await installFixtures(page, true, theme);
      await page.goto("/#/bieu-do");
      await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
      await page.waitForFunction(() => {
        const canvas = document.querySelector<HTMLCanvasElement>(".chart-wrap > canvas");
        const chart = canvas?.parentElement;
        return canvas && chart && Math.abs(canvas.width - chart.getBoundingClientRect().width * devicePixelRatio) < 1;
      });
      const sample = () => page.evaluate(() => {
        const canvas = document.querySelector<HTMLCanvasElement>(".chart-wrap > canvas")!;
        const chart = canvas.parentElement!;
        const region = document.querySelector(".ws")!;
        const rect = (element: Element) => {
          const r = element.getBoundingClientRect();
          return { x: r.x, right: r.right, width: r.width, scroll: element.scrollWidth, client: element.clientWidth };
        };
        return { viewport: innerWidth, document: rect(document.documentElement), region: rect(region), chart: rect(chart), canvas: rect(canvas), buffer: canvas.width };
      });
      const wide = await sample();
      await page.evaluate(() => window.dispatchEvent(new Event("f09-hold-chart-resize")));
      await page.setViewportSize({ width, height: 875 });
      await page.waitForFunction(() => Number(document.documentElement.dataset.f09ChartResizePending ?? 0) > 0);
      const held = await sample();
      try {
        expect(held.buffer, "Bộ đệm vẫn giữ kích thước trước resize").toBe(wide.buffer);
        expect.soft(held.document.scroll, "Document khi chờ observer").toBeLessThanOrEqual(held.document.client);
        expect.soft(held.region.scroll, "Vùng biểu đồ khi chờ observer").toBeLessThanOrEqual(held.region.client + 1);
        expect.soft(held.canvas.right, "Canvas nằm trong biểu đồ").toBeLessThanOrEqual(held.chart.right + 1);
      } finally {
        await page.evaluate(() => window.dispatchEvent(new Event("f09-release-chart-resize")));
      }
      await page.waitForFunction(() => {
        const canvas = document.querySelector<HTMLCanvasElement>(".chart-wrap > canvas");
        const chart = canvas?.parentElement;
        return canvas && chart && Math.abs(canvas.width - chart.getBoundingClientRect().width * devicePixelRatio) < 1;
      });
      const released = await sample();
      expect(released.document.scroll).toBeLessThanOrEqual(released.document.client);
      expect(released.region.scroll).toBeLessThanOrEqual(released.region.client + 1);
      const evidence = process.env.IPRM_F09_FIX1_EVIDENCE;
      if (evidence) {
        await mkdir(evidence, { recursive: true });
        await writeFile(join(evidence, `canvas-resize-${width}-${theme}.json`), JSON.stringify({ wide, held, released }, null, 2));
      }
    });
  }
}

for (const width of [375, 640, 720]) {
  for (const theme of themes) {
    test(`Chữ thập và Replay khớp điểm bấm khi observer chưa cập nhật ở ${width}px · ${theme}`, async ({ page }) => {
      await page.addInitScript(() => {
        const NativeResizeObserver = window.ResizeObserver;
        let hold = false;
        const pending: Array<() => void> = [];
        const state = {
          crosshair: [] as Array<{ x: number; y: number }>,
          bodies: [] as number[],
        };
        (window as unknown as Record<string, unknown>).__f09Fix2 = state;
        window.addEventListener("f09-hold-chart-resize", () => { hold = true; });
        window.addEventListener("f09-release-chart-resize", () => {
          hold = false;
          pending.splice(0).forEach((callback) => callback());
        });
        window.ResizeObserver = class extends NativeResizeObserver {
          constructor(callback: ResizeObserverCallback) {
            super((entries, observer) => {
              if (hold && entries.some((entry) => entry.target.matches(".chart-wrap"))) {
                pending.push(() => callback(entries, observer));
                document.documentElement.dataset.f09ChartResizePending = String(pending.length);
              } else {
                callback(entries, observer);
              }
            });
          }
        };
        const clear = CanvasRenderingContext2D.prototype.clearRect;
        CanvasRenderingContext2D.prototype.clearRect = function (x: number, y: number, w: number, h: number) {
          if (this.canvas.id === "cv") {
            state.crosshair = [];
            state.bodies = [];
          }
          return clear.call(this, x, y, w, h);
        };
        const move = CanvasRenderingContext2D.prototype.moveTo;
        CanvasRenderingContext2D.prototype.moveTo = function (x: number, y: number) {
          if (this.canvas.id === "cv" && this.getLineDash().join(",") === "3,3" && ((y === 0 && x > 0) || (x === 0 && y > 0))) {
            state.crosshair.push({ x, y });
          }
          return move.call(this, x, y);
        };
        const fill = CanvasRenderingContext2D.prototype.fillRect;
        CanvasRenderingContext2D.prototype.fillRect = function (x: number, y: number, w: number, h: number) {
          if (this.canvas.id === "cv" && this.globalAlpha === 1 && Math.abs(w - 6.3) < 0.01) {
            state.bodies.push(x + w / 2);
          }
          return fill.call(this, x, y, w, h);
        };
      });

      await page.setViewportSize({ width: 1440, height: 875 });
      await installFixtures(page, true, theme);
      await page.goto("/#/bieu-do");
      await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
      const waitBufferSync = () => page.waitForFunction(() => {
        const canvas = document.querySelector<HTMLCanvasElement>(".chart-wrap > canvas");
        const chart = canvas?.parentElement;
        return canvas && chart && Math.abs(canvas.width - chart.getBoundingClientRect().width * devicePixelRatio) < 1;
      });
      await waitBufferSync();

      const measureCrosshair = async () => {
        const box = await page.locator("#cv").boundingBox();
        if (!box) throw new Error("Canvas not visible");
        const targetX = box.x + box.width * 0.55;
        const targetY = box.y + box.height * 0.35;
        await page.mouse.move(targetX, targetY);
        await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
        return page.evaluate(({ targetX: tx, targetY: ty }) => {
          const canvas = document.querySelector<HTMLCanvasElement>("#cv")!;
          const rect = canvas.getBoundingClientRect();
          const state = (window as unknown as Record<string, { crosshair: Array<{ x: number; y: number }> }>).__f09Fix2;
          const vLine = state.crosshair.filter((p) => p.y === 0 && p.x > 0).pop() ?? null;
          const hLine = state.crosshair.filter((p) => p.x === 0 && p.y > 0).pop() ?? null;
          const dpr = devicePixelRatio;
          const bufW = canvas.width / dpr;
          const bufH = canvas.height / dpr;
          const localX = tx - rect.x;
          const localY = ty - rect.y;
          const paintedX = vLine ? ((vLine.x - 0.5) / bufW) * rect.width : null;
          const paintedY = hLine ? ((hLine.y - 0.5) / bufH) * rect.height : null;
          return {
            localX,
            localY,
            paintedX,
            paintedY,
            errorX: paintedX === null ? null : Math.abs(paintedX - localX),
            errorY: paintedY === null ? null : Math.abs(paintedY - localY),
          };
        }, { targetX, targetY });
      };

      await page.evaluate(() => window.dispatchEvent(new Event("f09-hold-chart-resize")));
      await page.setViewportSize({ width, height: 875 });
      await page.waitForFunction(() => Number(document.documentElement.dataset.f09ChartResizePending ?? 0) > 0);

      let heldCrosshair: Awaited<ReturnType<typeof measureCrosshair>>;
      let replayCheck: { expected: string; selected: string; nearest: number };
      try {
        heldCrosshair = await measureCrosshair();
        expect.soft(heldCrosshair.errorX, "Crosshair X khi chờ observer").not.toBeNull();
        expect.soft(heldCrosshair.errorY, "Crosshair Y khi chờ observer").not.toBeNull();
        if (heldCrosshair.errorX !== null) expect.soft(heldCrosshair.errorX, "Sai lệch X khi chờ observer").toBeLessThanOrEqual(2);
        if (heldCrosshair.errorY !== null) expect.soft(heldCrosshair.errorY, "Sai lệch Y khi chờ observer").toBeLessThanOrEqual(2);

        await page.locator("[data-act='replay']").click();
        await expect(page.locator("#rpHint")).toBeVisible();
        const clickPoint = await page.evaluate(() => {
          const canvas = document.querySelector<HTMLCanvasElement>("#cv")!;
          const box = canvas.getBoundingClientRect();
          const cx = box.x + box.width * 0.86;
          for (const ratio of [0.55, 0.65, 0.75, 0.45]) {
            const cy = box.y + box.height * ratio;
            if (document.elementFromPoint(cx, cy) === canvas) return { cx, cy };
          }
          throw new Error("Không tìm thấy điểm bấm trống trên canvas");
        });
        await page.mouse.move(clickPoint.cx, clickPoint.cy);
        await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
        const info = await page.evaluate(({ cx }) => {
          const canvas = document.querySelector<HTMLCanvasElement>("#cv")!;
          const rect = canvas.getBoundingClientRect();
          const bodies = (window as unknown as Record<string, { bodies: number[] }>).__f09Fix2.bodies;
          const projected = bodies.map((v) => (v / (canvas.width / devicePixelRatio)) * rect.width);
          const local = cx - rect.x;
          const nearest = projected.reduce((best, v, i) => (Math.abs(v - local) < Math.abs(projected[best] - local) ? i : best), 0);
          return { count: bodies.length, nearest };
        }, { cx: clickPoint.cx });
        expect(info.count, "Số thân nến được vẽ").toBe(80);
        const end = Math.floor(Date.UTC(2026, 11, 12, 12) / 1000);
        const expected = `${new Date((end - (80 - info.nearest) * 300) * 1000).toISOString().slice(0, 16).replace("T", " ")} UTC`;
        await page.mouse.click(clickPoint.cx, clickPoint.cy);
        await expect(page.locator("#rpDate")).not.toBeEmpty();
        const selected = ((await page.locator("#rpDate").textContent()) ?? "").trim();
        replayCheck = { expected, selected, nearest: info.nearest };
        expect.soft(selected, "Replay chọn đúng nến nhìn thấy khi chờ observer").toBe(expected);
      } finally {
        await page.evaluate(() => window.dispatchEvent(new Event("f09-release-chart-resize")));
      }

      await waitBufferSync();
      await page.locator("[data-act='replay']").click();
      await expect(page.locator("#rpHint")).toBeHidden();
      const releasedCrosshair = await measureCrosshair();
      expect.soft(releasedCrosshair.errorX, "Crosshair X sau nhả observer").not.toBeNull();
      expect.soft(releasedCrosshair.errorY, "Crosshair Y sau nhả observer").not.toBeNull();
      if (releasedCrosshair.errorX !== null) expect.soft(releasedCrosshair.errorX, "Sai lệch X sau nhả observer").toBeLessThanOrEqual(2);
      if (releasedCrosshair.errorY !== null) expect.soft(releasedCrosshair.errorY, "Sai lệch Y sau nhả observer").toBeLessThanOrEqual(2);

      const evidence = process.env.IPRM_F09_FIX2_EVIDENCE;
      if (evidence) {
        await mkdir(evidence, { recursive: true });
        await writeFile(
          join(evidence, `interaction-resize-${width}-${theme}.json`),
          JSON.stringify({ heldCrosshair, replayCheck, releasedCrosshair }, null, 2),
        );
      }
    });
  }
}

for (const dpr of [1, 2] as const) {
  test.describe(`Pan liên tục khi đồng bộ kích thước · DPR ${dpr}`, () => {
    test.use({ deviceScaleFactor: dpr });

    for (const mode of ["mid-drag", "held-only", "after-up"] as const) {
      test(`Pan ${mode} ở 640px · light · DPR ${dpr}`, async ({ page }) => {
        await page.addInitScript(() => {
          const NativeResizeObserver = window.ResizeObserver;
          let hold = false;
          const pending: Array<() => void> = [];
          window.addEventListener("f09-hold-chart-resize", () => { hold = true; });
          window.addEventListener("f09-release-chart-resize", () => {
            hold = false;
            pending.splice(0).forEach((callback) => callback());
          });
          window.ResizeObserver = class extends NativeResizeObserver {
            constructor(callback: ResizeObserverCallback) {
              super((entries, observer) => {
                if (hold && entries.some((entry) => entry.target.matches(".chart-wrap"))) {
                  pending.push(() => callback(entries, observer));
                  document.documentElement.dataset.f09ChartResizePending = String(pending.length);
                } else {
                  callback(entries, observer);
                }
              });
            }
          };
        });

        await page.setViewportSize({ width: 1440, height: 875 });
        await installFixtures(page, true, "light");
        await page.goto("/#/bieu-do");
        await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
        const waitBufferSync = () => page.waitForFunction(() => {
          const canvas = document.querySelector<HTMLCanvasElement>(".chart-wrap > canvas");
          const chart = canvas?.parentElement;
          return canvas && chart && Math.abs(canvas.width - chart.getBoundingClientRect().width * devicePixelRatio) < 1;
        });
        await waitBufferSync();

        await page.evaluate(() => window.dispatchEvent(new Event("f09-hold-chart-resize")));
        await page.setViewportSize({ width: 640, height: 875 });
        await page.waitForFunction(() => Number(document.documentElement.dataset.f09ChartResizePending ?? 0) > 0);

        const box = await page.locator("#cv").boundingBox();
        if (!box) throw new Error("Canvas not visible");
        const startX = box.x + box.width * 0.45;
        const startY = box.y + box.height * 0.43;
        const endX = startX + 60;

        const inferOffset = async (pointerX: number) => {
          await page.mouse.move(pointerX, startY);
          await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
          return page.evaluate(({ px }) => {
            const canvas = document.querySelector<HTMLCanvasElement>("#cv")!;
            const rect = canvas.getBoundingClientRect();
            const logicalWidth = canvas.width / devicePixelRatio;
            const mx = ((px - rect.x) * logicalWidth) / rect.width;
            const openText = document.querySelector(".legend .num")?.textContent?.replace(/^O\s+/, "").replace(/\./g, "").replace(",", ".") ?? "";
            const openPrice = Number(openText);
            const idx = (openPrice - 3000) / 0.25;
            const offset = 80 - idx - (logicalWidth - 74 - mx) / 9 - 0.5;
            return { openPrice, idx, offset, logicalWidth };
          }, { px: pointerX });
        };

        await page.mouse.move(startX, startY);
        await page.mouse.down();
        await page.mouse.move(endX, startY, { steps: 5 });
        const before = await inferOffset(endX);

        if (mode === "mid-drag") {
          await page.evaluate(() => window.dispatchEvent(new Event("f09-release-chart-resize")));
          await waitBufferSync();
        } else if (mode === "after-up") {
          await page.mouse.up();
          await page.evaluate(() => window.dispatchEvent(new Event("f09-release-chart-resize")));
          await waitBufferSync();
        }

        const nextX = endX + 1;
        await page.mouse.move(nextX, startY);
        const after = await inferOffset(nextX);
        if (mode !== "after-up") await page.mouse.up();
        if (mode === "held-only") {
          await page.evaluate(() => window.dispatchEvent(new Event("f09-release-chart-resize")));
          await waitBufferSync();
        }

        const evidence = process.env.IPRM_F09_FIX3_EVIDENCE;
        if (evidence) {
          await mkdir(evidence, { recursive: true });
          await writeFile(join(evidence, `pan-${mode}-dpr${dpr}.json`), JSON.stringify({ before, after, delta: after.offset - before.offset }, null, 2));
        }

        expect(Math.abs(after.offset - before.offset), `Pan ${mode} DPR ${dpr} không nhảy offset`).toBeLessThanOrEqual(1.1);
      });
    }
  });
}

test("Nhãn chỉ báo cập nhật khi ẩn, gỡ và thêm lại trên màn hẹp", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 875 });
  await installFixtures(page, true, "light");
  await page.goto("/#/bieu-do");
  const chips = page.locator(".ind-legend .ichip");
  await expect(chips).toHaveCount(3);
  await page.getByRole("button", { name: "Ẩn SMA 20" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Hiện SMA 20" })).toBeVisible();
  await page.getByRole("button", { name: "Hiện SMA 20" }).press("Enter");
  await page.getByRole("button", { name: "Gỡ SMA 20" }).press("Enter");
  await expect(chips).toHaveCount(2);
  await page.getByRole("button", { name: /Chỉ báo/ }).click();
  await page.getByRole("menuitem", { name: /^SMA 20\s/ }).click();
  await page.keyboard.press("Escape");
  await expect(chips).toHaveCount(3);
  await expect(page.locator(".legend .num")).toHaveCount(5);
  const overlaps = await page.evaluate(() => Array.from(document.querySelectorAll(".legend .num")).flatMap((label) => {
    const a = label.getBoundingClientRect();
    return Array.from(document.querySelectorAll(".ind-legend .ichip")).filter((chip) => {
      const b = chip.getBoundingClientRect();
      return Math.min(a.right, b.right) > Math.max(a.left, b.left) && Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top);
    }).map((chip) => chip.textContent);
  }));
  expect(overlaps).toEqual([]);
});

async function saveEvidence(name: string, phase: string, page: Page, measurement: unknown) {
  if (!evidenceRoot) return;
  const directory = join(evidenceRoot, name);
  await mkdir(directory, { recursive: true });
  await writeFile(join(directory, `${phase}.json`), JSON.stringify(measurement, null, 2));
  if (name.includes("-375-") || name.includes("-640-")) {
    await page.screenshot({ path: join(directory, `${phase}.png`) });
  }

}

for (const [route, title] of screens) {
  for (const width of widths) {
    for (const theme of themes) {
      test(`${route} · ${width}px · ${theme} · tải đầu và đổi kích thước`, async ({ page }) => {
        await page.setViewportSize({ width, height: 875 });
        await installFixtures(page, route !== "dang-nhap", theme);
        await page.goto(`/#/${route}`);
        if (route === "dang-nhap") await expect(page.getByRole("heading", { name: title, exact: true })).toBeVisible();
        else await expect(page.locator(".topbar h1")).toHaveText(title);
        if (route === "bieu-do") await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
        await page.waitForLoadState("networkidle");
        for (const phase of ["initial", "resize"] as const) {
          if (phase === "resize") {
            await page.setViewportSize({ width: width === 1440 ? 375 : 1440, height: 875 });
            await page.setViewportSize({ width, height: 875 });
          }
          const m = await measure(page);
          await saveEvidence(`${route}-${width}-${theme}`, phase, page, m);
          expect.soft(m.document.scrollWidth, `${phase} document ${JSON.stringify(m.document)}`).toBeLessThanOrEqual(m.document.clientWidth);
          expect.soft(m.region, "Có vùng nội dung").not.toBeNull();
          if (m.region) expect.soft(m.region.scrollWidth, `${phase} vùng nội dung ${JSON.stringify(m.region)}`).toBeLessThanOrEqual(m.region.clientWidth + 1);
          if (route === "bieu-do") {
            expect.soft(m.chart?.width ?? 0, "Biểu đồ có chiều rộng").toBeGreaterThan(0);
            expect.soft(m.chart?.height ?? 0, "Biểu đồ có chiều cao").toBeGreaterThan(0);
            expect.soft(m.alert, "Có nút đặt cảnh báo").not.toBeNull();
            if (m.alert) {
              expect.soft(m.alert.x, "Nút trong màn hình").toBeGreaterThanOrEqual(0);
              expect.soft(m.alert.right, "Nút trong màn hình").toBeLessThanOrEqual(width + 1);
              expect.soft(m.alert.bottom, "Nút trong chiều cao").toBeLessThanOrEqual(876);
            }
          }
          if (width === 375 && route !== "dang-nhap") {
            expect.soft(m.nav?.bottom ?? 0, "Điều hướng ở đáy").toBeGreaterThanOrEqual(874);
          }
        }
      });
    }
  }
}

test("Đặt cảnh báo nhận bàn phím ở 375, 640, 900 và 1180 px", async ({ page }) => {
  await installFixtures(page, true, "light");
  for (const width of [375, 640, 900, 1180]) {
    await page.setViewportSize({ width, height: 875 });
    await page.goto("/#/bieu-do");
    const button = page.getByRole("button", { name: /Đặt cảnh báo/ });
    await expect(button).toBeInViewport({ ratio: 1 });
    await button.focus();
    await expect(button).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Đóng" }).click();
  }
});

test("Đặt cảnh báo thao tác chạm ở 375, 640, 900 và 1180 px", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, ignoreHTTPSErrors: true, hasTouch: true, isMobile: true, viewport: { width: 375, height: 875 } });
  try {
    const page = await context.newPage();
    await installFixtures(page, true, "dark");
    for (const width of [375, 640, 900, 1180]) {
      await page.setViewportSize({ width, height: 875 });
      await page.goto("/#/bieu-do");
      const button = page.getByRole("button", { name: /Đặt cảnh báo/ });
      await expect(button).toBeInViewport({ ratio: 1 });
      await button.tap();
      1
    await page.getByRole("dialog").getByRole("button", { name: "Đóng" }).click();
    }
  } finally { await context.close(); }
});

test("Giảm chuyển động dừng hoạt ảnh trên trang, focus nhìn thấy được ở 200%", async ({ page }) => {
  await page.setViewportSize({ width: 720, height: 438 });
  await installFixtures(page, true, "light");
  await page.goto("/#/ho-so");
  await expect(page.getByRole("heading", { name: "Tài khoản", exact: true })).toBeVisible();
  const content = page.locator(".page");
  await expect(content).toBeVisible();
  const motion = await content.evaluate((element) => ({
    name: getComputedStyle(element).animationName,
    running: element.getAnimations({ subtree: true }).filter((animation) => animation.playState === "running").length,
  }));
  expect(motion.name).toBe("none");
  expect(motion.running).toBe(0);
  await page.keyboard.press("Tab");
  const focus = await page.evaluate(() => {
    const style = getComputedStyle(document.activeElement!);
    return { style: style.outlineStyle, width: parseFloat(style.outlineWidth) };
  });
  expect(focus.style).not.toBe("none");
  expect(focus.width).toBeGreaterThanOrEqual(2);
  const size = await measure(page);
  expect(size.document.scrollWidth).toBeLessThanOrEqual(size.document.clientWidth);
  expect(size.region!.scrollWidth).toBeLessThanOrEqual(size.region!.clientWidth + 1);
});


test("Bảng rộng cuộn trong thẻ và vẫn truy cập được ở 375 và 640 px", async ({ page }) => {
  await installFixtures(page, true, "light");
  for (const route of ["giao-dich", "canh-bao", "bao-cao"]) {
    for (const width of [375, 640]) {
      await page.setViewportSize({ width, height: 875 });
      await page.goto("/#/" + route);
      const table = page.locator(".page table.tbl").first();
      await expect(table).toBeVisible();
      const result = await table.evaluate((element) => {
        let scroller: Element | null = element;
        while (scroller && scroller !== document.querySelector(".page")) {
          const style = getComputedStyle(scroller);
          if (/(auto|scroll)/.test(style.overflowX) && scroller.scrollWidth > scroller.clientWidth + 1) break;
          scroller = scroller.parentElement;
        }
        const page = document.querySelector(".page")!;
        if (!scroller || scroller === page) return { local: false, pageWidth: page.scrollWidth, client: page.clientWidth, moved: false };
        scroller.scrollLeft = scroller.scrollWidth;
        return { local: true, pageWidth: page.scrollWidth, client: page.clientWidth, moved: scroller.scrollLeft > 0 };
      });
      expect(result.pageWidth, route + " " + width + "px: vùng trang").toBeLessThanOrEqual(result.client + 1);
      if (width === 375) {
        expect(result.local, route + ": bảng rộng có vùng cuộn riêng").toBe(true);
        expect(result.moved, route + ": cuộn ngang thao tác được").toBe(true);
      }
    }
  }
});

test("Chữ thường trên các nền và trạng thái đạt tương phản 4,5:1", async ({ page }) => {
  await installFixtures(page, true, "dark");
  for (const theme of themes) {
    await page.goto("/#/ho-so");
    await expect(page.locator(".topbar")).toBeVisible();
    await page.evaluate((value) => { document.documentElement.dataset.theme = value; }, theme);
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    const ratios = await page.evaluate(() => {
      const parse = (value: string) => {
        const parts = value.match(/[\d.]+/g)?.map(Number) ?? [];
        return [parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0, parts[3] ?? 1];
      };
      const blend = (fg: number[], bg: number[]) => fg.slice(0, 3).map((v, i) => v * fg[3] + bg[i] * (1 - fg[3]));
      const luminance = (rgb: number[]) => {
        const [r, g, b] = rgb.map((v) => {
          const c = v / 255;
          return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      };
      const pairs = [
        ...["--s1", "--s2", "--s3"].flatMap((bg) => ["--tx", "--tx2", "--mut", "--up", "--dn", "--warn", "--acc"].map((fg) => [fg, bg])),
        ["--up", "--up-bg"], ["--dn", "--dn-bg"], ["--warn", "--warn-bg"], ["--acc-ink", "--acc"],
      ];
      return pairs.map(([fg, bg]) => {
        const outer = document.createElement("div");
        const inner = document.createElement("span");
        outer.style.backgroundColor = "var(--s1)";
        inner.style.backgroundColor = "var(" + bg + ")";
        inner.style.color = "var(" + fg + ")";
        outer.append(inner);
        document.body.append(outer);
        const back = blend(parse(getComputedStyle(inner).backgroundColor), parse(getComputedStyle(outer).backgroundColor));
        const front = blend(parse(getComputedStyle(inner).color), back);
        outer.remove();
        const a = luminance(front), b = luminance(back);
        return { pair: fg + " trên " + bg, ratio: (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) };
      });
    });
    if (evidenceRoot) {
      await mkdir(evidenceRoot, { recursive: true });
      await writeFile(join(evidenceRoot, "contrast-" + theme + ".json"), JSON.stringify(ratios, null, 2));
    }
    for (const { pair, ratio } of ratios) expect.soft(ratio, theme + " · " + pair).toBeGreaterThanOrEqual(4.5);
  }
});






test("Nhãn bảng dưới biểu đồ không bị cắt khi dùng bàn phím ở màn hẹp", async ({ page }) => {
  await installFixtures(page, true, "dark");
  for (const width of [375, 640]) {
    await page.setViewportSize({ width, height: 875 });
    await page.goto("/#/bieu-do");
    const tabs = page.getByRole("tablist", { name: "Bảng dưới biểu đồ" });
    await expect(tabs).toBeVisible();
    for (const name of ["Trình soạn script", "Kiểm thử chiến lược"]) {
      const tab = tabs.getByRole("tab", { name });
      await tab.focus();
      const size = await tab.evaluate((element) => ({
        scrollHeight: element.scrollHeight, clientHeight: element.clientHeight,
        scrollWidth: element.scrollWidth, clientWidth: element.clientWidth,
      }));
      expect(size.scrollHeight, name + ": nhãn không bị cắt theo chiều cao").toBeLessThanOrEqual(size.clientHeight + 1);
      expect(size.scrollWidth, name + ": nhãn không bị cắt theo chiều rộng").toBeLessThanOrEqual(size.clientWidth + 1);
      await tab.press("Enter");
      await expect(tab).toHaveAttribute("aria-selected", "true");
      if (name === "Trình soạn script") await expect(page.locator(".code-in")).toBeFocused();
    }
  }
});
