import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type {
  AdminAuditLogList,
  AdminUserList,
  FxRateList,
  PriceStatus,
  PriceSyncRun,
  PriceSyncRunList,
} from "../../api/types";
import { visibleNavItems } from "../App";
import {
  AdminForbidden,
  AdminPage,
  AdminSections,
  executeFxSync,
  executePriceSync,
  type AdminApi,
  type SyncState,
} from "./AdminPage";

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

const FX: FxRateList = {
  items: [
    {
      base: "USD",
      quote: "VND",
      rate_date: "2026-10-15",
      rate: "25400.00000000",
      source: "fixture",
      is_simulated: true,
    },
  ],
};

function text(markup: string): string {
  return markup.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

describe("AdminSections v2", () => {
  it("hiển thị tài khoản, nhật ký, trạng thái đồng bộ và tỷ giá", () => {
    const html = renderToStaticMarkup(
      <AdminSections users={USERS} audit={AUDIT} status={STATUS} runs={RUNS} fxRates={FX} />,
    );
    expect(html).toContain('aria-labelledby="v2-admin-users-title"');
    expect(html).toContain('aria-labelledby="v2-admin-audit-title"');
    expect(html).toContain('aria-labelledby="v2-admin-sync-title"');
    expect(html).toContain('aria-labelledby="v2-admin-fx-title"');
    const content = text(html);
    expect(content).toContain("Tài khoản");
    expect(content).toContain("Nhật ký vận hành");
    expect(content).toContain("Trạng thái đồng bộ");
    expect(content).toContain("Tỷ giá");
    expect(content).toContain("an.nguyen@example.com");
    expect(content).toContain("auth.login_failed");
    expect(content).toContain("Phiên mới nhất");
    expect(content).toContain("Dữ liệu cũ");
    expect(content).toContain("USD/VND");
    expect(content).toContain("25400.00000000");
    expect(content).toContain("mô phỏng");
  });

  it("hiển thị trạng thái rỗng khi chưa có dữ liệu", () => {
    const html = renderToStaticMarkup(
      <AdminSections
        users={{ total: 0, limit: 20, offset: 0, items: [] }}
        audit={{ total: 0, limit: 50, offset: 0, items: [] }}
        status={STATUS}
        runs={{ items: [] }}
        fxRates={{ items: [] }}
      />,
    );
    expect(html).toContain("Không có tài khoản khớp bộ lọc.");
    expect(html).toContain("Không có sự kiện khớp bộ lọc.");
    expect(html).toContain("Chưa có lượt đồng bộ nào.");
    expect(html).toContain("Chưa có tỷ giá nào.");
  });

  it("hiển thị trạng thái đang tải khi dữ liệu còn null", () => {
    const html = renderToStaticMarkup(
      <AdminSections users={null} audit={null} status={null} runs={null} fxRates={null} />,
    );
    expect(html).toContain("Đang tải tài khoản…");
    expect(html).toContain("Đang tải nhật ký…");
    expect(html).toContain("Đang tải trạng thái giá…");
    expect(html).toContain("Đang tải các lượt đồng bộ…");
    expect(html).toContain("Đang tải tỷ giá…");
    expect(html.match(/role="status"/g)?.length).toBe(5);
  });
});

describe("quyền và điều hướng quản trị v2", () => {
  it("admin thấy mục Quản trị, người dùng thường thì không", () => {
    expect(visibleNavItems("admin").map((item) => item.id)).toContain("quan-tri");
    expect(visibleNavItems("user").map((item) => item.id)).not.toContain("quan-tri");
  });

  it("AdminForbidden hiển thị thông báo không có quyền", () => {
    const html = renderToStaticMarkup(<AdminForbidden message="Bạn không có quyền thực hiện thao tác này." />);
    expect(html).toContain('role="alert"');
    expect(text(html)).toContain("Không có quyền truy cập");
    expect(text(html)).toContain("Bạn không có quyền");
  });

  it("AdminPage với vai trò thường không gọi API và không hiện vùng thao tác", () => {
    const api = {
      users: vi.fn(),
      audit: vi.fn(),
      status: vi.fn(),
      runs: vi.fn(),
      fxRates: vi.fn(),
      startPriceSync: vi.fn(),
      syncFx: vi.fn(),
    } as unknown as AdminApi;
    const html = renderToStaticMarkup(<AdminPage role="user" csrfToken="csrf" api={api} />);
    expect(text(html)).toContain("Không có quyền truy cập");
    expect(html).not.toContain("Thao tác đồng bộ");
    expect(api.users).not.toHaveBeenCalled();
    expect(api.startPriceSync).not.toHaveBeenCalled();
  });
});

describe("thao tác đồng bộ với phản hồi kiểm soát", () => {
  const runningRun: PriceSyncRun = {
    id: "run-1",
    trigger: "manual_api",
    source: "twelvedata",
    status: "running",
    started_at: "2026-10-15T22:10:00Z",
    finished_at: null,
    requested_start: null,
    requested_end: null,
    symbols_requested: 2,
    records_upserted: 0,
    records_rejected: 0,
    missing: [],
    last_error: null,
  };

  it("đồng bộ giá báo đang gửi rồi nhận lần chạy 202", async () => {
    const startPriceSync = vi.fn().mockResolvedValue(runningRun);
    const seen: SyncState<PriceSyncRun>[] = [];
    const final = await executePriceSync(
      { startPriceSync } as unknown as Pick<AdminApi, "startPriceSync">,
      "csrf-token",
      (state) => seen.push(state),
    );
    expect(seen.map((state) => state.phase)).toEqual(["running", "done"]);
    expect(seen[0].message).toContain("Đang gửi yêu cầu đồng bộ giá");
    expect(final.result?.id).toBe("run-1");
    expect(final.message).toContain("xử lý trong nền");
    expect(startPriceSync).toHaveBeenCalledWith("csrf-token");
  });

  it("đồng bộ giá 409 báo đang có lượt chạy, không coi là thành công", async () => {
    const startPriceSync = vi
      .fn()
      .mockRejectedValue(new ApiError(409, { code: "sync_already_running", message: "Đang chạy." }));
    const seen: string[] = [];
    const final = await executePriceSync(
      { startPriceSync } as unknown as Pick<AdminApi, "startPriceSync">,
      "csrf-token",
      (state) => seen.push(state.phase),
    );
    expect(seen).toEqual(["running", "failed"]);
    expect(final.phase).toBe("failed");
    expect(final.message).toContain("Chờ hoàn tất rồi thử lại");
  });

  it("đồng bộ tỷ giá nhận 202 và báo số bản ghi theo hợp đồng", async () => {
    const syncFx = vi.fn().mockResolvedValue({
      run_id: "fx-run-1",
      status: "success",
      as_of: "2026-10-15",
      inserted: 1,
      updated: 2,
      unchanged: 3,
      rejected: 0,
    });
    const seen: string[] = [];
    const final = await executeFxSync(
      { syncFx } as unknown as Pick<AdminApi, "syncFx">,
      "csrf-token",
      (state) => seen.push(state.phase),
    );
    expect(seen).toEqual(["running", "done"]);
    expect(final.message).toContain("thêm 1");
    expect(final.message).toContain("cập nhật 2");
    expect(syncFx).toHaveBeenCalledWith("csrf-token");
  });

  it("lỗi 403 khi đồng bộ được báo là mất quyền", async () => {
    const startPriceSync = vi.fn().mockRejectedValue(new ApiError(403, { code: "forbidden", message: "Không có quyền." }));
    const final = await executePriceSync(
      { startPriceSync } as unknown as Pick<AdminApi, "startPriceSync">,
      "csrf-token",
      () => undefined,
    );
    expect(final.phase).toBe("failed");
    expect(final.message).toContain("không còn quyền quản trị");
    expect((final.error as ApiError).status).toBe(403);
  });
});
