import { apiDownloadBlob, apiRequest } from "./client";

export type ReportFormat = "pdf" | "xlsx";
export type ReportJobStatus = "queued" | "running" | "done" | "failed";
export type ReportPeriodKind = "month" | "quarter" | "year" | "custom";

export interface ReportCreateInput {
  period_kind: ReportPeriodKind;
  period_start: string;
  period_end: string;
  format: ReportFormat;
  include_ai_summary: boolean;
}

export interface ReportJob {
  id: string;
  portfolio_id: string;
  period_kind: ReportPeriodKind;
  period_start: string;
  period_end: string;
  format: ReportFormat;
  status: ReportJobStatus;
  file_sha256: string | null;
  created_at: string;
  file_size?: number | null;
  failure_reason?: string | null;
}

export interface ReportJobList {
  items: ReportJob[];
}

const portfolioReportsPath = (portfolioId: string): string =>
  "/portfolios/" + encodeURIComponent(portfolioId) + "/reports";

export function createReport(
  portfolioId: string,
  input: ReportCreateInput,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<ReportJob> {
  return apiRequest(portfolioReportsPath(portfolioId), {
    method: "POST",
    body: input,
    csrfToken,
    signal,
  });
}

export function getReports(portfolioId: string, signal?: AbortSignal): Promise<ReportJobList> {
  return apiRequest(portfolioReportsPath(portfolioId), { signal });
}

export function getReport(portfolioId: string, jobId: string, signal?: AbortSignal): Promise<ReportJob> {
  return apiRequest(
    portfolioReportsPath(portfolioId) + "/" + encodeURIComponent(jobId),
    { signal },
  );
}

export function downloadReportFile(portfolioId: string, jobId: string, signal?: AbortSignal): Promise<Blob> {
  return apiDownloadBlob(
    portfolioReportsPath(portfolioId) + "/" + encodeURIComponent(jobId) + "/file",
    signal,
  );
}
