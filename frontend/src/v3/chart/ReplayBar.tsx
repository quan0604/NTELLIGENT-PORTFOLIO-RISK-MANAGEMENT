import { useEffect, useRef } from "react";
import { Icon } from "../design/icons";
import { syncPills } from "../design/motion";
import { REPLAY_SPEEDS, type ReplaySpeed } from "./replay-model";

export interface ReplayBarProps {
  open: boolean;
  playing: boolean;
  speed: ReplaySpeed;
  currentDateUtc: string;
  onBack: () => void;
  onTogglePlay: () => void;
  onStep: () => void;
  onSpeedChange: (speed: ReplaySpeed) => void;
  onExit: () => void;
}

/** Thanh điều khiển phát/tạm dừng/bước/tốc độ/thoát cho chế độ Replay nến. */
export function ReplayBar({
  open,
  playing,
  speed,
  currentDateUtc,
  onBack,
  onTogglePlay,
  onStep,
  onSpeedChange,
  onExit,
}: ReplayBarProps) {
  const barRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open && barRef.current) {
      syncPills(barRef.current);
    }
  }, [open, speed]);

  return (
    <div
      ref={barRef}
      className="rp-bar"
      id="rpBar"
      hidden={!open}
      role="toolbar"
      aria-label="Điều khiển replay"
    >
      <span className="chip warn">Replay</span>
      <button
        type="button"
        className="icon-btn"
        data-rp="back"
        aria-label="Về điểm bắt đầu"
        onClick={onBack}
      >
        <Icon name="refresh" size={16} />
      </button>
      <button
        type="button"
        className="rp-play"
        data-rp={playing ? "pause" : "play"}
        aria-label={playing ? "Tạm dừng" : "Phát"}
        onClick={onTogglePlay}
      >
        {playing ? (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <rect x="6" y="5" width="4" height="14" rx="1" />
            <rect x="14" y="5" width="4" height="14" rx="1" />
          </svg>
        ) : (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M7 5v14l12-7z" />
          </svg>
        )}
      </button>
      <button
        type="button"
        className="icon-btn"
        data-rp="step"
        aria-label="Bước tới một nến"
        onClick={onStep}
      >
        <Icon name="send" size={16} />
      </button>
      <div className="seg" role="group" aria-label="Tốc độ">
        {REPLAY_SPEEDS.map((s) => (
          <button
            key={s}
            type="button"
            data-rp-speed={s}
            aria-pressed={speed === s}
            onClick={() => onSpeedChange(s)}
          >
            {s}×
          </button>
        ))}
      </div>
      <span className="num mut" id="rpDate" style={{ fontSize: 12, minWidth: 148 }}>
        {currentDateUtc}
      </span>
      <button type="button" className="btn sm" data-rp="exit" onClick={onExit}>
        Thoát replay
      </button>
    </div>
  );
}
