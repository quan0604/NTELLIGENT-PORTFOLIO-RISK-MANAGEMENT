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

export interface Asset {
  symbol: string;
  name: string;
  asset_type: string;
  sector: string | null;
  currency: "USD";
  exchange: string;
}

export type TransactionType =
  | "deposit"
  | "withdrawal"
  | "buy"
  | "sell"
  | "fee"
  | "dividend";

export type TransactionCreate =
  | {
      type: "deposit" | "withdrawal" | "fee";
      trade_date: string;
      amount: string;
      note?: string;
    }
  | {
      type: "dividend";
      trade_date: string;
      amount: string;
      symbol?: string;
      note?: string;
    }
  | {
      type: "buy" | "sell";
      trade_date: string;
      symbol: string;
      quantity: string;
      price: string;
      fee?: string;
      note?: string;
    };

export interface Transaction {
  id: string;
  sequence: number;
  trade_date: string;
  type: TransactionType;
  symbol: string | null;
  quantity: string | null;
  price: string | null;
  amount: string | null;
  fee: string;
  note: string | null;
  created_at: string;
}

export interface TransactionList {
  total: number;
  limit: number;
  offset: number;
  items: Transaction[];
}

export interface Position {
  symbol: string;
  quantity: string;
  average_cost: string;
  cost_basis: string;
  realized_pnl: string;
}

export interface Holdings {
  portfolio_id: string;
  currency: "USD";
  as_of: string;
  cash: string;
  realized_pnl: string;
  positions: Position[];
}
