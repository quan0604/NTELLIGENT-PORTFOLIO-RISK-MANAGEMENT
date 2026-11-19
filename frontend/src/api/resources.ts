import { apiRequest } from "./client";
import type {
  AuthSession,
  Portfolio,
  PortfolioInput,
  PortfolioList,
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
