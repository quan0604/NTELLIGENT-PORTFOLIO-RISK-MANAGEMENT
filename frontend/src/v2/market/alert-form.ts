/** Loại cảnh báo theo chỉ báo (v3 Task 13). Loại đường trung bình dùng số phiên; loại RSI dùng ngưỡng 0–100. */
export const SMA_KINDS = ["price_above_sma", "price_below_sma"];
export const RSI_KINDS = ["rsi_above", "rsi_below"];
/** Loại gắn với một mã (không gắn danh mục). */
export const ASSET_KINDS = ["price_change", ...SMA_KINDS, ...RSI_KINDS];

/** Phạm vi của quy tắc: theo mã, không phạm vi, hoặc theo danh mục. */
export function ruleScope(kind: string, assetId: string, portfolioId: string | null) {
  if (ASSET_KINDS.includes(kind)) return { asset_id: assetId || null, portfolio_id: null };
  if (kind === "sync_failed") return { asset_id: null, portfolio_id: null };
  return { asset_id: null, portfolio_id: portfolioId };
}

/** Thân yêu cầu tạo quy tắc. Loại SMA không dùng ngưỡng (gửi "0") và cần số phiên; loại khác không gửi số phiên. */
export function newRuleBody(input: {
  kind: string;
  threshold: string;
  windowDays: number;
  assetId: string;
  portfolioId: string | null;
  channels: string[];
}) {
  const sma = SMA_KINDS.includes(input.kind);
  return {
    kind: input.kind,
    threshold: sma ? "0" : input.threshold,
    channels: input.channels,
    ...(sma ? { window_days: input.windowDays } : {}),
    ...ruleScope(input.kind, input.assetId, input.portfolioId),
    enabled: true,
    cooldown_hours: 24,
  };
}

/** Chữ chi tiết của quy tắc: số phiên với loại đường trung bình, ngưỡng với các loại còn lại. */
export function ruleDetail(rule: { kind: string; threshold: string; window_days?: number | null }): string {
  return SMA_KINDS.includes(rule.kind) ? `${rule.window_days ?? "?"} phiên` : rule.threshold;
}
