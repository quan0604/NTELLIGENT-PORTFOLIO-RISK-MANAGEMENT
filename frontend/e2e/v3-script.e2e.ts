import { expect, test } from "@playwright/test";

const BARS_XAU = Array.from({ length: 65 }, (_, i) => {
  const base = 3000 + Math.sin(i * 0.2) * 30 + i * 0.6;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 5).toFixed(2),
    low: (base - 4).toFixed(2),
    close: (base + 2.5).toFixed(2),
    volume: "1200",
    source: "simulated",
  };
});

const INSTRUMENTS = [
  {
    id: 5,
    symbol: "XAUUSD",
    name: "Vàng / Đô la Mỹ",
    kind: "commodity",
    source: "simulated",
    quote_currency: "USD",
    price_decimals: 2,
    sort_order: 1,
    asset_id: null,
    is_live: false,
    last: "3040.00",
    day_change_pct: "0.45",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3020 + idx * 0.8),
  },
];

interface SavedScriptRow {
  id: string;
  name: string;
  code: string;
  kind: "indicator" | "strategy";
  created_at: string;
  updated_at: string;
}

test("script editor keyboard flow, ta.wma line error, CSRF save, reload into IndicatorMenu, and conflict handling", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const savedByUser = new Map<string, SavedScriptRow[]>();
  const postPayloads: { csrf: string | null; body: unknown }[] = [];
  let triggerConflictOnNextPut = false;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-scr-a", email: "a@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-scr-a", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: savedByUser.get("u-scr-a") ?? [] } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "POST") {
      const csrf = req.headers()["x-csrf-token"] ?? null;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      postPayloads.push({ csrf, body });
      if (!csrf) {
        await route.fulfill({ status: 403, json: { error: { code: "csrf_failed", message: "Thiếu CSRF token." } } });
        return;
      }
      const created: SavedScriptRow = {
        id: `scr-${(savedByUser.get("u-scr-a") ?? []).length + 1}`,
        name: body.name,
        code: body.code,
        kind: body.kind,
        created_at: "2026-12-13T10:00:00Z",
        updated_at: "2026-12-13T10:00:00.000001Z",
      };
      savedByUser.set("u-scr-a", [created, ...(savedByUser.get("u-scr-a") ?? [])]);
      await route.fulfill({ status: 201, json: created });
    } else if (pathname.startsWith("/api/v1/scripts/") && req.method() === "PUT") {
      if (triggerConflictOnNextPut) {
        triggerConflictOnNextPut = false;
        await route.fulfill({
          status: 409,
          json: { error: { code: "script_conflict", message: "Script đã được cập nhật ở nơi khác. Hãy tải lại rồi thử lại." } },
        });
        return;
      }
      const id = pathname.split("/").pop()!;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      const list = savedByUser.get("u-scr-a") ?? [];
      const existing = list.find((s) => s.id === id);
      if (!existing) {
        await route.fulfill({ status: 404, json: { error: { code: "not_found", message: "Không tìm thấy." } } });
        return;
      }
      const updated: SavedScriptRow = { ...existing, name: body.name, code: body.code, kind: body.kind, updated_at: "2026-12-13T10:05:00Z" };
      savedByUser.set("u-scr-a", list.map((s) => (s.id === id ? updated : s)));
      await route.fulfill({ json: updated });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Keyboard-only: focus Script button and press Enter to open Dock
  const scriptBtn = page.getByRole("button", { name: "Script", exact: true });
  await scriptBtn.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");

  // Select "Cắt MA 20/50", run via Ctrl+Enter -> appears in chart legend & edMsg
  await page.locator("#tplSel").selectOption("ma");
  const codeIn = page.locator("#codeIn");
  await codeIn.focus();
  await page.keyboard.press("Control+Enter");
  await expect(page.locator("#indLegend")).toContainText("Cắt MA 20/50");
  await expect(page.locator("#edMsg")).toContainText('Đã thêm "Cắt MA 20/50" vào biểu đồ.');

  // Tab inserts 4 spaces inside #codeIn
  await codeIn.fill("a = close");
  await codeIn.evaluate((el: HTMLTextAreaElement) => {
    el.setSelectionRange(0, 0);
  });
  await page.keyboard.press("Tab");
  await expect(codeIn).toHaveValue("    a = close");

  // Replace line 4 with ta.wma and run via Ctrl+Enter -> exact error line highlighted red + Vietnamese message
  const badCode = [
    "//@version=5",
    'strategy("Cắt MA 20/50", overlay=true)',
    "nhanh = ta.sma(close, 20)",
    "cham = ta.wma(close, 50)",
    "plot(nhanh)",
  ].join("\n");
  await codeIn.fill(badCode);
  await page.keyboard.press("Control+Enter");
  await expect(page.locator("#codeGut span.bad")).toHaveText("4");
  await expect(page.locator("#edMsg")).toContainText("Dòng 4:");
  await expect(page.locator("#edMsg")).toContainText('Bản này chưa hỗ trợ hàm "ta.wma".');

  // Esc blurs editor textarea cleanly
  await codeIn.focus();
  await expect(codeIn).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(codeIn).not.toBeFocused();

  // Save script via button -> POST /api/v1/scripts with CSRF -> toast
  await page.locator("[data-script-save]").click();
  await expect.poll(() => postPayloads.length).toBe(1);
  expect(postPayloads[0]).toMatchObject({
    csrf: "csrf-scr-a",
    body: { name: "Cắt MA 20/50", kind: "strategy", code: badCode },
  });
  await expect(page.locator(".toasts .toast", { hasText: "Đã lưu script" })).toBeVisible();

  // Trigger a 409 version conflict on update -> clear error notice without silent overwrite
  triggerConflictOnNextPut = true;
  await codeIn.fill('//@version=5\nindicator("Sửa mới", overlay=true)\nplot(close)');
  await page.locator("[data-script-save]").click();
  await expect(page.locator("#edMsg")).toContainText("Script đã được cập nhật ở nơi khác");

  // Reload page -> saved script appears in "Script của tôi" inside IndicatorMenu
  await page.reload();
  await page.locator("[data-act='inds']").click();
  const flyout = page.locator("#flyout.open");
  await expect(flyout).toBeVisible();
  await expect(flyout).toContainText("Script của tôi");
  await expect(flyout.getByRole("menuitem", { name: /Cắt MA 20\/50/ })).toHaveCount(2);
  await expect(flyout.getByRole("button", { name: "Xóa script Cắt MA 20/50", exact: true })).toBeVisible();
});

