import { FormEvent, useEffect, useState } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import { createPortfolio, getPortfolio, getPortfolios, updatePortfolio } from "../../api/resources";
import type { Portfolio, PortfolioInput } from "../../api/types";
import { focusFirstInvalid } from "../shared/forms";
import { PortfolioTransactions } from "../transactions/PortfolioTransactions";

interface PortfoliosPageProps {
  portfolioId: string | null;
  csrfToken: string | null;
  navigate: (path: string, replace?: boolean) => void;
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium" }).format(new Date(value));
}

export function PortfoliosPage(props: PortfoliosPageProps) {
  if (props.portfolioId) return <PortfolioDetail key={props.portfolioId} {...props} portfolioId={props.portfolioId} />;
  return <PortfolioList {...props} />;
}

function PortfolioList({ csrfToken, navigate }: PortfoliosPageProps) {
  const [items, setItems] = useState<Portfolio[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const load = (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    getPortfolios(signal).then(
      (result) => setItems(result.items),
      (error: unknown) => {
        if (!signal?.aborted) setLoadError(messageWithRequestId(error, "Không tải được danh sách danh mục."));
      },
    ).finally(() => {
      if (!signal?.aborted) setLoading(false);
    });
  };

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
    // The authenticated workspace remounts when the account changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const save = async (input: PortfolioInput) => {
    if (!csrfToken) throw new Error("Chưa sẵn sàng mã bảo vệ phiên. Vui lòng tải lại trang.");
    try {
      const created = await createPortfolio(input, csrfToken);
      navigate(`/portfolios/${encodeURIComponent(created.id)}`);
    } catch (error) {
      throw error;
    }
  };

  return (
    <section className="page-section">
      <div className="page-heading portfolio-heading">
        <div>
          <p className="eyebrow">TỔ CHỨC DANH MỤC</p>
          <h1>Danh mục của bạn</h1>
          <p className="muted">Mỗi danh mục được lưu riêng trong tài khoản của bạn.</p>
        </div>
        {!creating && <button className="button button-primary" type="button" onClick={() => setCreating(true)}>＋ Tạo danh mục</button>}
      </div>

      {creating && (
        <PortfolioForm
          title="Tạo danh mục mới"
          submitLabel="Tạo danh mục"
          onCancel={() => setCreating(false)}
          onSubmit={save}
        />
      )}

      {loading ? (
        <div className="page-card loading-card" aria-busy="true"><p role="status">Đang tải danh mục…</p></div>
      ) : loadError ? (
        <div className="page-card empty-state">
          <div className="empty-icon" aria-hidden="true">↻</div>
          <h2>Chưa tải được danh mục</h2>
          <p className="muted">{loadError}</p>
          <button className="button button-secondary" type="button" onClick={() => load()}>Thử lại</button>
        </div>
      ) : items.length === 0 ? (
        <div className="page-card empty-state">
          <div className="empty-icon" aria-hidden="true">◌</div>
          <p className="eyebrow">BẮT ĐẦU TỪ ĐÂY</p>
          <h2>Bạn chưa có danh mục</h2>
          <p className="muted">Tạo danh mục đầu tiên để sắp xếp các khoản đầu tư của bạn.</p>
          {!creating && <button className="button button-primary" type="button" onClick={() => setCreating(true)}>Tạo danh mục đầu tiên</button>}
        </div>
      ) : (
        <div className="portfolio-grid">
          {items.map((portfolio) => (
            <a className="portfolio-card" href={`/portfolios/${encodeURIComponent(portfolio.id)}`} key={portfolio.id} onClick={(event) => { event.preventDefault(); navigate(`/portfolios/${encodeURIComponent(portfolio.id)}`); }}>
              <div className="portfolio-card-top">
                <span className="portfolio-symbol" aria-hidden="true">{portfolio.name.slice(0, 1).toUpperCase()}</span>
                <span className="currency-pill">{portfolio.base_currency}</span>
              </div>
              <h2>{portfolio.name}</h2>
              <p className="portfolio-description">{portfolio.description || "Chưa có mô tả"}</p>
              <div className="portfolio-card-bottom">
                <span>{portfolio.transaction_count === 0 ? "Chưa có giao dịch" : `${portfolio.transaction_count} giao dịch`}</span>
                <span className="card-arrow" aria-hidden="true">↗</span>
              </div>
            </a>
          ))}
        </div>
      )}
      <p className="page-caption">Danh mục được hiển thị theo dữ liệu của phiên đăng nhập hiện tại.</p>
    </section>
  );
}

