import { apiRequest, apiRequestWithMetadata } from "./client";
import type {
  AuthSession,
  Asset,
  Holdings,
  Portfolio,
  PortfolioInput,
  PortfolioList,
  RegisterInput,
  RiskProfile,
  RiskProfileFields,
  Transaction,
  TransactionCreate,
  TransactionList,
  User,
} from "./types";

export function registerUser(input: RegisterInput): Promise<{ user: User }> {
  return apiRequest("/auth/register", { method: "POST", body: input });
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

export function getAssets(query = "", signal?: AbortSignal): Promise<{ items: Asset[] }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  const suffix = params.size > 0 ? `?${params.toString()}` : "";
  return apiRequest(`/assets${suffix}`, { signal });
}

export function createTransaction(
  portfolioId: string,
  input: TransactionCreate,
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
): Promise<Holdings> {
  return apiRequest(`/portfolios/${encodeURIComponent(portfolioId)}/holdings`, { signal });
}
