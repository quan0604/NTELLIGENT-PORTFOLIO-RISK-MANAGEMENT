import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import {
  commitImport,
  getImportTemplates,
  getImports,
  uploadImport,
} from "../../api/resources";
import type {
  Currency,
  ImportBatch,
  ImportBatchList,
  ImportCommitMode,
  ImportCommitResult,
  ImportTemplate,
} from "../../api/types";
import { formatMoney } from "../portfolio/format";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import {
  COMMIT_MODES,
  formatImportTime,
  importRequestError,
  importStatusLabel,
  rowErrorReason,
  sampleColumnLabel,
  sampleColumns,
  sampleValue,
} from "./import-model";
import "../b2.css";

export interface ImportViewProps {
  portfolioId: string;
  /** Tiền cơ sở của danh mục, dùng cho `final_cash`. */
  currency: Currency;
  csrfToken: string | null;
  /** Gọi sau khi ghi được dòng mới để danh sách danh mục tải lại số giao dịch. */
  onWritten?: () => void;
}

interface TemplateState {
  loading: boolean;
  items: ImportTemplate[];
  error: unknown;
}

interface HistoryState {
  loading: boolean;
  data: ImportBatchList | null;
  error: unknown;
}

/** Số cột dữ liệu của bảng mẫu, đủ rộng cho tệp FX-4. */
function SampleTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (rows.length === 0) {
    return <p className="v2-muted" role="status">Không có dòng mẫu.</p>;
  }
  const columns = sampleColumns(rows);
  return (
    <div className="v2-table-wrap">
      <table className="v2-table b2-sample-table">
        <caption>Mẫu tối đa 5 dòng đầu của tệp (không phải toàn bộ dòng hợp lệ).</caption>
        <thead>
          <tr>{columns.map((key) => <th key={key} scope="col">{sampleColumnLabel(key)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={String(row.row ?? index)}>
              {columns.map((key) => (
                <td key={key}>{sampleValue(row[key])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RowErrors({ batch }: { batch: ImportBatch }) {
  if (batch.errors.length === 0) return null;
  return (
    <div className="v2-table-wrap">
      <table className="v2-table" aria-label="Dòng lỗi của lô nhập">
        <caption className="v2-visually-hidden">Chi tiết {batch.errors.length} dòng lỗi</caption>
        <thead>
          <tr>
            <th scope="col">Dòng</th>
            <th scope="col">Mã GD</th>
            <th scope="col">Trường</th>
            <th scope="col">Lý do</th>
          </tr>
        </thead>
        <tbody>
          {batch.errors.map((error) => (
            <tr key={`${error.row}:${error.code}:${error.field ?? ""}`}>
              <th scope="row">{error.row}</th>
              <td>{error.external_id ?? "—"}</td>
              <td>{error.field ?? "—"}</td>
              <td>
                {rowErrorReason(error)}
                <small className="b2-code">{error.code}</small>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ImportView({ portfolioId, currency, csrfToken, onWritten }: ImportViewProps) {
  const [templates, setTemplates] = useState<TemplateState>({ loading: true, items: [], error: null });
  const [templatesAttempt, setTemplatesAttempt] = useState(0);
  const [history, setHistory] = useState<HistoryState>({ loading: true, data: null, error: null });
  const [historyKey, setHistoryKey] = useState(0);
  const [templateId, setTemplateId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [mode, setMode] = useState<ImportCommitMode>("valid_only");
  const [committing, setCommitting] = useState(false);
  const [commitResult, setCommitResult] = useState<ImportCommitResult | null>(null);
  const [commitError, setCommitError] = useState<string | null>(null);
  const previewController = useRef<AbortController | null>(null);
  const previewSeq = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    setTemplates((previous) => ({ ...previous, loading: true, error: null }));
    getImportTemplates(controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setTemplates({ loading: false, items: result.items, error: null });
        setTemplateId((current) =>
          current !== "" || result.items.length === 0
            ? current
            : (result.items.find((item) => item.file_kind === "csv") ?? result.items[0]).id,
        );
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setTemplates({ loading: false, items: [], error });
      },
    );
    return () => controller.abort();
  }, [templatesAttempt]);

  useEffect(() => {
    const controller = new AbortController();
    setHistory((previous) => ({ ...previous, loading: true, error: null }));
    getImports(portfolioId, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setHistory({ loading: false, data, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setHistory({ loading: false, data: null, error });
      },
    );
    return () => controller.abort();
  }, [portfolioId, historyKey]);

  useEffect(() => () => previewController.current?.abort(), []);

  const selectedTemplate = templates.items.find((item) => item.id === templateId) ?? null;

  /** Đổi tệp hoặc mẫu: bỏ lô cũ và bỏ phản hồi đang bay của lô trước. */
  function invalidatePreview() {
    previewSeq.current += 1;
    previewController.current?.abort();
    previewController.current = null;
    setBatch(null);
    setPreviewError(null);
    setPreviewing(false);
    setCommitResult(null);
    setCommitError(null);
  }

  async function runPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!csrfToken) {
      setPreviewError("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang trước khi tải tệp.");
      return;
    }
    if (!file || !templateId) {
      setPreviewError("Chọn mẫu ánh xạ và tệp sao kê trước khi xem trước.");
      return;
    }
    previewController.current?.abort();
    const controller = new AbortController();
    previewController.current = controller;
    const seq = previewSeq.current + 1;
    previewSeq.current = seq;
    setPreviewing(true);
    setPreviewError(null);
    setCommitResult(null);
    setCommitError(null);
    try {
      const result = await uploadImport(portfolioId, file, templateId, csrfToken, controller.signal);
      if (seq !== previewSeq.current) return;
      setBatch(result);
    } catch (error) {
      if (seq !== previewSeq.current || controller.signal.aborted) return;
      if (error instanceof ApiError && error.status === 401) return;
      setPreviewError(importRequestError(error));
    } finally {
      if (seq === previewSeq.current) setPreviewing(false);
    }
  }

  async function runCommit() {
    if (!csrfToken) {
      setCommitError("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang trước khi xác nhận.");
      return;
    }
    if (!batch || committing) return;
    setCommitting(true);
    setCommitError(null);
    setCommitResult(null);
    try {
      const result = await commitImport(portfolioId, batch.id, mode, csrfToken);
      setCommitResult(result);
      setBatch((previous) => (previous === null ? previous : { ...previous, status: result.status }));
      setHistoryKey((value) => value + 1);
      if (result.created > 0) onWritten?.();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return;
      setCommitError(importRequestError(error));
      setHistoryKey((value) => value + 1);
    } finally {
      setCommitting(false);
    }
  }

  const accept = selectedTemplate?.file_kind === "xlsx" ? ".xlsx" : ".csv";
  const previewDisabled = !csrfToken || previewing || file === null || templateId === "";

  return (
    <div className="v2-page b2-page">
      <header className="v2-page-head">
        <h1>Nhập sao kê</h1>
        <p className="v2-muted">
          Chọn mẫu ánh xạ, tải tệp, xem trước từng dòng rồi chọn cách ghi. Dòng lỗi không chặn xem trước;
          chế độ ghi quyết định có bỏ qua chúng hay không.
        </p>
      </header>

      <section className="v2-panel" aria-labelledby="b2-import-source">
        <h2 id="b2-import-source">Mẫu và tệp</h2>
        {templates.loading ? <Skeleton label="Đang tải mẫu ánh xạ" /> : null}
        {templates.error !== null ? (
          <ErrorState
            title="Không tải được mẫu ánh xạ"
            body={importRequestError(templates.error)}
            onRetry={() => setTemplatesAttempt((value) => value + 1)}
          />
        ) : null}
        {!templates.loading && templates.error === null ? (
          <form className="v2-form b2-import-form" onSubmit={runPreview}>
            <label className="v2-field">
              <span className="v2-label">Mẫu ánh xạ</span>
              <select
                id="b2-import-template"
                className="v2-select"
                value={templateId}
                onChange={(event) => {
                  setTemplateId(event.currentTarget.value);
                  invalidatePreview();
                }}
              >
                {templates.items.length === 0 ? <option value="">Chưa có mẫu</option> : null}
                {templates.items.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name} · {item.file_kind.toUpperCase()}
                  </option>
                ))}
              </select>
              <small className="v2-field-help">
                {selectedTemplate ? `Mã mẫu ${selectedTemplate.code}.` : "Chưa có mẫu nhập."}
              </small>
            </label>
            <label className="v2-field">
              <span className="v2-label">Tệp sao kê</span>
              <input
                id="b2-import-file"
                className="v2-input"
                type="file"
                accept={accept}
                aria-describedby="b2-import-file-help"
                onChange={(event) => {
                  setFile(event.currentTarget.files?.[0] ?? null);
                  invalidatePreview();
                }}
              />
              <small id="b2-import-file-help" className="v2-field-help">
                {file ? `Đã chọn ${file.name}.` : `Tệp ${selectedTemplate?.file_kind ?? "csv"} tối đa 2 MB.`}
              </small>
            </label>
            <div className="b2-actions">
              <button type="submit" className="v2-button" disabled={previewDisabled}>
                {previewing ? "Đang xem trước…" : "Xem trước tệp"}
              </button>
              {file ? (
                <button
                  type="button"
                  className="v2-button v2-button-quiet"
                  onClick={() => {
                    setFile(null);
                    invalidatePreview();
                  }}
                >
                  Bỏ tệp đã chọn
                </button>
              ) : null}
            </div>
            {!csrfToken ? (
              <p className="v2-notice v2-notice-warn" role="status">
                Thiếu mã bảo vệ phiên. Tải lại trang để nhận phiên mới trước khi tải tệp.
              </p>
            ) : null}
          </form>
        ) : null}
        {previewError !== null ? (
          <section className="v2-notice v2-notice-err" role="alert" aria-label="Lỗi xem trước">
            {previewError}
          </section>
        ) : null}
      </section>

      {batch !== null ? (
        <section className="v2-panel" aria-labelledby="b2-import-preview">
          <div className="b2-section-head">
            <h2 id="b2-import-preview">Xem trước lô nhập</h2>
            <span className={batch.rows_error > 0 ? "b2-badge b2-badge-warn" : "b2-badge"}>
              {importStatusLabel(batch.status)}
            </span>
          </div>
          <dl className="v2-metrics">
            <div><dt>Tổng số dòng</dt><dd className="b2-number">{batch.rows_total}</dd></div>
            <div><dt>Dòng hợp lệ</dt><dd className="b2-number">{batch.rows_ok}</dd></div>
            <div><dt>Dòng lỗi</dt><dd className="b2-number">{batch.rows_error}</dd></div>
          </dl>
          <p className="v2-muted">
            Lô <code>{batch.id}</code>
            {batch.file_name ? ` · tệp ${batch.file_name}` : ""}
            {batch.template_code ? ` · mẫu ${batch.template_code}` : ""}
            {batch.created_at ? ` · ${formatImportTime(batch.created_at)}` : ""}
          </p>
          <RowErrors batch={batch} />
          <div>
            <h3 className="b2-subhead">Dòng mẫu</h3>
            <SampleTable rows={batch.sample} />
          </div>
          {batch.rows_error > 0 ? (
            <p className="v2-notice v2-notice-warn" role="status">
              Còn {batch.rows_error} dòng lỗi. “Chỉ ghi dòng hợp lệ” bỏ qua các dòng này; “Tất cả hoặc không gì”
              sẽ không ghi dòng nào.
            </p>
          ) : null}
          <fieldset className="b2-modes">
            <legend className="v2-label">Chế độ ghi</legend>
            {COMMIT_MODES.map((option) => (
              <label key={option.value} className="v2-radio b2-mode">
                <input
                  type="radio"
                  name="b2-commit-mode"
                  value={option.value}
                  checked={mode === option.value}
                  onChange={() => {
                    setMode(option.value);
                    setCommitResult(null);
                    setCommitError(null);
                  }}
                />
                <span>
                  <strong>{option.label}</strong>
                  <small className="v2-field-help">{option.help}</small>
                </span>
              </label>
            ))}
          </fieldset>
          <div className="b2-actions">
            <button type="button" className="v2-button" onClick={() => void runCommit()} disabled={committing || !csrfToken}>
              {committing ? "Đang ghi…" : "Xác nhận ghi"}
            </button>
          </div>
          {commitError !== null ? (
            <section className="v2-notice v2-notice-err" role="alert" aria-label="Lỗi xác nhận ghi">
              {commitError}
            </section>
          ) : null}
          {commitResult !== null ? <CommitOutcome result={commitResult} currency={currency} /> : null}
        </section>
      ) : null}

      <section className="v2-panel" aria-labelledby="b2-import-history">
        <div className="b2-section-head">
          <h2 id="b2-import-history">Lịch sử nhập</h2>
          <button type="button" className="v2-button v2-button-quiet" onClick={() => setHistoryKey((value) => value + 1)}>
            Tải lại lịch sử
          </button>
        </div>
        {history.loading && history.data === null ? <Skeleton label="Đang tải lịch sử nhập" /> : null}
        {history.error !== null ? (
          <ErrorState
            title="Không tải được lịch sử nhập"
            body={importRequestError(history.error)}
            onRetry={() => setHistoryKey((value) => value + 1)}
          />
        ) : null}
        {history.data !== null && history.data.items.length === 0 ? (
          <EmptyState title="Chưa có lần nhập nào" body="Lần tải tệp đầu tiên sẽ xuất hiện ở đây sau khi ghi." />
        ) : null}
        {history.data !== null && history.data.items.length > 0 ? (
          <div className="v2-table-wrap">
            <table className="v2-table" aria-label="Lịch sử nhập sao kê">
              <thead>
                <tr>
                  <th scope="col">Thời điểm</th>
                  <th scope="col">Tệp</th>
                  <th scope="col">Mẫu</th>
                  <th scope="col">Trạng thái</th>
                  <th scope="col">Dòng</th>
                  <th scope="col">Hợp lệ</th>
                  <th scope="col">Lỗi</th>
                  <th scope="col">Ghi lúc</th>
                </tr>
              </thead>
              <tbody>
                {history.data.items.map((item) => (
                  <tr key={item.id}>
                    <th scope="row">{formatImportTime(item.created_at)}</th>
                    <td>{item.file_name ?? "—"}</td>
                    <td>{item.template_code ?? "—"}</td>
                    <td>{importStatusLabel(item.status)}</td>
                    <td>{item.rows_total}</td>
                    <td>{item.rows_ok}</td>
                    <td>{item.rows_error}</td>
                    <td>{formatImportTime(item.committed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </div>
  );
}

function CommitOutcome({ result, currency }: { result: ImportCommitResult; currency: Currency }) {
  if (result.status === "failed") {
    return (
      <section className="v2-notice v2-notice-err" role="alert" aria-label="Kết quả ghi">
        <strong>Không ghi dòng nào.</strong> Chế độ tất cả hoặc không gì gặp dòng lỗi.
        {result.errors && result.errors.length > 0 ? (
          <ul className="v2-list">
            {result.errors.map((error) => (
              <li key={`${error.row}:${error.code}`}>
                Dòng {error.row}: {rowErrorReason(error)} ({error.code})
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    );
  }
  const cash = formatMoney(result.final_cash, currency);
  return (
    <section className="v2-notice v2-notice-ok" role="status" aria-label="Kết quả ghi">
      Đã ghi <strong>{result.created}</strong> dòng mới, <strong>{result.existing}</strong> dòng đã có. Nhập lại
      cùng tệp tạo <strong>{result.reimport_new}</strong> dòng mới. Tiền mặt cuối: <strong>{cash ?? "—"}</strong>.
    </section>
  );
}
