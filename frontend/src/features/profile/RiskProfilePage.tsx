import { FormEvent, useEffect, useState } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { getRiskProfile, saveRiskProfile } from "../../api/resources";
import type { RiskProfile, RiskProfileFields } from "../../api/types";
import { focusFirstInvalid } from "../shared/forms";

type Draft = {
  goal: RiskProfileFields["goal"] | "";
  horizon_years: string;
  volatility_tolerance: RiskProfileFields["volatility_tolerance"] | "";
  loss_tolerance_pct: string;
  liquidity_need: RiskProfileFields["liquidity_need"] | "";
  investment_style: RiskProfileFields["investment_style"] | "";
};
type FieldErrors = Record<string, string>;

const EMPTY_DRAFT: Draft = {
  goal: "",
  horizon_years: "",
  volatility_tolerance: "",
  loss_tolerance_pct: "",
  liquidity_need: "",
  investment_style: "",
};

const GOALS = [
  ["capital_preservation", "Bảo toàn vốn"],
  ["income", "Tạo thu nhập"],
  ["balanced_growth", "Tăng trưởng cân bằng"],
  ["growth", "Tăng trưởng"],
];
const LEVELS = [["low", "Thấp"], ["medium", "Trung bình"], ["high", "Cao"]];
const STYLES = [["passive", "Thụ động"], ["mixed", "Kết hợp"], ["active", "Chủ động"]];

function profileToDraft(profile: RiskProfile): Draft {
  return {
    goal: profile.goal,
    horizon_years: String(profile.horizon_years),
    volatility_tolerance: profile.volatility_tolerance,
    loss_tolerance_pct: profile.loss_tolerance_pct,
    liquidity_need: profile.liquidity_need,
    investment_style: profile.investment_style,
  };
}

function riskLabel(value: RiskProfile["risk_category"]): string {
  return { conservative: "Thận trọng", balanced: "Cân bằng", aggressive: "Năng động" }[value];
}

interface RiskProfilePageProps {
  csrfToken: string | null;
}

