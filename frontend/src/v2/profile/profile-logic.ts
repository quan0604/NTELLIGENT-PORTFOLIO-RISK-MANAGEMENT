import { fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import type { RiskProfile, RiskProfileFields } from "../../api/types";

/** Bản nháp của form hồ sơ. Mọi trường là chuỗi để người dùng gõ tự do; kiểm tra và đổi kiểu khi lưu. */
export interface RiskDraft {
  goal: RiskProfileFields["goal"] | "";
  horizon_years: string;
  volatility_tolerance: RiskProfileFields["volatility_tolerance"] | "";
  loss_tolerance_pct: string;
  liquidity_need: RiskProfileFields["liquidity_need"] | "";
  investment_style: RiskProfileFields["investment_style"] | "";
}

export type FieldErrors = Record<string, string>;

export const EMPTY_DRAFT: RiskDraft = {
  goal: "",
  horizon_years: "",
  volatility_tolerance: "",
  loss_tolerance_pct: "",
  liquidity_need: "",
  investment_style: "",
};

export function draftFromProfile(profile: RiskProfile): RiskDraft {
  return {
    goal: profile.goal,
    horizon_years: String(profile.horizon_years),
    volatility_tolerance: profile.volatility_tolerance,
    loss_tolerance_pct: profile.loss_tolerance_pct,
    liquidity_need: profile.liquidity_need,
    investment_style: profile.investment_style,
  };
}

/** Kiểm tra hợp lệ ở phía giao diện, cùng miền với máy chủ (thời hạn 1–50 năm, tổn thất 0–100). */
export function validateDraft(draft: RiskDraft): FieldErrors {
  const errors: FieldErrors = {};
  const years = Number(draft.horizon_years);
  if (!draft.goal) errors.goal = "Chọn mục tiêu đầu tư.";
  if (!draft.horizon_years || !Number.isInteger(years) || years < 1 || years > 50) {
    errors.horizon_years = "Thời hạn đầu tư từ 1 đến 50 năm.";
  }
  if (!draft.volatility_tolerance) errors.volatility_tolerance = "Chọn mức chịu biến động.";
  const loss = Number(draft.loss_tolerance_pct);
  if (
    !draft.loss_tolerance_pct.trim() ||
    !/^\d+(\.\d+)?$/.test(draft.loss_tolerance_pct.trim()) ||
    !Number.isFinite(loss) || loss < 0 || loss > 100
  ) {
    errors.loss_tolerance_pct = "Nhập mức từ 0 đến 100 điểm phần trăm.";
  }
  if (!draft.liquidity_need) errors.liquidity_need = "Chọn nhu cầu thanh khoản.";
  if (!draft.investment_style) errors.investment_style = "Chọn phong cách đầu tư.";
  return errors;
}

export function draftToFields(draft: RiskDraft): RiskProfileFields {
  return {
    ...draft,
    horizon_years: Number(draft.horizon_years),
    loss_tolerance_pct: draft.loss_tolerance_pct.trim(),
  } as RiskProfileFields;
}

export type SaveOutcome =
  | { ok: true; profile: RiskProfile; reloaded: boolean }
  | { ok: false; fieldErrors: FieldErrors; message: string };

export interface ProfileApi {
  save: (fields: RiskProfileFields, csrfToken: string) => Promise<RiskProfile>;
  load: () => Promise<RiskProfile>;
}

/**
 * Lưu hồ sơ: kiểm tra hợp lệ, gọi PUT, rồi tải lại từ máy chủ để hiện đúng bản đã lưu.
 * Lỗi thì trả về lỗi theo trường và thông điệp; bản nháp do người gọi giữ nguyên.
 */
export async function saveRiskDraft(draft: RiskDraft, csrfToken: string | null, api: ProfileApi): Promise<SaveOutcome> {
  const errors = validateDraft(draft);
  if (Object.keys(errors).length > 0) return { ok: false, fieldErrors: errors, message: "" };
  if (!csrfToken) {
    return {
      ok: false,
      fieldErrors: {},
      message: "Chưa sẵn sàng mã bảo vệ phiên. Tải lại trạng thái phiên rồi thử lại.",
    };
  }

  let saved: RiskProfile;
  try {
    saved = await api.save(draftToFields(draft), csrfToken);
  } catch (error) {
    return {
      ok: false,
      fieldErrors: fieldErrorsFrom(error),
      message: messageWithRequestId(error, "Không lưu được hồ sơ. Vui lòng kiểm tra thông tin."),
    };
  }

  try {
    return { ok: true, profile: await api.load(), reloaded: true };
  } catch {
    // Đã lưu thành công nhưng tải lại lỗi: vẫn báo thành công, người dùng biết cần tải lại.
    return { ok: true, profile: saved, reloaded: false };
  }
}

/** Nhóm rủi ro tiếng Việt, hiển thị kèm hồ sơ. Giá trị do máy chủ tính. */
export function riskCategoryLabel(value: RiskProfile["risk_category"]): string {
  return { conservative: "Thận trọng", balanced: "Cân bằng", aggressive: "Năng động" }[value];
}

export const GOAL_OPTIONS: readonly [RiskProfileFields["goal"], string][] = [
  ["capital_preservation", "Bảo toàn vốn"],
  ["income", "Tạo thu nhập"],
  ["balanced_growth", "Tăng trưởng cân bằng"],
  ["growth", "Tăng trưởng"],
];
export const LEVEL_OPTIONS: readonly [RiskProfileFields["liquidity_need"], string][] = [
  ["low", "Thấp"],
  ["medium", "Trung bình"],
  ["high", "Cao"],
];
export const STYLE_OPTIONS: readonly [RiskProfileFields["investment_style"], string][] = [
  ["passive", "Thụ động"],
  ["mixed", "Kết hợp"],
  ["active", "Chủ động"],
];
