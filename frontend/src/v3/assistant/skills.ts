import type { SuggestedAction } from "../../api/aiChat";
import { createAssistantSummary } from "../../api/assistant";
import { ApiError } from "../../api/client";
import { createReport, type ReportCreateInput } from "../../api/reports";
import { createPriceAlert, setFlag, type InstrumentRow, type WsInterval } from "../../api/workspace";
import { nf } from "../design/format";
import type { RouteId, RouteParams } from "../router";
import { resolveAiAlertTargetPrice } from "./price-alert-normalize";
import type { ChartCommand, SkillExecutionResult } from "./types";

export interface SkillRuntimeContext {
  csrfToken: string | null;
  portfolioId: string | null;
  routeId: RouteId;
  currentSymbol: string | null;
  currentInterval: WsInterval;
  findInstrument: (symbol: string) => InstrumentRow | undefined;
  getReferencePrice?: (instrument: InstrumentRow) => number | null;
  notifyEmailEnabled?: boolean | null;
  onAlertCreated?: () => void;
  onInstrumentFlagged: (instrumentId: number) => void;
  onReportCreated: () => void;
  navigate: (route: RouteId, params?: RouteParams) => void;
  dispatchChart: (command: ChartCommand) => void;
  toast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  now?: Date;
}

function toIsoDate(date: Date): string {
  const y = date.getUTCFullYear();
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(date.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function subtractMonthsClamped(base: Date, months: number): Date {
  const y = base.getUTCFullYear();
  const m = base.getUTCMonth() - months;
  const targetYear = y + Math.floor(m / 12);
  const targetMonth = ((m % 12) + 12) % 12;
  const lastDay = new Date(Date.UTC(targetYear, targetMonth + 1, 0)).getUTCDate();
  const day = Math.min(base.getUTCDate(), lastDay);
  return new Date(Date.UTC(targetYear, targetMonth, day));
}

export function buildReportCreateInput(
  period: "1M" | "3M" | "6M" | "YTD" | "1Y" | "ALL",
  now: Date = new Date(),
): ReportCreateInput {
  const endDate = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  let startDate: Date;

  switch (period) {
    case "1M":
      startDate = subtractMonthsClamped(endDate, 1);
      break;
    case "3M":
      startDate = subtractMonthsClamped(endDate, 3);
      break;
    case "6M":
      startDate = subtractMonthsClamped(endDate, 6);
      break;
    case "YTD":
      startDate = new Date(Date.UTC(endDate.getUTCFullYear(), 0, 1));
      break;
    case "1Y":
      startDate = subtractMonthsClamped(endDate, 12);
      break;
    case "ALL":
      startDate = new Date(Date.UTC(2020, 0, 1));
      break;
  }

  return {
    period_kind: "custom",
    period_start: toIsoDate(startDate),
    period_end: toIsoDate(endDate),
    format: "pdf",
    include_ai_summary: false,
  };
}

export function formatActionParamsPreview(
  action: SuggestedAction,
  resolveReferencePrice?: (symbol: string) => number | null,
): string[] {
  switch (action.type) {
    case "price_alert": {
      const sym = action.params.symbol.toLocaleUpperCase("en-US");
      const refPrice = resolveReferencePrice?.(action.params.symbol) ?? null;
      const resolved = resolveAiAlertTargetPrice(action.params.target_price, refPrice);
      const displayPrice = resolved
        ? nf(Number(resolved.normalized), resolved.normalized.includes(".") ? 2 : 0)
        : String(action.params.target_price);
      const items = [
        `Mã: ${sym}`,
        `Giá đích: ${displayPrice}${resolved?.adjustedFromScale ? " (tự chuẩn hóa hàng nghìn)" : ""}`,
      ];
      if (action.params.condition) items.push(`Hướng gợi ý: ${action.params.condition === "above" ? "Vượt lên trên" : "Cắt xuống dưới"}`);
      return items;
    }
    case "watchlist_add":
      return [`Mã: ${action.params.symbol.toLocaleUpperCase("en-US")}`];
    case "chart_draw_horizontal": {
      const items = [`Giá: ${action.params.price}`];
      if (action.params.symbol) items.push(`Mã: ${action.params.symbol.toLocaleUpperCase("en-US")}`);
      return items;
    }
    case "report_generate":
      return [`Kỳ: ${action.params.period}`, "Định dạng: PDF (tùy chọn)"];
    case "portfolio_summary":
      return [`Kỳ: ${action.params.period}`];
    case "script_propose": {
      const items = [
        `Loại: ${action.params.kind === "strategy" ? "Chiến lược" : "Chỉ báo"}`,
        `Tên: ${action.params.name}`,
      ];
      if (action.params.summary) items.push(action.params.summary);
      return items;
    }
    default:
      return [];
  }
}

function errorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message.trim()) return err.message;
  return fallback;
}

