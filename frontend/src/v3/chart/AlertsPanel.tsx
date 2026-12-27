import type { PriceAlert } from "../../api/workspace";
import { AlertLogRow } from "../components/AlertLogRow";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { useTimeZone } from "../design/timezone";
import { directionLabel } from "./alert-model";

function formatCreatedTime(iso: string, timeZone: string): string {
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

export interface AlertsPanelProps {
  alerts: PriceAlert[];
  alertsLoading: boolean;
  alertsError: boolean;
  onRetryAlerts: () => void;
  cancellingId?: number | null;
  onCancelAlert?: (alert: PriceAlert) => void;
  log: PriceAlert[];
  logLoading: boolean;
  logError: boolean;
  onRetryLog: () => void;
}

export function AlertsPanel({
  alerts,
  alertsLoading,
  alertsError,
  onRetryAlerts,
  cancellingId = null,
  onCancelAlert,
  log,
  logLoading,
  logError,
  onRetryLog,
}: AlertsPanelProps) {
  const { timeZone } = useTimeZone();
  return (
    <div className="scroll" style={{ flex: 1 }}>
      {alertsLoading && alerts.length === 0 ? (
        <p className="mut" style={{ padding: 12, margin: 0, fontSize: 13 }}>
          Đang tải cảnh báo…
        </p>
      ) : alertsError ? (
        <div style={{ padding: 12, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <span className="mut" style={{ fontSize: 12.5, color: "var(--dn)" }}>Không tải được cảnh báo.</span>
          <button type="button" className="btn sm ghost" aria-label="Thử lại cảnh báo" onClick={onRetryAlerts}>
            Thử lại
          </button>
        </div>
      ) : alerts.length > 0 ? (
        alerts.map((a) => {
          const targetNum = Number(a.target_price);
          const decimals = Number.isFinite(targetNum) && targetNum >= 100 ? 2 : 4;
          const formattedTarget = Number.isFinite(targetNum) ? nf(targetNum, decimals) : a.target_price;
          const dirLabel = directionLabel(a.direction);
          return (
            <div key={a.id} className="al-row">
              <span style={{ color: "var(--warn)", marginTop: 1 }}>
                <Icon name="bell" size={15} />
              </span>
              <div style={{ flex: 1 }}>
                <b>{a.symbol}</b> {dirLabel}{" "}
                <span className="num">{formattedTarget}</span>
                <div className="mut" style={{ fontSize: 11.5 }}>
                  Tạo {formatCreatedTime(a.created_at, timeZone)} · gửi email và thông báo
                </div>
              </div>
              {onCancelAlert ? (
                <button
                  type="button"
                  className="flag"
                  style={{ opacity: 0.8 }}
                  disabled={cancellingId === a.id}
                  aria-label={`Hủy cảnh báo ${a.symbol} tại ${formattedTarget}`}
                  onClick={() => onCancelAlert(a)}
                >
                  <Icon name="x" size={13} />
                </button>
              ) : null}
            </div>
          );
        })
      ) : (
        <p className="mut" style={{ padding: 12, margin: 0, fontSize: 13 }}>
          Chưa có cảnh báo. Chuột phải lên trục giá hoặc bấm Alt+A để đặt.
        </p>
      )}
      <div className="grp" style={{ paddingTop: 12 }}>
        NHẬT KÝ
      </div>
      {logLoading && log.length === 0 ? (
        <p className="mut" style={{ padding: "8px 12px", margin: 0, fontSize: 12.5 }}>
          Đang tải nhật ký…
        </p>
      ) : logError ? (
        <div style={{ padding: "8px 12px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <span className="mut" style={{ fontSize: 12.5, color: "var(--dn)" }}>Không tải được nhật ký cảnh báo.</span>
          <button type="button" className="btn sm ghost" aria-label="Thử lại nhật ký cảnh báo" onClick={onRetryLog}>
            Thử lại
          </button>
        </div>
      ) : log.length > 0 ? (
        log.map((item) => <AlertLogRow key={item.id} alert={item} />)
      ) : (
        <p className="mut" style={{ padding: "8px 12px", margin: 0, fontSize: 12.5 }}>
          Chưa có cảnh báo nào được kích hoạt.
        </p>
      )}
    </div>
  );
}
