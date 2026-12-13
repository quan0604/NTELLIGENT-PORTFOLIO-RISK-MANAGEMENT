import { useEffect } from "react";
import { REDUCE } from "./motion";

type ScrollState = { targetY: number; frame: number | null };

export function useSmoothWheel(): void {
  useEffect(() => {
    if (REDUCE()) return;

    const states = new Map<HTMLElement, ScrollState>();
    const onWheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.shiftKey) return;
      const target = event.target;
      if (!(target instanceof Element) || target.closest(".chart-wrap")) return;
      const scroll = target.closest<HTMLElement>(".scroll");
      if (!scroll) return;

      const max = scroll.scrollHeight - scroll.clientHeight;
      if (max <= 0) return;
      const delta = event.deltaMode === 1
        ? event.deltaY * 32
        : event.deltaMode === 2
          ? event.deltaY * scroll.clientHeight
          : event.deltaY;
      const existing = states.get(scroll);
      const pendingY = existing?.targetY ?? scroll.scrollTop;
      if ((delta < 0 && scroll.scrollTop <= 0 && pendingY <= 0)
        || (delta > 0 && scroll.scrollTop >= max && pendingY >= max)) return;
      const state = existing ?? { targetY: scroll.scrollTop, frame: null };
      if (state.frame === null) state.targetY = scroll.scrollTop;
      const nextTarget = Math.max(0, Math.min(max, state.targetY + delta));
      if (nextTarget === state.targetY && state.frame === null) return;
      event.preventDefault();
      state.targetY = nextTarget;

      if (state.frame === null) {
        const step = () => {
          const difference = state.targetY - scroll.scrollTop;
          if (Math.abs(difference) < 0.5) {
            scroll.scrollTop = state.targetY;
            state.frame = null;
            return;
          }
          scroll.scrollTop += difference * 0.14;
          state.frame = requestAnimationFrame(step);
        };
        state.frame = requestAnimationFrame(step);
      }
      states.set(scroll, state);
    };

    document.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      document.removeEventListener("wheel", onWheel);
      for (const state of states.values()) {
        if (state.frame !== null) cancelAnimationFrame(state.frame);
      }
      states.clear();
    };
  }, []);
}
