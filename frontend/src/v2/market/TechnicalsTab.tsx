import { useEffect, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { getTechnicals, type CandleInterval, type Technicals } from "../../api/market";
import { ErrorState, Skeleton } from "../components/States";
import { GaugeDial } from "./GaugeDial";
import { indicatorMeaning, voteText } from "./analysis-model";
import { formatPrice } from "./SymbolPanel";

const FRAMES: readonly { value: CandleInterval; label: string }[] = [
  { value: "day", label: "Ngày" },
  { value: "week", label: "Tuần" },
  { value: "month", label: "Tháng" },
];

const PERCENT = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: Technicals };

/** Tỷ trọng khối lượng ở phiên tăng và phần còn lại (100 − X). Làm tròn một chữ số để tránh sai số dấu phẩy động. */
function volumeSplit(share: string): { up: number; rest: number } {
  const up = Math.round(Number(share) * 10) / 10;
  return { up, rest: Math.round((100 - up) * 10) / 10 };
}

/**
 * Tab Kỹ thuật. Đổi khung hoặc mã thì hủy yêu cầu cũ, nên phản hồi cũ không ghi đè lựa chọn hiện tại.
 * Trang gắn `key={assetId}`, nên đổi mã làm tab tải lại từ đầu.
 */
export function TechnicalsTab({ assetId }: { assetId: string }) {
  const [frame, setFrame] = useState<CandleInterval>("day");
  const [reloadKey, setReloadKey] = useState(0);
  const [load, setLoad] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setLoad({ status: "loading" });
    getTechnicals(assetId, frame, signal)
      .then((data) => {
        if (!signal.aborted) setLoad({ status: "ready", data });
      })
      .catch((error: unknown) => {
        if (!signal.aborted) {
          setLoad({ status: "error", message: messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.") });
        }
      });
    return () => controller.abort();
  }, [assetId, frame, reloadKey]);

  const retry = () => setReloadKey((value) => value + 1);
  const volume = load.status === "ready" && load.data.up_volume_share !== null ? volumeSplit(load.data.up_volume_share) : null;

  return (
    <section className="mk-tech" aria-label="Chỉ báo kỹ thuật">
      <div className="mk-toolbar">
        <div className="mk-segment" role="group" aria-label="Khung thời gian">
          {FRAMES.map((item) => (
            <button
              key={item.value}
              type="button"
              className={item.value === frame ? "mk-segment-item is-active" : "mk-segment-item"}
              aria-pressed={item.value === frame}
              onClick={() => setFrame(item.value)}
            >
              {item.label}
            </button>
          ))}
        </div>
        {load.status === "ready" && load.data.is_simulated ? <span className="mk-badge">Dữ liệu mô phỏng</span> : null}
      </div>

      {load.status === "loading" ? <Skeleton label="Đang tải chỉ báo" /> : null}
      {load.status === "error" ? (
        <ErrorState title="Không tải được chỉ báo" body={load.message} onRetry={retry} />
      ) : null}

      {load.status === "ready" ? (
        <>
          <div className="mk-gauges">
            <GaugeDial title="Dao động" gauge={load.data.oscillators} />
            <GaugeDial title="Tổng hợp" gauge={load.data.overall} />
            <GaugeDial title="Đường trung bình" gauge={load.data.moving_averages} />
          </div>

          <div className="mk-card">
            <table className="mk-tech-table">
              <thead>
                <tr>
                  <th scope="col">Chỉ báo</th>
                  <th scope="col">Giá trị</th>
                  <th scope="col">Nghĩa là</th>
                  <th scope="col">Xu hướng</th>
                </tr>
              </thead>
              <tbody>
                {load.data.indicators.map((item) => (
                  <tr key={item.key}>
                    <th scope="row">{item.label}</th>
                    <td>{item.value === null ? "Chưa đủ dữ liệu" : formatPrice(item.value)}</td>
                    <td>{indicatorMeaning(item.key, item.vote)}</td>
                    <td className={item.vote === "up" ? "mk-up" : item.vote === "down" ? "mk-down" : undefined}>
                      {voteText(item.vote)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {volume !== null ? (
            <div className="mk-card">
              <p className="mk-card-title">
                {`Khối lượng ở phiên tăng ${PERCENT.format(volume.up)}% · các phiên còn lại ${PERCENT.format(volume.rest)}%`}
              </p>
              <div className="mk-volume-bar" role="img" aria-label="Tỷ trọng khối lượng phiên tăng và các phiên còn lại">
                <span className="mk-volume-up" style={{ width: `${volume.up}%` }} />
                <span className="mk-volume-rest" style={{ width: `${volume.rest}%` }} />
              </div>
            </div>
          ) : null}

          <p className="v2-muted mk-legend">
            Chỉ mô tả diễn biến giá, không phải khuyến nghị đầu tư.{" "}
            {load.data.as_of === null ? "Chưa có phiên nào." : `Ngày nến cuối: ${load.data.as_of}.`}
          </p>
        </>
      ) : null}
    </section>
  );
}
