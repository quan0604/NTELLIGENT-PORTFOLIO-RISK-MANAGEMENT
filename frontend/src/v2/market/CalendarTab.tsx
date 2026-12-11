import { useEffect, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { getEconomicEvents, type EconomicEvent } from "../../api/market";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { eventTimeText, importanceText, justReleased, surpriseText, upcomingEventId } from "./analysis-model";

type MinImportance = 1 | 3;

const REFRESH_MS = 60_000;
const FILTERS: readonly { value: MinImportance; label: string }[] = [
  { value: 1, label: "Tất cả" },
  { value: 3, label: "Chỉ quan trọng cao" },
];

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; filter: MinImportance; items: EconomicEvent[]; stale: boolean };

/**
 * Tab Lịch KT. Lịch chung cho mọi mã, không nhận prop.
 * Tải ngay khi mở rồi làm mới mỗi 60 giây. Khi đổi bộ lọc hoặc rời tab, bộ hẹn giờ và yêu cầu đang chạy được hủy.
 * Lượt làm mới bỏ qua nếu yêu cầu trước chưa xong. Phản hồi cũ không ghi đè vì mỗi lần chạy có AbortController riêng.
 */
export function CalendarTab() {
  const [minImportance, setMinImportance] = useState<MinImportance>(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [load, setLoad] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    // Giữ bảng khi làm mới cùng bộ lọc; đổi bộ lọc hoặc thử lại thì quay về trạng thái đang tải.
    setLoad((previous) =>
      previous.status === "ready" && previous.filter === minImportance ? previous : { status: "loading" },
    );

    let inFlight: AbortController | null = null;
    const refresh = () => {
      if (inFlight !== null) return;
      const controller = new AbortController();
      inFlight = controller;
      getEconomicEvents(minImportance, controller.signal)
        .then((result) => {
          if (!controller.signal.aborted) {
            setLoad({ status: "ready", filter: minImportance, items: result.items, stale: false });
          }
        })
        .catch((error: unknown) => {
          if (controller.signal.aborted) return;
          const message = messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.");
          setLoad((previous) =>
            previous.status === "ready" && previous.filter === minImportance
              ? { ...previous, stale: true }
              : { status: "error", message },
          );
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
  }, [minImportance, reloadKey]);

  const retry = () => setReloadKey((value) => value + 1);

  return (
    <section className="mk-calendar" aria-label="Lịch kinh tế">
      <div className="mk-toolbar">
        <div className="mk-segment" role="group" aria-label="Lọc theo mức quan trọng">
          {FILTERS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={option.value === minImportance ? "mk-segment-item is-active" : "mk-segment-item"}
              aria-pressed={option.value === minImportance}
              onClick={() => setMinImportance(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {load.status === "loading" ? <Skeleton label="Đang tải lịch kinh tế" /> : null}
      {load.status === "error" ? (
        <ErrorState title="Không tải được lịch kinh tế" body={load.message} onRetry={retry} />
      ) : null}
      {load.status === "ready" ? <CalendarTable items={load.items} stale={load.stale} /> : null}
    </section>
  );
}

function CalendarTable({ items, stale }: { items: EconomicEvent[]; stale: boolean }) {
  const now = Date.now();
  const upcoming = upcomingEventId(items);
  const anySimulated = items.some((item) => item.is_simulated);

  return (
    <>
      {anySimulated ? <span className="mk-badge">Dữ liệu mô phỏng</span> : null}
      {stale ? (
        <p className="v2-muted mk-legend" role="status">
          Chưa làm mới được. Đang hiện dữ liệu cũ.
        </p>
      ) : null}
      {items.length === 0 ? (
        <EmptyState title="Chưa có sự kiện" body="Không có sự kiện trong khoảng thời gian này." />
      ) : (
        <div className="mk-card mk-cal-scroll">
          <table className="mk-cal-table">
            <thead>
              <tr>
                <th scope="col">Giờ (VN)</th>
                <th scope="col">Nước</th>
                <th scope="col">Sự kiện</th>
                <th scope="col">Mức</th>
                <th scope="col">Thực tế</th>
                <th scope="col">Dự báo</th>
                <th scope="col">Kỳ trước</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className={justReleased(item.release_at, now) ? "mk-cal-fresh" : undefined}>
                  <td>{eventTimeText(item.release_at)}</td>
                  <td>{item.country}</td>
                  <td>
                    {item.title}
                    {item.unit ? <span className="v2-muted"> ({item.unit})</span> : null}
                  </td>
                  <td>
                    <span
                      className="mk-cal-importance"
                      role="img"
                      aria-label={importanceText(item.importance)}
                      title={importanceText(item.importance)}
                    >
                      {[1, 2, 3].map((level) => (
                        <span key={level} className={level <= item.importance ? "mk-cal-bar is-on" : "mk-cal-bar"} />
                      ))}
                    </span>
                  </td>
                  <td>
                    {item.released ? (
                      <>
                        <span>{item.actual ?? "—"}</span>
                        {item.surprise !== null ? <span className="mk-cal-surprise">{surpriseText(item.surprise)}</span> : null}
                      </>
                    ) : item.id === upcoming ? (
                      <span className="mk-cal-soon">Sắp công bố</span>
                    ) : (
                      "—"
                    )}
                  </td>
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
