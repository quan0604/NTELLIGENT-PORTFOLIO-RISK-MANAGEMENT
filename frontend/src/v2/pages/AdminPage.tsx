import { useEffect, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import {
  getAdminAuditLogs,
  getAdminPriceSyncRuns,
  getAdminUsers,
  getFxRates,
  getPriceStatus,
  startPriceSync,
  syncFxRates,
} from "../../api/resources";
import type {
  AdminAuditLogList,
  AdminUserList,
  FxRateList,
  FxSyncResult,
  PriceStatus,
  PriceSyncRun,
  PriceSyncRunList,
} from "../../api/types";
import type { SessionRole } from "../session";
import "./admin.css";

/**
 * Trang Quản trị v2 (L6): tài khoản, nhật ký vận hành, trạng thái/lịch sử đồng bộ giá, thao tác đồng bộ giá và
 * tỷ giá theo hợp đồng hiện hành. Chỉ gọi API quản trị sau khi lớp vỏ đã xác nhận vai trò admin.
 */

const USER_PAGE_SIZE = 20;
const AUDIT_PAGE_SIZE = 50;
const RUN_LIMIT = 5;

export interface AdminApi {
  users: typeof getAdminUsers;
  audit: typeof getAdminAuditLogs;
  status: typeof getPriceStatus;
  runs: typeof getAdminPriceSyncRuns;
  fxRates: typeof getFxRates;
  startPriceSync: typeof startPriceSync;
  syncFx: typeof syncFxRates;
}

const defaultApi: AdminApi = {
  users: getAdminUsers,
  audit: getAdminAuditLogs,
  status: getPriceStatus,
  runs: getAdminPriceSyncRuns,
  fxRates: getFxRates,
  startPriceSync,
  syncFx: syncFxRates,
};

export type SyncPhase = "idle" | "running" | "done" | "failed";

export interface SyncState<T> {
  phase: SyncPhase;
  message: string;
  result: T | null;
  /** Lỗi gốc để lớp gọi phát hiện 403 và chuyển sang màn không có quyền. */
  error: unknown;
}

export const IDLE_SYNC: SyncState<never> = { phase: "idle", message: "", result: null, error: null };

function formatDateTime(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium" }).format(new Date(value));
}

export function priceSyncMessage(run: PriceSyncRun): string {
  if (run.status === "running") {
    return "Đã gửi yêu cầu đồng bộ giá. Lượt chạy đang xử lý trong nền; xem lại lịch sử để biết kết quả.";
  }
  return `Đã nhận yêu cầu đồng bộ giá · trạng thái ${run.status} · ghi ${run.records_upserted}, từ chối ${run.records_rejected}.`;
}

export function fxSyncMessage(result: FxSyncResult): string {
  return `Đồng bộ tỷ giá: ${result.status} · thêm ${result.inserted}, cập nhật ${result.updated}, giữ nguyên ${result.unchanged}, từ chối ${result.rejected}.`;
}

export function syncFailureMessage(kind: "giá" | "tỷ giá", error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "sync_already_running") {
      return `Đang có một lượt đồng bộ ${kind} chạy. Chờ hoàn tất rồi thử lại.`;
    }
    if (error.code === "price_provider_not_configured") {
      return "Chưa cấu hình nhà cung cấp giá. Liên hệ quản trị hệ thống.";
    }
    if (error.code === "csrf_failed") {
      return "Mã bảo vệ phiên không hợp lệ. Tải lại trang rồi thử lại thao tác.";
    }
    if (error.status === 403) {
      return "Tài khoản không còn quyền quản trị.";
    }
    return messageWithRequestId(error, `Không gửi được yêu cầu đồng bộ ${kind}.`);
  }
  return error instanceof Error ? error.message : `Không gửi được yêu cầu đồng bộ ${kind}.`;
}

/**
 * Gửi thao tác đồng bộ và báo từng bước cho giao diện. Hàm thuần nhận API qua tham số để test dùng phản hồi
 * kiểm soát được, kể cả trạng thái đang gửi.
 */
