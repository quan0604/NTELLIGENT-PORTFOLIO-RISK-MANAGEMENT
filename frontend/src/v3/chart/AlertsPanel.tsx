import type { PriceAlert } from "../../api/workspace";
import { AlertLogRow } from "../components/AlertLogRow";
import { nf } from "../design/format";
import { Icon } from "../design/icons";

export interface AlertsPanelProps {
  alerts: PriceAlert[];
  log: PriceAlert[];
}

export function AlertsPanel({ alerts, log }: AlertsPanelProps) {
  return (
    <div className="scroll" style={{ flex: 1 }}>
      {alerts.length > 0 ? (
        alerts.map((a) => {
          const targetNum = Number(a.target_price);
          const decimals = Number.isFinite(targetNum) && targetNum >= 100 ? 2 : 4;
          const dirLabel = a.direction === "cross_up" ? "cắt lên" : "cắt xuống";
          return (
            <div key={a.id} className="al-row">
              <span style={{ color: "var(--warn)", marginTop: 1 }}>
                <Icon name="bell" size={15} />
              </span>
              <div style={{ flex: 1 }}>
                <b>{a.symbol}</b> {dirLabel}{" "}
                <span className="num">{Number.isFinite(targetNum) ? nf(targetNum, decimals) : a.target_price}</span>
              </div>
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
      {log.length > 0 ? (
        log.map((item) => <AlertLogRow key={item.id} alert={item} />)
      ) : (
        <p className="mut" style={{ padding: "8px 12px", margin: 0, fontSize: 12.5 }}>
          Chưa có cảnh báo nào được kích hoạt.
        </p>
      )}
    </div>
  );
}
