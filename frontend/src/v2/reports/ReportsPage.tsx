import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, fieldErrorsFrom } from "../../api/client";
import {
  createReport,
  downloadReportFile,
  getReport,
  getReports,
  type ReportCreateInput,
  type ReportJob,
  type ReportJobStatus,
  type ReportPeriodKind,
} from "../../api/reports";
import { EmptyState } from "../components/States";
import { reportPeriodLabel } from "../format/vi-labels";
import { buildReportPeriodPayload, type ReportPeriodSelection } from "./report-model";
import { reportErrorMessage, reportFailureMessage } from "./report-errors";
import "./reports.css";

const STATUS_LABELS: Record<ReportJobStatus, string> = {
  queued: "Đang chờ",
  running: "Đang tạo",
  done: "Hoàn tất",
  failed: "Thất bại",
};

function currentMonth(): string {
  const now = new Date();
  return String(now.getFullYear()).padStart(4, "0") + "-" + String(now.getMonth() + 1).padStart(2, "0");
}

export interface ReportsPageProps {
  portfolioId: string | null;
  portfolioName: string | null;
  csrfToken: string | null;
}

/** Báo cáo PDF/XLSX của danh mục đang chọn; danh sách và poll bị hủy theo vòng đời trang. */
export function ReportsPage({ portfolioId, portfolioName, csrfToken }: ReportsPageProps) {
  const [periodKind, setPeriodKind] = useState<ReportPeriodKind>("month");
  const [month, setMonth] = useState(currentMonth);
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [quarter, setQuarter] = useState("1");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [format, setFormat] = useState<"pdf" | "xlsx">("pdf");
  const [includeAiSummary, setIncludeAiSummary] = useState(false);
  const [jobs, setJobs] = useState<ReportJob[]>([]);
  const jobsRef = useRef(jobs);
  const createController = useRef<AbortController | null>(null);
  const downloadController = useRef<AbortController | null>(null);
  const [listLoading, setListLoading] = useState(Boolean(portfolioId));
  const [listError, setListError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [createError, setCreateError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [pollGeneration, setPollGeneration] = useState(0);
  const [retryUntil, setRetryUntil] = useState<number | null>(null);
  const [retrySeconds, setRetrySeconds] = useState(0);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  useEffect(() => {
    jobsRef.current = jobs;
  }, [jobs]);

  useEffect(() => {
    if (!portfolioId) {
      setJobs([]);
      setListLoading(false);
      setListError(null);
      return;
    }
    const controller = new AbortController();
    setListLoading(true);
    setListError(null);
    setJobs([]);
    getReports(portfolioId, controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        const matching = result.items.filter((job) => job.portfolio_id === portfolioId);
        setJobs(matching);
        setListLoading(false);
        if (matching.some((job) => job.status === "queued" || job.status === "running")) {
          setPollGeneration((value) => value + 1);
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setListError(reportErrorMessage(error));
        setListLoading(false);
      },
    );
    return () => controller.abort();
  }, [portfolioId, refresh]);

  useEffect(() => {
    if (!portfolioId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      const active = jobsRef.current.filter((job) => job.status === "queued" || job.status === "running");
      if (active.length === 0) return;
      const updates = await Promise.all(active.map(async (job) => {
        try {
          return await getReport(portfolioId, job.id, controller.signal);
        } catch (error: unknown) {
          if (!controller.signal.aborted) setListError(reportErrorMessage(error));
          return null;
        }
      }));
      if (controller.signal.aborted) return;
      const received = updates.filter((job): job is ReportJob => job !== null && job.portfolio_id === portfolioId);
      if (received.length > 0) {
        const byId = new Map(received.map((job) => [job.id, job]));
        const latest = jobsRef.current.map((job) => byId.get(job.id) ?? job);
        jobsRef.current = latest;
        setJobs(latest);
        setListError(null);
      }
      if (jobsRef.current.some((job) => job.status === "queued" || job.status === "running")) {
        timer = setTimeout(() => { void poll(); }, 1500);
      }
    };
    if (jobsRef.current.some((job) => job.status === "queued" || job.status === "running")) {
      timer = setTimeout(() => { void poll(); }, 1500);
    }
    return () => {
      controller.abort();
      if (timer !== undefined) clearTimeout(timer);
    };
  }, [portfolioId, pollGeneration, refresh]);

  useEffect(() => {
    if (retryUntil === null) return;
    const update = () => {
      const remaining = Math.max(0, Math.ceil((retryUntil - Date.now()) / 1000));
      setRetrySeconds(remaining);
      if (remaining === 0) setRetryUntil(null);
    };
    update();
    if (retryUntil <= Date.now()) return;
    const timer = setTimeout(update, 1000);
    return () => clearTimeout(timer);
  }, [retryUntil, retrySeconds]);

  useEffect(() => () => {
    createController.current?.abort();
    downloadController.current?.abort();
  }, []);

  const selection = (): ReportPeriodSelection => {
    if (periodKind === "month") return { periodKind, month };
    if (periodKind === "quarter") return { periodKind, year, quarter };
    if (periodKind === "year") return { periodKind, year };
    return { periodKind, periodStart, periodEnd };
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFieldErrors({});
    setCreateError(null);
    setCreateSuccess(null);
    const period = buildReportPeriodPayload(selection());
    if (!period.ok) {
      setFieldErrors(period.fieldErrors);
      return;
    }
    if (!portfolioId) {
      setCreateError("Chọn danh mục trước khi tạo báo cáo.");
      return;
    }
    if (!csrfToken) {
      setCreateError("Phiên chưa sẵn sàng mã bảo vệ. Tải lại trang rồi thử lại.");
      return;
    }

    const controller = new AbortController();
    createController.current?.abort();
    createController.current = controller;
    setCreating(true);
    const input: ReportCreateInput = { ...period.value, format, include_ai_summary: includeAiSummary };
    try {
      const job = await createReport(portfolioId, input, csrfToken, controller.signal);
      if (controller.signal.aborted || job.portfolio_id !== portfolioId) return;
      setJobs((current) => [job, ...current.filter((item) => item.id !== job.id)]);
      setCreateSuccess("Yêu cầu báo cáo đã được tiếp nhận.");
      setPollGeneration((value) => value + 1);
    } catch (error: unknown) {
      if (controller.signal.aborted) return;
      setFieldErrors(fieldErrorsFrom(error));
      setCreateError(reportErrorMessage(error));
      if (error instanceof ApiError && error.status === 429 && error.code === "rate_limited") {
        const seconds = Math.max(1, error.retryAfterSeconds ?? 600);
        setRetryUntil(Date.now() + seconds * 1000);
        setRetrySeconds(seconds);
      }
    } finally {
      if (!controller.signal.aborted) setCreating(false);
    }
  }

  async function download(job: ReportJob) {
    if (!portfolioId) return;
    setDownloadError(null);
    setDownloadingId(job.id);
    const controller = new AbortController();
    downloadController.current?.abort();
    downloadController.current = controller;
    try {
      const blob = await downloadReportFile(portfolioId, job.id, controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "bao-cao-" + job.period_start + "-" + job.period_end + "." + job.format;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    } catch (error: unknown) {
      if (!controller.signal.aborted) setDownloadError(reportErrorMessage(error));
    } finally {
      if (!controller.signal.aborted) setDownloadingId(null);
    }
  }

  return (
    <div className="v2-page v2-reports-page">
      <div className="v2-page-heading">
        <div>
          <p className="v2-eyebrow">T36 · Báo cáo định kỳ</p>
          <h1>Báo cáo</h1>
        </div>
        {portfolioName ? <span className="v2-muted">Danh mục: {portfolioName}</span> : null}
      </div>

      {portfolioId === null ? (
        <EmptyState title="Chưa chọn danh mục" body="Chọn danh mục trước khi tạo báo cáo." />
      ) : (
        <>
          <form className="v2-card v2-report-form" onSubmit={(event) => { void submit(event); }} noValidate>
            <h2>Tạo báo cáo</h2>
            <label className="v2-field">
              <span>Kỳ báo cáo</span>
              <select className="v2-input" value={periodKind} onChange={(event) => {
                setPeriodKind(event.currentTarget.value as ReportPeriodKind);
                setFieldErrors({});
              }}>
                <option value="month">Tháng</option>
                <option value="quarter">Quý</option>
                <option value="year">Năm</option>
                <option value="custom">Tùy chọn</option>
              </select>
            </label>

            {periodKind === "month" ? (
              <label className="v2-field">
                <span>Tháng</span>
                <input className="v2-input" type="month" value={month} aria-invalid={Boolean(fieldErrors.period_start)}
                  aria-describedby={fieldErrors.period_start ? "report-period-start-error" : undefined}
                  onChange={(event) => { setMonth(event.currentTarget.value); setFieldErrors({}); }} />
                {fieldErrors.period_start ? <small id="report-period-start-error" className="v2-field-error">{fieldErrors.period_start}</small> : null}
              </label>
            ) : null}

            {periodKind === "quarter" ? (
              <div className="v2-report-period-row">
                <label className="v2-field">
                  <span>Quý</span>
                  <select className="v2-input" value={quarter} onChange={(event) => setQuarter(event.currentTarget.value)}>
                    <option value="1">Quý I</option><option value="2">Quý II</option>
                    <option value="3">Quý III</option><option value="4">Quý IV</option>
                  </select>
                </label>
                <label className="v2-field">
                  <span>Năm</span>
                  <input className="v2-input" type="number" min="1" max="9999" value={year} aria-invalid={Boolean(fieldErrors.period_start)}
                    onChange={(event) => setYear(event.currentTarget.value)} />
                  {fieldErrors.period_start ? <small className="v2-field-error">{fieldErrors.period_start}</small> : null}
                </label>
              </div>
            ) : null}

            {periodKind === "year" ? (
              <label className="v2-field">
                <span>Năm</span>
                <input className="v2-input" type="number" min="1" max="9999" value={year} aria-invalid={Boolean(fieldErrors.period_start)}
                  onChange={(event) => setYear(event.currentTarget.value)} />
                {fieldErrors.period_start ? <small className="v2-field-error">{fieldErrors.period_start}</small> : null}
              </label>
            ) : null}

            {periodKind === "custom" ? (
              <div className="v2-report-period-row">
                <label className="v2-field">
                  <span>Ngày bắt đầu</span>
                  <input className="v2-input" type="date" value={periodStart} aria-invalid={Boolean(fieldErrors.period_start)}
                    aria-describedby={fieldErrors.period_start ? "report-period-start-error" : undefined}
                    onChange={(event) => { setPeriodStart(event.currentTarget.value); setFieldErrors((current) => ({ ...current, period_start: "" })); }} />
                  {fieldErrors.period_start ? <small id="report-period-start-error" className="v2-field-error">{fieldErrors.period_start}</small> : null}
                </label>
                <label className="v2-field">
                  <span>Ngày kết thúc</span>
                  <input className="v2-input" type="date" value={periodEnd} aria-invalid={Boolean(fieldErrors.period_end)}
                    aria-describedby={fieldErrors.period_end ? "report-period-end-error" : undefined}
                    onChange={(event) => { setPeriodEnd(event.currentTarget.value); setFieldErrors((current) => ({ ...current, period_end: "" })); }} />
                  {fieldErrors.period_end ? <small id="report-period-end-error" className="v2-field-error">{fieldErrors.period_end}</small> : null}
                </label>
              </div>
            ) : null}

            <label className="v2-field">
              <span>Định dạng</span>
              <select className="v2-input" value={format} onChange={(event) => setFormat(event.currentTarget.value === "xlsx" ? "xlsx" : "pdf")}>
                <option value="pdf">PDF</option>
                <option value="xlsx">XLSX</option>
              </select>
            </label>
            <label className="v2-report-check">
              <input type="checkbox" checked={includeAiSummary} onChange={(event) => setIncludeAiSummary(event.currentTarget.checked)} />
              <span>Kèm tóm tắt AI</span>
            </label>
            <p className="v2-muted">Báo cáo không kèm AI vẫn tạo bình thường khi trợ lý đang tắt.</p>
            {createError ? <p className="v2-field-error" role="alert">{createError}</p> : null}
            {createSuccess ? <p className="v2-notice" role="status">{createSuccess}</p> : null}
            {retrySeconds > 0 ? <p className="v2-field-error" role="status">Có thể tạo lại sau {retrySeconds} giây.</p> : null}
            <button type="submit" className="v2-button" disabled={creating || retrySeconds > 0 || csrfToken === null}>
              {creating ? "Đang gửi…" : retrySeconds > 0 ? "Đang chờ hạn mức" : "Tạo báo cáo"}
            </button>
          </form>

          <section className="v2-card v2-report-list" aria-labelledby="v2-report-list-title">
            <div className="v2-section-head">
              <h2 id="v2-report-list-title">Báo cáo đã tạo</h2>
              <button type="button" className="v2-button v2-button-quiet" onClick={() => setRefresh((value) => value + 1)}>
                Tải lại danh sách
              </button>
            </div>
            {listLoading ? <p role="status">Đang tải danh sách báo cáo…</p> : null}
            {listError ? <p className="v2-field-error" role="alert">{listError}</p> : null}
            {downloadError ? <p className="v2-field-error" role="alert">{downloadError}</p> : null}
            {!listLoading && !listError && jobs.length === 0 ? (
              <EmptyState title="Chưa có báo cáo" body="Báo cáo mới sẽ xuất hiện ở đây." />
            ) : null}
            {jobs.map((job) => (
              <article className="v2-report-job" key={job.id}>
                <div>
                  <h3>{job.period_start} — {job.period_end} · {job.format.toUpperCase()}</h3>
                  <p className="v2-muted">{reportPeriodLabel(job.period_kind)} · danh mục {portfolioName ?? job.portfolio_id}</p>
                </div>
                <p className="v2-report-status" role="status">{STATUS_LABELS[job.status]}</p>
                {job.status === "failed" ? <p className="v2-field-error">{reportFailureMessage(job.failure_reason)}</p> : null}
                {job.status === "done" ? (
                  <div className="v2-report-file">
                    <p>SHA-256: <code>{job.file_sha256 ?? "API chưa cung cấp mã SHA-256."}</code></p>
                    <button type="button" className="v2-button" disabled={downloadingId === job.id} onClick={() => { void download(job); }}>
                      {downloadingId === job.id ? "Đang tải…" : "Tải tệp"}
                    </button>
                  </div>
                ) : null}
              </article>
            ))}
          </section>
        </>
      )}
    </div>
  );
}
