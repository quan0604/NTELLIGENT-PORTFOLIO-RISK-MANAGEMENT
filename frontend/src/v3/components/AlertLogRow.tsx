import type { PriceAlert, PriceAlertEmailStatus } from "../../api/workspace";
import { Icon } from "../design/icons";
import { nf } from "../design/format";
import { useTimeZone } from "../design/timezone";

function mailLabel(status: PriceAlertEmailStatus | null) {
  if (status === "sent") {
    return (
      <span className="chip up">
        <Icon name="mail" size={12} /> Đã gửi email
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="chip warn">
        <Icon name="warn" size={12} /> Gửi email lỗi
      </span>
    );
  }
  if (status === "skipped") {
    return <span className="chip">Đã bỏ qua</span>;
  }
  return <span className="chip">Đang gửi</span>;
}

function formatAlertTime(iso: string | null, timeZone: string): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    timeZone,
  }).format(date);
}

export function AlertLogRow({ alert }: { alert: PriceAlert }) {
  const { timeZone } = useTimeZone();
  const numericLevel = Number(alert.triggered_price ?? alert.target_price);
  const formattedLevel = Number.isFinite(numericLevel)
    ? nf(numericLevel, numericLevel >= 100 ? 2 : 4)
    : alert.target_price;
  const dirText = alert.direction === "cross_up" ? "cắt lên" : "cắt xuống";

  return (
    <div className="al-row">
      <span style={{ color: "var(--acc)", marginTop: 1 }}>
        <Icon name="check" size={16} />
      </span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div>
          <b>{alert.symbol}</b> chạm <span className="num">{formattedLevel}</span>{" "}
          <span className="mut">({dirText})</span>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 4 }}>
          <span className="mut num" style={{ fontSize: 12 }}>
            {formatAlertTime(alert.triggered_at ?? alert.created_at, timeZone)}
          </span>
          {mailLabel(alert.email_status)}
        </div>
      </div>
    </div>
  );
}
