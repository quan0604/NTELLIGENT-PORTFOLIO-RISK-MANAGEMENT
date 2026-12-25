import { nf, pct } from "../design/format";
import { Icon } from "../design/icons";
import type { RunResult, ScriptExitReason, ScriptTrade } from "./script/run";

export interface StrategyTesterProps {
  result: RunResult | null;
  isStrategyActive: boolean;
  priceDigits: number;
  onOpenTemplateMa: () => void;
}

export function StrategyTester({
  result,
  isStrategyActive,
  priceDigits,
  onOpenTemplateMa,
}: StrategyTesterProps) {
  if (!isStrategyActive || !result || !result.stats) {
    return (
      <div className="state" style={{ minHeight: 0, padding: 24 }}>
        <div className="ic">
          <Icon name="ind" size={22} />
        </div>
        <h3>Chưa có chiến lược trên biểu đồ</h3>
        <p>
          Viết script bằng strategy(...) rồi bấm Thêm vào biểu đồ để xem kết quả kiểm thử trên dữ liệu quá khứ.
        </p>
        <button type="button" className="btn" data-tpl="ma" onClick={onOpenTemplateMa}>
          Mở mẫu Cắt MA 20/50
        </button>
      </div>
    );
  }

  const s = result.stats;
  const eqv = result.equity;
  let linePath = "";
  if (eqv.length === 1) {
    linePath = "M0 38.0 L600.0 38.0";
  } else if (eqv.length > 1) {
    const mn = Math.min(...eqv);
    const mx = Math.max(...eqv);
    const span = mx - mn || 1;
    const denom = eqv.length - 1;
    linePath = eqv
      .map((e, i) => `${i === 0 ? "M" : "L"}${((i / denom) * 600).toFixed(1)} ${(70 - ((e - mn) / span) * 64).toFixed(1)}`)
      .join(" ");
  }
  const areaPath = linePath ? `${linePath} L600 74 L0 74Z` : "";

  const cards = [
    { label: "Lợi nhuận ròng", value: pct(s.netPct), cls: s.netPct >= 0 ? "up" : "dn" },
    { label: "Số lệnh đã đóng", value: String(s.closedTrades), cls: "" },
    { label: "Tỷ lệ thắng", value: `${nf(s.winRatePct, 1)}%`, cls: "" },
    { label: "Hệ số lợi nhuận", value: s.profitFactor === null ? "—" : nf(s.profitFactor, 2), cls: "" },
    { label: "Sụt giảm lớn nhất", value: `−${nf(s.maxDrawdownPct, 2)}%`, cls: "dn" },
  ] as const;

  const tradesNewest = result.trades.slice().reverse();

  const exitReasonLabel = (t: ScriptTrade): string => {
    const reason: ScriptExitReason = t.exitReason ?? (t.open ? "open" : "signal");
    switch (reason) {
      case "tp":
        return "TP";
      case "sl":
        return "SL";
      case "reverse":
        return "Đảo chiều";
      case "liquidation":
        return "Thanh lý";
      case "open":
        return "Đang mở";
      default:
        return "Tín hiệu";
    }
  };

  const hasFees = s.commissionValuePct > 0 || s.slippageBps > 0;
  const feeClause = hasFees
    ? `đã tính phí ${nf(s.commissionValuePct, 2)}%/chiều và trượt giá ${nf(s.slippageBps, 2)} bps mỗi chiều.`
    : "không tính phí.";

  return (
    <div className="tester">
      <div className="tms">
        {cards.map((card) => (
          <div key={card.label} className="tm">
            <span>{card.label}</span>
            <b className={`num${card.cls ? ` ${card.cls}` : ""}`}>{card.value}</b>
          </div>
        ))}
      </div>
      <div className="tester-b">
        <div>
          <svg
            viewBox="0 0 600 74"
            width="100%"
            height="110"
            preserveAspectRatio="none"
            role="img"
            aria-label="Đường vốn của chiến lược"
          >
            {areaPath ? <path d={areaPath} fill="var(--up-bg)" /> : null}
            {linePath ? (
              <path
                className="draw"
                d={linePath}
                fill="none"
                stroke="var(--acc)"
                strokeWidth="1.8"
                pathLength={1}
              />
            ) : null}
          </svg>
          <p className="mut" style={{ fontSize: 11.5, margin: "6px 0 0" }}>
            Vốn giả định 10.000 USD, vào toàn bộ vốn, {feeClause} Kết quả trên dữ liệu quá khứ (mô phỏng)
            không bảo đảm kết quả tương lai và không phải khuyến nghị đầu tư.
          </p>
        </div>
        <div className="scroll" style={{ maxHeight: 170 }}>
          <table className="tbl" style={{ fontSize: 12.5 }}>
            <caption className="sr">Danh sách lệnh</caption>
            <thead>
              <tr>
                <th>#</th>
                <th>Vào</th>
                <th>Chiều</th>
                <th>Ra</th>
                <th>Lý do thoát</th>
                <th className="r">Lãi/lỗ</th>
              </tr>
            </thead>
            <tbody>
              {tradesNewest.length > 0 ? (
                tradesNewest.map((t, k) => (
                  <tr key={`${t.ei}-${t.xi ?? "open"}-${k}`}>
                    <td className="mut">{result.trades.length - k}</td>
                    <td className="num">{nf(t.ep, priceDigits)}</td>
                    <td>{t.side === "short" ? "Short" : "Long"}</td>
                    <td className="num">
                      {t.open ? <span className="chip">Đang mở</span> : nf(t.xp, priceDigits)}
                    </td>
                    <td>{exitReasonLabel(t)}</td>
                    <td className={`r num ${t.pnl >= 0 ? "up" : "dn"}`}>
                      {pct(t.pnl * 100)}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="mut">
                    Chưa có lệnh nào trong vùng dữ liệu này.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
