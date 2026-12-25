import type { InstrumentTechnicals, InstrumentTechnicalsInterval } from "../../api/instruments-analysis";
import { nf } from "../design/format";
import { Gauge } from "./Gauge";
import { gaugeScoreFromCounts } from "./analysis-model";

export interface TechnicalTabProps {
  interval: InstrumentTechnicalsInterval;
  onIntervalChange: (interval: InstrumentTechnicalsInterval) => void;
  data: InstrumentTechnicals | null;
  loading: boolean;
  error: boolean;
  onRetry: () => void;
  priceDecimals: number;
}

const INTERVAL_OPTIONS: readonly { id: InstrumentTechnicalsInterval; label: string }[] = [
  { id: "1m", label: "1m" },
  { id: "5m", label: "5m" },
  { id: "15m", label: "15m" },
  { id: "hour", label: "1 giờ" },
  { id: "4hour", label: "4 giờ" },
  { id: "day", label: "Ngày" },
  { id: "week", label: "Tuần" },
  { id: "month", label: "Tháng" },
];

const VOTE_LABELS: Record<string, { label: string; cls: string }> = {
  up: { label: "Nghiêng tăng", cls: "up" },
  down: { label: "Nghiêng giảm", cls: "dn" },
  neutral: { label: "Trung tính", cls: "" },
};

export function TechnicalTab({
  interval,
  onIntervalChange,
  data,
  loading,
  error,
  onRetry,
  priceDecimals,
}: TechnicalTabProps) {
  const osc = data?.oscillators ?? { up: 0, neutral: 0, down: 0, label: "Trung tính" };
  const ma = data?.moving_averages ?? { up: 0, neutral: 0, down: 0, label: "Trung tính" };
  const all = data?.overall ?? { up: 0, neutral: 0, down: 0, label: "Trung tính" };

  return (
    <>
      <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 12, flexWrap: "wrap" }}>
        <div className="seg" role="group" aria-label="Khung thời gian">
          {INTERVAL_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              data-seg=""
              aria-pressed={interval === opt.id}
              onClick={() => onIntervalChange(opt.id)}
            >
              {opt.label}
            </button>
          ))}
        </div>
        <span className="grow" />
        <span className="mut" style={{ fontSize: 12.5 }}>
          Mô tả trạng thái chỉ báo, không phải khuyến nghị mua bán
        </span>
      </div>

      {error ? (
        <section className="card">
          <div className="card-b" style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span className="dn">Không tải được chỉ báo kỹ thuật.</span>
            <button type="button" className="btn sm" onClick={onRetry}>Thử lại</button>
          </div>
        </section>
      ) : (
        <>
          <section
            className="card"
            style={{ padding: 20, display: "grid", gridTemplateColumns: "repeat(3,minmax(0,1fr))", gap: 20, textAlign: "center" }}
          >
            <Gauge
              label="Dao động"
              score={gaugeScoreFromCounts(osc.up, osc.neutral, osc.down)}
              verdict={osc.label ?? "Chưa đủ dữ liệu"}
              counts={{ down: osc.down, neutral: osc.neutral, up: osc.up }}
            />
            <Gauge
              label="Tổng hợp"
              score={gaugeScoreFromCounts(all.up, all.neutral, all.down)}
              verdict={all.label ?? "Chưa đủ dữ liệu"}
              counts={{ down: all.down, neutral: all.neutral, up: all.up }}
            />
            <Gauge
              label="Trung bình động"
              score={gaugeScoreFromCounts(ma.up, ma.neutral, ma.down)}
              verdict={ma.label ?? "Chưa đủ dữ liệu"}
              counts={{ down: ma.down, neutral: ma.neutral, up: ma.up }}
            />
          </section>

          <section className="card" style={{ marginTop: 12 }}>
            {loading && !data ? (
              <div className="card-b mut">Đang tính chỉ báo kỹ thuật…</div>
            ) : (
              <table className="tbl">
                <caption className="sr">Chỉ báo kỹ thuật</caption>
                <thead>
                  <tr>
                    <th>Chỉ báo</th>
                    <th className="r">Giá trị</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.indicators ?? []).map((ind) => {
                    const numVal = ind.value !== null ? Number(ind.value) : null;
                    const voteMeta = ind.vote ? VOTE_LABELS[ind.vote] : null;
                    return (
                      <tr key={ind.key}>
                        <td>{ind.label}</td>
                        <td className="r num">
                          {numVal !== null && Number.isFinite(numVal)
                            ? nf(numVal, Math.abs(numVal) > 1000 ? priceDecimals : 2)
                            : "—"}
                        </td>
                        <td>
                          {voteMeta ? (
                            <span className={`chip ${voteMeta.cls}`}>{voteMeta.label}</span>
                          ) : (
                            <span className="mut">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </section>
        </>
      )}
    </>
  );
}
