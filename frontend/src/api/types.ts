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

export type Currency = "USD" | "VND";

export interface CashBalance {
  currency: Currency;
  amount: string;
  amount_base: string | null;
}

export interface PortfolioInput {
  name: string;
  description?: string | null;
  base_currency?: Currency;
}

export interface Portfolio {
  id: string;
  name: string;
  description: string | null;
  base_currency: Currency;
  transaction_count: number;
  created_at: string;
  updated_at: string;
}

export interface PortfolioList {
  items: Portfolio[];
}

// ---------------------------------------------------------------- quản trị (T14)

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  role: "user" | "admin";
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  locked_until: string | null;
}

export interface AdminUserList {
  total: number;
  limit: number;
  offset: number;
  items: AdminUser[];
}

export interface AdminAuditLog {
  id: number;
  occurred_at: string;
  actor_user_id: string | null;
  actor_email: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  request_id: string | null;
}

export interface AdminAuditLogList {
  total: number;
  limit: number;
  offset: number;
  items: AdminAuditLog[];
}

export interface PriceStatus {
  latest_session_date: string | null;
  expected_session_date: string;
  is_stale: boolean;
  price_source: string | null;
  last_sync: { status: string; finished_at: string | null } | null;
}

export interface PriceSyncRun {
  id: string;
  trigger: string;
  source: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  requested_start: string | null;
  requested_end: string | null;
  symbols_requested: number;
  records_upserted: number;
  records_rejected: number;
  missing: { symbol?: string; date?: string }[];
  last_error: string | null;
}

export interface PriceSyncRunList {
  items: PriceSyncRun[];
}

export interface FxRate {
  base: string;
  quote: string;
  rate_date: string;
  rate: string;
  source: string;
  is_simulated: boolean;
}

export interface FxRateList {
  items: FxRate[];
}

export interface FxSyncResult {
  run_id: string;
  status: "success" | "partial" | "failed";
  as_of: string;
  inserted: number;
  updated: number;
  unchanged: number;
  rejected: number;
}

export interface Asset {
  /** Có khi API v2 trả định danh tài sản; cần cho TransactionCreateV2. */
  id?: string;
  symbol: string;
  name: string;
  asset_type: string;
  sector: string | null;
  currency: Currency;
  exchange: string;
  lot_size?: number;
  board?: string | null;
}

export interface Exchange {
  mic: string;
  name: string;
  country: string;
  timezone: string;
  currency: Currency;
  calendar_id: string;
  price_unit?: string;
  default_lot_size?: number;
  is_simulated?: boolean;
  board?: string | null;
}

export interface ExchangeList {
  items: Exchange[];
}

export interface ExchangeSession {
  session_date: string;
  is_half_day: boolean;
}

export interface SessionList {
  calendar_id?: string;
  items: ExchangeSession[];
}

export interface FeeSchedule {
  id: string;
  exchange_mic: string;
  broker_code: string;
  buy_fee_rate: string;
  sell_fee_rate: string;
  min_fee: string;
  sell_tax_rate: string;
  effective_from: string;
  is_simulated?: boolean;
}

export interface FeeScheduleList {
  items: FeeSchedule[];
}

export interface MissingFx {
  base: string;
  quote: string;
  date: string;
}

export type TransactionType =
  | "deposit"
  | "withdrawal"
  | "buy"
  | "sell"
  | "fee"
  | "dividend"
  | "stock_dividend"
  | "fx_exchange";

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

/** Hợp đồng v2: giao dịch tài sản dùng asset_id, có thêm stock_dividend và fx_exchange. */
export type TransactionCreateV2 =
  | {
      type: "deposit" | "withdrawal" | "fee";
      trade_date: string;
      amount: string;
      currency?: Currency;
      note?: string;
    }
  | {
      type: "dividend";
      trade_date: string;
      amount: string;
      currency?: Currency;
      note?: string;
    }
  | {
      type: "buy" | "sell";
      trade_date: string;
      asset_id: string;
      quantity: string;
      price: string;
      currency?: Currency;
      fee?: string;
      tax?: string;
      note?: string;
    }
  | {
      type: "stock_dividend";
      trade_date: string;
      asset_id: string;
      quantity: string;
      currency?: Currency;
      note?: string;
    }
  | {
      type: "fx_exchange";
      trade_date: string;
      fx_from: Currency;
      fx_to: Currency;
      amount: string;
      fx_rate: string;
      fee?: string;
      note?: string;
    };

export type TransactionInput = TransactionCreate | TransactionCreateV2;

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
  currency?: Currency;
  tax?: string;
  fx_rate?: string | null;
  source?: "manual" | "import" | "paper";
  import_batch_id?: string | null;
  asset_id?: string | null;
  exchange_mic?: string | null;
  fx_from?: Currency | null;
  fx_to?: Currency | null;
  fx_to_amount?: string | null;
}

export interface TransactionList {
  total: number;
  limit: number;
  offset: number;
  items: Transaction[];
}

export interface Position {
  symbol: string;
  exchange?: string;
  currency?: Currency;
  quantity: string;
  average_cost: string;
  cost_basis: string;
  realized_pnl: string;
  fx_rate?: string | null;
  market_value_base?: string | null;
  unrealized_price_gain_base?: string | null;
  unrealized_fx_gain_base?: string | null;
  settlement_date?: string | null;
}

export interface Holdings {
  portfolio_id: string;
  currency: Currency;
  base_currency?: Currency;
  cash_total_base?: string | null;
  cash_by_currency?: CashBalance[];
  missing_fx?: MissingFx[];
  data_status?: "ok" | "missing_prices" | "missing_fx" | "no_data";
  missing_prices?: { symbol: string; date: string; exchange?: string; reason?: string }[];
  as_of: string;
  cash: string;
  realized_pnl: string;
  positions: Position[];
}
