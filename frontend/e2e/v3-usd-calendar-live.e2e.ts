import { expect, test } from "@playwright/test";

test("USD calendar displays lifecycle states, zero actual, summary, revision, and safe source link", async ({ page }) => {
  const nowSec = Math.floor(Date.now() / 1000);
  const phase1 = [
    {
      id: "101",
      release_at: new Date((nowSec + 120) * 1000).toISOString(),
      country: "US",
      title: "CPI Mỹ (so tháng trước)",
      importance: 3,
      unit: "%",
      previous: "0.2",
      forecast: "0.1",
      actual: null,
      released: false,
      surprise: null,
      is_simulated: false,
      status: "scheduled",
      period: "11/2026",
      revised_actual: null,
      source_url: "https://www.bls.gov/cpi/",
      source_updated_at: new Date(nowSec * 1000).toISOString(),
      summary_vi: null,
    },
    {
      id: "102",
      release_at: new Date((nowSec - 30) * 1000).toISOString(),
      country: "US",
      title: "Doanh số bán lẻ Mỹ",
      importance: 3,
      unit: "%",
      previous: "0.2",
      forecast: "0.3",
      actual: null,
      released: false,
      surprise: null,
      is_simulated: false,
      status: "awaiting_release",
      period: "11/2026",
      revised_actual: null,
      source_url: "javascript:alert(1)",
      source_updated_at: new Date(nowSec * 1000).toISOString(),
      summary_vi: null,
    },
    {
      id: "103",
      release_at: new Date((nowSec + 180) * 1000).toISOString(),
      country: "US",
      title: "Core PCE MoM",
      importance: 2,
      unit: "%",
      previous: "0.2",
      forecast: "0.2",
      actual: null,
      released: false,
      surprise: null,
      is_simulated: false,
      status: "scheduled",
      period: "11/2026",
      revised_actual: null,
      source_url: "https://tradingeconomics.com/united-states/core-pce",
      source_updated_at: new Date(nowSec * 1000).toISOString(),
      summary_vi: null,
    },
  ];
  const phase2 = [
    {
      ...phase1[0],
      actual: "0",
      released: true,
      surprise: "below",
      status: "released",
      revised_actual: "0.1",
      summary_vi: "CPI Mỹ (so tháng trước) (11/2026): 0%, thấp hơn dự báo 0,1 điểm phần trămsố kỳ trước ban đầu 0,1%.",
    },
    phase1[1],
    phase1[2],
  ];
  let current: Record<string, unknown>[] = phase1;

  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: "u-cal", email: "cal@example.test", display_name: "Cal Tester", role: "user" },
          csrf_token: "csrf-cal",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (path === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (path === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [{
            id: "p-cal",
            name: "Danh mục Cal",
            description: null,
            base_currency: "USD",
            transaction_count: 0,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          }],
        },
      });
    } else if (path === "/api/v1/economic-events") {
      await route.fulfill({ json: {
        items: current, freshness: "fresh", last_synced_at: new Date().toISOString(),
      } });
    } else if (path === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/tong-quan");
  await expect(page.getByText("CPI Mỹ (so tháng trước)")).toBeVisible();
  await expect(page.getByText(/^Đồng bộ .*\(giờ VN\)$/)).toBeVisible();
  await expect(page.getByText("Sắp công bố")).toBeVisible();
  await expect(page.getByText("Đang chờ số liệu")).toBeVisible();
  // Link javascript: nguy hiểm phải bị chặn
  await expect(page.locator('a[href^="javascript:"]')).toHaveCount(0);
  // Link chính thức https:// được giữ nguyên
  await expect(page.locator('a[href="https://www.bls.gov/cpi/"]')).toBeVisible();

  // Mặc định chỉ hiện mức 3; mức 2 bị ẩn cho tới khi bấm "Xem mức 2"
  await expect(page.getByText("Core PCE MoM")).toHaveCount(0);
  await page.getByRole("button", { name: "Xem mức 2" }).click();
  await expect(page.getByText("Core PCE MoM")).toBeVisible();
  await expect(page.getByText("Nguồn Trading Economics")).toBeVisible();
  await expect(page.getByText("Nguồn chính thức")).toBeVisible();

  // Chuyển sang pha 2 (đã công bố với actual=0 + summary_vi) và chờ poll 5s (trong cửa sổ quanh giờ tin)
  current = phase2;
  await expect(page.getByText("Đã công bố")).toBeVisible({ timeout: 9000 });
  await expect(page.getByText("0,1 điểm phần trăm")).toBeVisible();
  await expect(page.getByText("số kỳ trước ban đầu 0,1%")).toBeVisible();

  // Biểu đồ đọc cùng endpoint và tự thấy kết quả mới khi vẫn mở trang.
  current = phase1;
  await page.goto("/#/bieu-do");
  const sidebar = page.locator("aside").filter({ hasText: "Lịch kinh tế" });
  const calendarButton = sidebar.getByRole("button", { name: "Lịch kinh tế" });
  if ((await calendarButton.getAttribute("aria-expanded")) === "false") {
    await calendarButton.click();
  }
  await expect(sidebar.getByText("Sắp công bố")).toBeVisible();
  await expect(sidebar.getByText(/^Đồng bộ .*\(giờ VN\)$/)).toBeVisible();
  current = phase2;
  await expect(sidebar.getByText("Đã công bố")).toBeVisible({ timeout: 9000 });
});
