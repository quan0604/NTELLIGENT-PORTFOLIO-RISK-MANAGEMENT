import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  createAssistantSummary,
  getAssistantUsage,
  sendAssistantFeedback,
  type AssistantFact,
  type AssistantFeedback,
  type AssistantSummary,
  type AssistantStatement,
  type AssistantUsage,
} from "../../api/assistant";
import type { PeriodChoice } from "../../features/dashboard/dashboard-data";
import { EmptyState } from "../components/States";
import { assistantErrorMessage, assistantTabForKey, evidenceForStatement, type AssistantTab } from "./assistant-model";
import { NewsTab } from "./NewsTab";
import "./assistant.css";

export interface AssistantCardProps {
  portfolioId: string;
  period: PeriodChoice;
  asOf: string;
  csrfToken: string | null;
}

export function AssistantSummaryBody({ summary }: { summary: AssistantSummary }) {
  const statements: AssistantStatement[] = summary.guard_status === "failed"
    ? []
    : (summary.output.statements ?? []);
  const facts: AssistantFact[] = summary.output.facts ?? [];
  return (
    <div className="v2-assistant-summary">
      {summary.guard_status === "failed" ? (
        <p className="v2-notice v2-notice-warn">Không thể xác minh bản tóm tắt theo quy tắc an toàn.</p>
      ) : (
        <>
          <h3>{summary.output.headline}</h3>
          {summary.guard_status === "filtered" ? (
            <p className="v2-notice v2-notice-warn">Đã lọc một số nội dung theo quy tắc an toàn.</p>
          ) : null}
          {statements.length === 0 ? <p className="v2-muted">Không có câu tóm tắt được giữ lại.</p> : null}
          {statements.map((statement, index) => (
            <details className="v2-assistant-statement" key={index}>
              <summary>{statement.text}</summary>
              <div className="v2-assistant-evidence">
                {evidenceForStatement(statement, facts).length === 0 ? (
                  <p className="v2-muted">Câu này không dẫn dữ kiện.</p>
                ) : null}
                {evidenceForStatement(statement, facts).map(({ id, fact }) => fact === null ? (
                  <p className="v2-field-error" key={id}>Không tìm thấy dữ kiện: {id}</p>
                ) : (
                  <dl className="v2-kv" key={id}>
                    <div><dt>Dữ kiện</dt><dd>{fact.label ?? fact.name ?? fact.id}</dd></div>
                    <div><dt>Giá trị</dt><dd>{fact.value === null ? "Chưa có giá trị" : String(fact.value)}{fact.unit ? " " + fact.unit : ""}</dd></div>
                    {fact.source ? <div><dt>Nguồn</dt><dd>{fact.source}</dd></div> : null}
                    <div><dt>Ngày chốt</dt><dd>{fact.as_of ?? fact.date ?? summary.as_of}</dd></div>
                  </dl>
                ))}
              </div>
            </details>
          ))}
          {summary.output.data_gaps?.length ? (
            <section aria-label="Dữ liệu còn thiếu">
              <h3>Dữ liệu còn thiếu</h3>
              <ul className="v2-list">{summary.output.data_gaps.map((gap, index) => <li key={index}>{gap.text}</li>)}</ul>
            </section>
          ) : null}
          {summary.is_simulated ? <p className="v2-muted">Dữ liệu mô phỏng</p> : null}
        </>
      )}
      <p className="v2-assistant-disclaimer">{AI_DISCLAIMER}</p>
    </div>
  );
}

const AI_DISCLAIMER =
  "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.";

