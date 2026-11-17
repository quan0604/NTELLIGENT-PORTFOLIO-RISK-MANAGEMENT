export interface User {
  id: string;
  email: string;
  display_name: string;
  role: "user" | "admin";
}

export interface AuthSession {
  user: User;
  csrf_token: string;
  session_expires_at: string;
}

export interface RegisterInput {
  email: string;
  password: string;
  display_name?: string;
}

export interface RiskProfileFields {
  goal: "capital_preservation" | "income" | "balanced_growth" | "growth";
  horizon_years: number;
  volatility_tolerance: "low" | "medium" | "high";
  loss_tolerance_pct: string;
  liquidity_need: "low" | "medium" | "high";
  investment_style: "passive" | "mixed" | "active";
}

export interface RiskProfile extends RiskProfileFields {
  risk_category: "conservative" | "balanced" | "aggressive";
  updated_at: string;
}

export interface PortfolioInput {
  name: string;
  description?: string | null;
}

export interface Portfolio {
  id: string;
  name: string;
  description: string | null;
  base_currency: "USD";
  transaction_count: number;
  created_at: string;
  updated_at: string;
}

export interface PortfolioList {
  items: Portfolio[];
}
