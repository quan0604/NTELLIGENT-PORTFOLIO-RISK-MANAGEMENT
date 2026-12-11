import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiError, messageWithRequestId } from "../../api/client";
import { getAssets, getPortfolios } from "../../api/resources";
import type { Asset, Portfolio } from "../../api/types";
import { EmptyState, Skeleton } from "../components/States";
import { ASSET_KINDS, RSI_KINDS, SMA_KINDS, newRuleBody, ruleDetail } from "../market/alert-form";
import "../b2.css";
import "./paper-alerts.css";

export interface Rule { id: string; kind: string; threshold: string; channels: string[]; enabled: boolean; portfolio_id?: string | null; asset_id?: string | null; window_days?: number | null; cooldown_hours: number }
interface Event { id: string; session_date?: string | null; fired_at?: string; created_at?: string; status: string; value?: string | null; observed_value?: string | null }

export const kinds: Record<string, string> = { weight_above: "Tỷ trọng vượt ngưỡng", drawdown_below: "Sụt giảm", price_change: "Biến động giá", missing_price: "Thiếu giá", sync_failed: "Đồng bộ thất bại", price_above_sma: "Giá trên đường trung bình", price_below_sma: "Giá dưới đường trung bình", rsi_above: "RSI vượt mức", rsi_below: "RSI xuống dưới mức" };
const channelNames: Record<string, string> = { in_app: "Trong ứng dụng", email: "Email" };

/** Nhãn kênh cho người đọc. Mã kênh lạ không được in ra; hiện "Kênh khác". */
export function channelText(channels: string[]): string {
  if (channels.length === 0) return "Chưa chọn kênh";
  return channels.map((channel) => channelNames[channel] ?? "Kênh khác").join(", ");
}

/** Tên quy tắc: loại + tài sản (nếu có). Không dùng mã định danh. */
export function ruleTitle(rule: Rule, assets: Asset[]): string {
  const kind = kinds[rule.kind] ?? "Loại khác";
  const asset = rule.asset_id ? assets.find((item) => item.id === rule.asset_id) : undefined;
  return asset ? `${kind} · ${asset.symbol}` : kind;
}

/** Nhãn danh mục áp dụng: tên danh mục, hoặc trạng thái khi chưa chọn / chưa tải xong. */
export function scopeLabel(portfolioId: string | null, portfolios: Portfolio[] | null): string {
  if (portfolioId === null) return "Chưa chọn";
  if (portfolios === null) return "Đang tải…";
  return portfolios.find((item) => item.id === portfolioId)?.name ?? "Không tìm thấy";
}

function errorText(error: unknown): string { if (error instanceof ApiError) return `${error.code}: ${error.message}${error.details.map((d) => ` · ${d.field ?? ""}: ${d.message} (${d.code})`).join("")}`; return messageWithRequestId(error, "Không thực hiện được yêu cầu."); }

export interface AlertRuleListProps {
  rules: Rule[];
  assets: Asset[];
  busy: boolean;
  onEdit: (rule: Rule) => void;
  onToggle: (rule: Rule) => void;
  onHistory: (rule: Rule) => void;
}