export function AssistantCard({ portfolioId, period, asOf, csrfToken }: AssistantCardProps) {
  const [activeTab, setActiveTab] = useState<AssistantTab>("summary");
  const summaryTabRef = useRef<HTMLButtonElement>(null);
  const newsTabRef = useRef<HTMLButtonElement>(null);
  const [summary, setSummary] = useState<AssistantSummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [usage, setUsage] = useState<AssistantUsage | null>(null);
  const [usageError, setUsageError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<AssistantFeedback["rating"] | null>(null);
  const [feedbackBusy, setFeedbackBusy] = useState(false);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const controllers = useRef(new Set<AbortController>());
  const summaryController = useRef<AbortController | null>(null);
  const feedbackController = useRef<AbortController | null>(null);
  const currentSummaryId = useRef<string | null>(null);
  const usageRequest = useRef(0);

  function controller(): AbortController {
    const next = new AbortController();
    controllers.current.add(next);
    return next;
  }

  async function refreshUsage() {
    const request = ++usageRequest.current;
    const active = controller();
    try {
      const result = await getAssistantUsage(active.signal);
      if (!active.signal.aborted && request === usageRequest.current) {
        setUsage(result);
        setUsageError(null);
      }
    } catch (error: unknown) {
      if (!active.signal.aborted && request === usageRequest.current) setUsageError(assistantErrorMessage(error));
    } finally {
      controllers.current.delete(active);
    }
  }

  useEffect(() => {
    void refreshUsage();
    return () => {
      usageRequest.current += 1;
      for (const active of controllers.current) active.abort();
      controllers.current.clear();
    };
  }, []);

  useEffect(() => {
    summaryController.current?.abort();
    feedbackController.current?.abort();
    currentSummaryId.current = null;
    setSummary(null);
    setSummaryError(null);
    setSummaryLoading(false);
    setFeedback(null);
    setFeedbackBusy(false);
    setFeedbackMessage(null);
  }, [portfolioId, period, asOf]);

  async function generateSummary(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSummaryError(null);
    setFeedbackMessage(null);
    if (!csrfToken) {
      setSummaryError("Phiên chưa sẵn sàng mã bảo vệ. Tải lại trang rồi thử lại.");
      return;
    }
    const active = controller();
    summaryController.current?.abort();
    summaryController.current = active;
    setSummaryLoading(true);
    try {
      const result = await createAssistantSummary(portfolioId, { period, as_of: asOf }, csrfToken, active.signal);
      if (active.signal.aborted || result.portfolio_id !== portfolioId) return;
      currentSummaryId.current = result.id;
      setSummary(result);
      setFeedback(null);
      setFeedbackMessage(null);
      await refreshUsage();
    } catch (error: unknown) {
      if (!active.signal.aborted) setSummaryError(assistantErrorMessage(error));
    } finally {
      controllers.current.delete(active);
      if (summaryController.current === active) summaryController.current = null;
      if (!active.signal.aborted) setSummaryLoading(false);
    }
  }

  async function submitFeedback(rating: "up" | "down") {
    if (!summary || !csrfToken) return;
    const summaryId = summary.id;
    const active = controller();
    feedbackController.current?.abort();
    feedbackController.current = active;
    setFeedbackBusy(true);
    setFeedbackMessage(null);
    try {
      await sendAssistantFeedback({ summary_id: summaryId, rating }, csrfToken, active.signal);
      if (!active.signal.aborted && summaryId === currentSummaryId.current) {
        setFeedback(rating);
        setFeedbackMessage("Đã ghi nhận phản hồi.");
      }
    } catch (error: unknown) {
      if (!active.signal.aborted) setFeedbackMessage(assistantErrorMessage(error));
    } finally {
      controllers.current.delete(active);
      if (feedbackController.current === active) feedbackController.current = null;
      if (!active.signal.aborted) setFeedbackBusy(false);
    }
  }

  function moveTab(event: KeyboardEvent<HTMLButtonElement>) {
    const nextTab = assistantTabForKey(activeTab, event.key);
    if (!nextTab) return;
    event.preventDefault();
    setActiveTab(nextTab);
    (nextTab === "summary" ? summaryTabRef.current : newsTabRef.current)?.focus();
  }

  return (
    <section className="v2-card v2-assistant-card" aria-labelledby="v2-assistant-title">
      <div className="v2-section-head">
        <div><p className="v2-eyebrow">Mô tả số liệu danh mục</p><h2 id="v2-assistant-title">Tóm tắt AI</h2></div>
        <p className="v2-muted">{asOf ? `Ngày chốt ${asOf}` : "Chưa chọn ngày chốt"} · Kỳ {period}</p>
      </div>
      <div role="tablist" aria-label="Nội dung trợ lý AI" className="v2-assistant-tabs">
        <button ref={summaryTabRef} id="v2-assistant-summary-tab" type="button" role="tab" tabIndex={activeTab === "summary" ? 0 : -1}
          aria-selected={activeTab === "summary"} aria-controls="v2-assistant-summary-panel" onKeyDown={moveTab}
          onClick={() => setActiveTab("summary")}>Tóm tắt</button>
        <button ref={newsTabRef} id="v2-assistant-news-tab" type="button" role="tab" tabIndex={activeTab === "news" ? 0 : -1}
          aria-selected={activeTab === "news"} aria-controls="v2-assistant-news-panel" onKeyDown={moveTab}
          onClick={() => setActiveTab("news")}>Tin tức</button>
      </div>

        <div id="v2-assistant-summary-panel" role="tabpanel" aria-labelledby="v2-assistant-summary-tab" tabIndex={0}
          hidden={activeTab !== "summary"} className="v2-assistant-panel">
          <p role="status">
            {usage ? "Lượt còn lại: " + usage.remaining + "/" + usage.limit + " hôm nay." : "Đang tải hạn mức AI…"}
          </p>
          {usageError ? <p className="v2-muted">{usageError}</p> : null}
          {!summary ? <p className="v2-muted">{asOf ? "Tạo tóm tắt mô tả từ dữ liệu của danh mục đang chọn." : "Chọn ngày chốt ở trên để tạo tóm tắt."}</p> : <AssistantSummaryBody summary={summary} />}
          {summaryError ? <p role="alert" className="v2-field-error">{summaryError}</p> : null}
          <form onSubmit={(event) => { void generateSummary(event); }}>
            <button type="submit" className="v2-button" disabled={summaryLoading || csrfToken === null || !asOf}>
              {summaryLoading ? "Đang tạo tóm tắt…" : "Tạo tóm tắt"}
            </button>
          </form>
          {summary ? (
            <div className="v2-assistant-feedback" aria-label="Phản hồi tóm tắt">
              <span>Phản hồi</span>
              <button type="button" aria-label="Hữu ích" aria-pressed={feedback === "up"} disabled={feedbackBusy || csrfToken === null}
                onClick={() => { void submitFeedback("up"); }}>👍</button>
              <button type="button" aria-label="Chưa hữu ích" aria-pressed={feedback === "down"} disabled={feedbackBusy || csrfToken === null}
                onClick={() => { void submitFeedback("down"); }}>👎</button>
              {feedbackMessage ? <span role="status">{feedbackMessage}</span> : null}
            </div>
          ) : null}
        </div>
        <div id="v2-assistant-news-panel" role="tabpanel" aria-labelledby="v2-assistant-news-tab" tabIndex={0}
          hidden={activeTab !== "news"} className="v2-assistant-panel">
          {activeTab === "news" && !asOf ? <p role="status">Chọn ngày chốt ở trên để xem tin tức.</p> : null}
          <NewsTab portfolioId={portfolioId} asOf={asOf} enabled={activeTab === "news" && Boolean(asOf)} />
          <p className="v2-assistant-disclaimer">{AI_DISCLAIMER}</p>
        </div>
    </section>
  );
}
