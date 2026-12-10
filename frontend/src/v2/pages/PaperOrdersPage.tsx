import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, messageWithRequestId } from "../../api/client";
import { getAssets, getExchangeSessions, getFeeSchedules, getPaperGroups } from "../../api/resources";
import type { Asset, FeeSchedule, PaperGroup } from "../../api/types";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { exchangeMicOf, previewFees, selectFeeSchedule } from "../transactions/markets";
import { paperSessionPreview } from "./paperSession";
import "../b2.css";
import "./paper-alerts.css";

interface Order { id: string; asset_id: string; side: string; quantity: string; status: string; reject_reason?: string | null; fill_session?: string | null; fill_price?: string | null; cutoff_rule?: string; close_time?: string; transaction_id?: string | null }
const reasons: Record<string, string> = { invalid_lot_size: "Số lượng không đúng quy cách lô", invalid_price_tick: "Giá khớp không đúng bước giá", price_out_of_band: "Giá khớp ngoài biên độ", missing_reference_price: "Thiếu giá tham chiếu phiên trước", missing_price_rule: "Thiếu quy tắc giá", insufficient_cash: "Không đủ tiền", insufficient_quantity: "Không đủ số lượng", missing_prices: "Thiếu giá", unknown_asset: "Tài sản không hợp lệ" };

/**
 * Nhóm đang dùng để đặt lệnh: nhóm chọn trong ô trước, rồi nhóm đang mở ở Nhóm giấy, rồi nhóm đầu tiên
 * trong danh sách của máy chủ. Khi danh sách chưa tải xong (null) thì giữ nhóm đang mở.
 */
export function resolvePaperGroup(groups: PaperGroup[] | null, current: PaperGroup | null, chosenId: string | null): PaperGroup | null {
  if (groups === null || groups.length === 0) return current;
  const chosen = chosenId === null ? undefined : groups.find((item) => item.id === chosenId);
  if (chosen) return chosen;
  if (current && groups.some((item) => item.id === current.id)) return current;
  return groups[0] ?? null;
}