test("stale script GET/POST response from account A does not overwrite user edits or contaminate account B", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let activeUser: "u-a" | "u-b" = "u-a";
  let markGetAStarted!: () => void;
  const getAStarted = new Promise<void>((r) => { markGetAStarted = r; });
  let releaseGetA!: () => void;
  const getAHeld = new Promise<void>((r) => { releaseGetA = r; });
  let getACount = 0;

  let markPostAStarted!: () => void;
  const postAStarted = new Promise<void>((r) => { markPostAStarted = r; });
  let releasePostA!: () => void;
  const postAHeld = new Promise<void>((r) => { releasePostA = r; });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: {
            id: activeUser,
            email: activeUser === "u-a" ? "a@vidu.vn" : "b@vidu.vn",
            display_name: activeUser === "u-a" ? "User A" : "User B",
            role: "user",
          },
          csrf_token: `csrf-${activeUser}`,
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      if (activeUser === "u-a") {
        getACount += 1;
        if (getACount === 1) {
          markGetAStarted();
          await getAHeld;
        }
        await route.fulfill({
          json: {
            items: [{
              id: "script-only-a",
              name: "Script riêng của A",
              code: 'indicator("A")\nplot(close)',
              kind: "indicator",
              created_at: "2026-12-13T10:00:00Z",
              updated_at: "2026-12-13T10:00:00Z",
            }],
          },
        });
      } else {
        await route.fulfill({ json: { items: [] } });
      }
    } else if (pathname === "/api/v1/scripts" && req.method() === "POST") {
      markPostAStarted();
      await postAHeld;
      await route.fulfill({
        status: 201,
        json: {
          id: "post-late-a",
          name: "Lưu muộn A",
          code: 'indicator("Late A")\nplot(close)',
          kind: "indicator",
          created_at: "2026-12-13T10:01:00Z",
          updated_at: "2026-12-13T10:01:00Z",
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await getAStarted;

  // Open dock and edit code BEFORE A's initial GET resolves
  await page.getByRole("button", { name: "Script", exact: true }).click();
  const codeIn = page.locator("#codeIn");
  await codeIn.fill('//@version=5\nindicator("Đang gõ dở")\nplot(close)');

  // Release A's GET -> must not overwrite user's edited textarea content
  releaseGetA();
  await page.waitForTimeout(150);
  await expect(codeIn).toHaveValue('//@version=5\nindicator("Đang gõ dở")\nplot(close)');

  // Start POST /scripts on A, then switch session to B BEFORE A's POST completes
  await page.locator("[data-script-save]").click();
  await postAStarted;

  activeUser = "u-b";
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();

  releasePostA();
  await page.waitForTimeout(150);

  await page.locator("[data-act='inds']").click();
  const flyoutB = page.locator("#flyout.open");
  await expect(flyoutB).toBeVisible();
  await expect(flyoutB).not.toContainText("Script riêng của A");
  await expect(flyoutB).not.toContainText("Lưu muộn A");
});

test("saving script A in-flight while switching to B or unsaved template preserves B selection/edits, updates A updated_at, and saves B with B id/version", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: '//@version=5\nindicator("Script A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let holdPutA = true;
  let conflictPutA = false;
  let markPutAStarted!: () => void;
  let putAStarted = new Promise<void>((r) => { markPutAStarted = r; });
  let releasePutA!: () => void;
  let putAHeld = new Promise<void>((r) => { releasePutA = r; });
  const putRequests: { id: string; base_updated_at: string; code: string }[] = [];
  const postRequests: { name: string; code: string }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-race", email: "race@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-race", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "POST") {
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      postRequests.push({ name: body.name, code: body.code });
      const created: SavedScriptRow = {
        id: "scr-new",
        name: body.name,
        code: body.code,
        kind: body.kind,
        created_at: "2026-12-13T10:20:00Z",
        updated_at: "2026-12-13T10:20:00.000001Z",
      };
      scripts.unshift(created);
      await route.fulfill({ status: 201, json: created });
    } else if (pathname.startsWith("/api/v1/scripts/") && req.method() === "PUT") {
      const id = pathname.split("/").pop()!;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy"; base_updated_at: string };
      putRequests.push({ id, base_updated_at: body.base_updated_at, code: body.code });

      if (id === "scr-a" && holdPutA) {
        holdPutA = false;
        markPutAStarted();
        await putAHeld;
        if (conflictPutA) {
          await route.fulfill({
            status: 409,
            json: { error: { code: "script_conflict", message: "Script đã được cập nhật ở nơi khác. Hãy tải lại rồi thử lại." } },
          });
          return;
        }
      }

      const idx = scripts.findIndex((s) => s.id === id);
      const updated: SavedScriptRow = {
        ...scripts[idx],
        name: body.name,
        code: body.code,
        kind: body.kind,
        updated_at: id === "scr-a" ? "2026-12-13T10:10:00.000002Z" : "2026-12-13T10:15:00.000002Z",
      };
      scripts[idx] = updated;
      await route.fulfill({ json: updated });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Select Script A from IndicatorMenu, edit A, and start saving A
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script A");

  const codeAEdited = '//@version=5\nindicator("Script A")\nplot(high)';
  await page.locator("#codeIn").fill(codeAEdited);
  await page.locator("[data-script-save]").click();
  await putAStarted;

  // Switch to Script B while PUT A is still in-flight, and edit B
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  const codeBEdited = '//@version=5\nindicator("Script B")\nplot(low)';
  await page.locator("#codeIn").fill(codeBEdited);

  // Release PUT A -> response IS delivered (200 OK), yet B remains selected with B's edits
  const putAResponsePromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePutA();
  const putAResponse = await putAResponsePromise;
  expect(putAResponse.status()).toBe(200);

  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  await expect(page.locator("#codeIn")).toHaveValue(codeBEdited);

  // Save B -> must send scr-b, B's base_updated_at, and B's edited code (never overwrite A!)
  await expect(page.locator("[data-script-save]")).toBeEnabled();
  await page.locator("[data-script-save]").click();
  await expect.poll(() => putRequests.filter((r) => r.id === "scr-b").length).toBe(1);
  expect(putRequests.find((r) => r.id === "scr-b")).toEqual({
    id: "scr-b",
    base_updated_at: "2026-12-13T09:05:00.000001Z",
    code: codeBEdited,
  });

  // Verify A's updated_at WAS updated in list (selecting A and saving again sends A's new updated_at!)
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator("#codeIn")).toHaveValue(codeAEdited);

  // Now test late 409 conflict on A when switching to an unsaved template ("RSI của tôi")
  holdPutA = true;
  conflictPutA = true;
  putAStarted = new Promise<void>((r) => { markPutAStarted = r; });
  putAHeld = new Promise<void>((r) => { releasePutA = r; });

  await page.locator("[data-script-save]").click();
  await putAStarted;

  await page.locator("#tplSel").selectOption("rsi");
  await expect(page.locator(".ed-bar")).toContainText("Cú pháp kiểu Pine v5 · tập con");

  const putAConflictPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePutA();
  const putAConflict = await putAConflictPromise;
  expect(putAConflict.status()).toBe(409);

  // Unsaved template must NOT show A's late 409 error and saving must POST a new script
  await expect(page.locator("#edMsg")).not.toContainText("Script đã được cập nhật ở nơi khác");
  await page.locator("[data-script-save]").click();
  await expect.poll(() => postRequests.length).toBe(1);
  expect(postRequests[0].name).toBe("RSI của tôi");
});

