import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { downloadReportFile, getReport, getReports, type ReportJob, type ReportPeriodKind } from "../../api/reports";
import type { Portfolio } from "../../api/types";
import { Icon } from "../design/icons";
import { staggerIn } from "../design/motion";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import { ReportDrawer, type ReportDrawerInitial } from "./ReportDrawer";
import { formatIsoToDdMmYyyy } from "./portfolio-model";

const PERIOD_TITLES: Record<ReportPeriodKind, string> = {
  month: "Báo cáo tháng",
  quarter: "Báo cáo quý",
  year: "Báo cáo năm",
  custom: "Báo cáo tùy chọn",
};

export interface ReportsPageProps {
  portfolios: Portfolio[];
  portfoliosLoading: boolean;
  portfoliosError: { message: string; requestId?: string | null } | null;
  selectedPortfolioId: string | null;
  onRetryPortfolios: () => void;
  csrfToken: string | null;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  externalRefreshTick?: number;
}

export function ReportsPage({
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onRetryPortfolios,
  csrfToken,
  onToast,
  externalRefreshTick = 0,
}: ReportsPageProps) {
  const [jobs, setJobs] = useState<ReportJob[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [rebuildInitial, setRebuildInitial] = useState<ReportDrawerInitial | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const rootRef = useRef<HTMLDivElement>(null);
  const activePortfolioRef = useRef<string | null>(selectedPortfolioId);
  const seqRef = useRef(0);

  const activePortfolio = useMemo(
    () => portfolios.find((item) => item.id === selectedPortfolioId) ?? portfolios[0] ?? null,
    [portfolios, selectedPortfolioId],
  );
  const activeId = activePortfolio?.id ?? null;
  activePortfolioRef.current = activeId;

  useEffect(() => {
    if (rootRef.current) staggerIn(rootRef.current);
  }, [jobs, activeId]);

  useEffect(() => {
    setDrawerOpen(false);
    setRebuildInitial(null);
  }, [activeId]);

  useEffect(() => {
    if (!activeId) {
      setJobs(null);
      setError(null);
      setLoading(false);
      return;
    }

    const seq = ++seqRef.current;
    const controller = new AbortController();
    setJobs(null);
    setError(null);
    setLoading(true);

    getReports(activeId, controller.signal)
      .then((res) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setJobs(res.items);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setError({ requestId: err instanceof ApiError ? err.requestId : null });
        setLoading(false);
      });

    return () => controller.abort();
  }, [activeId, reloadTick, externalRefreshTick]);

  const pendingJobIdsKey = useMemo(
    () =>
      (jobs ?? [])
        .filter((j) => j.status === "queued" || j.status === "running")
        .map((j) => j.id)
        .join(","),
    [jobs],
  );

  useEffect(() => {
    if (!activeId || !pendingJobIdsKey) return;
    const ids = pendingJobIdsKey.split(",").filter(Boolean);
    if (ids.length === 0) return;

    const seq = seqRef.current;
    const pollPortfolioId = activeId;
    const controller = new AbortController();
    let timerId: number | null = null;
    let disposed = false;

    const pollOnce = async () => {
      try {
        const updated = await Promise.all(
          ids.map((id) => getReport(pollPortfolioId, id, controller.signal).catch(() => null)),
        );
        if (
          disposed
          || controller.signal.aborted
          || seqRef.current !== seq
          || activePortfolioRef.current !== pollPortfolioId
        ) {
          return;
        }
        const byId = new Map<string, ReportJob>();
        for (const item of updated) {
          if (item) byId.set(item.id, item);
        }
        if (byId.size > 0) {
          setJobs((prev) => (prev ? prev.map((row) => byId.get(row.id) ?? row) : prev));
        }
      } catch {
        // Bỏ qua lỗi mạng tạm thời, không tự đổi job sang failed
      }
      if (!disposed && !controller.signal.aborted && activePortfolioRef.current === pollPortfolioId) {
        timerId = window.setTimeout(() => { void pollOnce(); }, 700);
      }
    };

    timerId = window.setTimeout(() => { void pollOnce(); }, 500);
    return () => {
      disposed = true;
      if (timerId !== null) window.clearTimeout(timerId);
      controller.abort();
    };
  }, [activeId, pendingJobIdsKey]);

  const handleDownload = useCallback(
    async (job: ReportJob) => {
      if (!activeId || job.status !== "done" || downloadingId !== null) return;
      setDownloadingId(job.id);
      try {
        const blob = await downloadReportFile(activeId, job.id);
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `bao-cao-${job.period_start}_${job.period_end}.${job.format}`;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
      } catch (err) {
        onToast("Không tải được tệp báo cáo", messageWithRequestId(err, "Vui lòng thử lại."), "warn");
      } finally {
        setDownloadingId(null);
      }
    },
    [activeId, downloadingId, onToast],
  );

  const openCreate = () => {
    setRebuildInitial(null);
    setDrawerOpen(true);
  };

  const openRebuild = (job: ReportJob) => {
    setRebuildInitial({
      period_kind: job.period_kind,
      period_start: job.period_start,
      period_end: job.period_end,
      format: job.format,
    });
    setDrawerOpen(true);
  };

  if (portfoliosLoading) return <Loading label="Đang tải danh sách báo cáo" />;
  if (portfoliosError) {
    return (
      <ErrorBlock
        title="Không tải được danh sách báo cáo"
        requestId={portfoliosError.requestId}
        onRetry={onRetryPortfolios}
      />
    );
  }
  if (!activeId) {
    return (
      <Empty
        title="Chưa có báo cáo nào"
        body="Tạo báo cáo PDF hoặc XLSX cho một kỳ bất kỳ."
        icon="file"
      />
    );
  }
  if (loading || (!jobs && !error)) {
    return <Loading label="Đang tải danh sách báo cáo" />;
  }
  if (error || !jobs) {
    return (
      <ErrorBlock
        title="Không tải được danh sách báo cáo"
        requestId={error?.requestId}
        onRetry={() => setReloadTick((tick) => tick + 1)}
      />
    );
  }

  return (
    <div ref={rootRef}>
      <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 14 }}>
        <p className="mut" style={{ margin: 0 }}>
          Báo cáo được dựng ở nền; bạn có thể rời trang trong lúc chờ.
        </p>
        <div className="grow" />
        <button type="button" className="btn primary" onClick={openCreate}>
          <Icon name="plus" size={16} />
          Tạo báo cáo
        </button>
      </div>

      {jobs.length === 0 ? (
        <Empty
          title="Chưa có báo cáo nào"
          body="Tạo báo cáo PDF hoặc XLSX cho một kỳ bất kỳ."
          icon="file"
          action={{ label: "Tạo báo cáo", onClick: openCreate }}
        />
      ) : (
        <section className="card">
          <table className="tbl">
            <thead>
              <tr>
                <th>Báo cáo</th>
                <th>Kỳ</th>
                <th>Định dạng</th>
                <th>Trạng thái</th>
                <th className="r" />
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td><b>{PERIOD_TITLES[job.period_kind] ?? "Báo cáo"}</b></td>
                  <td className="num tx2">
                    {formatIsoToDdMmYyyy(job.period_start)} – {formatIsoToDdMmYyyy(job.period_end)}
                  </td>
                  <td>
                    <span className="chip">{job.format.toLocaleUpperCase("en-US")}</span>
                  </td>
                  <td>
                    {job.status === "done" ? (
                      <span className="chip up">Sẵn sàng</span>
                    ) : job.status === "running" || job.status === "queued" ? (
                      <span className="chip">
                        <span className="sk" style={{ width: 10, height: 10, borderRadius: "50%" }} />
                        {job.status === "queued" ? "Đang chờ" : "Đang dựng"}
                      </span>
                    ) : (
                      <span className="chip dn" title={job.failure_reason ?? undefined}>
                        Lỗi dựng
                      </span>
                    )}
                  </td>
                  <td className="r">
                    {job.status === "done" ? (
                      <button
                        type="button"
                        className="btn sm"
                        disabled={downloadingId === job.id}
                        onClick={() => { void handleDownload(job); }}
                      >
                        <Icon name="down" size={14} />
                        Tải về
                      </button>
                    ) : job.status === "failed" ? (
                      <button
                        type="button"
                        className="btn sm"
                        onClick={() => openRebuild(job)}
                      >
                        <Icon name="refresh" size={14} />
                        Dựng lại
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <ReportDrawer
        open={drawerOpen}
        portfolioId={activeId}
        csrfToken={csrfToken}
        initialValues={rebuildInitial}
        onClose={() => setDrawerOpen(false)}
        onCreated={(created, pid) => {
          if (activePortfolioRef.current !== pid) return;
          setJobs((prev) => (prev ? [created, ...prev] : [created]));
          onToast("Đang dựng báo cáo", "Bạn sẽ nhận thông báo khi tải về được.");
        }}
      />
    </div>
  );
}
