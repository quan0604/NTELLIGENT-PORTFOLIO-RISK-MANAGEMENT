import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { AdminAuditLogList, AdminUserList, PriceStatus, PriceSyncRunList } from "../../api/types";
import { AdminForbidden, AdminNavLink, AdminSections } from "./AdminPage";

const USERS: AdminUserList = {
  total: 1,
  limit: 20,
  offset: 0,
  items: [
    {
      id: "6b1f0d0e-3b52-4c1c-9d10-2f0f6f2a7a01",
      email: "an.nguyen@example.com",
      display_name: "An Nguyễn",
      role: "user",
      is_active: true,
      created_at: "2026-10-13T09:00:00Z",
      last_login_at: "2026-10-15T09:00:00Z",
      locked_until: null,
    },
  ],
};

const AUDIT: AdminAuditLogList = {
  total: 1,
  limit: 50,
  offset: 0,
  items: [
    {
      id: 214,
      occurred_at: "2026-10-16T07:55:00Z",
      actor_user_id: null,
      actor_email: null,
      action: "auth.login_failed",
      entity_type: "user",
      entity_id: null,
      request_id: "req_01JCBBBBB1",
    },
  ],
};

const STATUS: PriceStatus = {
  latest_session_date: "2026-10-19",
  expected_session_date: "2026-11-13",
  is_stale: true,
  price_source: "fixture",
  last_sync: { status: "success", finished_at: "2026-10-19T22:05:00Z" },
};

const RUNS: PriceSyncRunList = {
  items: [
    {
      id: "0d6f2b0a-4a7e-4d0c-8f77-5e6a2c1b9e11",
      trigger: "manual_csv",
      source: "csv",
      status: "success",
      started_at: "2026-10-19T22:00:00Z",
      finished_at: "2026-10-19T22:05:00Z",
      requested_start: null,
      requested_end: null,
      symbols_requested: 2,
      records_upserted: 20,
      records_rejected: 0,
      missing: [],
      last_error: null,
    },
  ],
};

describe("AdminSections", () => {
  it("hiển thị đủ ba phần cho quản trị viên", () => {
    const html = renderToStaticMarkup(
      <AdminSections users={USERS} audit={AUDIT} status={STATUS} runs={RUNS} />,
    );
    expect(html).toContain("Tài khoản");
    expect(html).toContain("Nhật ký vận hành");
    expect(html).toContain("Trạng thái đồng bộ");
    expect(html).toContain("an.nguyen@example.com");
    expect(html).toContain("auth.login_failed");
    expect(html).toContain("Phiên mới nhất");
    expect(html).toContain("Dữ liệu cũ");
  });

  it("hiển thị trạng thái rỗng khi chưa có dữ liệu", () => {
    const html = renderToStaticMarkup(
      <AdminSections
        users={{ total: 0, limit: 20, offset: 0, items: [] }}
        audit={{ total: 0, limit: 50, offset: 0, items: [] }}
        status={STATUS}
        runs={{ items: [] }}
      />,
    );
    expect(html).toContain("Không có tài khoản khớp bộ lọc.");
    expect(html).toContain("Không có sự kiện khớp bộ lọc.");
    expect(html).toContain("Chưa có lượt đồng bộ nào.");
  });
});

describe("AdminNavLink", () => {
  it("hiện liên kết với quản trị viên", () => {
    const html = renderToStaticMarkup(
      <AdminNavLink role="admin" active={false} onNavigate={() => undefined} />,
    );
    expect(html).toContain("Quản trị");
  });

  it("không hiện liên kết với người dùng thường", () => {
    const html = renderToStaticMarkup(
      <AdminNavLink role="user" active={false} onNavigate={() => undefined} />,
    );
    expect(html).toBe("");
  });
});

describe("AdminForbidden", () => {
  it("hiển thị thông báo không có quyền khi API trả 403", () => {
    const html = renderToStaticMarkup(<AdminForbidden message="Bạn không có quyền thực hiện thao tác này." />);
    expect(html).toContain("Không có quyền truy cập");
    expect(html).toContain("Bạn không có quyền");
  });
});