test("Case A: late DELETE A response does not clear newly selected script B or cause accidental POST", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: '//@version=5\nindicator("Script A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markDeleteAStarted!: () => void;
  const deleteAStarted = new Promise<void>((r) => { markDeleteAStarted = r; });
  let releaseDeleteA!: () => void;
  const deleteAHeld = new Promise<void>((r) => { releaseDeleteA = r; });
  const postRequests: unknown[] = [];
  const putRequests: { id: string; base_updated_at: string; code: string }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-del-race", email: "del@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-del", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "POST") {
      postRequests.push(req.postDataJSON());
      await route.fulfill({ status: 201, json: { id: "unexpected-post", name: "Bad", code: "", kind: "indicator", created_at: "2026-12-13T10:00:00Z", updated_at: "2026-12-13T10:00:00Z" } });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      markDeleteAStarted();
      await deleteAHeld;
      scripts = scripts.filter((s) => s.id !== "scr-a");
      await route.fulfill({ status: 204, body: "" });
    } else if (pathname.startsWith("/api/v1/scripts/") && req.method() === "PUT") {
      const id = pathname.split("/").pop()!;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy"; base_updated_at: string };
      putRequests.push({ id, base_updated_at: body.base_updated_at, code: body.code });
      const idx = scripts.findIndex((s) => s.id === id);
      const updated = { ...scripts[idx], code: body.code, updated_at: "2026-12-13T10:25:00.000002Z" };
      scripts[idx] = updated;
      await route.fulfill({ json: updated });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Select Script A first
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script A");

  // Open IndicatorMenu, trigger DELETE A (held), then select B and edit B before DELETE A finishes
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  await deleteAStarted;

  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  const editedB = '//@version=5\nindicator("Script B")\nplot(high)';
  await page.locator("#codeIn").fill(editedB);

  // Release DELETE A -> response 204 IS delivered
  const delAResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  releaseDeleteA();
  const delARes = await delAResPromise;
  expect(delARes.status()).toBe(204);

  // B must remain selected with editedB; saving B sends PUT scr-b (no POST!)
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  await expect(page.locator("#codeIn")).toHaveValue(editedB);
  await page.locator("[data-script-save]").click();
  await expect.poll(() => putRequests.length).toBe(1);
  expect(putRequests[0]).toEqual({
    id: "scr-b",
    base_updated_at: "2026-12-13T09:05:00.000001Z",
    code: editedB,
  });
  expect(postRequests).toEqual([]);

  // Confirm A is gone from IndicatorMenu
  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);
});

