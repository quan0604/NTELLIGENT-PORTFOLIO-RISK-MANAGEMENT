import { useEffect, useState } from "react";
import { getEconomicEvents, type EconomicCalendar } from "../../api/market";
import { nextEconomicPollMs } from "./economic-model";

interface CalendarState {
  key: string | null;
  data: EconomicCalendar | null;
  loading: boolean;
  error: boolean;
}

export function useEconomicCalendar(key: string | null, minImportance: 1 | 2 | 3) {
  const [state, setState] = useState<CalendarState>({ key, data: null, loading: true, error: false });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!key) return;
    const controller = new AbortController();
    let timer: number | undefined;
    let running = false;
    let latest: EconomicCalendar | null = null;
    setState((prev) => ({
      key, data: prev.key === key ? prev.data : null, loading: true, error: false,
    }));

    async function refresh() {
      if (running || controller.signal.aborted || document.hidden) return;
      running = true;
      try {
        latest = await getEconomicEvents(minImportance, controller.signal);
        if (!controller.signal.aborted) {
          setState({ key, data: latest, loading: false, error: false });
        }
      } catch {
        if (!controller.signal.aborted) {
          setState((prev) => ({ ...prev, loading: false, error: true }));
        }
      } finally {
        running = false;
        if (!controller.signal.aborted && !document.hidden) {
          timer = window.setTimeout(refresh, nextEconomicPollMs(latest?.items ?? [], Date.now()));
        }
      }
    }

    function onVisibilityChange() {
      window.clearTimeout(timer);
      if (!document.hidden) void refresh();
    }

    document.addEventListener("visibilitychange", onVisibilityChange);
    void refresh();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [key, minImportance, retry]);

  return {
    data: state.key === key ? state.data : null,
    loading: Boolean(key) && (state.key !== key || state.loading),
    error: state.key === key && state.error,
    retry: () => setRetry((prev) => prev + 1),
  };
}
