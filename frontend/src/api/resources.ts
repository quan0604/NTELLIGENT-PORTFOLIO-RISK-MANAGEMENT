import { apiRequest } from "./client";
import type {
  AdminAuditLogList,
  AdminUserList,
  AuthSession,
  Portfolio,
  PortfolioInput,
  PortfolioList,
  PriceStatus,
  PriceSyncRunList,
  RegisterInput,
  RiskProfile,
  RiskProfileFields,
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
