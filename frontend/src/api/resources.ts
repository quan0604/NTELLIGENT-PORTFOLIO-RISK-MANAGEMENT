import { apiRequest, apiRequestWithMetadata } from "./client";
import type {
  AdminAuditLogList,
  AdminUserList,
  AuthSession,
  RegisterResponse,
  Asset,
  BenchmarkAnalytics,
  BenchmarkList,
  FxRateList,
  FxSyncResult,
  Holdings,
  ExchangeList,
  FeeScheduleList,
  ImportBatch,
  ImportBatchList,
  ImportCommitMode,
  ImportCommitResult,
  ImportTemplateList,
  QuoteList,
  ScreenerResult,
  SessionList,
  Portfolio,
  PortfolioInput,
  PaperGroupList,
  PortfolioList,
  PriceStatus,
  PriceSyncRun,
  PriceSyncRunList,
  RegisterInput,
  RiskProfile,
  RiskProfileFields,
  Transaction,
  TransactionInput,
  TransactionList,
  User,
  Watchlist,
  WatchlistList,
} from "./types";

export function registerUser(input: RegisterInput): Promise<RegisterResponse> {
  return apiRequest("/auth/register", { method: "POST", body: input });
}

export function verifyEmail(token: string): Promise<{ verified: boolean }> {
  return apiRequest("/auth/verify-email", { method: "POST", body: { token } });
}

export function resendVerification(email: string): Promise<{ message: string }> {
  return apiRequest("/auth/resend-verification", { method: "POST", body: { email } });
}

export function requestPasswordReset(email: string): Promise<{ message: string }> {
  return apiRequest("/auth/forgot-password", { method: "POST", body: { email } });
}

export function resetPassword(token: string, newPassword: string): Promise<{ reset: boolean }> {
  return apiRequest("/auth/reset-password", { method: "POST", body: { token, new_password: newPassword } });
}

export function changePassword(
  currentPassword: string,
  newPassword: string,
  csrfToken: string,
): Promise<{ changed: boolean; revoked_other_sessions: number }> {
  return apiRequest("/auth/change-password", {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
    csrfToken,
  });
}

export function loginUser(input: Pick<RegisterInput, "email" | "password">): Promise<AuthSession> {
  return apiRequest("/auth/login", { method: "POST", body: input });
}

export function getCurrentSession(signal?: AbortSignal): Promise<AuthSession> {
  return apiRequest("/auth/me", { signal });
}

export function logoutUser(csrfToken: string): Promise<void> {
  return apiRequest("/auth/logout", { method: "POST", csrfToken });
}

export function getRiskProfile(signal?: AbortSignal): Promise<RiskProfile> {
  return apiRequest("/profile/risk", { signal });
}

export function saveRiskProfile(
  input: RiskProfileFields,
  csrfToken: string,
): Promise<RiskProfile> {
  return apiRequest("/profile/risk", { method: "PUT", body: input, csrfToken });
}

export function getPortfolios(signal?: AbortSignal): Promise<PortfolioList> {
  return apiRequest("/portfolios", { signal });
}

export function getPortfolio(id: string, signal?: AbortSignal): Promise<Portfolio> {
  return apiRequest(`/portfolios/${encodeURIComponent(id)}`, { signal });
}

/** Các nhóm giấy mà người dùng là chủ hoặc thành viên (GET /paper-groups). */
export function getPaperGroups(signal?: AbortSignal): Promise<PaperGroupList> {
  return apiRequest("/paper-groups", { signal });
}

export function createPortfolio(input: PortfolioInput, csrfToken: string): Promise<Portfolio> {
  return apiRequest("/portfolios", { method: "POST", body: input, csrfToken });
}

