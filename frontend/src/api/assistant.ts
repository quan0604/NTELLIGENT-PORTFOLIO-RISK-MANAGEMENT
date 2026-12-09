import { apiRequest } from "./client";

export interface AssistantSettings {
  assistant_enabled: boolean;
  assistant_enabled_at: string | null;
}

export interface AssistantUsage {
  usage_date: string;
  used: number;
  limit: number;
  remaining: number;
}

export interface AssistantStatement {
  text: string;
  fact_ids: string[];
}

export interface AssistantFact {
  id: string;
  label?: string;
  name?: string;
  value: string | number | null;
  unit?: string;
  source?: string;
  as_of?: string;
  date?: string;
}

export interface AssistantSummary {
  id: string;
  portfolio_id: string;
  kind: "portfolio" | "news";
  as_of: string;
  output: {
    headline: string;
    statements: AssistantStatement[];
    facts: AssistantFact[];
    data_gaps: Array<{ text: string }>;
  };
  guard_status: "ok" | "filtered" | "failed";
  cached: boolean;
  disclaimer?: string;
  is_simulated?: boolean;
}

export interface AssistantNewsItem {
  title: string;
  summary: string;
  symbols: string[];
  source: string;
  source_url: string;
  published_at: string;
  is_simulated: boolean;
}

export interface AssistantNews {
  portfolio_id: string;
  as_of: string;
  items: AssistantNewsItem[];
}

export interface AssistantFeedbackInput {
  summary_id: string;
  rating: "up" | "down";
}

export interface AssistantFeedback extends AssistantFeedbackInput {
  accepted: boolean;
}

const portfolioAssistantPath = (portfolioId: string): string =>
  "/portfolios/" + encodeURIComponent(portfolioId) + "/assistant";

export function getAssistantSettings(signal?: AbortSignal): Promise<AssistantSettings> {
  return apiRequest("/profile", { signal });
}

export function updateAssistantSettings(
  assistantEnabled: boolean,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<AssistantSettings> {
  return apiRequest("/profile", {
    method: "PATCH",
    body: { assistant_enabled: assistantEnabled },
    csrfToken,
    signal,
  });
}

export function createAssistantSummary(
  portfolioId: string,
  input: { period: string; as_of: string },
  csrfToken: string,
  signal?: AbortSignal,
): Promise<AssistantSummary> {
  return apiRequest(portfolioAssistantPath(portfolioId) + "/summary", {
    method: "POST",
    body: input,
    csrfToken,
    signal,
  });
}

export function getAssistantNews(
  portfolioId: string,
  asOf: string,
  days = 30,
  signal?: AbortSignal,
): Promise<AssistantNews> {
  const query = new URLSearchParams({ as_of: asOf, days: String(days) });
  return apiRequest(portfolioAssistantPath(portfolioId) + "/news?" + query.toString(), { signal });
}

export function getAssistantUsage(signal?: AbortSignal): Promise<AssistantUsage> {
  return apiRequest("/assistant/usage", { signal });
}

export function sendAssistantFeedback(
  input: AssistantFeedbackInput,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<AssistantFeedback> {
  return apiRequest("/assistant/feedback", {
    method: "POST",
    body: input,
    csrfToken,
    signal,
  });
}