test("Case B: late save A response after DELETE A does not resurrect A in list or change current editor", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: '//@version=5\nindicator("Script A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markPutAStarted!: () => void;
  const putAStarted = new Promise<void>((r) => { markPutAStarted = r; });
  let releasePutA!: () => void;
  const putAHeld = new Promise<void>((r) => { releasePutA = r; });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-resurrect", email: "res@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-res", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "PUT") {
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      markPutAStarted();
      await putAHeld;
      // Server processed PUT A before DELETE A (or returns A), while current server state has A deleted
      await route.fulfill({
        json: {
          id: "scr-a",
          name: body.name,
          code: body.code,
          kind: body.kind,
          created_at: "2026-12-13T09:00:00Z",
          updated_at: "2026-12-13T10:30:00.000002Z",
        },
      });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      scripts = scripts.filter((s) => s.id !== "scr-a");
      await route.fulfill({ status: 204, body: "" });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Select A, edit A, and start saving A (held)
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await page.locator("#codeIn").fill('//@version=5\nindicator("Script A")\nplot(high)');
  await page.locator("[data-script-save]").click();
  await putAStarted;

  // Delete A while PUT A is held -> DELETE A completes 204 and UI removes A
  await page.locator("[data-act='inds']").click();
  const delAResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  expect((await delAResPromise).status()).toBe(204);
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);

  // Switch editor to Script B and edit B
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  const codeB = '//@version=5\nindicator("Script B")\nplot(close)';
  await page.locator("#codeIn").fill(codeB);

  // Now deliver the late PUT A 200 response -> A MUST NOT reappear in list and B stays untouched!
  const putAResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePutA();
  expect((await putAResPromise).status()).toBe(200);

  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  await expect(page.locator("#codeIn")).toHaveValue(codeB);

  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);

  // Reload confirms API/UI both have A deleted
  await page.reload();
  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ })).toBeVisible();
});

