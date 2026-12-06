import { useEffect, useState } from "react";
import { getHoldings, getPortfolios } from "../../api/resources";
import { getDashboard, type Dimension, type DashboardData, type CalendarOptions, type PeriodChoice } from "../../features/dashboard/dashboard-data";
import type { Holdings, Portfolio } from "../../api/types";

export interface PortfolioListState {
  loading: boolean;
  items: Portfolio[];
  error: unknown;
  retry: () => void;
}

/** Danh sách danh mục của người dùng hiện tại. Dùng cho ô chọn ở thanh trên và cho trang Danh mục. */
export function usePortfolioList(): PortfolioListState {
  const [state, setState] = useState<{ loading: boolean; items: Portfolio[]; error: unknown }>({
    loading: true,
    items: [],
    error: null,
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    getPortfolios(controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setState({ loading: false, items: result.items, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setState({ loading: false, items: [], error });
      },
    );
    return () => controller.abort();
  }, [attempt]);

  return { ...state, retry: () => setAttempt((value) => value + 1) };
}

export interface PortfolioDataState {
  loading: boolean;
  error: unknown;
  dashboard: DashboardData | null;
  holdings: Holdings | null;
  retry: () => void;
}

/**
 * Số liệu một danh mục: Dashboard (định giá, hiệu suất, phân bổ, trạng thái giá) và nắm giữ.
 * Đổi kỳ hoặc chiều phân bổ thì tải lại; nắm giữ không phụ thuộc hai lựa chọn đó.
 */
export function usePortfolioData(portfolioId: string, period: PeriodChoice, dimension: Dimension, calendar: CalendarOptions): PortfolioDataState {
  const [state, setState] = useState<{ loading: boolean; error: unknown; dashboard: DashboardData | null; holdings: Holdings | null }>({
    loading: true,
    error: null,
    dashboard: null,
    holdings: null,
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    getDashboard(portfolioId, period, dimension, controller.signal, calendar).then(async (dashboard) => {
      const holdings = await getHoldings(portfolioId, controller.signal, dashboard.valuation.as_of);
      return [dashboard, holdings] as const;
    }).then(
      ([dashboard, holdings]) => {
        if (!controller.signal.aborted) setState({ loading: false, error: null, dashboard, holdings });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setState({ loading: false, error, dashboard: null, holdings: null });
      },
    );
    return () => controller.abort();
  }, [portfolioId, period, dimension, calendar, attempt]);

  return { ...state, retry: () => setAttempt((value) => value + 1) };
}