export function RiskProfilePage({ csrfToken }: RiskProfilePageProps) {
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [profile, setProfile] = useState<RiskProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [success, setSuccess] = useState<string | null>(null);
  const [notConfigured, setNotConfigured] = useState(false);

  const load = (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    getRiskProfile(signal).then(
      (result) => {
        setProfile(result);
        setDraft(profileToDraft(result));
        setNotConfigured(false);
      },
      (error: unknown) => {
        if (signal?.aborted) return;
        if (error instanceof ApiError && error.status === 404 && error.code === "risk_profile_not_set") {
          setProfile(null);
          setDraft(EMPTY_DRAFT);
          setNotConfigured(true);
          return;
        }
        setLoadError(messageWithRequestId(error, "Không tải được hồ sơ rủi ro."));
      },
    ).finally(() => {
      if (!signal?.aborted) setLoading(false);
    });
  };

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
    // Loading is tied to the authenticated component lifetime.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setField = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key]: "" }));
    setSuccess(null);
  };

  const validate = (): FieldErrors => {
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
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaveError(null);
    setSuccess(null);
    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      focusFirstInvalid();
      return;
    }
    if (!csrfToken) {
      setSaveError("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trạng thái phiên rồi thử lại.");
      return;
    }

    setSaving(true);
    try {
      const saved = await saveRiskProfile(
        {
          ...draft,
          horizon_years: Number(draft.horizon_years),
          loss_tolerance_pct: draft.loss_tolerance_pct.trim(),
        } as RiskProfileFields,
        csrfToken,
      );
      setProfile(saved);
      setDraft(profileToDraft(saved));
      setNotConfigured(false);
      setFieldErrors({});
      setSuccess("Hồ sơ rủi ro đã được lưu.");
    } catch (error) {
      const serverFieldErrors = fieldErrorsFrom(error);
      setFieldErrors(serverFieldErrors);
      if (Object.keys(serverFieldErrors).length > 0) focusFirstInvalid();
      setSaveError(messageWithRequestId(error, "Không lưu được hồ sơ. Vui lòng kiểm tra thông tin."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <section className="page-card loading-card" aria-busy="true"><p role="status">Đang tải hồ sơ rủi ro…</p></section>;
  }

  return (
    <section className="page-section">
      <div className="page-heading">
        <div>
          <p className="eyebrow">HỒ SƠ CỦA BẠN</p>
          <h1>Hồ sơ rủi ro</h1>
          <p className="muted">Thông tin này giúp bạn hiểu hồ sơ của mình; đây không phải khuyến nghị đầu tư.</p>
        </div>
        {profile && (
          <div className="risk-summary">
            <span className="summary-label">Nhóm tham khảo</span>
            <strong>{riskLabel(profile.risk_category)}</strong>
            <span className="summary-caption">Do hệ thống phân loại</span>
          </div>
        )}
      </div>

      {loadError && (
        <div className="notice notice-error" role="alert">
          <span>{loadError}</span>
          <button className="text-button" type="button" onClick={() => load()}>Thử lại</button>
        </div>
      )}
      {notConfigured && <div className="notice notice-info" role="status">Bạn chưa thiết lập hồ sơ. Hãy điền các trường bên dưới để bắt đầu.</div>}
      {success && <div className="notice notice-success" role="status">{success}</div>}
      {saveError && <div className="notice notice-error" role="alert">{saveError}</div>}

      <form className="page-card profile-form" onSubmit={submit} noValidate>
        <div className="card-heading">
          <div><h2>Thông tin đầu tư</h2><p className="muted">Các trường có dấu * là bắt buộc.</p></div>
          {profile && <span className="updated-label">Cập nhật {new Date(profile.updated_at).toLocaleDateString("vi-VN")}</span>}
        </div>

        <div className="form-grid">
          <label className="field" htmlFor="risk-goal">
            <span>Mục tiêu đầu tư <span className="required-mark">*</span></span>
            <select id="risk-goal" value={draft.goal} onChange={(event) => setField("goal", event.target.value as Draft["goal"])} aria-invalid={Boolean(fieldErrors.goal)}>
              <option value="">Chọn mục tiêu</option>
              {GOALS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {fieldErrors.goal && <span className="field-error">{fieldErrors.goal}</span>}
          </label>

          <label className="field" htmlFor="risk-horizon">
            <span>Thời hạn đầu tư <span className="required-mark">*</span></span>
            <div className="input-with-unit">
              <input id="risk-horizon" type="number" min="1" max="50" step="1" inputMode="numeric" value={draft.horizon_years} onChange={(event) => setField("horizon_years", event.target.value)} aria-invalid={Boolean(fieldErrors.horizon_years)} />
              <span>năm</span>
            </div>
            {fieldErrors.horizon_years && <span className="field-error">{fieldErrors.horizon_years}</span>}
          </label>

          <label className="field" htmlFor="risk-volatility">
            <span>Mức chịu biến động <span className="required-mark">*</span></span>
            <select id="risk-volatility" value={draft.volatility_tolerance} onChange={(event) => setField("volatility_tolerance", event.target.value as Draft["volatility_tolerance"])} aria-invalid={Boolean(fieldErrors.volatility_tolerance)}>
              <option value="">Chọn mức độ</option>
              {LEVELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {fieldErrors.volatility_tolerance && <span className="field-error">{fieldErrors.volatility_tolerance}</span>}
          </label>

          <label className="field" htmlFor="risk-loss">
            <span>Mức tổn thất tối đa chấp nhận <span className="required-mark">*</span></span>
            <div className="input-with-unit">
              <input id="risk-loss" type="text" inputMode="decimal" placeholder="20.00" value={draft.loss_tolerance_pct} onChange={(event) => setField("loss_tolerance_pct", event.target.value)} aria-invalid={Boolean(fieldErrors.loss_tolerance_pct)} />
              <span>%</span>
            </div>
            <span className="field-hint">Điểm phần trăm, từ 0 đến 100.</span>
            {fieldErrors.loss_tolerance_pct && <span className="field-error">{fieldErrors.loss_tolerance_pct}</span>}
          </label>

          <label className="field" htmlFor="risk-liquidity">
            <span>Nhu cầu thanh khoản <span className="required-mark">*</span></span>
            <select id="risk-liquidity" value={draft.liquidity_need} onChange={(event) => setField("liquidity_need", event.target.value as Draft["liquidity_need"])} aria-invalid={Boolean(fieldErrors.liquidity_need)}>
              <option value="">Chọn mức độ</option>
              {LEVELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {fieldErrors.liquidity_need && <span className="field-error">{fieldErrors.liquidity_need}</span>}
          </label>

          <label className="field" htmlFor="risk-style">
            <span>Phong cách đầu tư <span className="required-mark">*</span></span>
            <select id="risk-style" value={draft.investment_style} onChange={(event) => setField("investment_style", event.target.value as Draft["investment_style"])} aria-invalid={Boolean(fieldErrors.investment_style)}>
              <option value="">Chọn phong cách</option>
              {STYLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {fieldErrors.investment_style && <span className="field-error">{fieldErrors.investment_style}</span>}
          </label>
        </div>

        <div className="form-actions">
          <p className="muted form-note">Nhóm rủi ro do API tính và chỉ mang tính tham khảo.</p>
          <button className="button button-primary" type="submit" disabled={saving || Boolean(loadError)}>
            {saving ? "Đang lưu…" : profile ? "Lưu thay đổi" : "Lưu hồ sơ"}
          </button>
        </div>
      </form>
    </section>
  );
}