export function PaperOrdersPage({ group, csrfToken }: { group: PaperGroup | null; csrfToken: string | null }) {
  const [estimatedPrice, setEstimatedPrice] = useState("");
  const [sessions, setSessions] = useState<string[]>([]); const [clock, setClock] = useState(() => new Date());
  const localDay = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit" }).format(clock);
  const [assets, setAssets] = useState<Asset[]>([]); const [assetId, setAssetId] = useState(""); const [side, setSide] = useState("buy"); const [quantity, setQuantity] = useState(""); const [orders, setOrders] = useState<Order[]>([]); const [fees, setFees] = useState<FeeSchedule[]>([]); const [error, setError] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [version, setVersion] = useState(0); const [loading, setLoading] = useState(true);
  const [groups, setGroups] = useState<PaperGroup[] | null>(null); const [groupsError, setGroupsError] = useState<unknown>(null); const [groupsKey, setGroupsKey] = useState(0); const [chosenId, setChosenId] = useState<string | null>(null);
  const current = resolvePaperGroup(groups, group, chosenId);
  const portfolioId = current?.portfolio_id ?? null;

  useEffect(() => { const c = new AbortController(); setGroupsError(null); getPaperGroups(c.signal).then((data) => { if (!c.signal.aborted) setGroups(data.items); }, (e: unknown) => { if (!c.signal.aborted) setGroupsError(e); }); return () => c.abort(); }, [groupsKey]);
  useEffect(() => { const c = new AbortController(); getAssets("", c.signal).then((data) => { if (!c.signal.aborted) setAssets(data.items.filter((item) => Boolean(item.id))); }, (e: unknown) => { if (!c.signal.aborted) setError(messageWithRequestId(e, "Không tải được tài sản.")); }); return () => c.abort(); }, []);
  useEffect(() => { const c = new AbortController(); const asset = assets.find((a) => a.id === assetId); setFees([]); if (asset) getFeeSchedules(exchangeMicOf(asset.exchange), c.signal).then((data) => { if (!c.signal.aborted) setFees(data.items); }, () => { if (!c.signal.aborted) setError("Không tải được biểu phí."); }); return () => c.abort(); }, [assetId, assets]);
  useEffect(() => { const timer = window.setInterval(() => setClock(new Date()), 30000); return () => window.clearInterval(timer); }, []);
  useEffect(() => { const c = new AbortController(); const asset = assets.find((a) => a.id === assetId); setSessions([]); if (asset && exchangeMicOf(asset.exchange) === "XSTC") { const end = new Date(`${localDay}T00:00:00Z`); end.setUTCDate(end.getUTCDate() + 30); getExchangeSessions("XSTC", { from: localDay, to: end.toISOString().slice(0, 10) }, c.signal).then((data) => { if (!c.signal.aborted) setSessions(data.items.map((item) => item.session_date)); }, () => { if (!c.signal.aborted) setSessions([]); }); } return () => c.abort(); }, [assetId, assets, localDay]);
  useEffect(() => { setOrders([]); setLoading(Boolean(portfolioId)); if (!portfolioId) return; const c = new AbortController(); apiRequest<{ items: Order[] }>(`/portfolios/${encodeURIComponent(portfolioId)}/paper-orders`, { signal: c.signal }).then((data) => { if (!c.signal.aborted) setOrders(data.items); }, (e: unknown) => { if (!c.signal.aborted) setError(messageWithRequestId(e, "Không tải được lệnh.")); }).finally(() => { if (!c.signal.aborted) setLoading(false); }); return () => c.abort(); }, [portfolioId, version]);
  async function submit(e: FormEvent) { e.preventDefault(); if (!portfolioId || !csrfToken || busy) return; setBusy(true); setError(null); try { const order = await apiRequest<Order>(`/portfolios/${encodeURIComponent(portfolioId)}/paper-orders`, { method: "POST", csrfToken, body: { asset_id: assetId, side, quantity } }); setOrders((previous) => [order, ...previous.filter((item) => item.id !== order.id)]); } catch (reason) { setError(messageWithRequestId(reason, "Không đặt được lệnh.")); } finally { setBusy(false); } }
  const asset = assets.find((item) => item.id === assetId);
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  const schedule = asset ? selectFeeSchedule(fees, exchangeMicOf(asset.exchange), today) : null;
  const estimate = asset ? previewFees({ side: side === "sell" ? "sell" : "buy", quantity, price: estimatedPrice, currency: asset.currency, schedule }) : null;
  const expectedSession = asset ? paperSessionPreview(exchangeMicOf(asset.exchange), clock, sessions) : null;
  const noGroups = groups !== null && current === null;

  return (
    <div className="v2-page b2-page pa-page">
      <header className="v2-page-head">
        <h1>Lệnh giấy · Mô phỏng</h1>
      </header>
      {error !== null ? <p className="v2-notice v2-notice-err" role="alert">{error}</p> : null}
      {groupsError !== null ? (
        <ErrorState title="Không tải được nhóm giấy" body={messageWithRequestId(groupsError, "Không tải được nhóm giấy.")} onRetry={() => setGroupsKey((value) => value + 1)} />
      ) : null}
      {groups === null && groupsError === null && group === null ? <Skeleton label="Đang tải nhóm giấy" /> : null}
      {noGroups ? (
        <EmptyState title="Chưa có nhóm giấy" body="Hãy tạo hoặc tham gia nhóm giấy trước khi đặt lệnh." action={<a className="v2-button" href="#/nhom-giay">Mở nhóm giấy</a>} />
      ) : null}

      {current !== null ? (
        <>
          <section className="v2-panel" aria-label="Đặt lệnh giấy">
            <div className="pa-group-head">
              <p>Nhóm {current.name} · danh mục mô phỏng</p>
              {groups !== null && groups.length > 1 ? (
                <label className="v2-field">
                  <span className="v2-label">Chọn nhóm</span>
                  <select className="v2-select" value={current.id} onChange={(event) => setChosenId(event.target.value)}>
                    {groups.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                </label>
              ) : null}
            </div>
            <form className="pa-form" onSubmit={(e) => { void submit(e); }}>
              <div className="pa-form-grid">
                <label className="v2-field">
                  <span className="v2-label">Tài sản</span>
                  <select required className="v2-select" value={assetId} onChange={(e) => setAssetId(e.target.value)}>
                    <option value="">Chọn mã</option>
                    {assets.map((a) => <option key={a.id} value={a.id}>{a.symbol} · {a.exchange}</option>)}
                  </select>
                </label>
                <label className="v2-field">
                  <span className="v2-label">Loại lệnh</span>
                  <select className="v2-select" value={side} onChange={(e) => setSide(e.target.value)}>
                    <option value="buy">Mua</option>
                    <option value="sell">Bán</option>
                  </select>
                </label>
                <label className="v2-field">
                  <span className="v2-label">Số lượng</span>
                  <input required inputMode="decimal" className="v2-input v2-input-number" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
                </label>
              </div>
              <p className="b2-note">Quy cách lô: {asset?.lot_size ?? "Chưa có dữ liệu"}. Phiên dự kiến: {expectedSession ?? "chưa xác định"}. Dự kiến theo lịch sàn, giờ thiết bị và cutoff XSTC 14:45; máy chủ xác nhận khi nhận lệnh.</p>
              <label className="v2-field">
                <span className="v2-label">Giá giả định để ước tính</span>
                <input inputMode="decimal" className="v2-input v2-input-number" value={estimatedPrice} onChange={(e) => setEstimatedPrice(e.target.value)} />
              </label>
              <p className="b2-note">Giá giả định chỉ dùng để ước tính phí, không gửi theo lệnh; giá khớp thực tế do máy chủ xác định.</p>
              {estimate ? <p className="b2-note">{estimate.message ?? `Phí dự kiến ${estimate.fee} ${estimate.currency}; thuế dự kiến ${estimate.tax} ${estimate.currency}.`}</p> : null}
              {schedule ? <p className="b2-note">Biểu phí {schedule.broker_code}, hiệu lực từ {schedule.effective_from}.</p> : null}
              <div className="b2-actions">
                <button type="submit" className="v2-button" disabled={!csrfToken || busy || !portfolioId}>Đặt lệnh giấy</button>
              </div>
            </form>
          </section>

          <section className="v2-panel" aria-labelledby="pa-orders-title">
            <div className="b2-section-head">
              <h2 id="pa-orders-title" className="b2-subhead">Lệnh đã đặt</h2>
              <button type="button" className="v2-button v2-button-quiet" onClick={() => setVersion((v) => v + 1)}>Cập nhật trạng thái</button>
            </div>
            <p className="b2-note">Lệnh chờ có thể bị từ chối khi kiểm giá khớp; lệnh bị từ chối không sinh giao dịch.</p>
            {loading ? <Skeleton label="Đang tải lệnh" /> : null}
            {!loading && orders.length === 0 ? <EmptyState title="Chưa có lệnh" body="Lệnh giấy bạn đặt sẽ hiện ở đây." /> : null}
            {orders.length > 0 ? (
              <ul className="pa-list">
                {orders.map((o) => (
                  <li key={o.id} className="pa-item">{assets.find((a) => a.id === o.asset_id)?.symbol ?? o.asset_id} · {o.side === "buy" ? "Mua" : "Bán"} · {o.quantity} · {o.status === "pending" ? "Chờ khớp" : o.status === "filled" ? "Đã khớp" : o.status === "rejected" ? "Bị từ chối" : o.status}{o.reject_reason ? `: ${reasons[o.reject_reason] ?? o.reject_reason} (${o.reject_reason})` : ""}{o.fill_session ? ` · Phiên ${o.fill_session}` : ""}{o.fill_price ? ` · Giá ${o.fill_price}` : ""}</li>
                ))}
              </ul>
            ) : null}
          </section>
        </>
      ) : null}
    </div>
  );
}