export function updatePortfolio(
  id: string,
  input: PortfolioInput,
  csrfToken: string,
): Promise<Portfolio> {
  return apiRequest(`/portfolios/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: input,
    csrfToken,
  });
}

function queryString(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export function getAdminUsers(
  params: { limit: number; offset: number; q?: string; role?: string; is_active?: string },
  signal?: AbortSignal,
): Promise<AdminUserList> {
  return apiRequest(`/admin/users${queryString(params)}`, { signal });
}

export function getAdminAuditLogs(
  params: {
    limit: number;
    offset: number;
    action?: string;
    actor_user_id?: string;
    entity_type?: string;
    occurred_from?: string;
    occurred_to?: string;
  },
  signal?: AbortSignal,
): Promise<AdminAuditLogList> {
  return apiRequest(`/admin/audit-logs${queryString(params)}`, { signal });
}

export function getPriceStatus(signal?: AbortSignal): Promise<PriceStatus> {
  return apiRequest("/prices/status", { signal });
}

export function getAdminPriceSyncRuns(limit: number, signal?: AbortSignal): Promise<PriceSyncRunList> {
  return apiRequest(`/admin/price-sync-runs${queryString({ limit })}`, { signal });
}

export function startPriceSync(csrfToken: string): Promise<PriceSyncRun> {
  return apiRequest("/admin/price-sync", { method: "POST", body: {}, csrfToken });
}

export function getFxRates(signal?: AbortSignal): Promise<FxRateList> {
  return apiRequest("/fx-rates", { signal });
}

export function getExchanges(signal?: AbortSignal): Promise<ExchangeList> {
  return apiRequest("/exchanges", { signal });
}

export function getExchangeSessions(
  mic: string,
  range: { from?: string; to?: string } = {},
  signal?: AbortSignal,
): Promise<SessionList> {
  return apiRequest(
    `/exchanges/${encodeURIComponent(mic)}/sessions${queryString(range)}`,
    { signal },
  );
}

export function getFeeSchedules(exchange?: string, signal?: AbortSignal): Promise<FeeScheduleList> {
  return apiRequest(`/fee-schedules${queryString({ exchange })}`, { signal });
}

export function getFxRateRange(
  params: { base?: string; quote?: string; from?: string; to?: string } = {},
  signal?: AbortSignal,
): Promise<FxRateList> {
  return apiRequest(`/fx-rates${queryString(params)}`, { signal });
}

export function syncFxRates(csrfToken: string): Promise<FxSyncResult> {
  return apiRequest("/admin/fx-sync", { method: "POST", csrfToken });
}

export function getAssets(query = "", signal?: AbortSignal): Promise<{ items: Asset[] }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  const suffix = params.size > 0 ? `?${params.toString()}` : "";
  return apiRequest(`/assets${suffix}`, { signal });
}

export function createTransaction(
  portfolioId: string,
  input: TransactionInput,
  csrfToken: string,
  idempotencyKey: string,
): Promise<{ transaction: Transaction; replayed: boolean }> {
  return apiRequestWithMetadata<Transaction>(`/portfolios/${encodeURIComponent(portfolioId)}/transactions`, {
    method: "POST",
    body: input,
    csrfToken,
    idempotencyKey,
  }).then(({ data, headers }) => ({
    transaction: data,
    replayed: headers.get("Idempotent-Replayed") === "true",
  }));
}

export function getTransactions(
  portfolioId: string,
  options: { limit?: number; offset?: number; signal?: AbortSignal } = {},
): Promise<TransactionList> {
  const params = new URLSearchParams({
    limit: String(options.limit ?? 500),
    offset: String(options.offset ?? 0),
  });
  return apiRequest(
    `/portfolios/${encodeURIComponent(portfolioId)}/transactions?${params.toString()}`,
    { signal: options.signal },
  );
}

export async function getAllTransactions(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<Transaction[]> {
  const limit = 500;
  const firstPage = await getTransactions(portfolioId, { limit, offset: 0, signal });
  const items = [...firstPage.items];

  for (let offset = firstPage.items.length; offset < firstPage.total; offset += limit) {
    const page = await getTransactions(portfolioId, { limit, offset, signal });
    if (page.items.length === 0) break;
    items.push(...page.items);
  }

  return items;
}

export function getHoldings(
  portfolioId: string,
  signal?: AbortSignal,
  asOf?: string,
): Promise<Holdings> {
  const query = asOf ? "?" + new URLSearchParams({ as_of: asOf }) : "";
  return apiRequest(`/portfolios/${encodeURIComponent(portfolioId)}/holdings${query}`, { signal });
}

// ---------------------------------------------------------------- B2 · T30 (nhập, theo dõi, lọc, chỉ số)

export function getImportTemplates(signal?: AbortSignal): Promise<ImportTemplateList> {
  return apiRequest("/import-templates", { signal });
}

export function uploadImport(
  portfolioId: string,
  file: File,
  templateId: string,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<ImportBatch> {
  const form = new FormData();
  form.append("file", file);
  form.append("template_id", templateId);
  return apiRequest(`/portfolios/${encodeURIComponent(portfolioId)}/imports`, {
    method: "POST",
    formData: form,
    csrfToken,
    signal,
  });
}

export function commitImport(
  portfolioId: string,
  batchId: string,
  mode: ImportCommitMode,
  csrfToken: string,
): Promise<ImportCommitResult> {
  return apiRequest(
    `/portfolios/${encodeURIComponent(portfolioId)}/imports/${encodeURIComponent(batchId)}/commit`,
    { method: "POST", body: { mode }, csrfToken },
  );
}

export function getImports(portfolioId: string, signal?: AbortSignal): Promise<ImportBatchList> {
  return apiRequest(`/portfolios/${encodeURIComponent(portfolioId)}/imports`, { signal });
}

export function getBenchmarks(signal?: AbortSignal): Promise<BenchmarkList> {
  return apiRequest("/benchmarks", { signal });
}

export function getBenchmarkAnalytics(
  portfolioId: string,
  options: { code?: string; period?: string; asOf?: string } = {},
  signal?: AbortSignal,
): Promise<BenchmarkAnalytics> {
  const params: Record<string, string | undefined> = {
    code: options.code,
    period: options.period,
    as_of: options.asOf,
  };
  return apiRequest(
    `/portfolios/${encodeURIComponent(portfolioId)}/benchmark${queryString(params)}`,
    { signal },
  );
}

export function getWatchlists(signal?: AbortSignal): Promise<WatchlistList> {
  return apiRequest("/watchlists", { signal });
}

export function createWatchlist(name: string, csrfToken: string): Promise<Watchlist> {
  return apiRequest("/watchlists", { method: "POST", body: { name }, csrfToken });
}

export function updateWatchlist(id: string, name: string, csrfToken: string): Promise<Watchlist> {
  return apiRequest(`/watchlists/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: { name },
    csrfToken,
  });
}