export async function executePriceSync(
  api: Pick<AdminApi, "startPriceSync">,
  csrfToken: string,
  report: (state: SyncState<PriceSyncRun>) => void,
): Promise<SyncState<PriceSyncRun>> {
  report({ phase: "running", message: "Đang gửi yêu cầu đồng bộ giá…", result: null, error: null });
  try {
    const run = await api.startPriceSync(csrfToken);
    const done: SyncState<PriceSyncRun> = {
      phase: "done",
      message: priceSyncMessage(run),
      result: run,
      error: null,
    };
    report(done);
    return done;
  } catch (error) {
    const failed: SyncState<PriceSyncRun> = {
      phase: "failed",
      message: syncFailureMessage("giá", error),
      result: null,
      error,
    };
    report(failed);
    return failed;
  }
}

export async function executeFxSync(
  api: Pick<AdminApi, "syncFx">,
  csrfToken: string,
  report: (state: SyncState<FxSyncResult>) => void,
): Promise<SyncState<FxSyncResult>> {
  report({ phase: "running", message: "Đang gửi yêu cầu đồng bộ tỷ giá…", result: null, error: null });
  try {
    const result = await api.syncFx(csrfToken);
    const done: SyncState<FxSyncResult> = {
      phase: "done",
      message: fxSyncMessage(result),
      result,
      error: null,
    };
    report(done);
    return done;
  } catch (error) {
    const failed: SyncState<FxSyncResult> = {
      phase: "failed",
      message: syncFailureMessage("tỷ giá", error),
      result: null,
      error,
    };
    report(failed);
    return failed;
  }
}

export function AdminForbidden({ message }: { message?: string }) {
  return (
    <section className="v2-state v2-admin-forbidden" role="alert">
      <h2>Không có quyền truy cập</h2>
      <p>
        {message ??
          "Trang quản trị chỉ dành cho quản trị viên. Tài khoản hiện tại không có quyền đọc dữ liệu này."}
      </p>
    </section>
  );
}

interface AdminSectionsProps {
  users: AdminUserList | null;
  audit: AdminAuditLogList | null;
  status: PriceStatus | null;
  runs: PriceSyncRunList | null;
  fxRates: FxRateList | null;
}