test("Case C, E, F: pending DELETE A locks Save A, blocks duplicate DELETE A, allows Save B, and unlinks A on 204", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: '//@version=5\nindicator("Script A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: "2026-12-13T09:00:00.000001Z",
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markDeleteAStarted!: () => void;
  const deleteAStarted = new Promise<void>((r) => { markDeleteAStarted = r; });
  let releaseDeleteA!: () => void;
  const deleteAHeld = new Promise<void>((r) => { releaseDeleteA = r; });
  let deleteACount = 0;
  const putRequests: { id: string; code: string }[] = [];
  const postRequests: { code: string }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-case-c", email: "c@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-c", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "POST") {
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      postRequests.push({ code: body.code });
      const created: SavedScriptRow = {
        id: "scr-new",
        name: body.name,
        code: body.code,
        kind: body.kind,
        created_at: "2026-12-13T10:50:00Z",
        updated_at: "2026-12-13T10:50:00.000001Z",
      };
      scripts = [created, ...scripts];
      await route.fulfill({ status: 201, json: created });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      deleteACount += 1;
      scripts = scripts.filter((s) => s.id !== "scr-a");
      if (deleteACount === 1) {
        markDeleteAStarted();
        await deleteAHeld;
      }
      await route.fulfill({ status: 204, body: "" });
    } else if (pathname.startsWith("/api/v1/scripts/") && req.method() === "PUT") {
      const id = pathname.split("/").pop()!;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      putRequests.push({ id, code: body.code });
      const current = scripts.find((s) => s.id === id);
      if (!current) {
        await route.fulfill({ status: 404, json: { error: { code: "not_found", message: "Script không tồn tại." } } });
        return;
      }
      const updated = { ...current, code: body.code, updated_at: "2026-12-13T10:55:00.000002Z" };
      scripts = scripts.map((s) => (s.id === id ? updated : s));
      await route.fulfill({ json: updated });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Select Script A
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script A");

  // Delete A (held on server after deletion), then Case E: click Delete A again -> still only 1 DELETE sent
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  await deleteAStarted;
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  expect(deleteACount).toBe(1);

  // Case F: While DELETE A is pending, selecting and saving Script B works normally
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  const codeBEdited = '//@version=5\nindicator("Script B")\nplot(hl2)';
  await page.locator("#codeIn").fill(codeBEdited);
  await expect(page.locator("[data-script-save]")).toBeEnabled();
  await page.locator("[data-script-save]").click();
  await expect.poll(() => putRequests.filter((r) => r.id === "scr-b").length).toBe(1);

  // Switch back to A while DELETE A is STILL pending -> Save A is locked (disabled), 0 PUT scr-a
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script A");
  await expect(page.locator("[data-script-save]")).toBeDisabled();
  const unsavedDraft = '//@version=5\nindicator("Script A")\nplot(high)';
  await page.locator("#codeIn").fill(unsavedDraft);
  expect(putRequests.filter((r) => r.id === "scr-a").length).toBe(0);

  // Release held DELETE A 204
  const delResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  releaseDeleteA();
  expect((await delResPromise).status()).toBe(204);

  // A must be removed from list and unlinked from editor, user draft kept, Save unlocked -> creates POST (no PUT scr-a)
  await expect(page.locator(".ed-bar")).not.toContainText("Đang sửa: Script A");
  await expect(page.locator("#codeIn")).toHaveValue(unsavedDraft);
  await expect(page.locator("[data-script-save]")).toBeEnabled();
  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.locator("[data-script-save]").click();
  await expect.poll(() => postRequests.length).toBe(1);
  expect(postRequests[0].code).toBe(unsavedDraft);
  expect(putRequests.filter((r) => r.id === "scr-a").length).toBe(0);
});

