import { useEffect, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  createReport,
  type ReportCreateInput,
  type ReportFormat,
  type ReportJob,
  type ReportPeriodKind,
} from "../../api/reports";
import { Icon } from "../design/icons";
import { Drawer } from "../shell/Drawer";
import { formatIsoToDdMmYyyy, parseDdMmYyyyToIso } from "./portfolio-model";

export interface ReportDrawerInitial {
  period_kind: ReportPeriodKind;
  period_start: string;
  period_end: string;
  format: ReportFormat;
}

export interface ReportDrawerProps {
  open: boolean;
  portfolioId: string | null;
  csrfToken: string | null;
  initialValues?: ReportDrawerInitial | null;
  onClose: () => void;
  onCreated: (job: ReportJob, portfolioId: string) => void;
}

export function ReportDrawer({
  open,
  portfolioId,
  csrfToken,
  initialValues,
  onClose,
  onCreated,
}: ReportDrawerProps) {
  const [periodKind, setPeriodKind] = useState<ReportPeriodKind>("month");
  const [startText, setStartText] = useState("01/11/2026");
  const [endText, setEndText] = useState("30/11/2026");
  const [format, setFormat] = useState<ReportFormat>("pdf");
  const [includeAiSummary, setIncludeAiSummary] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const firstFieldRef = useRef<HTMLSelectElement>(null);
  const activePortfolioRef = useRef<string | null>(portfolioId);
  const submitSeqRef = useRef(0);

  useEffect(() => {
    activePortfolioRef.current = portfolioId;
    submitSeqRef.current += 1;
    setSubmitting(false);
    setError(null);
  }, [portfolioId]);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialValues) {
      setPeriodKind(initialValues.period_kind);
      setStartText(formatIsoToDdMmYyyy(initialValues.period_start));
      setEndText(formatIsoToDdMmYyyy(initialValues.period_end));
      setFormat(initialValues.format);
      setIncludeAiSummary(false);
    } else {
      setPeriodKind("month");
      setStartText("01/11/2026");
      setEndText("30/11/2026");
      setFormat("pdf");
      setIncludeAiSummary(false);
    }
    const timer = window.setTimeout(() => firstFieldRef.current?.focus(), 60);
    return () => window.clearTimeout(timer);
  }, [open, initialValues]);

  const handleSubmit = async () => {
    if (submitting || !portfolioId || !csrfToken) return;
    setError(null);

    const periodStart = parseDdMmYyyyToIso(startText);
    const periodEnd = parseDdMmYyyyToIso(endText);
    if (!periodStart || !periodEnd) {
      setError("Ngày báo cáo không hợp lệ (dùng dd/mm/yyyy).");
      return;
    }
    if (periodStart > periodEnd) {
      setError("Từ ngày không được lớn hơn đến ngày.");
      return;
    }

    const input: ReportCreateInput = {
      period_kind: periodKind,
      period_start: periodStart,
      period_end: periodEnd,
      format,
      include_ai_summary: includeAiSummary,
    };

    const targetPortfolioId = portfolioId;
    const seq = ++submitSeqRef.current;
    setSubmitting(true);
    try {
      const job = await createReport(targetPortfolioId, input, csrfToken);
      if (activePortfolioRef.current !== targetPortfolioId || submitSeqRef.current !== seq) {
        return;
      }
      onCreated(job, targetPortfolioId);
      onClose();
    } catch (err) {
      if (activePortfolioRef.current !== targetPortfolioId || submitSeqRef.current !== seq) {
        return;
      }
      setError(messageWithRequestId(err, "Không tạo được báo cáo. Vui lòng thử lại."));
    } finally {
      if (submitSeqRef.current === seq) {
        setSubmitting(false);
      }
    }
  };

  return (
    <Drawer
      open={open}
      title="Tạo báo cáo"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn ghost" onClick={onClose}>
            Hủy
          </button>
          <button
            type="button"
            className="btn primary"
            disabled={submitting || !portfolioId}
            onClick={() => { void handleSubmit(); }}
          >
            {submitting ? "Đang tạo..." : "Tạo báo cáo"}
          </button>
        </>
      }
    >
      <div className="field">
        <label htmlFor="r1">Loại báo cáo</label>
        <select
          ref={firstFieldRef}
          className="input"
          id="r1"
          value={periodKind}
          onChange={(e) => setPeriodKind(e.target.value as ReportPeriodKind)}
        >
          <option value="month">Báo cáo tháng</option>
          <option value="quarter">Báo cáo quý</option>
          <option value="year">Báo cáo năm</option>
          <option value="custom">Tùy chọn kỳ</option>
        </select>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <div className="field">
          <label htmlFor="r2">Từ ngày</label>
          <input
            className="input num"
            id="r2"
            value={startText}
            onChange={(e) => setStartText(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="r3">Đến ngày</label>
          <input
            className="input num"
            id="r3"
            value={endText}
            onChange={(e) => setEndText(e.target.value)}
          />
        </div>
      </div>

      <div className="field">
        <label>Định dạng</label>
        <div className="seg" role="group" aria-label="Định dạng">
          <button
            type="button"
            aria-pressed={format === "pdf"}
            onClick={() => setFormat("pdf")}
          >
            PDF
          </button>
          <button
            type="button"
            aria-pressed={format === "xlsx"}
            onClick={() => setFormat("xlsx")}
          >
            XLSX
          </button>
        </div>
      </div>

      <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
        <input
          type="checkbox"
          checked={includeAiSummary}
          onChange={(e) => setIncludeAiSummary(e.target.checked)}
          style={{ accentColor: "var(--acc)" }}
        />
        Kèm tóm tắt AI
      </label>

      {error ? (
        <p className="err-text" role="alert" style={{ margin: 0 }}>
          <Icon name="alert" size={14} /> {error}
        </p>
      ) : null}
    </Drawer>
  );
}
