import { useEffect, useState } from "react";
import { getRisk, riskPeriods, type RiskAnalytics, type RiskPeriod } from "../../features/risk/risk-data";
import type { PeriodChoice } from "../../features/dashboard/dashboard-data";

const RISK_PERIOD_KEYS = Object.keys(riskPeriods) as RiskPeriod[];

/** Kỳ tính của rủi ro là tập con của kỳ hiệu suất. Kỳ không có ở rủi ro (ví dụ 1D) đưa về Tất cả. */
export function toRiskPeriod(value: string | null | undefined): RiskPeriod {
  return value !== null && value !== undefined && (RISK_PERIOD_KEYS as string[]).includes(value)
    ? (value as RiskPeriod)
    : "ALL";
}

/** Kỳ đang xem ở Danh mục, truyền sang Rủi ro qua `&period=` trên hash. Không có thì Tất cả. */
export function riskPeriodFromHash(hash: string): RiskPeriod {
  const query = hash.split("?")[1] ?? "";
  return toRiskPeriod(new URLSearchParams(query).get("period"));
}

/** Liên kết vào Rủi ro, giữ ID danh mục và kỳ đang xem. */
export function riskHref(portfolioId: string, period: PeriodChoice | RiskPeriod): string {
  return `#/rui-ro?p=${encodeURIComponent(portfolioId)}&period=${toRiskPeriod(period)}`;
}

export type RiskLoad =
  | { keyId: string; status: "loading" }
  | { keyId: string; status: "ready"; data: RiskAnalytics }
  | { keyId: string; status: "error"; error: unknown };

/** Mã khóa của một lần truy vấn. Đổi danh mục, kỳ, ngày chốt hoặc thử lại đều đổi mã. */
export function riskKeyId(portfolioId: string, period: RiskPeriod, asOf: string, attempt: number): string {
  return JSON.stringify([portfolioId, period, asOf, attempt]);
}

/**
 * Trạng thái hiển thị cho một mã khóa. Kết quả của lựa chọn trước (mã khác) bị bỏ qua,
 * nên màn hình không bao giờ hiện số liệu của danh mục hoặc kỳ cũ.
 */
export function viewForKey(load: RiskLoad | null, keyId: string): RiskLoad {
  return load !== null && load.keyId === keyId ? load : { keyId, status: "loading" };
}

/** Tải rủi ro theo danh mục, kỳ và ngày chốt. Hủy yêu cầu đang chạy khi lựa chọn đổi. */
export function useRiskAnalytics(portfolioId: string, period: RiskPeriod, asOf: string) {
  const [attempt, setAttempt] = useState(0);
  const [load, setLoad] = useState<RiskLoad | null>(null);
  const keyId = riskKeyId(portfolioId, period, asOf, attempt);

  useEffect(() => {
    const controller = new AbortController();
    getRisk(portfolioId, period, asOf, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setLoad({ keyId, status: "ready", data });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) {
          setLoad({ keyId, status: "error", error: error instanceof Error ? error : new Error("Không tải được dữ liệu rủi ro.") });
        }
      },
    );
    return () => controller.abort();
    // keyId đã mã hóa đủ portfolioId, period, asOf và attempt.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keyId]);

  return {
    view: viewForKey(load, keyId),
    retry: () => setAttempt((value) => value + 1),
  };
}