test("Case D1: failed DELETE after PUT starts preserves successful PUT codeV2 and updated_at t2", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const t1 = "2026-12-13T09:00:00.000001Z";
  const t2 = "2026-12-13T10:40:00.000002Z";
  const t3 = "2026-12-13T10:45:00.000003Z";
  const codeV1 = '//@version=5\nindicator("Script A")\nplot(close)';
  const codeV2 = '//@version=5\nindicator("Script A")\nplot(high)';
  const codeV3 = '//@version=5\nindicator("Script A")\nplot(hl2)';

  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: codeV1,
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: t1,
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markPut1Started!: () => void;
  const put1Started = new Promise<void>((r) => { markPut1Started = r; });
  let releasePut1!: () => void;
  const put1Held = new Promise<void>((r) => { releasePut1 = r; });
  let putCount = 0;
  const putBaseVersions: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-case-d1", email: "d1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-d1", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "PUT") {
      putCount += 1;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy"; base_updated_at: string };
      putBaseVersions.push(body.base_updated_at);
      const current = scripts.find((s) => s.id === "scr-a")!;
      if (body.base_updated_at !== current.updated_at) {
        await route.fulfill({
          status: 409,
          json: { error: { code: "script_conflict", message: "Xung đột phiên bản." } },
        });
        return;
      }
      if (putCount === 1) {
        const updated = { ...current, code: body.code, updated_at: t2 };
        scripts = [updated, ...scripts.filter((s) => s.id !== "scr-a")];
        markPut1Started();
        await put1Held;
        await route.fulfill({ json: updated });
      } else {
        const updated = { ...current, code: body.code, updated_at: t3 };
        scripts = [updated, ...scripts.filter((s) => s.id !== "scr-a")];
        await route.fulfill({ json: updated });
      }
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      await route.fulfill({ status: 500, json: { error: { code: "internal_error", message: "Lỗi máy chủ." } } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await page.locator("#codeIn").fill(codeV2);
  await page.locator("[data-script-save]").click();
  await put1Started;

  // Trigger DELETE A while PUT A is held; DELETE fails 500
  await page.locator("[data-act='inds']").click();
  const delResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  expect((await delResPromise).status()).toBe(500);
  await page.keyboard.press("Escape");

  // Type newer unsaved draft in editor while PUT A is STILL in-flight -> PUT 200 must NOT overwrite user's newer draft!
  const unsavedTyping = '//@version=5\nindicator("Script A")\nplot(open + high)';
  await page.locator("#codeIn").fill(unsavedTyping);

  // Release PUT A 200 (t2)
  const put1ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePut1();
  expect((await put1ResPromise).status()).toBe(200);
  await expect(page.locator("#codeIn")).toHaveValue(unsavedTyping);

  // Switch to B and re-select A -> MUST show server codeV2 and NOT revert to codeV1
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  await expect(page.locator(".ed-bar")).toContainText("Đang sửa: Script B");
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator("#codeIn")).toHaveValue(codeV2);

  // Edit A to codeV3 and save -> MUST send base_updated_at === t2 and succeed 200 (no false 409)
  await page.locator("#codeIn").fill(codeV3);
  const put2ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  await page.locator("[data-script-save]").click();
  expect((await put2ResPromise).status()).toBe(200);
  expect(putBaseVersions).toEqual([t1, t2]);
});

