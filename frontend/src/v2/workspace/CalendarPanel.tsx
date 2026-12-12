import { useEffect, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { getEconomicEvents, type EconomicEvent } from "../../api/market";
import { eventTimeText } from "../market/analysis-model";
import { calendarActualText, countryFlag } from "./workspace-model";

const REFRESH_MS = 60_000;

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; items: EconomicEvent[]; stale: boolean };

/**
 * Lịch kinh tế gọn cho cột phải. Tải ngay, làm mới mỗi 60 giây theo cùng quy tắc với tab Lịch KT.
 * Khi rời trang thì xóa bộ hẹn giờ và hủy yêu cầu đang chạy. Lần làm mới lỗi giữ dữ liệu đã tải.
 */
export function CalendarPanel() {
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    setLoad((previous) => (previous.status === "ready" ? previous : { status: "loading" }));

    let inFlight: AbortController | null = null;
    const refresh = () => {
      if (inFlight !== null) return;
      const controller = new AbortController();
      inFlight = controller;
      getEconomicEvents(1, controller.signal)
        .then((result) => {
          if (!controller.signal.aborted) setLoad({ status: "ready", items: result.items, stale: false });
        })
        .catch((error: unknown) => {
          if (controller.signal.aborted) return;
          const message = messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.");
          setLoad((previous) => (previous.status === "ready" ? { ...previous, stale: true } : { status: "error", message }));
        })
        .finally(() => {
          if (inFlight === controller) inFlight = null;
        });
    };

    refresh();
    const timer = window.setInterval(refresh, REFRESH_MS);
    return () => {
      window.clearInterval(timer);
      inFlight?.abort();
    };
  }, [reloadKey]);

  return (
    <section className="ws-panel ws-calendar" aria-label="Lịch kinh tế">
      <h2 className="ws-panel-title">Lịch kinh tế</h2>
      {load.status === "loading" ? <p className="ws-panel-empty">Đang tải lịch…</p> : null}
      {load.status === "error" ? (
        <div>
          <p className="ws-state-error" role="alert">Không tải được lịch kinh tế. {load.message}</p>
          <button type="button" className="ws-button ws-button-small" onClick={() => setReloadKey((value) => value + 1)}>
            Thử lại
          </button>
        </div>
      ) : null}
      {load.status === "ready" ? <CalendarRows items={load.items} stale={load.stale} /> : null}
    </section>
  );
}

function CalendarRows({ items, stale }: { items: EconomicEvent[]; stale: boolean }) {
  const anySimulated = items.some((item) => item.is_simulated);
  return (
    <>
      {anySimulated ? <span className="ws-badge ws-badge-sim">Dữ liệu mô phỏng</span> : null}
      {stale ? (
        <p className="ws-notice" role="status">Chưa làm mới được. Đang hiện dữ liệu cũ.</p>
      ) : null}
      {items.length === 0 ? (
        <p className="ws-panel-empty">Chưa có sự kiện trong khoảng thời gian này.</p>
      ) : (
        <div className="ws-panel-scroll">
          <table className="ws-cal-table">
            <thead>
              <tr>
                <th scope="col">Giờ (VN)</th>
                <th scope="col">Nước</th>
                <th scope="col">Sự kiện</th>
                <th scope="col">Thực tế</th>
                <th scope="col">Dự báo</th>
                <th scope="col">Kỳ trước</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{eventTimeText(item.release_at)}</td>
                  <td>
                    <span role="img" aria-label={item.country} title={item.country}>{countryFlag(item.country)}</span>
                  </td>
                  <td>{item.title}</td>
                  <td>{calendarActualText(item)}</td>
                  <td>{item.forecast ?? "—"}</td>
                  <td>{item.previous ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