function PortfolioDetail({ portfolioId, csrfToken, navigate }: PortfoliosPageProps & { portfolioId: string }) {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    getPortfolio(portfolioId, signal).then(
      setPortfolio,
      (error: unknown) => {
        if (signal?.aborted) return;
        if (error instanceof ApiError && error.status === 404) {
          setLoadError("Không tìm thấy danh mục hoặc bạn không có quyền truy cập.");
        } else {
          setLoadError(messageWithRequestId(error, "Không tải được danh mục."));
        }
      },
    ).finally(() => {
      if (!signal?.aborted) setLoading(false);
    });
  };

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
    // A new detail route mounts with its own ID and account session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [portfolioId]);

  const save = async (input: PortfolioInput) => {
    if (!csrfToken) throw new Error("Chưa sẵn sàng mã bảo vệ phiên. Vui lòng tải lại trang.");
    const updated = await updatePortfolio(portfolioId, input, csrfToken);
    setPortfolio(updated);
    setEditing(false);
    setSaved(true);
  };

  if (loading) return <section className="page-card loading-card" aria-busy="true"><p role="status">Đang tải danh mục…</p></section>;

  if (loadError || !portfolio) {
    return (
      <section className="page-card empty-state">
        <div className="empty-icon" aria-hidden="true">⌕</div>
        <h1>Không thể mở danh mục</h1>
        <p className="muted">{loadError ?? "Không tìm thấy danh mục hoặc bạn không có quyền truy cập."}</p>
        <div className="inline-actions">
          <button className="button button-secondary" type="button" onClick={() => navigate("/portfolios")}>Về danh sách danh mục</button>
          {!loadError?.startsWith("Không tìm thấy") && <button className="button button-quiet" type="button" onClick={() => load()}>Thử lại</button>}
        </div>
      </section>
    );
  }

  const confirmedTransactionCount = Number.isSafeInteger(portfolio.transaction_count) && portfolio.transaction_count >= 0
    ? portfolio.transaction_count
    : null;

  return (
    <section className="page-section">
      <button className="back-link" type="button" onClick={() => navigate("/portfolios")}>← Tất cả danh mục</button>
      {saved && <div className="notice notice-success" role="status">Thông tin danh mục đã được lưu.</div>}
      {editing ? (
        <PortfolioForm
          title="Sửa thông tin danh mục"
          submitLabel="Lưu thay đổi"
          initial={{ name: portfolio.name, description: portfolio.description ?? "" }}
          onCancel={() => setEditing(false)}
          onSubmit={save}
        />
      ) : (
        <>
          <div className="portfolio-detail-head page-card">
            <div className="portfolio-detail-symbol" aria-hidden="true">{portfolio.name.slice(0, 1).toUpperCase()}</div>
            <div className="portfolio-detail-title">
              <p className="eyebrow">DANH MỤC · {portfolio.base_currency}</p>
              <h1>{portfolio.name}</h1>
              <p className="muted">{portfolio.description || "Chưa có mô tả."}</p>
            </div>
            <div className="inline-actions portfolio-detail-actions">
              <button className="button button-secondary" type="button" onClick={() => { setSaved(false); setEditing(true); }}>Sửa thông tin</button>
              <button className="button button-secondary" type="button" onClick={() => navigate(`/portfolios/${encodeURIComponent(portfolioId)}/risk`)}>Xem rủi ro</button>
              <button className="button button-primary" type="button" onClick={() => navigate(`/portfolios/${encodeURIComponent(portfolioId)}/dashboard`)}>Xem Dashboard</button>
            </div>
          </div>
          <div className="portfolio-meta-grid">
            <div className="page-card meta-card"><span className="summary-label">Đồng tiền cơ sở</span><strong>{portfolio.base_currency}</strong><span className="summary-caption">Theo hợp đồng danh mục</span></div>
            <div className="page-card meta-card"><span className="summary-label">Giao dịch</span><strong>{confirmedTransactionCount ?? "—"}</strong><span className="summary-caption">{confirmedTransactionCount === null ? "Chưa xác nhận" : confirmedTransactionCount === 0 ? "Danh mục chưa có giao dịch" : "Đã ghi nhận"}</span></div>
            <div className="page-card meta-card"><span className="summary-label">Ngày tạo</span><strong>{formatDate(portfolio.created_at)}</strong><span className="summary-caption">Thông tin từ API</span></div>
          </div>
          <PortfolioTransactions
            portfolioId={portfolioId}
            csrfToken={csrfToken}
            confirmedTransactionCount={confirmedTransactionCount}
            onTransactionCountConfirmed={(count) => setPortfolio((current) => current ? { ...current, transaction_count: count } : current)}
          />
        </>
      )}
    </section>
  );
}