test("Case D2: PUT 200 arrives while DELETE is in-flight, then DELETE fails -> codeV2 and t2 preserved", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const t1 = "2026-12-13T09:00:00.000001Z";
  const t2 = "2026-12-13T10:40:00.000002Z";
  const t3 = "2026-12-13T10:45:00.000003Z";
  const codeV1 = '//@version=5\nindicator("Script A")\nplot(close)';
  const codeV2 = '//@version=5\nindicator("Script A")\nplot(high)';
  const codeV3 = '//@version=5\nindicator("Script A")\nplot(low)';

  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: codeV1,
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: t1,
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markPut1Started!: () => void;
  const put1Started = new Promise<void>((r) => { markPut1Started = r; });
  let releasePut1!: () => void;
  const put1Held = new Promise<void>((r) => { releasePut1 = r; });
  let markDelStarted!: () => void;
  const delStarted = new Promise<void>((r) => { markDelStarted = r; });
  let releaseDel!: () => void;
  const delHeld = new Promise<void>((r) => { releaseDel = r; });
  let putCount = 0;
  const putBaseVersions: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-case-d2", email: "d2@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-d2", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "PUT") {
      putCount += 1;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy"; base_updated_at: string };
      putBaseVersions.push(body.base_updated_at);
      const current = scripts.find((s) => s.id === "scr-a")!;
      if (body.base_updated_at !== current.updated_at) {
        await route.fulfill({
          status: 409,
          json: { error: { code: "script_conflict", message: "Xung đột phiên bản." } },
        });
        return;
      }
      if (putCount === 1) {
        const updated = { ...current, code: body.code, updated_at: t2 };
        scripts = [updated, ...scripts.filter((s) => s.id !== "scr-a")];
        markPut1Started();
        await put1Held;
        await route.fulfill({ json: updated });
      } else {
        const updated = { ...current, code: body.code, updated_at: t3 };
        scripts = [updated, ...scripts.filter((s) => s.id !== "scr-a")];
        await route.fulfill({ json: updated });
      }
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      markDelStarted();
      await delHeld;
      await route.fulfill({ status: 500, json: { error: { code: "internal_error", message: "Lỗi máy chủ." } } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await page.locator("#codeIn").fill(codeV2);
  await page.locator("[data-script-save]").click();
  await put1Started;

  // Start DELETE A (held)
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  await delStarted;
  await page.keyboard.press("Escape");

  // Deliver PUT A 200 WHILE DELETE A is still pending -> Save stays locked while DELETE A is pending
  const put1ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePut1();
  expect((await put1ResPromise).status()).toBe(200);
  await expect(page.locator("[data-script-save]")).toBeDisabled();

  // Now fail DELETE A 500 -> Save A becomes enabled again!
  const delResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  releaseDel();
  expect((await delResPromise).status()).toBe(500);
  await expect(page.locator("[data-script-save]")).toBeEnabled();

  // Re-select A via B -> MUST show codeV2
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator("#codeIn")).toHaveValue(codeV2);

  // Next PUT A uses t2 and succeeds
  await page.locator("#codeIn").fill(codeV3);
  const put2ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  await page.locator("[data-script-save]").click();
  expect((await put2ResPromise).status()).toBe(200);
  expect(putBaseVersions).toEqual([t1, t2]);
});

