import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { InstrumentStats } from "../../api/instruments-analysis";
import { previewWhatIf, type WhatIfResult } from "../../api/market";
import type { InstrumentRow } from "../../api/workspace";
import { messageWithRequestId } from "../../api/client";
import { nf, pct } from "../design/format";
import { createWhatIfGuard, KIND_LABELS, PERF_ITEMS } from "./analysis-model";

export function formatWhatIfValue(
  raw: string | null | undefined,
  decimals = 2,
  suffix = "",
): string {
  if (raw === null || raw === undefined || raw === "") return "—";
  const num = Number(raw);
  if (!Number.isFinite(num)) return "—";
  return `${nf(num, decimals)}${suffix}`;
}

export interface OverviewTabProps {
  userId?: string | null;
  instrument: InstrumentRow;
  stats: InstrumentStats | null;
  statsLoading: boolean;
  statsError: boolean;
  onRetryStats: () => void;
  portfolioId: string | null;
  csrfToken: string | null;
  isLive?: boolean;
  source?: string | null;
  sourceLabel?: string;
  previewWhatIfFn?: typeof previewWhatIf;
}

export function OverviewTab({
  userId = null,
  instrument,
  stats,
  statsLoading,
  statsError,
  onRetryStats,
  portfolioId,
  csrfToken,
  isLive,
  source,
  sourceLabel,
  previewWhatIfFn = previewWhatIf,
}: OverviewTabProps) {
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [quantity, setQuantity] = useState("1");
  const [whatIfBusy, setWhatIfBusy] = useState(false);
  const [whatIfError, setWhatIfError] = useState<string | null>(null);
  const [whatIfResult, setWhatIfResult] = useState<WhatIfResult | null>(null);

  const guardRef = useRef<ReturnType<typeof createWhatIfGuard> | null>(null);
  if (!guardRef.current) {
    guardRef.current = createWhatIfGuard();
  }

  const invalidateWhatIf = () => {
    guardRef.current?.invalidate();
    setWhatIfBusy(false);
    setWhatIfError(null);
    setWhatIfResult(null);
  };

  useEffect(() => {
    const guard = createWhatIfGuard();
    guardRef.current = guard;
    return () => {
      guard.dispose();
    };
  }, []);

  useEffect(() => {
    invalidateWhatIf();
  }, [userId, instrument.id, portfolioId]);

  const d = instrument.price_decimals;
  const perfValues = PERF_ITEMS.map((item) => {
    const raw = stats?.performance?.[item.key] ?? null;
    const num = raw !== null ? Number(raw) : null;
    return { ...item, num: num !== null && Number.isFinite(num) ? num : null };
  });
  const pMax = Math.max(1, ...perfValues.map((p) => (p.num !== null ? Math.abs(p.num) : 0)));

  const fmtVal = (raw: string | null | undefined) => {
    if (!raw) return "—";
    const num = Number(raw);
    return Number.isFinite(num) ? nf(num, d) : "—";
  };

  const fmtVol = (raw: string | null | undefined) => {
    if (!raw) return "—";
    const num = Number(raw);
    if (!Number.isFinite(num)) return "—";
    return nf(num, num >= 1000 ? 0 : 2);
  };

  const handleWhatIf = async () => {
    invalidateWhatIf();
    if (!instrument.asset_id || !portfolioId || !csrfToken) {
      setWhatIfError("Cần danh mục và phiên đăng nhập để xem thử.");
      return;
    }
    const qtyNum = Number(quantity.replace(",", "."));
    if (!Number.isFinite(qtyNum) || qtyNum <= 0) {
      setWhatIfError("Số lượng phải lớn hơn 0.");
      return;
    }
    const token = guardRef.current!.begin();
    setWhatIfBusy(true);
    setWhatIfError(null);
    try {
      const snap = await previewWhatIfFn(
        portfolioId,
        {
          asset_id: String(instrument.asset_id),
          side,
          quantity: String(qtyNum),
          price: null,
        },
        csrfToken,
        token.signal,
      );
      if (!token.isCurrent()) {
        return;
      }
      setWhatIfResult(snap);
    } catch (err) {
      if (!token.isCurrent()) {
        return;
      }
      setWhatIfError(messageWithRequestId(err, "Không thể mô phỏng lúc này."));
    } finally {
      guardRef.current?.finish(token);
      if (token.isCurrent()) {
        setWhatIfBusy(false);
      }
    }
  };

  return (
    <>
      {statsError ? (
        <section className="card" style={{ marginBottom: 12 }}>
          <div className="card-b" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
            <span className="dn">Không tải được thống kê mã.</span>
            <button type="button" className="btn sm" onClick={onRetryStats}>Thử lại</button>
          </div>
        </section>
      ) : null}

      <div className="grid2" style={{ marginTop: 0 }}>
        <section className="card">
          <div className="card-h">
            <h2>Hiệu suất</h2>
            {statsLoading ? <span className="mut" style={{ fontSize: 12 }}>Đang tải…</span> : null}
          </div>
          <div
            className="card-b"
            style={{ display: "grid", gridTemplateColumns: "repeat(6,minmax(0,1fr))", gap: 10, alignItems: "end", height: 200 }}
          >
            {perfValues.map((item) => {
              const val = item.num;
              const h = val !== null ? Math.max(4, (Math.abs(val) / pMax) * 120) : 0;
              return (
                <div
                  key={item.key}
                  style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, height: "100%", justifyContent: "flex-end" }}
                >
                  <span className={`num ${val === null ? "mut" : val >= 0 ? "up" : "dn"}`} style={{ fontSize: 12.5 }}>
                    {val === null ? "—" : pct(val)}
                  </span>
                  {val !== null ? (
                    <div
                      className={`pbar ${val >= 0 ? "u" : "d"}`}
                      style={{ "--h": `${h}px` } as CSSProperties}
                    />
                  ) : (
                    <div style={{ height: 4, width: "100%", maxWidth: 44, background: "var(--line2)", borderRadius: 3 }} />
                  )}
                  <span className="mut" style={{ fontSize: 12 }}>{item.label}</span>
                </div>
              );
            })}
          </div>
        </section>

        <section className="card">
          <div className="card-h">
            <h2>Thông tin mã</h2>
          </div>
          <div className="card-b">
            <dl className="kv">
              <div>
                <dt>Cao / thấp hôm nay</dt>
                <dd className="num">{fmtVal(stats?.day_high)} / {fmtVal(stats?.day_low)}</dd>
              </div>
              <div>
                <dt>Biên độ 52 tuần</dt>
                <dd className="num">{fmtVal(stats?.high_52w)} / {fmtVal(stats?.low_52w)}</dd>
              </div>
              <div>
                <dt>Khối lượng</dt>
                <dd className="num">{fmtVol(stats?.volume)}</dd>
              </div>
              <div>
                <dt>Loại</dt>
                <dd>{KIND_LABELS[instrument.kind] ?? instrument.kind}</dd>
              </div>
              <div>
                <dt>Nguồn giá</dt>
                <dd>{sourceLabel ?? (stats?.source === "simulated" ? "Mô phỏng" : (stats?.source ?? "Chưa xác định"))}</dd>
              </div>
              <div>
                <dt>Giờ giao dịch</dt>
                <dd>{(source !== undefined ? source : (stats?.source ?? null)) === null ? "—" : (isLive ?? (stats?.source !== "simulated")) ? "24/7" : "Theo phiên mô phỏng"}</dd>
              </div>
            </dl>
          </div>
        </section>
      </div>

      {instrument.asset_id !== null ? (
        <section className="card" style={{ marginTop: 12 }}>
          <div className="card-h">
            <h2>Thử trước khi mua</h2>
            <span className="chip">Không ghi vào sổ</span>
          </div>
          <div className="card-b" style={{ display: "flex", gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}>
            <div className="field">
              <label htmlFor="wf1">Lệnh</label>
              <select
                className="input"
                id="wf1"
                value={side}
                onChange={(e) => {
                  invalidateWhatIf();
                  setSide(e.target.value as "buy" | "sell");
                }}
              >
                <option value="buy">Mua</option>
                <option value="sell">Bán</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="wf2">Số lượng</label>
              <input
                className="input num"
                id="wf2"
                value={quantity}
                onChange={(e) => {
                  invalidateWhatIf();
                  setQuantity(e.target.value);
                }}
              />
            </div>
            <button type="button" className="btn" disabled={whatIfBusy} onClick={handleWhatIf}>
              {whatIfBusy ? "Đang tính…" : "Xem thử"}
            </button>
            <span className="mut" style={{ fontSize: 13 }}>
              Xem tỷ trọng, tiền mặt và độ biến động của danh mục thay đổi thế nào.
            </span>
          </div>
          {whatIfError ? (
            <div className="card-b dn" style={{ paddingTop: 0, fontSize: 12.5 }}>{whatIfError}</div>
          ) : null}
          {whatIfResult ? (
            <div className="card-b" style={{ paddingTop: 0 }}>
              <dl className="kv">
                <div>
                  <dt>Tiền mặt sau lệnh</dt>
                  <dd className="num">{formatWhatIfValue(whatIfResult.after?.cash, 2)}</dd>
                </div>
                <div>
                  <dt>Tổng giá trị danh mục</dt>
                  <dd className="num">{formatWhatIfValue(whatIfResult.after?.nav, 2)}</dd>
                </div>
                <div>
                  <dt>Tỷ trọng mã</dt>
                  <dd className="num">{formatWhatIfValue(whatIfResult.after?.asset_weight, 2, "%")}</dd>
                </div>
              </dl>
            </div>
          ) : null}
        </section>
      ) : null}
    </>
  );
}
