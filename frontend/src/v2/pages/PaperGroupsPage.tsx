import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiError, messageWithRequestId } from "../../api/client";

export interface PaperGroup { id: string; name: string; join_code: string; portfolio_id: string; start_cash: string; currency: string; start_date: string; end_date: string }
interface Row { rank: number; display_name: string; twr: string | null; mdd: string | null; trades: number }
interface Board { as_of: string; items: Row[] }

export function PaperGroupsPage({ csrfToken, group, onGroup }: { csrfToken: string | null; group: PaperGroup | null; onGroup: (group: PaperGroup) => void }) {
  const [name, setName] = useState(""); const [cash, setCash] = useState("100000000"); const [currency, setCurrency] = useState("VND");
  const [start, setStart] = useState(""); const [end, setEnd] = useState(""); const [code, setCode] = useState(""); const [asOf, setAsOf] = useState("");
  const [board, setBoard] = useState<Board | null>(null); const [error, setError] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [loading, setLoading] = useState(false);
  useEffect(() => {
    setBoard(null); if (!group) return;
    const controller = new AbortController(); setLoading(true); setError(null);
    const query = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
    apiRequest<Board>(`/paper-groups/${encodeURIComponent(group.id)}/leaderboard${query}`, { signal: controller.signal }).then((data) => { if (!controller.signal.aborted) setBoard(data); }, (reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof ApiError && reason.status === 404 ? "Không tìm thấy nhóm." : messageWithRequestId(reason, "Không tải được bảng xếp hạng.")); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [group, asOf]);
  async function submit(event: FormEvent, join: boolean) { event.preventDefault(); if (!csrfToken || busy) return; setBusy(true); setError(null); try { onGroup(await apiRequest<PaperGroup>(join ? "/paper-groups/join" : "/paper-groups", { method: "POST", csrfToken, body: join ? { join_code: code } : { name, start_cash: cash, currency, start_date: start, end_date: end } })); } catch (reason) { setError(messageWithRequestId(reason, "Không lưu được nhóm.")); } finally { setBusy(false); } }
  return <section><h1>Nhóm giao dịch giấy</h1><p>Danh mục trong nhóm là <strong>Mô phỏng</strong>, tách biệt với sổ thật.</p>
    <form onSubmit={(event) => { void submit(event, false); }}><h2>Tạo nhóm</h2>
      <label>Tên nhóm <input required value={name} onChange={(e) => setName(e.target.value)} /></label>{" "}
      <label>Tiền ban đầu <input required value={cash} onChange={(e) => setCash(e.target.value)} /></label>{" "}
      <label>Tiền tệ <select value={currency} onChange={(e) => setCurrency(e.target.value)}><option>VND</option><option>USD</option></select></label>{" "}
      <label>Ngày bắt đầu <input type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></label>{" "}
      <label>Ngày kết thúc <input type="date" required value={end} onChange={(e) => setEnd(e.target.value)} /></label>{" "}<button disabled={busy || !csrfToken}>Tạo nhóm</button>
    </form>
    <form onSubmit={(event) => { void submit(event, true); }}><h2>Tham gia nhóm</h2><label>Mã tham gia <input required value={code} onChange={(e) => setCode(e.target.value)} /></label>{" "}<button disabled={busy || !csrfToken}>Tham gia</button></form>
    <p>Để mở lại nhóm sau khi tải trang, hãy tham gia lại bằng mã mời.</p>
    {group ? <section><h2>{group.name} · Mô phỏng</h2><p>Mã tham gia: <strong>{group.join_code}</strong></p><a href="#/lenh-giay">Đặt lệnh giấy</a><h3>Bảng xếp hạng</h3><label>Ngày chốt bảng xếp hạng <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} /></label><p>Bỏ trống để chốt theo phiên mới nhất của máy chủ.</p>
      {loading ? <p role="status">Đang tải bảng xếp hạng…</p> : null}{board ? <><p>Ngày chốt: {board.as_of}</p><table><thead><tr><th>Hạng</th><th>Tên</th><th>TWR</th><th>MDD</th><th>Giao dịch</th></tr></thead><tbody>{board.items.map((row, index) => <tr key={index}><td>{row.rank}</td><td>{row.display_name}</td><td>{row.twr ?? "Thiếu dữ liệu"}</td><td>{row.mdd ?? "Thiếu dữ liệu"}</td><td>{row.trades}</td></tr>)}</tbody></table></> : null}</section> : null}
    {error ? <p role="alert">{error}</p> : null}
  </section>;
}