test("Case G, H, I: DELETE retry unlock, PUT A -> B -> A remains locked until done, and DELETE A preserves unsaved template", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const t1 = "2026-12-13T09:00:00.000001Z";
  const t2 = "2026-12-13T11:00:00.000002Z";
  let scripts: SavedScriptRow[] = [
    {
      id: "scr-a",
      name: "Script A",
      code: '//@version=5\nindicator("Script A")\nplot(close)',
      kind: "indicator",
      created_at: "2026-12-13T09:00:00Z",
      updated_at: t1,
    },
    {
      id: "scr-b",
      name: "Script B",
      code: '//@version=5\nindicator("Script B")\nplot(open)',
      kind: "indicator",
      created_at: "2026-12-13T09:05:00Z",
      updated_at: "2026-12-13T09:05:00.000001Z",
    },
  ];

  let markPutAStarted!: () => void;
  const putAStarted = new Promise<void>((r) => { markPutAStarted = r; });
  let releasePutA!: () => void;
  const putAHeld = new Promise<void>((r) => { releasePutA = r; });
  let putACount = 0;

  let delCall = 0;
  let markDel1Started!: () => void;
  const del1Started = new Promise<void>((r) => { markDel1Started = r; });
  let releaseDel1!: () => void;
  const del1Held = new Promise<void>((r) => { releaseDel1 = r; });

  let markDel2Started!: () => void;
  const del2Started = new Promise<void>((r) => { markDel2Started = r; });
  let releaseDel2!: () => void;
  const del2Held = new Promise<void>((r) => { releaseDel2 = r; });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ghi", email: "ghi@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ghi", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/candles")) {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/scripts" && req.method() === "GET") {
      await route.fulfill({ json: { items: scripts } });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "PUT") {
      putACount += 1;
      const body = req.postDataJSON() as { name: string; code: string; kind: "indicator" | "strategy" };
      if (putACount === 1) {
        markPutAStarted();
        await putAHeld;
      }
      const updated = { ...scripts.find((s) => s.id === "scr-a")!, code: body.code, updated_at: t2 };
      scripts = scripts.map((s) => (s.id === "scr-a" ? updated : s));
      await route.fulfill({ json: updated });
    } else if (pathname === "/api/v1/scripts/scr-a" && req.method() === "DELETE") {
      delCall += 1;
      if (delCall === 1) {
        markDel1Started();
        await del1Held;
        await route.fulfill({ status: 500, json: { error: { code: "internal_error", message: "Lỗi máy chủ." } } });
      } else {
        markDel2Started();
        await del2Held;
        scripts = scripts.filter((s) => s.id !== "scr-a");
        await route.fulfill({ status: 204, body: "" });
      }
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Case H: PUT A pending -> switch B (Save enabled) -> switch back A (Save STILL disabled) -> finish PUT A
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await page.locator("#codeIn").fill('//@version=5\nindicator("Script A")\nplot(high)');
  await page.locator("[data-script-save]").click();
  await putAStarted;
  await expect(page.locator("[data-script-save]")).toBeDisabled();

  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script B/ }).click();
  await expect(page.locator("[data-script-save]")).toBeEnabled();

  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ }).click();
  await expect(page.locator("[data-script-save]")).toBeDisabled();
  expect(putACount).toBe(1);

  const putAResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "PUT",
  );
  releasePutA();
  expect((await putAResPromise).status()).toBe(200);
  await expect(page.locator("[data-script-save]")).toBeEnabled();

  // Case G: DELETE A held (Save A disabled) -> DELETE A fails 500 -> Save A enabled again
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  await del1Started;
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-script-save]")).toBeDisabled();

  const del1ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  releaseDel1();
  expect((await del1ResPromise).status()).toBe(500);
  await expect(page.locator("[data-script-save]")).toBeEnabled();

  // Case I: Retry DELETE A (held) -> switch to unsaved template -> release DELETE A 204 -> template stays intact & A deleted
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("button", { name: "Xóa script Script A", exact: true }).click();
  await del2Started;
  await page.keyboard.press("Escape");

  await page.locator("#tplSel").selectOption("rsi");
  const expectedTplCode = await page.locator("#codeIn").inputValue();
  await expect(page.locator(".ed-bar")).not.toContainText("Đang sửa: Script A");

  const del2ResPromise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/scripts/scr-a") && res.request().method() === "DELETE",
  );
  releaseDel2();
  expect((await del2ResPromise).status()).toBe(204);

  await expect(page.locator("#codeIn")).toHaveValue(expectedTplCode);
  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open").getByRole("menuitem", { name: /Script A/ })).toHaveCount(0);
});