export function AdminSections({ users, audit, status, runs, fxRates }: AdminSectionsProps) {
  return (
    <>
      <section className="v2-panel v2-admin-panel" aria-labelledby="v2-admin-users-title">
        <div className="v2-admin-heading">
          <h2 id="v2-admin-users-title">Tài khoản</h2>
          {users ? <span className="v2-admin-count">{users.total} tài khoản</span> : null}
        </div>
        {users === null ? (
          <p className="v2-admin-muted" role="status">Đang tải tài khoản…</p>
        ) : users.items.length === 0 ? (
          <p className="v2-admin-muted">Không có tài khoản khớp bộ lọc.</p>
        ) : (
          <div className="v2-admin-table-wrap">
            <table className="v2-admin-table">
              <thead>
                <tr>
                  <th scope="col">Email</th>
                  <th scope="col">Tên hiển thị</th>
                  <th scope="col">Vai trò</th>
                  <th scope="col">Trạng thái</th>
                  <th scope="col">Tạo lúc</th>
                  <th scope="col">Đăng nhập gần nhất</th>
                </tr>
              </thead>
              <tbody>
                {users.items.map((user) => (
                  <tr key={user.id}>
                    <td>{user.email}</td>
                    <td>{user.display_name}</td>
                    <td>{user.role === "admin" ? "Quản trị" : "Người dùng"}</td>
                    <td>{user.is_active ? "Hoạt động" : "Đã vô hiệu hóa"}</td>
                    <td>{formatDateTime(user.created_at)}</td>
                    <td>{user.locked_until ? `Khóa đến ${formatDateTime(user.locked_until)}` : formatDateTime(user.last_login_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="v2-panel v2-admin-panel" aria-labelledby="v2-admin-audit-title">
        <div className="v2-admin-heading">
          <h2 id="v2-admin-audit-title">Nhật ký vận hành</h2>
          {audit ? <span className="v2-admin-count">{audit.total} sự kiện</span> : null}
        </div>
        {audit === null ? (
          <p className="v2-admin-muted" role="status">Đang tải nhật ký…</p>
        ) : audit.items.length === 0 ? (
          <p className="v2-admin-muted">Không có sự kiện khớp bộ lọc.</p>
        ) : (
          <div className="v2-admin-table-wrap">
            <table className="v2-admin-table">
              <thead>
                <tr>
                  <th scope="col">Thời điểm</th>
                  <th scope="col">Hành động</th>
                  <th scope="col">Người thực hiện</th>
                  <th scope="col">Đối tượng</th>
                  <th scope="col">Mã yêu cầu</th>
                </tr>
              </thead>
              <tbody>
                {audit.items.map((row) => (
                  <tr key={row.id}>
                    <td>{formatDateTime(row.occurred_at)}</td>
                    <td>{row.action}</td>
                    <td>{row.actor_email ?? "—"}</td>
                    <td>{row.entity_type ?? "—"}</td>
                    <td>{row.request_id ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="v2-panel v2-admin-panel" aria-labelledby="v2-admin-sync-title">
        <div className="v2-admin-heading">
          <h2 id="v2-admin-sync-title">Trạng thái đồng bộ</h2>
          {status ? (
            <span className="v2-admin-badge">{status.is_stale ? "Dữ liệu cũ" : "Đủ mới"}</span>
          ) : null}
        </div>
        {status === null ? (
          <p className="v2-admin-muted" role="status">Đang tải trạng thái giá…</p>
        ) : (
          <dl className="v2-admin-facts">
            <div><dt>Phiên mới nhất</dt><dd>{formatDate(status.latest_session_date)}</dd></div>
            <div><dt>Phiên đã hoàn tất</dt><dd>{formatDate(status.expected_session_date)}</dd></div>
            <div><dt>Nguồn giá</dt><dd>{status.price_source ?? "Chưa có giá"}</dd></div>
            <div>
              <dt>Lần đồng bộ gần nhất</dt>
              <dd>
                {status.last_sync
                  ? `${status.last_sync.status} · ${formatDateTime(status.last_sync.finished_at)}`
                  : "Chưa có"}
              </dd>
            </div>
          </dl>
        )}
        <h3 className="v2-admin-subtitle">Lịch sử đồng bộ giá</h3>
        {runs === null ? (
          <p className="v2-admin-muted" role="status">Đang tải các lượt đồng bộ…</p>
        ) : runs.items.length === 0 ? (
          <p className="v2-admin-muted">Chưa có lượt đồng bộ nào.</p>
        ) : (
          <div className="v2-admin-table-wrap">
            <table className="v2-admin-table">
              <thead>
                <tr>
                  <th scope="col">Bắt đầu</th>
                  <th scope="col">Nguồn</th>
                  <th scope="col">Trạng thái</th>
                  <th scope="col">Số mã yêu cầu</th>
                  <th scope="col">Đã ghi</th>
                  <th scope="col">Bị từ chối</th>
                </tr>
              </thead>
              <tbody>
                {runs.items.map((run) => (
                  <tr key={run.id}>
                    <td>{formatDateTime(run.started_at)}</td>
                    <td>{run.source}</td>
                    <td>{run.status}</td>
                    <td>{run.symbols_requested}</td>
                    <td>{run.records_upserted}</td>
                    <td>{run.records_rejected}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="v2-panel v2-admin-panel" aria-labelledby="v2-admin-fx-title">
        <div className="v2-admin-heading">
          <h2 id="v2-admin-fx-title">Tỷ giá</h2>
          {fxRates ? <span className="v2-admin-count">{fxRates.items.length} mức</span> : null}
        </div>
        {fxRates === null ? (
          <p className="v2-admin-muted" role="status">Đang tải tỷ giá…</p>
        ) : fxRates.items.length === 0 ? (
          <p className="v2-admin-muted">Chưa có tỷ giá nào.</p>
        ) : (
          <div className="v2-admin-table-wrap">
            <table className="v2-admin-table">
              <thead>
                <tr>
                  <th scope="col">Cặp</th>
                  <th scope="col">Ngày</th>
                  <th scope="col">Tỷ giá</th>
                  <th scope="col">Nguồn</th>
                </tr>
              </thead>
              <tbody>
                {fxRates.items.map((rate) => (
                  <tr key={`${rate.base}-${rate.quote}-${rate.rate_date}`}>
                    <td>{rate.base}/{rate.quote}</td>
                    <td>{formatDate(rate.rate_date)}</td>
                    <td>{rate.rate}</td>
                    <td>{rate.is_simulated ? `${rate.source} · mô phỏng` : rate.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function isForbidden(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}

export function AdminPage({
  role,
  csrfToken,
  api = defaultApi,
}: {
  role: SessionRole;
  csrfToken: string | null;
  api?: AdminApi;
}) {
  const enabled = role === "admin";
  const [users, setUsers] = useState<AdminUserList | null>(null);
  const [audit, setAudit] = useState<AdminAuditLogList | null>(null);
  const [status, setStatus] = useState<PriceStatus | null>(null);
  const [runs, setRuns] = useState<PriceSyncRunList | null>(null);
  const [fxRates, setFxRates] = useState<FxRateList | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [priceSync, setPriceSync] = useState<SyncState<PriceSyncRun>>(IDLE_SYNC);
  const [fxSync, setFxSync] = useState<SyncState<FxSyncResult>>(IDLE_SYNC);

  useEffect(() => {
    if (!enabled || forbidden) return;
    const controller = new AbortController();
    api.users({ limit: USER_PAGE_SIZE, offset: 0 }, controller.signal).then(
      (result) => setUsers(result),
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        if (isForbidden(cause)) setForbidden(true);
        else setError((previous) => previous ?? messageWithRequestId(cause, "Không tải được tài khoản."));
      },
    );
    return () => controller.abort();
  }, [api, enabled, forbidden, reload]);

  useEffect(() => {
    if (!enabled || forbidden) return;
    const controller = new AbortController();
    api.audit({ limit: AUDIT_PAGE_SIZE, offset: 0 }, controller.signal).then(
      (result) => setAudit(result),
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        if (isForbidden(cause)) setForbidden(true);
        else setError((previous) => previous ?? messageWithRequestId(cause, "Không tải được nhật ký vận hành."));
      },
    );
    return () => controller.abort();
  }, [api, enabled, forbidden, reload]);

  useEffect(() => {
    if (!enabled || forbidden) return;
    const controller = new AbortController();
    api.status(controller.signal).then(
      (result) => setStatus(result),
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        if (isForbidden(cause)) setForbidden(true);
        else setError((previous) => previous ?? messageWithRequestId(cause, "Không tải được trạng thái giá."));
      },
    );
    api.runs(RUN_LIMIT, controller.signal).then(
      (result) => setRuns(result),
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        if (isForbidden(cause)) setForbidden(true);
        else setError((previous) => previous ?? messageWithRequestId(cause, "Không tải được lịch sử đồng bộ."));
      },
    );
    return () => controller.abort();
  }, [api, enabled, forbidden, reload]);

  useEffect(() => {
    if (!enabled || forbidden) return;
    const controller = new AbortController();
    api.fxRates(controller.signal).then(
      (result) => setFxRates(result),
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        if (isForbidden(cause)) setForbidden(true);
        else setError((previous) => previous ?? messageWithRequestId(cause, "Không tải được tỷ giá."));
      },
    );
    return () => controller.abort();
  }, [api, enabled, forbidden, reload]);

  const retryAll = () => {
    setError(null);
    setUsers(null);
    setAudit(null);
    setStatus(null);
    setRuns(null);
    setFxRates(null);
    setReload((value) => value + 1);
  };

  const runPriceSync = async () => {
    if (!enabled) return;
    setPriceSync({ phase: "running", message: "Đang gửi yêu cầu đồng bộ giá…", result: null, error: null });
    if (!csrfToken) {
      setPriceSync({
        phase: "failed",
        message: "Chưa có mã bảo vệ phiên. Tải lại trang rồi thử lại thao tác.",
        result: null,
        error: null,
      });
      return;
    }
    const final = await executePriceSync(api, csrfToken, setPriceSync);
    if (final.phase === "done") setReload((value) => value + 1);
    if (isForbidden(final.error)) setForbidden(true);
  };

  const runFxSync = async () => {
    if (!enabled) return;
    setFxSync({ phase: "running", message: "Đang gửi yêu cầu đồng bộ tỷ giá…", result: null, error: null });
    if (!csrfToken) {
      setFxSync({
        phase: "failed",
        message: "Chưa có mã bảo vệ phiên. Tải lại trang rồi thử lại thao tác.",
        result: null,
        error: null,
      });
      return;
    }
    const final = await executeFxSync(api, csrfToken, setFxSync);
    if (final.phase === "done") setReload((value) => value + 1);
    if (isForbidden(final.error)) setForbidden(true);
  };

  if (!enabled) return <AdminForbidden />;
  if (forbidden) {
    return <AdminForbidden message="Phiên hiện tại không còn quyền quản trị. Đăng nhập lại bằng tài khoản quản trị nếu cần." />;
  }

  return (
    <div className="v2-page v2-admin">
      <header className="v2-page-head">
        <h1>Quản trị</h1>
        <p className="v2-muted">Tài khoản, nhật ký vận hành, trạng thái đồng bộ giá và tỷ giá.</p>
      </header>

      {error ? (
        <div className="v2-notice v2-notice-err" role="alert">
          <p>{error}</p>
          <button type="button" className="v2-button v2-button-quiet" onClick={retryAll}>Thử lại</button>
        </div>
      ) : null}

      <section className="v2-panel v2-admin-panel" aria-labelledby="v2-admin-actions-title">
        <div className="v2-admin-heading">
          <h2 id="v2-admin-actions-title">Thao tác đồng bộ</h2>
        </div>
        <div className="v2-admin-actions">
          <div className="v2-admin-action">
            <button
              type="button"
              className="v2-button"
              onClick={() => { void runPriceSync(); }}
              disabled={priceSync.phase === "running"}
            >
              {priceSync.phase === "running" ? "Đang gửi…" : "Đồng bộ giá"}
            </button>
            {priceSync.message ? (
              <p
                className={priceSync.phase === "failed" ? "v2-admin-feedback is-error" : "v2-admin-feedback"}
                role={priceSync.phase === "failed" ? "alert" : "status"}
              >
                {priceSync.message}
              </p>
            ) : null}
          </div>
          <div className="v2-admin-action">
            <button
              type="button"
              className="v2-button v2-button-quiet"
              onClick={() => { void runFxSync(); }}
              disabled={fxSync.phase === "running"}
            >
              {fxSync.phase === "running" ? "Đang gửi…" : "Đồng bộ tỷ giá"}
            </button>
            {fxSync.message ? (
              <p
                className={fxSync.phase === "failed" ? "v2-admin-feedback is-error" : "v2-admin-feedback"}
                role={fxSync.phase === "failed" ? "alert" : "status"}
              >
                {fxSync.message}
              </p>
            ) : null}
          </div>
        </div>
      </section>

      <AdminSections users={users} audit={audit} status={status} runs={runs} fxRates={fxRates} />
    </div>
  );
}
