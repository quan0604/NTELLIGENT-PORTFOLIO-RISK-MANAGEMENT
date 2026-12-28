import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { getRiskProfile } from "../../api/resources";
import type { Portfolio, RiskProfile } from "../../api/types";
import { nf } from "../design/format";
import { staggerIn } from "../design/motion";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import { getRisk, type RiskSnapshot } from "./overview-api";

const RISK_CATEGORY_META: Record<
  RiskProfile["risk_category"],
  { label: string; limit: number; markerLeft: string }
> = {
  conservative: { label: "Thận trọng", limit: 15, markerLeft: "16%" },
  balanced: { label: "Cân bằng", limit: 20, markerLeft: "50%" },
  aggressive: { label: "Mạo hiểm", limit: 30, markerLeft: "84%" },
};

export interface RiskPageProps {
  portfolios: Portfolio[];
  portfoliosLoading: boolean;
  portfoliosError: { message: string; requestId?: string | null } | null;
  selectedPortfolioId: string | null;
  onRetryPortfolios: () => void;
  initialData?: {
    risk: RiskSnapshot;
    riskProfile: RiskProfile | null;
  };
}

export function RiskPage({
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onRetryPortfolios,
  initialData,
}: RiskPageProps) {
  const [bundle, setBundle] = useState<{ risk: RiskSnapshot; riskProfile: RiskProfile | null } | null>(
    initialData ?? null,
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const rootRef = useRef<HTMLDivElement>(null);
  const activePortfolioRef = useRef<string | null>(selectedPortfolioId);
  const seqRef = useRef(0);

  const activePortfolio = useMemo(
    () => portfolios.find((item) => item.id === selectedPortfolioId) ?? portfolios[0] ?? null,
    [portfolios, selectedPortfolioId],
  );
  const activeId = activePortfolio?.id ?? null;
  activePortfolioRef.current = activeId;

  useEffect(() => {
    if (rootRef.current) staggerIn(rootRef.current);
  }, [bundle, activeId]);

  useEffect(() => {
    if (initialData) return;
    if (!activeId) {
      setBundle(null);
      setError(null);
      setLoading(false);
      return;
    }

    const seq = ++seqRef.current;
    const controller = new AbortController();
    setBundle(null);
    setError(null);
    setLoading(true);

    Promise.all([
      getRisk(activeId, "ALL", controller.signal),
      getRiskProfile(controller.signal).catch(() => null),
    ])
      .then(([risk, riskProfile]) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setBundle({ risk, riskProfile });
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setError({ requestId: err instanceof ApiError ? err.requestId : null });
        setLoading(false);
      });

    return () => controller.abort();
  }, [activeId, reloadTick, initialData]);

  if (portfoliosLoading) return <Loading label="Đang tải rủi ro" />;
  if (portfoliosError) {
    return (
      <ErrorBlock
        title="Không tính được chỉ số rủi ro"
        requestId={portfoliosError.requestId}
        onRetry={onRetryPortfolios}
      />
    );
  }

  if (portfolios.length === 0) {
    return (
      <Empty
        title="Chưa đủ dữ liệu để tính rủi ro"
        body="Cần ít nhất 20 phiên giá cho các mã trong danh mục."
        icon="shield"
      />
    );
  }

  if (loading || (!bundle && !error)) {
    return <Loading label="Đang tải rủi ro" />;
  }

  if (error || !bundle) {
    return (
      <ErrorBlock
        title="Không tính được chỉ số rủi ro"
        requestId={error?.requestId}
        onRetry={() => setReloadTick((tick) => tick + 1)}
      />
    );
  }

  const { risk, riskProfile } = bundle;
  const volMetric = risk.metrics.volatility;
  const ddMetric = risk.metrics.max_drawdown;
  const sharpeMetric = risk.metrics.sharpe;
  const betaMetric = risk.metrics.beta_benchmark;

  const volVal = volMetric?.value != null ? Number(volMetric.value) : null;
  const ddVal = ddMetric?.value != null ? Number(ddMetric.value) : null;
  const sharpeVal = sharpeMetric?.value != null ? Number(sharpeMetric.value) : null;
  const betaVal = betaMetric?.value != null ? Number(betaMetric.value) : null;

  const drawdownPoints = risk.drawdown_series ?? [];
  const maxDepth = Math.max(
    1,
    ...drawdownPoints.map((pt) => Math.abs(Number(pt.value) || 0)),
  );
  const ddCoords = drawdownPoints.map((pt, index) => {
    const x = drawdownPoints.length > 1 ? (index / (drawdownPoints.length - 1)) * 800 : 0;
    const depth = Math.abs(Number(pt.value) || 0);
    const y = 10 + (depth / maxDepth) * 170;
    return `${x.toFixed(1)} ${y.toFixed(1)}`;
  });
  const ddLinePath = ddCoords.length > 0 ? `M${ddCoords.join(" L")}` : "";
  const ddAreaPath = ddCoords.length > 0 ? `M0 10 L${ddCoords.join(" L")} L800 10Z` : "";

  const category = riskProfile?.risk_category ?? "balanced";
  const categoryMeta = RISK_CATEGORY_META[category];
  const lossTolerance = riskProfile?.loss_tolerance_pct != null ? Number(riskProfile.loss_tolerance_pct) : 15;
  const largestSym = risk.concentration?.largest_position_symbol;
  const largestWeight = risk.concentration?.largest_position?.value != null
    ? Number(risk.concentration.largest_position.value)
    : null;
  const exceedsLimit = largestSym && largestWeight !== null && largestWeight > categoryMeta.limit;

  const symbols = risk.correlation?.symbols ?? [];
  const matrix = risk.correlation?.matrix ?? [];

  const noDataAtAll =
    volVal === null &&
    ddVal === null &&
    sharpeVal === null &&
    betaVal === null &&
    drawdownPoints.length === 0 &&
    symbols.length === 0;

  if (noDataAtAll && risk.data_status === "insufficient_data") {
    return (
      <Empty
        title="Chưa đủ dữ liệu để tính rủi ro"
        body="Cần ít nhất 20 phiên giá cho các mã trong danh mục."
        icon="shield"
      />
    );
  }

  return (
    <div ref={rootRef}>
      <div className="kpis">
        <div className="card kpi">
          <div className="lbl">Độ biến động (năm)</div>
          <div className="val num">
            {volVal !== null && Number.isFinite(volVal) ? `${nf(volVal, 1)}%` : "—"}
          </div>
          <div className="sub mut">
            {volMetric?.observations != null ? `Danh mục, ${volMetric.observations} phiên` : "Danh mục"}
          </div>
        </div>
        <div className="card kpi">
          <div className="lbl">Sụt giảm lớn nhất</div>
          <div className={`val num ${ddVal !== null ? "dn" : ""}`}>
            {ddVal !== null && Number.isFinite(ddVal)
              ? `${ddVal > 0 ? "−" : ""}${nf(Math.abs(ddVal), 1)}%`
              : "—"}
          </div>
          <div className="sub mut">
            {ddVal === null
              || !Number.isFinite(ddVal)
              || drawdownPoints.length === 0
              || ddMetric?.observations === 0
              ? "Chưa có dữ liệu phiên"
              : risk.period
                ? `${risk.period.start} → ${risk.period.end}`
                : "Trong kỳ"}
          </div>
        </div>
        <div className="card kpi">
          <div className="lbl">Sharpe</div>
          <div className="val num">
            {sharpeVal !== null && Number.isFinite(sharpeVal) ? nf(sharpeVal, 2) : "—"}
          </div>
          <div className="sub mut">
            Lãi suất phi rủi ro {nf(Number(risk.parameters?.risk_free_rate ?? "0"), 1)}%
          </div>
        </div>
        <div className="card kpi">
          <div className="lbl">Beta so với {risk.benchmark_code ?? "VN-Index"}</div>
          <div className="val num">
            {betaVal !== null && Number.isFinite(betaVal) ? nf(betaVal, 2) : "—"}
          </div>
          <div className="sub mut">
            Hồi quy {risk.period?.type ?? "ALL"}
          </div>
        </div>
      </div>

      <div className="grid2">
        <section className="card">
          <div className="card-h">
            <h2>Mức sụt giảm từ đỉnh</h2>
            <div className="grow" />
            <span className="chip">{drawdownPoints.length} phiên</span>
          </div>
          <div className="card-b">
            {drawdownPoints.length > 0 ? (
              <svg
                viewBox="0 0 800 200"
                width="100%"
                height="200"
                preserveAspectRatio="none"
                role="img"
                aria-label={
                  ddVal !== null
                    ? `Sụt giảm từ đỉnh, thấp nhất −${nf(Math.abs(ddVal), 1)}%`
                    : "Sụt giảm từ đỉnh"
                }
              >
                {[0, 1, 2, 3].map((i) => (
                  <line key={i} x1="0" x2="800" y1={10 + i * 60} y2={10 + i * 60} stroke="var(--grid)" />
                ))}
                <path d={ddAreaPath} fill="var(--dn-bg)" />
                <path d={ddLinePath} fill="none" stroke="var(--dn)" strokeWidth="1.6" />
              </svg>
            ) : (
              <p className="mut" style={{ margin: 0 }}>Chưa có chuỗi sụt giảm.</p>
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-h">
            <h2>Hồ sơ rủi ro</h2>
          </div>
          <div className="card-b">
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }} className="mut">
              <span>Thận trọng</span>
              <span>Cân bằng</span>
              <span>Mạo hiểm</span>
            </div>
            <div
              style={{
                position: "relative",
                height: 10,
                borderRadius: 10,
                margin: "8px 0 16px",
                background: "linear-gradient(90deg, #2BC4A4, #F2B544, #F0616A)",
              }}
            >
              <i
                style={{
                  position: "absolute",
                  left: categoryMeta.markerLeft,
                  top: -5,
                  width: 4,
                  height: 20,
                  borderRadius: 3,
                  background: "var(--tx)",
                }}
              />
            </div>
            <p style={{ margin: "0 0 6px" }}>
              <b>{categoryMeta.label}</b>: chấp nhận sụt giảm đến {nf(lossTolerance, 0)}%, mỗi mã tối đa{" "}
              {nf(categoryMeta.limit, 0)}%.
            </p>
            <p className="mut" style={{ margin: 0, fontSize: 13 }}>
              {exceedsLimit
                ? `Danh mục hiện vượt giới hạn tập trung ở ${largestSym}. `
                : ""}
              Không phải khuyến nghị đầu tư.
            </p>
          </div>
        </section>
      </div>

      <section className="card" style={{ marginTop: 12 }}>
        <div className="card-h">
          <h2>Tương quan giữa các mã</h2>
          <div className="grow" />
          <span className="mut" style={{ fontSize: 12 }}>Lợi suất ngày</span>
        </div>
        <div className="card-b" style={{ overflowX: "auto" }}>
          {symbols.length > 0 && matrix.length > 0 ? (
            <table style={{ borderCollapse: "separate", borderSpacing: 4 }}>
              <caption className="sr">Ma trận tương quan</caption>
              <thead>
                <tr>
                  <th />
                  {symbols.map((sym) => (
                    <th key={sym} className="mut" style={{ fontSize: 12, fontWeight: 500 }}>
                      {sym}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {symbols.map((rowSym, rowIndex) => (
                  <tr key={rowSym}>
                    <th
                      className="mut"
                      style={{ fontSize: 12, fontWeight: 500, textAlign: "right", paddingRight: 6 }}
                    >
                      {rowSym}
                    </th>
                    {(matrix[rowIndex] ?? []).map((cell, colIndex) => {
                      const raw = cell?.value;
                      const numeric = raw !== null && raw !== undefined ? Number(raw) : NaN;
                      const hasValue = raw !== null && raw !== undefined && Number.isFinite(numeric);
                      const intensity = hasValue ? Math.round(Math.max(0, Math.min(1, Math.abs(numeric))) * 70) : 0;
                      const reason = cell?.reason ?? "Thiếu dữ liệu";
                      return (
                        <td
                          key={`${rowSym}-${symbols[colIndex] ?? colIndex}`}
                          className="num"
                          title={!hasValue ? reason : undefined}
                          style={{
                            width: 72,
                            height: 40,
                            textAlign: "center",
                            borderRadius: 6,
                            fontSize: 12.5,
                            background: hasValue
                              ? `color-mix(in srgb, var(--acc) ${intensity}%, var(--s2))`
                              : "var(--s2)",
                            color: hasValue && numeric > 0.6 ? "var(--acc-ink)" : "var(--tx)",
                          }}
                        >
                          {hasValue ? nf(numeric, 2) : "—"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mut" style={{ margin: 0 }}>
              {(() => {
                const reason = risk.correlation?.reason;
                if (reason === "no_positions") return "Chưa có vị thế trong danh mục để tính tương quan.";
                if (reason === "single_position") return "Cần tối thiểu 2 vị thế khác nhau để tính tương quan.";
                if (reason === "insufficient_data") return "Chưa đủ dữ liệu lịch sử để tính tương quan.";
                return reason ?? "Chưa đủ dữ liệu tương quan giữa các mã.";
              })()}
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
