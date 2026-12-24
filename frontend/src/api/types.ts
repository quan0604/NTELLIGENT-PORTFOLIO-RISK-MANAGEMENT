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
  email_verified?: boolean;
}

export interface RegisterResponse {
  user: User;
  verification_required?: boolean;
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

/** Nhóm giao dịch giấy. `join_code` chỉ có với chủ nhóm; thành viên nhận null. */
export interface PaperGroup {
  id: string;
  name: string;
  join_code: string | null;
  portfolio_id: string;
  start_cash: string;
  currency: string;
  start_date: string;
  end_date: string;
}

export interface PaperGroupList {
  items: PaperGroup[];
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

// ---------------------------------------------------------------- nhập sao kê (T30 · B2)

export interface ImportTemplate {
  id: string;
  code: string;
  name: string;
  file_kind: "csv" | "xlsx";
  column_map: Record<string, unknown>;
  date_format?: string;
  decimal_sep?: string;
  owner_user_id: string | null;
}

export interface ImportTemplateList {
  items: ImportTemplate[];
}

/** Lỗi của MỘT dòng trong tệp nhập (nằm trong phản hồi 202/200, không phải lỗi HTTP). */
export interface ImportRowError {
  row: number;
  external_id?: string;
  field?: string;
  code: string;
  message?: string;
}

export type ImportBatchStatus = "preview" | "committed" | "failed";

/** Lô nhập. `id` của lô chính là `batch_id` khi xác nhận ghi. */
export interface ImportBatch {
  id: string;
  portfolio_id: string;
  status: ImportBatchStatus;
  rows_total: number;
  rows_ok: number;
  rows_error: number;
  errors: ImportRowError[];
  /** Chỉ là mẫu tối đa 5 dòng; số dòng hợp lệ thật là `rows_ok`. */
  sample: Record<string, unknown>[];
  file_sha256?: string;
  file_name?: string;
  template_code?: string;
  created_at: string;
  committed_at?: string | null;
  created_by_display?: string;
  is_simulated?: boolean;
}

export interface ImportBatchList {
  items: ImportBatch[];
}

export type ImportCommitMode = "all_or_nothing" | "valid_only";

export interface ImportCommitResult {
  batch_id: string;
  status: "committed" | "failed";
  created: number;
  existing: number;
  errors?: ImportRowError[];
  reimport_new: number;
  final_cash: string | null;
}

// ---------------------------------------------------------------- chỉ số tham chiếu (T30 · B2)

export interface Benchmark {
  id: string;
  code: string;
  name: string;
  currency: Currency;
  asset_id?: string;
  is_simulated: boolean;
}

export interface BenchmarkList {
  items: Benchmark[];
}

export type BenchmarkStatus = "ok" | "undefined" | "insufficient_data" | "missing_prices";
export type BenchmarkReason = "insufficient_observations" | "zero_variance";

export interface BenchmarkSeriesPoint {
  date: string;
  portfolio_index: string;
  benchmark_index: string;
}

export interface PeriodRange {
  type: string;
  start: string;
  end: string;
}

export interface BenchmarkAnalytics {
  portfolio_id: string;
  benchmark: string;
  as_of: string;
  period: PeriodRange;
  base_currency: Currency;
  status: BenchmarkStatus;
  reason: BenchmarkReason | null;
  observations: number;
  beta: string | null;
  alpha: string | null;
  tracking_error: string | null;
  information_ratio: string | null;
  excess_return: string | null;
  twr_portfolio: string | null;
  twr_benchmark: string | null;
  series: BenchmarkSeriesPoint[];
  converted_currency: Currency | null;
  is_simulated: boolean;
  beta_status: BenchmarkStatus;
  alpha_status: BenchmarkStatus;
  tracking_error_status: BenchmarkStatus;
  information_ratio_status: BenchmarkStatus;
  excess_return_status: BenchmarkStatus;
  beta_reason: BenchmarkReason | null;
  alpha_reason: BenchmarkReason | null;
  tracking_error_reason: BenchmarkReason | null;
  information_ratio_reason: BenchmarkReason | null;
  excess_return_reason: BenchmarkReason | null;
}

// ---------------------------------------------------------------- danh sách theo dõi (T30 · B2)

export interface WatchlistItem {
  asset_id: string;
  symbol: string;
  exchange?: string;
  added_at?: string;
}

export interface Watchlist {
  id: string;
  name: string;
  items: WatchlistItem[];
  symbols_count?: number;
}

export interface WatchlistList {
  items: Watchlist[];
}

export interface Quote {
  symbol: string;
  exchange?: string;
  as_of: string;
  close: string | null;
  change_percent: string | null;
  price_source: string;
  is_simulated: boolean;
  currency?: Currency;
}

export interface QuoteList {
  quotes: Quote[];
}

// ---------------------------------------------------------------- bộ lọc mã (T30 · B2)

export type ScreenerAssetType = "stock" | "etf" | "gold_etf";

export interface ScreenerItem {
  symbol: string;
  name: string;
  exchange: string;
  asset_type: string;
  sector: string | null;
  close: string | null;
  change_pct: string | null;
  currency: Currency;
  price?: string | null;
  change_percent?: string | null;
  as_of?: string;
  price_source?: string;
  is_simulated?: boolean;
}

export interface ScreenerResult {
  items: ScreenerItem[];
  total: number;
  page: number;
  page_size: number;
}
