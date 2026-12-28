import { expect, test, type Page } from "@playwright/test";

function gate() {
  let release!: () => void;
  const promise = new Promise<void>((resolve) => {
    release = resolve;
  });
  return { promise, release };
}

interface SessionFixture {
  id: string;
  channel: "drawer";
  title: string;
  message_count: number;
  preview: string;
  match_snippet: string | null;
  created_at: string;
  updated_at: string;
}

const LATEST_SESSION: SessionFixture = {
  id: "s-latest",
  channel: "drawer",
  title: "Phiên mới nhất",
  message_count: 2,
  preview: "Nội dung phiên mới nhất",
  match_snippet: null,
  created_at: "2026-12-27T09:00:00Z",
  updated_at: "2026-12-27T09:10:00Z",
};

const OTHER_SESSION: SessionFixture = {
  id: "s-other",
  channel: "drawer",
  title: "Phiên khác",
  message_count: 2,
  preview: "Nội dung phiên khác",
  match_snippet: null,
  created_at: "2026-12-27T08:00:00Z",
  updated_at: "2026-12-27T08:10:00Z",
};

function detailPayload(session: SessionFixture, assistantText: string) {
  return {
    session,
    messages: [
      { id: `${session.id}-u1`, role: "user", content: `Hỏi ${session.title}`, created_at: session.created_at },
      { id: `${session.id}-a1`, role: "assistant", content: assistantText, created_at: session.updated_at },
    ],
  };
}

async function installBaseRoutes(
  page: Page,
  options: {
    sessions: SessionFixture[];
    onDetail?: (
      id: string,
      attempt: number,
      fulfill: (body: unknown) => Promise<void>,
    ) => Promise<void>;
  },
) {
  const detailCalls: string[] = [];
  const listCalls: number[] = [];
  const detailAttempts = new Map<string, number>();

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;

    if (path === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: {
            id: "u-qa05",
            email: "qa05@example.test",
            display_name: "QA User",
            role: "user",
          },
          csrf_token: "csrf-qa05",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
      return;
    }
    if (path === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
      return;
    }
    if (path === "/api/v1/profile") {
      await route.fulfill({
        json: { notify_email: true, notify_in_app: true, assistant_enabled: true },
      });
      return;
    }
    if (path === "/api/v1/ai-chat/health") {
      await route.fulfill({
        json: {
          status: "connected",
          host: "ai.example.test",
          latency_ms: 42,
          model: "test-model",
        },
      });
      return;
    }
    if (path === "/api/v1/ai-chat/sessions" && req.method() === "GET") {
      listCalls.push(Date.now());
      await route.fulfill({ json: { items: options.sessions } });
      return;
    }
    const detailMatch = path.match(/^\/api\/v1\/ai-chat\/sessions\/([^/]+)$/);
    if (detailMatch && req.method() === "GET") {
      const id = decodeURIComponent(detailMatch[1]);
      detailCalls.push(id);
      const attempt = (detailAttempts.get(id) ?? 0) + 1;
      detailAttempts.set(id, attempt);
      const fulfill = async (body: unknown) => {
        try {
          await route.fulfill({ json: body });
        } catch {
          // Request may already be aborted when drawer closed.
        }
      };
      if (options.onDetail) {
        await options.onDetail(id, attempt, fulfill);
        return;
      }
      const session = options.sessions.find((item) => item.id === id) ?? LATEST_SESSION;
      const text = id === OTHER_SESSION.id ? "Trả lời từ phiên khác" : "Trả lời từ phiên mới nhất";
      await fulfill(detailPayload(session, text));
      return;
    }
    if (path === "/api/v1/stream") {
      await route.fulfill({ status: 200, contentType: "text/event-stream", body: ": ok\n\n" });
      return;
    }
    if (path === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
      return;
    }
    if (path === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [] } });
      return;
    }
    if (req.method() !== "GET") {
      await route.fulfill({ status: 204 });
      return;
    }
    await route.fulfill({ json: { items: [] } });
  });

  return { detailCalls, listCalls };
}

async function openDrawer(page: Page) {
  await page.getByRole("button", { name: /Trợ lý AI/i }).click();
  await expect(page.getByRole("dialog", { name: "Trợ lý AI" })).toBeVisible();
}

async function closeDrawer(page: Page) {
  await page.getByRole("button", { name: "Đóng trợ lý AI" }).click();
  await expect(page.getByRole("dialog", { name: "Trợ lý AI" })).toBeHidden();
}

test("reopening drawer while latest session detail is pending retries and displays session", async ({ page }) => {
  const firstStarted = gate();
  const firstRelease = gate();
  const secondRelease = gate();

  const tracker = await installBaseRoutes(page, {
    sessions: [LATEST_SESSION, OTHER_SESSION],
    onDetail: async (id, attempt, fulfill) => {
      if (id === LATEST_SESSION.id && attempt === 1) {
        firstStarted.release();
        await firstRelease.promise;
        await fulfill(detailPayload(LATEST_SESSION, "Phản hồi cũ bị hủy"));
        return;
      }
      if (id === LATEST_SESSION.id && attempt === 2) {
        await secondRelease.promise;
        await fulfill(detailPayload(LATEST_SESSION, "Trả lời mới nhất sau khi mở lại"));
        return;
      }
      await fulfill(detailPayload(OTHER_SESSION, "Trả lời từ phiên khác"));
    },
  });

  await page.goto("/");
  await openDrawer(page);
  await firstStarted.promise;

  // Close drawer while first detail request is still in flight.
  await closeDrawer(page);
  firstRelease.release();

  // Reopen drawer: must send a second detail request and render the session content.
  await openDrawer(page);
  await expect.poll(() => tracker.detailCalls.filter((id) => id === LATEST_SESSION.id).length).toBe(2);

  secondRelease.release();
  await expect(page.getByRole("dialog", { name: "Trợ lý AI" })).toContainText("Trả lời mới nhất sau khi mở lại");
});

