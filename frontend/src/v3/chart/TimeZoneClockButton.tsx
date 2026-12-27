import { useEffect, useRef, useState } from "react";
import {
  TIMEZONE_PRESETS,
  formatClockWithOffset,
  formatUtcOffsetLabel,
  resolveTimeZone,
  useTimeZone,
} from "../design/timezone";

export interface TimeZoneClockButtonProps {
  now?: Date;
  initialOpen?: boolean;
}

export function TimeZoneClockButton({ now, initialOpen = false }: TimeZoneClockButtonProps) {
  const { preference, timeZone, setPreference } = useTimeZone();
  const [open, setOpen] = useState(initialOpen);
  const [tickNow, setTickNow] = useState<Date>(() => now ?? new Date());
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (now) {
      setTickNow(now);
      return;
    }
    const timer = window.setInterval(() => {
      setTickNow(new Date());
    }, 1000);
    return () => window.clearInterval(timer);
  }, [now]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const currentDate = now ?? tickNow;
  const displayClock = formatClockWithOffset(currentDate, timeZone);

  return (
    <div ref={wrapRef} className="tz-wrap">
      <button
        type="button"
        id="clock"
        className="tz-btn num mut"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Múi giờ: ${displayClock}`}
        onClick={() => setOpen((prev) => !prev)}
      >
        <span>{displayClock}</span>
        <span className="tz-caret" aria-hidden="true">▾</span>
      </button>
      {open ? (
        <div className="tz-popover" role="menu" aria-label="Chọn múi giờ">
          {TIMEZONE_PRESETS.map((preset) => {
            const presetTz = resolveTimeZone(preset.id);
            const offset = formatUtcOffsetLabel(presetTz, currentDate);
            const selected = preference === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                role="menuitemradio"
                aria-checked={selected}
                className={`tz-item${selected ? " active" : ""}`}
                onClick={() => {
                  setPreference(preset.id);
                  setOpen(false);
                }}
              >
                <span className="tz-check" aria-hidden="true">{selected ? "✓" : ""}</span>
                <span className="tz-label">{preset.label}</span>
                <span className="tz-offset num">{offset}</span>
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