export function deleteWatchlist(id: string, csrfToken: string): Promise<void> {
  return apiRequest(`/watchlists/${encodeURIComponent(id)}`, { method: "DELETE", csrfToken });
}

export function addWatchlistItem(
  watchlistId: string,
  assetId: string,
  csrfToken: string,
): Promise<{ asset_id: string; symbol: string; exchange?: string; added_at?: string }> {
  return apiRequest(`/watchlists/${encodeURIComponent(watchlistId)}/items`, {
    method: "POST",
    body: { asset_id: assetId },
    csrfToken,
  });
}

export function removeWatchlistItem(
  watchlistId: string,
  assetId: string,
  csrfToken: string,
): Promise<void> {
  return apiRequest(
    `/watchlists/${encodeURIComponent(watchlistId)}/items${queryString({ asset_id: assetId })}`,
    { method: "DELETE", csrfToken },
  );
}

export function getWatchlistQuotes(
  watchlistId: string,
  asOf?: string,
  signal?: AbortSignal,
): Promise<QuoteList> {
  return apiRequest(
    `/watchlists/${encodeURIComponent(watchlistId)}/quotes${queryString({ as_of: asOf })}`,
    { signal },
  );
}

export interface ScreenerFilters {
  exchange?: string;
  asset_type?: string;
  sector?: string;
  price_min?: string;
  price_max?: string;
  change_days?: string;
  change_min?: string;
  change_max?: string;
  page?: string;
  page_size?: string;
}

export function getScreener(filters: ScreenerFilters, signal?: AbortSignal): Promise<ScreenerResult> {
  return apiRequest(`/screener${queryString(filters as Record<string, string | undefined>)}`, { signal });
}