test("normal open loads latest session and empty list does not call detail or loop", async ({ page }) => {
  const populated = await installBaseRoutes(page, {
    sessions: [LATEST_SESSION],
  });

  await page.goto("/");
  await openDrawer(page);
  await expect(page.getByRole("dialog", { name: "Trợ lý AI" })).toContainText("Trả lời từ phiên mới nhất");
  expect(populated.detailCalls).toEqual([LATEST_SESSION.id]);

  // Empty session list on fresh page.
  await page.unroute("**/api/v1/**");
  const empty = await installBaseRoutes(page, {
    sessions: [],
  });
  await page.goto("/");
  await openDrawer(page);
  await closeDrawer(page);
  await openDrawer(page);
  expect(empty.detailCalls).toEqual([]);
  expect(empty.listCalls.length).toBe(1);
});

test("manual session selection while initial load is pending ignores late response", async ({ page }) => {
  const initialStarted = gate();
  const initialRelease = gate();

  await installBaseRoutes(page, {
    sessions: [LATEST_SESSION, OTHER_SESSION],
    onDetail: async (id, _attempt, fulfill) => {
      if (id === LATEST_SESSION.id) {
        initialStarted.release();
        await initialRelease.promise;
        await fulfill(detailPayload(LATEST_SESSION, "NỘI DUNG TRỄ KHÔNG ĐƯỢC GHI ĐÈ"));
        return;
      }
      await fulfill(detailPayload(OTHER_SESSION, "Nội dung phiên khác đã chọn"));
    },
  });

  await page.goto("/");
  await openDrawer(page);
  await initialStarted.promise;

  // Open sessions panel and pick the other session manually.
  await page.getByRole("button", { name: /Phiên chat/i }).click();
  await page.locator(".ai-session-main", { hasText: "Phiên khác" }).click();

  const drawer = page.getByRole("dialog", { name: "Trợ lý AI" });
  await expect(drawer).toContainText("Nội dung phiên khác đã chọn");

  // Release late response from initial auto-restore.
  initialRelease.release();
  await page.waitForTimeout(100);
  await expect(drawer).toContainText("Nội dung phiên khác đã chọn");
  await expect(drawer).not.toContainText("NỘI DUNG TRỄ KHÔNG ĐƯỢC GHI ĐÈ");
});

test("clicking new chat while initial load is pending stays blank even after close and reopen", async ({ page }) => {
  const initialStarted = gate();
  const initialRelease = gate();

  const tracker = await installBaseRoutes(page, {
    sessions: [LATEST_SESSION],
    onDetail: async (id, _attempt, fulfill) => {
      initialStarted.release();
      await initialRelease.promise;
      await fulfill(detailPayload(LATEST_SESSION, "NỘI DUNG CŨ KHÔNG ĐƯỢC TỰ KHÔI PHỤC"));
    },
  });

  await page.goto("/");
  await openDrawer(page);
  await initialStarted.promise;

  await page.getByRole("button", { name: "+ Chat mới" }).click();
  initialRelease.release();

  const drawer = page.getByRole("dialog", { name: "Trợ lý AI" });
  await closeDrawer(page);
  await openDrawer(page);

  await expect(drawer).not.toContainText("NỘI DUNG CŨ KHÔNG ĐƯỢC TỰ KHÔI PHỤC");
  expect(tracker.detailCalls.length).toBe(1);
});

test("reopening drawer while sessions panel is open does not fire redundant auto-restore requests", async ({ page }) => {
  const initialStarted = gate();
  const initialRelease = gate();

  const tracker = await installBaseRoutes(page, {
    sessions: [LATEST_SESSION, OTHER_SESSION],
    onDetail: async (id, attempt, fulfill) => {
      if (id === LATEST_SESSION.id && attempt === 1) {
        initialStarted.release();
        await initialRelease.promise;
        await fulfill(detailPayload(LATEST_SESSION, "Lần 1 bị hủy"));
        return;
      }
      await fulfill(detailPayload(LATEST_SESSION, "Khôi phục sau khi đóng danh sách phiên"));
    },
  });

  await page.goto("/");
  await openDrawer(page);
  await initialStarted.promise;

  // Open sessions panel while initial detail load is still pending.
  await page.getByRole("button", { name: /Phiên chat/i }).click();
  initialRelease.release();
  await expect(page.locator(".ai-session-main", { hasText: "Phiên mới nhất" })).toBeVisible();

  const listCallsBeforeReopen = tracker.listCalls.length;
  await closeDrawer(page);
  await openDrawer(page);
  await expect(page.locator(".ai-session-main", { hasText: "Phiên mới nhất" })).toBeVisible();

  // Only the sessions panel refresh should run (1 list call), NOT an aborted auto-restore list call + panel call (2).
  expect(tracker.listCalls.length - listCallsBeforeReopen).toBe(1);

  // Closing sessions panel now completes initial restore of the latest session.
  await page.getByRole("button", { name: /Phiên chat/i }).click();
  await expect(page.getByRole("dialog", { name: "Trợ lý AI" })).toContainText("Khôi phục sau khi đóng danh sách phiên");
});