export function AlertRuleList({ rules, assets, busy, onEdit, onToggle, onHistory }: AlertRuleListProps) {
  return (
    <ul className="pa-list">
      {rules.map((rule) => (
        <li key={rule.id} className="pa-item">
          <div className="pa-item-head">
            <strong className="pa-item-title">{`${ruleTitle(rule, assets)} · ${ruleDetail(rule)}`}</strong>
            <span className="b2-badge">{rule.enabled ? "Đang bật" : "Đã tắt"}</span>
          </div>
          <span className="pa-item-meta">{channelText(rule.channels)}</span>
          <div className="b2-actions">
            <button type="button" className="v2-button v2-button-quiet" disabled={busy} onClick={() => onEdit(rule)}>Sửa</button>
            <button type="button" className="v2-button v2-button-quiet" disabled={busy} onClick={() => onToggle(rule)}>{rule.enabled ? "Tắt" : "Bật"}</button>
            <button type="button" className="v2-button v2-button-quiet" onClick={() => onHistory(rule)}>Lịch sử</button>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function AlertsPage({ csrfToken, portfolioId }: { csrfToken: string | null; portfolioId: string | null }) {
  const [rules, setRules] = useState<Rule[] | null>(null); const [assets, setAssets] = useState<Asset[]>([]); const [portfolios, setPortfolios] = useState<Portfolio[] | null>(null); const [kind, setKind] = useState("weight_above"); const [threshold, setThreshold] = useState(""); const [assetId, setAssetId] = useState(""); const [inApp, setInApp] = useState(true); const [email, setEmail] = useState(false); const [edit, setEdit] = useState<Rule | null>(null); const [events, setEvents] = useState<Event[] | null>(null); const [eventRule, setEventRule] = useState<string | null>(null); const [error, setError] = useState<string | null>(null); const [version, setVersion] = useState(0); const [busy, setBusy] = useState(false); const [windowDays, setWindowDays] = useState(200);
  useEffect(() => { const c = new AbortController(); apiRequest<{ items: Rule[] }>("/alert-rules", { signal: c.signal }).then((data) => { if (!c.signal.aborted) setRules(data.items); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, [version]);
  useEffect(() => { const c = new AbortController(); getAssets("", c.signal).then((data) => { if (!c.signal.aborted) setAssets(data.items.filter((a) => !!a.id)); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, []);
  useEffect(() => { const c = new AbortController(); getPortfolios(c.signal).then((data) => { if (!c.signal.aborted) setPortfolios(data.items); }, () => { if (!c.signal.aborted) setPortfolios([]); }); return () => c.abort(); }, []);
  useEffect(() => { setEvents(null); if (!eventRule) return; const c = new AbortController(); apiRequest<{ items: Event[] }>(`/alert-rules/${encodeURIComponent(eventRule)}/events`, { signal: c.signal }).then((data) => { if (!c.signal.aborted) setEvents(data.items); }, (e: unknown) => { if (!c.signal.aborted) setError(errorText(e)); }); return () => c.abort(); }, [eventRule, version]);
  async function save(e: FormEvent) { e.preventDefault(); if (!csrfToken || busy) return; setBusy(true); setError(null); const channels = [...(inApp ? ["in_app"] : []), ...(email ? ["email"] : [])]; try { await apiRequest(edit ? `/alert-rules/${encodeURIComponent(edit.id)}` : "/alert-rules", { method: edit ? "PATCH" : "POST", csrfToken, body: edit ? (SMA_KINDS.includes(kind) ? { channels } : { threshold, channels }) : newRuleBody({ kind, threshold, windowDays, assetId, portfolioId, channels }) }); setEdit(null); setVersion((v) => v + 1); } catch (reason) { setError(errorText(reason)); } finally { setBusy(false); } }
  async function toggle(rule: Rule) { if (!csrfToken || busy) return; setBusy(true); setError(null); try { await apiRequest(`/alert-rules/${encodeURIComponent(rule.id)}`, { method: "PATCH", csrfToken, body: { enabled: !rule.enabled } }); setVersion((v) => v + 1); } catch (reason) { setError(errorText(reason)); } finally { setBusy(false); } }
  function startEdit(rule: Rule) { setEdit(rule); setKind(rule.kind); setThreshold(rule.threshold); setWindowDays(rule.window_days ?? 200); setInApp(rule.channels.includes("in_app")); setEmail(rule.channels.includes("email")); }

  const needsPortfolio = !ASSET_KINDS.includes(kind) && kind !== "sync_failed";
  const historyRule = eventRule === null ? null : rules?.find((item) => item.id === eventRule) ?? null;

  return (
    <div className="v2-page pa-page">
      <header className="v2-page-head"><h1>Quy tắc cảnh báo</h1></header>
      {error !== null ? <p className="v2-notice v2-notice-err" role="alert">{error}</p> : null}

      <form className="v2-panel pa-form" aria-labelledby="pa-form-title" onSubmit={(e) => { void save(e); }}>
        <h2 id="pa-form-title" className="b2-subhead">{edit ? "Sửa quy tắc" : "Tạo quy tắc"}</h2>
        <div className="pa-form-grid">
          <label className="v2-field">
            <span className="v2-label">Loại</span>
            <select className="v2-select" disabled={!!edit} value={kind} onChange={(e) => setKind(e.target.value)}>
              {Object.entries(kinds).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>
          {SMA_KINDS.includes(kind) ? (
            <label className="v2-field">
              <span className="v2-label">Số phiên</span>
              <select className="v2-select" disabled={!!edit} value={windowDays} onChange={(e) => setWindowDays(Number(e.target.value))}>
                {[20, 50, 200].map((n) => <option key={n} value={n}>{n} phiên</option>)}
              </select>
            </label>
          ) : (
            <label className="v2-field">
              <span className="v2-label">{RSI_KINDS.includes(kind) ? "Mức RSI (0–100)" : "Ngưỡng"}</span>
              <input required className="v2-input" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
            </label>
          )}
          <label className="v2-field">
            <span className="v2-label">Tài sản</span>
            <select className="v2-select" disabled={!!edit} value={assetId} onChange={(e) => setAssetId(e.target.value)}>
              <option value="">Không chọn</option>
              {assets.map((a) => <option key={a.id} value={a.id}>{a.symbol} · {a.exchange}</option>)}
            </select>
          </label>
        </div>
        <fieldset className="pa-checks">
          <legend className="v2-label">Kênh nhận</legend>
          <label className="pa-check"><input type="checkbox" checked={inApp} onChange={(e) => setInApp(e.target.checked)} /><span>Trong ứng dụng</span></label>
          <label className="pa-check"><input type="checkbox" checked={email} onChange={(e) => setEmail(e.target.checked)} /><span>Email</span></label>
        </fieldset>
        <p className="b2-note">{needsPortfolio ? `Danh mục: ${scopeLabel(portfolioId, portfolios)}` : "Quy tắc này không gắn với danh mục."}</p>
        <div className="b2-actions">
          <button type="submit" className="v2-button" disabled={busy || !csrfToken}>Lưu</button>
          {edit ? <button type="button" className="v2-button v2-button-quiet" onClick={() => setEdit(null)}>Hủy sửa</button> : null}
        </div>
      </form>

      <section className="v2-panel" aria-labelledby="pa-rules-title">
        <h2 id="pa-rules-title" className="b2-subhead">Quy tắc của bạn</h2>
        {rules === null && error === null ? <Skeleton label="Đang tải quy tắc" /> : null}
        {rules !== null && rules.length === 0 ? <EmptyState title="Chưa có quy tắc" body="Tạo quy tắc đầu tiên bằng biểu mẫu phía trên." /> : null}
        {rules !== null && rules.length > 0 ? (
          <AlertRuleList
            rules={rules}
            assets={assets}
            busy={busy}
            onEdit={startEdit}
            onToggle={(rule) => { void toggle(rule); }}
            onHistory={(rule) => setEventRule(rule.id)}
          />
        ) : null}
      </section>

      {eventRule !== null ? (
        <section className="v2-panel" aria-labelledby="pa-history-title">
          <h2 id="pa-history-title" className="b2-subhead">Lịch sử quy tắc</h2>
          <p className="b2-note">{historyRule ? `${ruleTitle(historyRule, assets)} · ${ruleDetail(historyRule)}` : "Quy tắc đã chọn"}</p>
          {events === null ? <Skeleton label="Đang tải lịch sử" /> : null}
          {events !== null && events.length === 0 ? <EmptyState title="Chưa có sự kiện" body="Quy tắc này chưa phát sinh cảnh báo nào." /> : null}
          {events !== null && events.length > 0 ? (
            <ul className="pa-list">
              {events.map((event) => (
                <li key={event.id} className="pa-item">{event.session_date ? `Phiên ${event.session_date} · ` : ""}{event.fired_at ?? event.created_at} · {event.status} · {event.value ?? event.observed_value ?? "—"}</li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
