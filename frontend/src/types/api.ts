export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface ApiErrorPayload {
  error?: {
    code: string
    message: string
    details?: Record<string, unknown>
  }
}

export interface User {
  id: number
  email: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AuthResponse {
  user: User
  access_token: string
  token_type: string
  csrf_token?: string
}

export interface Store {
  id: number
  name: string
  store_type: 'kiosk' | 'shop' | 'chain_branch' | string
  level: number
  status: string
  initial_capital: string
  daily_operating_cost: string
  created_at: string
  cash_balance: string
  inventory_value: string
  total_units_in_stock: number
  low_stock_count: number
}

export interface Supplier {
  id: number
  name: string
  category_focus: string
  reliability_note: string
  created_at: string
}

export interface Product {
  id: number
  sku: string
  name: string
  description: string
  category: string
  icon: string
  supplier_id: number | null
  supplier_name: string | null
  base_purchase_price: string
  base_selling_price: string
  profit_margin: string
  is_active: boolean
  created_at: string
}

export interface InventoryItem {
  id: number
  store_id: number
  store_name: string
  product_id: number
  sku: string
  product_name: string
  category: string
  icon: string
  supplier_id: number | null
  supplier_name: string | null
  quantity: number
  avg_unit_cost: string
  base_purchase_price: string
  base_selling_price: string
  stock_value: string
  potential_revenue: string
  is_low_stock: boolean
  updated_at: string
}

export interface OperationItem {
  id: number
  product_id: number
  product_name: string
  product_sku: string
  quantity: number
  unit_price: string
  unit_cost_snapshot: string
  total_amount: string
  stock_before: number
  stock_after: number
}

export interface Operation {
  id: number
  store_id: number
  store_name: string
  game_day_id: number | null
  game_day_number: number | null
  supplier_id: number | null
  supplier_name: string | null
  operation_type: 'initial_capital' | 'purchase' | 'sale' | 'operating_expense' | 'owner_withdrawal' | string
  source: 'manual' | 'simulation' | 'automation' | 'system' | string
  total_amount: string
  balance_before: string
  balance_after: string
  balance_delta: string
  description: string
  created_at: string
  items: OperationItem[]
}

export interface FinanceSummary {
  store_id: number | null
  store_name: string
  initial_capital: string
  cash_balance: string
  revenue: string
  cogs: string
  gross_profit: string
  operating_expenses: string
  net_profit: string
  purchases_total: string
  inventory_value: string
  owner_withdrawals: string
  total_sales_count: number
  total_purchases_count: number
  total_customers: number
  gross_margin_percent: string
  accounting_explanation: string
}

export interface FinanceTransaction {
  id: number
  store_id: number
  store_name: string
  operation_id: number
  transaction_type: string
  amount: string
  description: string
  created_at: string
}

export interface ReconciliationCheckItem {
  check_name: string
  passed: boolean
  expected: string
  actual: string
  difference: string
  note: string
}

export interface FinanceReconciliation {
  store_id: number | null
  is_balanced: boolean
  checked_at: string
  checks: ReconciliationCheckItem[]
  summary_note: string
}

export interface DailyFinancePoint {
  day_number: number
  revenue: string
  cogs: string
  gross_profit: string
  operating_expenses: string
  net_profit: string
  customers: number
  successful_sales: number
  missed_sales: number
}

export interface GameDay {
  id: number
  day_number: number
  seed: number | null
  total_customers: number
  successful_sales: number
  missed_sales: number
  total_revenue: string
  total_cogs: string
  total_operating_expenses: string
  net_profit: string
  details: {
    stores?: Array<{
      store_id: number
      store_name: string
      customers: number
      successful_sales: number
      missed_sales: number
      revenue: string
      operating_expense: string
    }>
    sold_products?: Record<string, number>
    missed_products?: Record<string, number>
  }
  created_at: string
}

export interface SimulationRunResponse {
  days_simulated: number
  seed_used: number
  start_day: number
  end_day: number
  total_customers: number
  total_successful_sales: number
  total_missed_sales: number
  total_revenue: string
  total_operating_expenses: string
  automation_triggers: number
  days: GameDay[]
}

export interface AutomationRule {
  id: number
  name: string
  store_id: number
  store_name: string
  product_id: number
  product_name: string
  product_sku: string
  current_stock: number
  minimum_quantity: number
  reorder_quantity: number
  estimated_order_cost: string
  is_active: boolean
  needs_reorder: boolean
  created_at: string
  updated_at: string
}

export interface AutomationLog {
  id: number
  rule_id: number
  rule_name: string
  store_id: number
  store_name: string
  product_id: number
  product_name: string
  operation_id: number | null
  status: 'EXECUTED' | 'FAILED' | 'SKIPPED' | string
  stock_at_check: number
  requested_quantity: number
  estimated_cost: string
  message: string
  created_at: string
}

export interface AutomationCheckResponse {
  checked_rules: number
  executed_count: number
  failed_count: number
  skipped_count: number
  logs: AutomationLog[]
}

export interface DemandProfile {
  id: number
  store_id: number
  store_name: string
  product_id: number
  product_name: string
  product_category: string
  base_demand: string
  current_demand: string
  adaptation_factor: string
  min_demand: string
  max_demand: string
  last_adapted_day: number
  change_vs_base_percent: string
  updated_at: string
}

export interface DemandAdaptationLog {
  id: number
  store_id: number
  store_name: string
  product_id: number
  product_name: string
  previous_demand: string
  actual_demand: string
  new_demand: string
  adaptation_factor: string
  period_days: number
  reason: string
  created_at: string
}

export interface DemandAdaptResponse {
  adapted_count: number
  lookback_days: number
  alpha_used: string
  algorithm_note: string
  logs: DemandAdaptationLog[]
}

export interface DemandResetResponse {
  reset_count: number
  message: string
}

export interface ProgressionCondition {
  key: string
  label: string
  current_value: string
  target_value: string
  progress_percent: number
  met: boolean
}

export interface ProgressionStageInfo {
  stage: 'kiosk' | 'shop' | 'chain' | string
  title: string
  subtitle: string
  unlocked: boolean
  is_current: boolean
  perks: string[]
  conditions: ProgressionCondition[]
}

export interface ProgressionStatus {
  current_stage: 'kiosk' | 'shop' | 'chain' | string
  current_stage_title: string
  current_day: number
  stores_count: number
  can_upgrade: boolean
  next_stage: string | null
  next_stage_title: string | null
  can_open_new_store: boolean
  max_stores_allowed: number
  stages: ProgressionStageInfo[]
}

export interface StoreNetworkRow {
  store_id: number
  store_name: string
  store_type: string
  level: number
  status: string
  cash_balance: string
  revenue: string
  cogs: string
  operating_expenses: string
  net_profit: string
  inventory_value: string
  owner_withdrawals: string
  units_in_stock: number
  sales_count: number
}

export interface NetworkAnalytics {
  total_stores: number
  total_cash_balance: string
  total_revenue: string
  total_net_profit: string
  total_inventory_value: string
  total_owner_withdrawals: string
  stores: StoreNetworkRow[]
}
