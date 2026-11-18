import { useEffect, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import {
  getAdminAuditLogs,
  getAdminPriceSyncRuns,
  getAdminUsers,
  getPriceStatus,
} from "../../api/resources";
import type {
  AdminAuditLogList,
  AdminUserList,
  PriceStatus,
  PriceSyncRunList,
} from "../../api/types";
import "./admin.css";

/**
 * Trang quản trị cơ bản (T14): tài khoản, nhật ký vận hành, trạng thái đồng bộ.
 *
 * Chỉ đọc. Không có nút ghi: lần đồng bộ giá vẫn do lệnh CLI hoặc API riêng. Liên kết điều hướng chỉ hiện với
 * `role: admin`; người khác vào thẳng địa chỉ nhận 403 từ API và thấy thông báo không có quyền.
 */

const PAGE_SIZE = 20;
const AUDIT_PAGE_SIZE = 50;

export interface AdminApi {
  users: typeof getAdminUsers;
  audit: typeof getAdminAuditLogs;
  status: typeof getPriceStatus;
  runs: typeof getAdminPriceSyncRuns;
}

const defaultApi: AdminApi = {
  users: getAdminUsers,
  audit: getAdminAuditLogs,
  status: getPriceStatus,
  runs: getAdminPriceSyncRuns,
};

function formatDateTime(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium" }).format(new Date(value));
}

export function AdminNavLink({
  role,
  active,
  onNavigate,
}: {
  role: "user" | "admin";
  active: boolean;
  onNavigate: () => void;
}) {
  if (role !== "admin") return null;
  return (
    <button
      className={active ? "nav-link active" : "nav-link"}
      type="button"
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
    >
      Quản trị
    </button>
  );
}

export function AdminForbidden({ message }: { message?: string }) {
  return (
    <div className="page-card admin-forbidden" role="alert">
      <div className="empty-icon" aria-hidden="true">⛔</div>
      <h2>Không có quyền truy cập</h2>
      <p className="muted">
        {message ??
          "Trang quản trị chỉ dành cho quản trị viên. Tài khoản hiện tại không có quyền đọc dữ liệu này."}
      </p>
    </div>
  );
}

export function AdminSections({
  users,
  audit,
  status,
  runs,
}: {
  users: AdminUserList | null;
  audit: AdminAuditLogList | null;
  status: PriceStatus | null;
  runs: PriceSyncRunList | null;
}) {
  return (
    <>
      <section className="admin-panel" aria-labelledby="admin-users-title">
        <div className="admin-panel-heading">
          <div>
            <p className="eyebrow">TÀI KHOẢN</p>
            <h2 id="admin-users-title">Tài khoản</h2>
          </div>
          {users && <span className="admin-count">{users.total} tài khoản</span>}
        </div>
        {users === null ? (
          <p className="admin-muted" role="status">Đang tải tài khoản…</p>
        ) : users.items.length === 0 ? (
          <p className="admin-muted">Không có tài khoản khớp bộ lọc.</p>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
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
                    <td><span className="admin-badge">{user.role === "admin" ? "Quản trị" : "Người dùng"}</span></td>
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

      <section className="admin-panel" aria-labelledby="admin-audit-title">
        <div className="admin-panel-heading">
          <div>
            <p className="eyebrow">NHẬT KÝ VẬN HÀNH</p>
            <h2 id="admin-audit-title">Nhật ký vận hành</h2>
          </div>
          {audit && <span className="admin-count">{audit.total} sự kiện</span>}
        </div>
        {audit === null ? (
          <p className="admin-muted" role="status">Đang tải nhật ký…</p>
        ) : audit.items.length === 0 ? (
          <p className="admin-muted">Không có sự kiện khớp bộ lọc.</p>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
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

      <section className="admin-panel" aria-labelledby="admin-sync-title">
        <div className="admin-panel-heading">
          <div>
            <p className="eyebrow">TRẠNG THÁI ĐỒNG BỘ</p>
            <h2 id="admin-sync-title">Trạng thái đồng bộ</h2>
          </div>
          {status && <span className="admin-badge">{status.is_stale ? "Dữ liệu cũ" : "Đủ mới"}</span>}
        </div>
        {status === null ? (
          <p className="admin-muted" role="status">Đang tải trạng thái giá…</p>
        ) : (
          <dl className="admin-facts">
            <div><dt>Phiên mới nhất</dt><dd>{formatDate(status.latest_session_date)}</dd></div>
            <div><dt>Phiên đã hoàn tất</dt><dd>{formatDate(status.expected_session_date)}</dd></div>
            <div><dt>Nguồn giá</dt><dd>{status.price_source ?? "Chưa có giá"}</dd></div>
            <div><dt>Lần đồng bộ gần nhất</dt><dd>{status.last_sync ? `${status.last_sync.status} · ${formatDateTime(status.last_sync.finished_at)}` : "Chưa có"}</dd></div>
          </dl>
        )}
        {runs === null ? (
          <p className="admin-muted" role="status">Đang tải các lượt đồng bộ…</p>
        ) : runs.items.length === 0 ? (
          <p className="admin-muted">Chưa có lượt đồng bộ nào.</p>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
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
    </>
  );
}

function adminFailure(error: unknown): { forbidden: boolean; message: string } {
  if (error instanceof ApiError && error.status === 403) {
    return { forbidden: true, message: error.message };
  }
  return { forbidden: false, message: messageWithRequestId(error, "Không tải được dữ liệu quản trị.") };
}

export function AdminPage({ api = defaultApi }: { api?: AdminApi }) {
  const [users, setUsers] = useState<AdminUserList | null>(null);
  const [audit, setAudit] = useState<AdminAuditLogList | null>(null);
  const [status, setStatus] = useState<PriceStatus | null>(null);
  const [runs, setRuns] = useState<PriceSyncRunList | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [userQuery, setUserQuery] = useState({ limit: PAGE_SIZE, offset: 0, q: "", role: "", is_active: "" });
  const [auditQuery, setAuditQuery] = useState({
    limit: AUDIT_PAGE_SIZE,
    offset: 0,
    action: "",
    entity_type: "",
    occurred_from: "",
    occurred_to: "",
  });

  useEffect(() => {
    const controller = new AbortController();
    api.users({ ...userQuery, q: userQuery.q || undefined, role: userQuery.role || undefined, is_active: userQuery.is_active || undefined }, controller.signal).then(
      (result) => { setUsers(result); setError(null); },
      (cause: unknown) => {
        if (controller.signal.aborted) return;
        const failure = adminFailure(cause);
        setForbidden(failure.forbidden);
        if (!failure.forbidden) setError(failure.message);
      },
    );
    return () => controller.abort();
  }, [api, userQuery]);

  useEffect(() => {
    const controller = new AbortController();
    api.audit(
      {
        ...auditQuery,
        action: auditQuery.action || undefined,
        entity_type: auditQuery.entity_type || undefined,
        occurred_from: auditQuery.occurred_from || undefined,
        occurred_to: auditQuery.occurred_to || undefined,
      },
      controller.signal,
    ).then(
      (result) => setAudit(result),
      () => undefined,
    );
    return () => controller.abort();
  }, [api, auditQuery]);

  useEffect(() => {
    const controller = new AbortController();
    api.status(controller.signal).then((result) => setStatus(result), () => setStatus(null));
    api.runs(5, controller.signal).then((result) => setRuns(result), () => setRuns(null));
    return () => controller.abort();
  }, [api]);

  if (forbidden) return <AdminForbidden message={error ?? undefined} />;

  return (
    <section className="page-section admin-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">QUẢN TRỊ HỆ THỐNG</p>
          <h1>Quản trị</h1>
          <p className="muted">Tài khoản, nhật ký vận hành và trạng thái dữ liệu giá. Chỉ đọc.</p>
        </div>
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      <div className="admin-filters" role="group" aria-label="Lọc tài khoản">
        <label className="field">
          <span>Tìm tài khoản</span>
          <input
            type="search"
            value={userQuery.q}
            placeholder="Email hoặc tên hiển thị"
            onChange={(event) => setUserQuery({ ...userQuery, q: event.target.value, offset: 0 })}
          />
        </label>
        <label className="field">
          <span>Vai trò</span>
          <select
            value={userQuery.role}
            onChange={(event) => setUserQuery({ ...userQuery, role: event.target.value, offset: 0 })}
          >
            <option value="">Tất cả</option>
            <option value="admin">Quản trị</option>
            <option value="user">Người dùng</option>
          </select>
        </label>
        <label className="field">
          <span>Trạng thái</span>
          <select
            value={userQuery.is_active}
            onChange={(event) => setUserQuery({ ...userQuery, is_active: event.target.value, offset: 0 })}
          >
            <option value="">Tất cả</option>
            <option value="true">Hoạt động</option>
            <option value="false">Đã vô hiệu hóa</option>
          </select>
        </label>
      </div>
      <div className="admin-filters" role="group" aria-label="Lọc nhật ký">
        <label className="field">
          <span>Hành động</span>
          <input
            type="text"
            value={auditQuery.action}
            placeholder="auth.login_failed"
            onChange={(event) => setAuditQuery({ ...auditQuery, action: event.target.value, offset: 0 })}
          />
        </label>
        <label className="field">
          <span>Đối tượng</span>
          <input
            type="text"
            value={auditQuery.entity_type}
            placeholder="user, portfolio, transaction…"
            onChange={(event) => setAuditQuery({ ...auditQuery, entity_type: event.target.value, offset: 0 })}
          />
        </label>
        <label className="field">
          <span>Từ ngày</span>
          <input
            type="date"
            value={auditQuery.occurred_from}
            onChange={(event) => setAuditQuery({ ...auditQuery, occurred_from: event.target.value, offset: 0 })}
          />
        </label>
        <label className="field">
          <span>Đến ngày</span>
          <input
            type="date"
            value={auditQuery.occurred_to}
            onChange={(event) => setAuditQuery({ ...auditQuery, occurred_to: event.target.value, offset: 0 })}
          />
        </label>
      </div>
      <AdminSections users={users} audit={audit} status={status} runs={runs} />
      <div className="admin-pager">
        {users && (
          <span>
            Trang tài khoản {users.offset + 1}–{Math.min(users.offset + users.limit, users.total)} / {users.total}
          </span>
        )}
        {audit && (
          <span>
            Nhật ký {audit.offset + 1}–{Math.min(audit.offset + audit.limit, audit.total)} / {audit.total}
          </span>
        )}
        <button
          className="button button-secondary"
          type="button"
          disabled={!users || users.offset === 0}
          onClick={() => setUserQuery({ ...userQuery, offset: Math.max(0, userQuery.offset - PAGE_SIZE) })}
        >
          Trang tài khoản trước
        </button>
        <button
          className="button button-secondary"
          type="button"
          disabled={!users || users.offset + users.limit >= users.total}
          onClick={() => setUserQuery({ ...userQuery, offset: userQuery.offset + PAGE_SIZE })}
        >
          Trang tài khoản sau
        </button>
        <button
          className="button button-secondary"
          type="button"
          disabled={!audit || audit.offset === 0}
          onClick={() => setAuditQuery({ ...auditQuery, offset: Math.max(0, auditQuery.offset - AUDIT_PAGE_SIZE) })}
        >
          Trang nhật ký trước
        </button>
        <button
          className="button button-secondary"
          type="button"
          disabled={!audit || audit.offset + audit.limit >= audit.total}
          onClick={() => setAuditQuery({ ...auditQuery, offset: auditQuery.offset + AUDIT_PAGE_SIZE })}
        >
          Trang nhật ký sau
        </button>
      </div>
    </section>
  );
}
