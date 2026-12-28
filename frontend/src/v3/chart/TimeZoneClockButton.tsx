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
  const [popoverPos, setPopoverPos] = useState<{ bottom: number; right: number } | null>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);

  const computePopoverPos = () => {
    const btn = btnRef.current;
    if (!btn || typeof window === "undefined") return null;
    const rect = btn.getBoundingClientRect();
    if (!rect.width && !rect.height) return null;
    return {
      bottom: Math.max(8, window.innerHeight - rect.top + 6),
      right: Math.max(8, window.innerWidth - rect.right),
    };
  };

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
    setPopoverPos(computePopoverPos());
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
    const onViewportChange = () => {
      setPopoverPos(computePopoverPos());
    };
    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("resize", onViewportChange);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("resize", onViewportChange);
    };
  }, [open]);

  const currentDate = now ?? tickNow;
  const displayClock = formatClockWithOffset(currentDate, timeZone);

  return (
    <div ref={wrapRef} className="tz-wrap">
      <button
        ref={btnRef}
        type="button"
        id="clock"
        className="tz-btn num mut"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Múi giờ: ${displayClock}`}
        onClick={() => {
          setOpen((prev) => {
            const next = !prev;
            if (next) setPopoverPos(computePopoverPos());
            return next;
          });
        }}
      >
        <span>{displayClock}</span>
        <span className="tz-caret" aria-hidden="true">▾</span>
      </button>
      {open ? (
        <div
          className="tz-popover"
          role="menu"
          aria-label="Chọn múi giờ"
          style={popoverPos ? { position: "fixed", bottom: popoverPos.bottom, right: popoverPos.right } : undefined}
        >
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