export async function executeSkillAction(
  action: SuggestedAction,
  ctx: SkillRuntimeContext,
): Promise<SkillExecutionResult> {
  const now = ctx.now ?? new Date();

  switch (action.type) {
    case "price_alert": {
      if (!ctx.csrfToken) {
        const msg = "Phiên đăng nhập chưa sẵn sàng (thiếu CSRF token).";
        ctx.toast("Không tạo được cảnh báo", msg, "warn");
        return { ok: false, message: msg };
      }
      const inst = ctx.findInstrument(action.params.symbol);
      if (!inst) {
        const msg = `Không tìm thấy mã ${action.params.symbol}.`;
        ctx.toast("Không tìm thấy mã", action.params.symbol, "warn");
        return { ok: false, message: msg };
      }
      const refPrice = ctx.getReferencePrice?.(inst) ?? (inst.last !== null ? Number(inst.last) : null);
      const resolved = resolveAiAlertTargetPrice(action.params.target_price, refPrice);
      if (!resolved) {
        const msg = "Giá đích phải là số dương hợp lệ.";
        ctx.toast("Giá đích không hợp lệ", msg, "warn");
        return { ok: false, message: msg };
      }
      try {
        await createPriceAlert(inst.id, resolved.normalized, ctx.csrfToken);
        const currentSymUpper = ctx.currentSymbol?.toLocaleUpperCase("en-US");
        if (ctx.routeId === "bieu-do" && currentSymUpper && currentSymUpper !== inst.symbol.toLocaleUpperCase("en-US")) {
          ctx.navigate("bieu-do", { s: inst.symbol });
        }
        ctx.dispatchChart({ kind: "refresh_alerts" });
        ctx.onAlertCreated?.();
        const emailHint = ctx.notifyEmailEnabled === false ? " · Đang tắt gửi email trong Hồ sơ" : "";
        const msg = `Đã tạo cảnh báo giá ${inst.symbol} · ${resolved.normalized}${emailHint}`;
        ctx.toast("Đã tạo cảnh báo giá", `${inst.symbol} · ${resolved.normalized}${emailHint}`);
        return { ok: true, message: msg };
      } catch (err) {
        const msg = errorMessage(err, "Không thể tạo cảnh báo giá.");
        ctx.toast("Lỗi tạo cảnh báo", msg, "warn");
        return { ok: false, message: msg };
      }
    }

    case "watchlist_add": {
      if (!ctx.csrfToken) {
        const msg = "Phiên đăng nhập chưa sẵn sàng (thiếu CSRF token).";
        ctx.toast("Không thêm được mã theo dõi", msg, "warn");
        return { ok: false, message: msg };
      }
      const inst = ctx.findInstrument(action.params.symbol);
      if (!inst) {
        const msg = `Không tìm thấy mã ${action.params.symbol}.`;
        ctx.toast("Không tìm thấy mã", action.params.symbol, "warn");
        return { ok: false, message: msg };
      }
      try {
        await setFlag(String(inst.id), true, ctx.csrfToken);
        ctx.onInstrumentFlagged(inst.id);
        const msg = `Đã gắn cờ theo dõi ${inst.symbol}`;
        ctx.toast("Đã thêm vào theo dõi", inst.symbol);
        return { ok: true, message: msg };
      } catch (err) {
        const msg = errorMessage(err, "Không thể gắn cờ mã.");
        ctx.toast("Lỗi gắn cờ mã", msg, "warn");
        return { ok: false, message: msg };
      }
    }

    case "chart_draw_horizontal": {
      const price = Number(action.params.price);
      if (!Number.isFinite(price) || price <= 0) {
        const msg = "Mức giá vẽ đường ngang phải là số dương hợp lệ.";
        ctx.toast("Giá không hợp lệ", msg, "warn");
        return { ok: false, message: msg };
      }
      const targetSymbol = action.params.symbol?.trim().toLocaleUpperCase("en-US") || undefined;
      if (targetSymbol && !ctx.findInstrument(targetSymbol)) {
        const msg = `Không tìm thấy mã ${targetSymbol}.`;
        ctx.toast("Không tìm thấy mã", targetSymbol, "warn");
        return { ok: false, message: msg };
      }
      const currentSymUpper = ctx.currentSymbol?.toLocaleUpperCase("en-US");
      if (ctx.routeId !== "bieu-do" || (targetSymbol && targetSymbol !== currentSymUpper)) {
        ctx.navigate("bieu-do", targetSymbol ? { s: targetSymbol } : undefined);
      }
      ctx.dispatchChart({ kind: "draw_horizontal", price, targetSymbol });
      const msg = `Đang vẽ đường ngang ${targetSymbol ?? ctx.currentSymbol ?? ""} ở ${price}`.trim();
      ctx.toast("Đã gửi lệnh vẽ đường ngang", `${targetSymbol ?? ctx.currentSymbol ?? "Biểu đồ"} · ${price}`);
      return { ok: true, message: msg };
    }

    case "report_generate": {
      if (!ctx.portfolioId) {
        const msg = "Chưa có danh mục được chọn. Vui lòng tạo hoặc chọn danh mục ở trang Báo cáo.";
        ctx.navigate("bao-cao");
        ctx.toast("Cần chọn danh mục", msg, "warn");
        return { ok: false, message: msg };
      }
      if (!ctx.csrfToken) {
        const msg = "Phiên đăng nhập chưa sẵn sàng (thiếu CSRF token).";
        ctx.toast("Không tạo được báo cáo", msg, "warn");
        return { ok: false, message: msg };
      }
      try {
        const payload = buildReportCreateInput(action.params.period, now);
        await createReport(ctx.portfolioId, payload, ctx.csrfToken);
        ctx.onReportCreated();
        ctx.navigate("bao-cao", { p: ctx.portfolioId });
        const msg = `Đã xếp hàng tạo báo cáo kỳ ${action.params.period} (${payload.period_start} → ${payload.period_end})`;
        ctx.toast("Đã tạo yêu cầu báo cáo", `Kỳ ${action.params.period}`);
        return { ok: true, message: msg };
      } catch (err) {
        const msg = errorMessage(err, "Không thể tạo báo cáo.");
        ctx.toast("Lỗi tạo báo cáo", msg, "warn");
        return { ok: false, message: msg };
      }
    }

    case "portfolio_summary": {
      if (!ctx.portfolioId) {
        const msg = "Chưa có danh mục được chọn để tóm tắt.";
        ctx.toast("Cần chọn danh mục", msg, "warn");
        return { ok: false, message: msg };
      }
      if (!ctx.csrfToken) {
        const msg = "Phiên đăng nhập chưa sẵn sàng (thiếu CSRF token).";
        ctx.toast("Không tạo được tóm tắt AI", msg, "warn");
        return { ok: false, message: msg };
      }
      try {
        const summary = await createAssistantSummary(
          ctx.portfolioId,
          { period: action.params.period, as_of: toIsoDate(now) },
          ctx.csrfToken,
        );
        const msg = `Đã tạo tóm tắt danh mục kỳ ${action.params.period}`;
        ctx.toast("Tóm tắt AI hoàn tất", summary.output.headline);
        return { ok: true, message: msg, summary };
      } catch (err) {
        if (err instanceof ApiError && err.status === 403) {
          const msg = "Bạn chưa bật Trợ lý AI trong mục Hồ sơ và cài đặt.";
          ctx.toast("Chưa bật Trợ lý AI", msg, "warn");
          return { ok: false, message: msg, openProfileHint: true };
        }
        const msg = errorMessage(err, "Không thể tạo tóm tắt danh mục.");
        ctx.toast("Lỗi tóm tắt AI", msg, "warn");
        return { ok: false, message: msg };
      }
    }

    case "chart_view": {
      const nextSym = action.params.symbol?.trim().toLocaleUpperCase("en-US") || ctx.currentSymbol || undefined;
      const nextInterval = action.params.interval ?? ctx.currentInterval;
      if (ctx.routeId !== "bieu-do" || action.params.symbol || action.params.interval) {
        const params: Record<string, string> = {};
        if (nextSym) params.s = nextSym;
        if (nextInterval) params.i = nextInterval;
        ctx.navigate("bieu-do", Object.keys(params).length > 0 ? params : undefined);
      }
      ctx.dispatchChart({
        kind: "view",
        symbol: nextSym,
        interval: action.params.interval,
        range: action.params.range,
        chart_type: action.params.chart_type,
        reset_view: action.params.reset_view,
      });
      return { ok: true, message: action.label };
    }

    case "chart_indicator": {
      if (ctx.routeId !== "bieu-do") ctx.navigate("bieu-do");
      ctx.dispatchChart({
        kind: "indicator",
        action: action.params.action,
        indicators: action.params.indicators,
      });
      return { ok: true, message: action.label };
    }

    case "chart_price_action": {
      if (ctx.routeId !== "bieu-do") ctx.navigate("bieu-do");
      ctx.dispatchChart({
        kind: "price_action",
        action: action.params.action,
        features: action.params.features,
      });
      return { ok: true, message: action.label };
    }

    case "navigate_page": {
      const targetSym = action.params.symbol?.trim().toLocaleUpperCase("en-US") || undefined;
      ctx.navigate(action.params.route, targetSym ? { s: targetSym } : undefined);
      if (action.params.dock_tab) {
        ctx.dispatchChart({ kind: "open_dock", tab: action.params.dock_tab });
      }
      if (action.params.open_replay) {
        ctx.dispatchChart({ kind: "open_replay", targetSymbol: targetSym });
      }
      return { ok: true, message: action.label };
    }

    case "script_propose": {
      // Chỉ gửi đề xuất tới trình soạn (để xem diff); không tự áp dụng, không tự lưu.
      ctx.dispatchChart({ kind: "propose_script", proposal: action.params });
      const msg = `Đã gửi đề xuất script "${action.params.name}" tới trình soạn thảo.`;
      ctx.toast("Đề xuất script AI", action.params.name);
      return { ok: true, message: msg };
    }

    default:
      return { ok: false, message: "Thao tác AI này chưa được hỗ trợ." };
  }
}
