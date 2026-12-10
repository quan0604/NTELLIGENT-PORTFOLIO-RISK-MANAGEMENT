import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiError, messageWithRequestId } from "../../api/client";
import { getPaperGroups } from "../../api/resources";
import type { PaperGroup } from "../../api/types";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import "../b2.css";
import "./paper-alerts.css";

export type { PaperGroup } from "../../api/types";

interface Row { rank: number; display_name: string; twr: string | null; mdd: string | null; trades: number }
interface Board { as_of: string; items: Row[] }

/** Đưa nhóm vừa tạo hoặc tham gia vào danh sách: thay bản cũ cùng id, nếu chưa có thì thêm lên đầu. */
export function upsertPaperGroup(groups: PaperGroup[], group: PaperGroup): PaperGroup[] {
  return groups.some((item) => item.id === group.id)
    ? groups.map((item) => (item.id === group.id ? group : item))
    : [group, ...groups];
}

export function PaperGroupList({ groups, activeId, onSelect }: { groups: PaperGroup[]; activeId: string | null; onSelect: (group: PaperGroup) => void }) {
  return (
    <ul className="b2-watchlist-list">
      {groups.map((item) => {
        const active = item.id === activeId;
        return (
          <li key={item.id}>
            <button
              type="button"
              className={active ? "b2-watchlist-button is-active" : "b2-watchlist-button"}
              aria-pressed={active}
              onClick={() => onSelect(item)}
            >
              <span>{item.name}</span>
              <small>{item.start_date} → {item.end_date}</small>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function PaperGroupsPage({ csrfToken, group, onGroup }: { csrfToken: string | null; group: PaperGroup | null; onGroup: (group: PaperGroup) => void }) {
  const [name, setName] = useState(""); const [cash, setCash] = useState("100000000"); const [currency, setCurrency] = useState("VND");
  const [start, setStart] = useState(""); const [end, setEnd] = useState(""); const [code, setCode] = useState(""); const [asOf, setAsOf] = useState("");
  const [groups, setGroups] = useState<PaperGroup[] | null>(null); const [listError, setListError] = useState<unknown>(null); const [listKey, setListKey] = useState(0);
  const [board, setBoard] = useState<Board | null>(null); const [boardError, setBoardError] = useState<string | null>(null); const [boardLoading, setBoardLoading] = useState(false);
  const [error, setError] = useState<string | null>(null); const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setListError(null);
    getPaperGroups(controller.signal).then(
      (result) => { if (!controller.signal.aborted) setGroups(result.items); },
      (reason: unknown) => { if (!controller.signal.aborted) setListError(reason); },
    );
    return () => controller.abort();
  }, [listKey]);

  useEffect(() => {
    setBoard(null); setBoardError(null); setBoardLoading(false);
    if (!group) return;
    const controller = new AbortController(); setBoardLoading(true);
    const query = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
    apiRequest<Board>(`/paper-groups/${encodeURIComponent(group.id)}/leaderboard${query}`, { signal: controller.signal }).then(
      (data) => { if (!controller.signal.aborted) setBoard(data); },
      (reason: unknown) => {
        if (!controller.signal.aborted) setBoardError(reason instanceof ApiError && reason.status === 404 ? "Không tìm thấy nhóm." : messageWithRequestId(reason, "Không tải được bảng xếp hạng."));
      },
    ).finally(() => { if (!controller.signal.aborted) setBoardLoading(false); });
    return () => controller.abort();
  }, [group, asOf]);

  async function submit(event: FormEvent, join: boolean) {
    event.preventDefault();
    if (!csrfToken || busy) return;
    setBusy(true); setError(null);
    try {
      const saved = await apiRequest<PaperGroup>(join ? "/paper-groups/join" : "/paper-groups", {
        method: "POST",
        csrfToken,
        body: join ? { join_code: code } : { name, start_cash: cash, currency, start_date: start, end_date: end },
      });
      setGroups((previous) => upsertPaperGroup(previous ?? [], saved));
      onGroup(saved);
    } catch (reason) {
      setError(messageWithRequestId(reason, "Không lưu được nhóm."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="v2-page b2-page pa-page">
      <header className="v2-page-head">
        <h1>Nhóm giao dịch giấy</h1>
        <p className="v2-muted">Danh mục trong nhóm là <strong>Mô phỏng</strong>, tách biệt với sổ thật.</p>
      </header>
      {error !== null ? <p className="v2-notice v2-notice-err" role="alert">{error}</p> : null}

      <div className="b2-watchlist-grid">
        <div className="pa-stack">
          <section className="v2-panel" aria-labelledby="pa-groups-list-title">
            <h2 id="pa-groups-list-title" className="b2-subhead">Nhóm của bạn</h2>
            {listError !== null ? (
              <ErrorState
                title="Không tải được danh sách nhóm"
                body={messageWithRequestId(listError, "Không tải được danh sách nhóm.")}
                onRetry={() => setListKey((value) => value + 1)}
              />
            ) : groups === null ? (
              <Skeleton label="Đang tải danh sách nhóm" />
            ) : groups.length === 0 ? (
              <EmptyState title="Chưa có nhóm nào" body="Tạo nhóm mới hoặc tham gia bằng mã mời bên dưới." />
            ) : (
              <PaperGroupList groups={groups} activeId={group?.id ?? null} onSelect={onGroup} />
            )}
          </section>

          <form className="v2-panel pa-form" aria-labelledby="pa-create-title" onSubmit={(event) => { void submit(event, false); }}>
            <h2 id="pa-create-title" className="b2-subhead">Tạo nhóm</h2>
            <div className="pa-form-grid">
              <label className="v2-field">
                <span className="v2-label">Tên nhóm</span>
                <input required className="v2-input" value={name} onChange={(event) => setName(event.target.value)} />
              </label>
              <label className="v2-field">
                <span className="v2-label">Tiền ban đầu</span>
                <input required inputMode="decimal" className="v2-input v2-input-number" value={cash} onChange={(event) => setCash(event.target.value)} />
              </label>
              <label className="v2-field">
                <span className="v2-label">Tiền tệ</span>
                <select className="v2-select" value={currency} onChange={(event) => setCurrency(event.target.value)}>
                  <option>VND</option>
                  <option>USD</option>
                </select>
              </label>
              <label className="v2-field">
                <span className="v2-label">Ngày bắt đầu</span>
                <input type="date" required className="v2-input" value={start} onChange={(event) => setStart(event.target.value)} />
              </label>
              <label className="v2-field">
                <span className="v2-label">Ngày kết thúc</span>
                <input type="date" required className="v2-input" value={end} onChange={(event) => setEnd(event.target.value)} />
              </label>
            </div>
            <div className="b2-actions">
              <button type="submit" className="v2-button" disabled={busy || !csrfToken}>Tạo nhóm</button>
            </div>
          </form>

          <form className="v2-panel pa-form" aria-labelledby="pa-join-title" onSubmit={(event) => { void submit(event, true); }}>
            <h2 id="pa-join-title" className="b2-subhead">Tham gia nhóm</h2>
            <label className="v2-field">
              <span className="v2-label">Mã tham gia</span>
              <input required className="v2-input v2-input-number" value={code} onChange={(event) => setCode(event.target.value)} />
            </label>
            <div className="b2-actions">
              <button type="submit" className="v2-button" disabled={busy || !csrfToken}>Tham gia</button>
            </div>
          </form>
        </div>

        <div className="pa-stack">
          {group === null ? (
            <EmptyState title="Chưa chọn nhóm" body="Chọn một nhóm trong danh sách để xem bảng xếp hạng và đặt lệnh giấy." />
          ) : (
            <section className="v2-panel" aria-label="Chi tiết nhóm">
              <div className="b2-section-head">
                <h2>{group.name} · Mô phỏng</h2>
                <a className="v2-button v2-button-quiet" href="#/lenh-giay">Đặt lệnh giấy</a>
              </div>
              {group.join_code ? <p className="v2-muted">Mã tham gia: <strong>{group.join_code}</strong></p> : null}

              <h3 className="b2-subhead">Bảng xếp hạng</h3>
              <label className="v2-field">
                <span className="v2-label">Ngày chốt bảng xếp hạng</span>
                <input type="date" className="v2-input" value={asOf} onChange={(event) => setAsOf(event.target.value)} />
              </label>
              <p className="b2-note">Bỏ trống để chốt theo phiên mới nhất của máy chủ.</p>

              {boardLoading ? <Skeleton label="Đang tải bảng xếp hạng" /> : null}
              {boardError !== null ? <ErrorState title="Không tải được bảng xếp hạng" body={boardError} /> : null}
              {board !== null && board.items.length === 0 ? (
                <EmptyState title="Chưa có bảng xếp hạng" body="Nhóm chưa có số liệu để chốt tại ngày đã chọn." />
              ) : null}
              {board !== null && board.items.length > 0 ? (
                <>
                  <p className="b2-note">Ngày chốt: {board.as_of}</p>
                  <div className="v2-table-wrap">
                    <table className="v2-table pa-board">
                      <thead>
                        <tr><th>Hạng</th><th>Tên</th><th>TWR</th><th>MDD</th><th>Giao dịch</th></tr>
                      </thead>
                      <tbody>
                        {board.items.map((row, index) => (
                          <tr key={`${row.rank}-${index}`}>
                            <td>{row.rank}</td>
                            <td>{row.display_name}</td>
                            <td>{row.twr ?? "Thiếu dữ liệu"}</td>
                            <td>{row.mdd ?? "Thiếu dữ liệu"}</td>
                            <td>{row.trades}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