interface PortfolioFormProps {
  title: string;
  submitLabel: string;
  initial?: { name: string; description: string };
  onCancel: () => void;
  onSubmit: (input: PortfolioInput) => Promise<void>;
}

function PortfolioForm({ title, submitLabel, initial, onCancel, onSubmit }: PortfolioFormProps) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFieldErrors({});
    setErrorMessage(null);
    const errors: Record<string, string> = {};
    if (!name.trim()) errors.name = "Tên danh mục là bắt buộc.";
    else if (name.trim().length > 100) errors.name = "Tên danh mục tối đa 100 ký tự.";
    if (description.length > 500) errors.description = "Mô tả tối đa 500 ký tự.";
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      focusFirstInvalid();
      return;
    }

    setSubmitting(true);
    try {
      const normalizedDescription = description.trim();
      const input: PortfolioInput = { name: name.trim() };
      if (!initial) {
        // T05 currently errors when a blank description is sent as null, so leave it out on create.
        if (normalizedDescription) input.description = normalizedDescription;
      } else if (normalizedDescription !== initial.description.trim()) {
        // Leave unchanged descriptions out of PATCH bodies. This keeps name-only edits valid;
        // an explicit clear still uses the nullable OpenAPI value and surfaces any API error.
        input.description = normalizedDescription || null;
      }
      await onSubmit(input);
    } catch (error) {
      const serverFieldErrors = fieldErrorsFrom(error);
      setFieldErrors(serverFieldErrors);
      if (error instanceof ApiError && error.code === "portfolio_name_taken") {
        setFieldErrors((current) => ({ ...current, name: error.message }));
      } else {
        setErrorMessage(messageWithRequestId(error, "Không lưu được danh mục."));
      }
      if (Object.keys(serverFieldErrors).length > 0 || (error instanceof ApiError && error.code === "portfolio_name_taken")) {
        focusFirstInvalid();
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="page-card portfolio-form" onSubmit={submit} noValidate>
      <div className="card-heading"><div><p className="eyebrow">USD</p><h2>{title}</h2></div></div>
      {errorMessage && <div className="notice notice-error" role="alert">{errorMessage}</div>}
      <label className="field" htmlFor="portfolio-name">
        <span>Tên danh mục <span className="required-mark">*</span></span>
        <input id="portfolio-name" type="text" maxLength={100} autoFocus value={name} onChange={(event) => { setName(event.target.value); setFieldErrors((current) => ({ ...current, name: "" })); }} aria-invalid={Boolean(fieldErrors.name)} aria-describedby={fieldErrors.name ? "portfolio-name-error" : "portfolio-name-hint"} />
        <span className="field-hint" id="portfolio-name-hint">Tối đa 100 ký tự. Tên không trùng với danh mục khác trong tài khoản.</span>
        {fieldErrors.name && <span className="field-error" id="portfolio-name-error">{fieldErrors.name}</span>}
      </label>
      <label className="field" htmlFor="portfolio-description">
        <span>Mô tả <span className="optional">· không bắt buộc</span></span>
        <textarea id="portfolio-description" rows={3} maxLength={500} value={description} onChange={(event) => { setDescription(event.target.value); setFieldErrors((current) => ({ ...current, description: "" })); }} aria-invalid={Boolean(fieldErrors.description)} aria-describedby={fieldErrors.description ? "portfolio-description-error" : "portfolio-description-hint"} />
        <span className="field-hint" id="portfolio-description-hint">{description.length}/500 ký tự</span>
        {fieldErrors.description && <span className="field-error" id="portfolio-description-error">{fieldErrors.description}</span>}
      </label>
      <div className="form-actions">
        <span className="currency-fixed"><span className="currency-dot" /> Đồng tiền cơ sở <strong>USD</strong></span>
        <div className="inline-actions">
          <button className="button button-quiet" type="button" onClick={onCancel} disabled={submitting}>Hủy</button>
          <button className="button button-primary" type="submit" disabled={submitting}>{submitting ? "Đang lưu…" : submitLabel}</button>
        </div>
      </div>
    </form>
  );
}
