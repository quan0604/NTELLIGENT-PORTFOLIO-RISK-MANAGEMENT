import type { FormEvent } from "react";
import type { RiskProfile } from "../../api/types";
import {
  GOAL_OPTIONS,
  LEVEL_OPTIONS,
  STYLE_OPTIONS,
  riskCategoryLabel,
  type FieldErrors,
  type RiskDraft,
} from "./profile-logic";

export interface ProfileFormProps {
  draft: RiskDraft;
  profile: RiskProfile | null;
  fieldErrors: FieldErrors;
  saving: boolean;
  loadError: string | null;
  saveError: string | null;
  success: string | null;
  notConfigured: boolean;
  onChange: <K extends keyof RiskDraft>(key: K, value: RiskDraft[K]) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onRetryLoad: () => void;
}

/** Form hồ sơ rủi ro (L5). Chỉ hiển thị; trạng thái và lưu nằm ở ProfilePage. */
export function ProfileForm({
  draft, profile, fieldErrors, saving, loadError, saveError, success, notConfigured, onChange, onSubmit, onRetryLoad,
}: ProfileFormProps) {
  const error = (key: keyof RiskDraft) => (fieldErrors[key] ? <span className="v2-field-error">{fieldErrors[key]}</span> : null);
  const invalid = (key: keyof RiskDraft) => Boolean(fieldErrors[key]);

  return (
    <div className="v2-page profile-page">
      <header className="v2-page-head">
        <p className="v2-eyebrow">Hồ sơ của bạn</p>
        <h1>Hồ sơ rủi ro</h1>
        <p className="v2-muted">Thông tin này giúp bạn hiểu hồ sơ của mình; đây không phải khuyến nghị đầu tư.</p>
        {profile ? (
          <dl className="v2-kv">
            <div>
              <dt>Nhóm tham khảo</dt>
              <dd>{riskCategoryLabel(profile.risk_category)} <small className="v2-muted">Do hệ thống phân loại</small></dd>
            </div>
          </dl>
        ) : null}
      </header>

      {loadError !== null ? (
        <section className="v2-state v2-state-error" role="alert">
          <p className="v2-state-body">{loadError}</p>
          <div className="v2-state-action">
            <button type="button" className="v2-button" onClick={onRetryLoad}>Thử lại</button>
          </div>
        </section>
      ) : null}
      {notConfigured ? (
        <p className="v2-notice" role="status">Bạn chưa thiết lập hồ sơ. Hãy điền các trường bên dưới để bắt đầu.</p>
      ) : null}
      {success !== null ? <p className="v2-notice" role="status">{success}</p> : null}
      {saveError !== null ? <p className="v2-notice v2-notice-warn" role="alert">{saveError}</p> : null}

      <form className="v2-card v2-form" onSubmit={onSubmit} noValidate>
        <div className="v2-section-head">
          <div>
            <h2>Thông tin đầu tư</h2>
            <p className="v2-muted">Các trường có dấu * là bắt buộc.</p>
          </div>
          {profile ? <span className="v2-muted">Cập nhật {new Date(profile.updated_at).toLocaleDateString("vi-VN")}</span> : null}
        </div>

        <div className="v2-grid-2">
          <label className="v2-field" htmlFor="v2-risk-goal">
            <span>Mục tiêu đầu tư <span aria-hidden="true">*</span></span>
            <select id="v2-risk-goal" className="v2-input" value={draft.goal} aria-invalid={invalid("goal")}
              onChange={(event) => onChange("goal", event.currentTarget.value as RiskDraft["goal"])}>
              <option value="">Chọn mục tiêu</option>
              {GOAL_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {error("goal")}
          </label>

          <label className="v2-field" htmlFor="v2-risk-horizon">
            <span>Thời hạn đầu tư (năm) <span aria-hidden="true">*</span></span>
            <input id="v2-risk-horizon" className="v2-input" type="number" min="1" max="50" step="1" inputMode="numeric"
              value={draft.horizon_years} aria-invalid={invalid("horizon_years")}
              onChange={(event) => onChange("horizon_years", event.currentTarget.value)} />
            {error("horizon_years")}
          </label>

          <label className="v2-field" htmlFor="v2-risk-volatility">
            <span>Mức chịu biến động <span aria-hidden="true">*</span></span>
            <select id="v2-risk-volatility" className="v2-input" value={draft.volatility_tolerance} aria-invalid={invalid("volatility_tolerance")}
              onChange={(event) => onChange("volatility_tolerance", event.currentTarget.value as RiskDraft["volatility_tolerance"])}>
              <option value="">Chọn mức độ</option>
              {LEVEL_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {error("volatility_tolerance")}
          </label>

          <label className="v2-field" htmlFor="v2-risk-loss">
            <span>Mức tổn thất tối đa chấp nhận (%) <span aria-hidden="true">*</span></span>
            <input id="v2-risk-loss" className="v2-input" type="text" inputMode="decimal" placeholder="20.00"
              value={draft.loss_tolerance_pct} aria-invalid={invalid("loss_tolerance_pct")}
              aria-describedby="v2-risk-loss-help"
              onChange={(event) => onChange("loss_tolerance_pct", event.currentTarget.value)} />
            <span id="v2-risk-loss-help" className="v2-field-help">Điểm phần trăm, từ 0 đến 100.</span>
            {error("loss_tolerance_pct")}
          </label>

          <label className="v2-field" htmlFor="v2-risk-liquidity">
            <span>Nhu cầu thanh khoản <span aria-hidden="true">*</span></span>
            <select id="v2-risk-liquidity" className="v2-input" value={draft.liquidity_need} aria-invalid={invalid("liquidity_need")}
              onChange={(event) => onChange("liquidity_need", event.currentTarget.value as RiskDraft["liquidity_need"])}>
              <option value="">Chọn mức độ</option>
              {LEVEL_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {error("liquidity_need")}
          </label>

          <label className="v2-field" htmlFor="v2-risk-style">
            <span>Phong cách đầu tư <span aria-hidden="true">*</span></span>
            <select id="v2-risk-style" className="v2-input" value={draft.investment_style} aria-invalid={invalid("investment_style")}
              onChange={(event) => onChange("investment_style", event.currentTarget.value as RiskDraft["investment_style"])}>
              <option value="">Chọn phong cách</option>
              {STYLE_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {error("investment_style")}
          </label>
        </div>

        <div className="v2-controls">
          <p className="v2-muted">Nhóm rủi ro do hệ thống tính và chỉ mang tính tham khảo.</p>
          <button type="submit" className="v2-button" disabled={saving || loadError !== null}>
            {saving ? "Đang lưu…" : profile ? "Lưu thay đổi" : "Lưu hồ sơ"}
          </button>
        </div>
      </form>
    </div>
  );
}
