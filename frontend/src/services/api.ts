import type {
  ApiErrorPayload,
  AutomationCheckResponse,
  AutomationLog,
  AutomationRule,
  DailyFinancePoint,
  DemandAdaptResponse,
  DemandAdaptationLog,
  DemandProfile,
  DemandResetResponse,
  FinanceReconciliation,
  FinanceSummary,
  FinanceTransaction,
  GameDay,
  InventoryItem,
  NetworkAnalytics,
  Operation,
  PaginatedResponse,
  Product,
  ProgressionStatus,
  SimulationRunResponse,
  Store,
  Supplier,
} from '../types/api'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')

export class ApiClientError extends Error {
  code: string
  status: number
  details?: Record<string, unknown>

  constructor(message: string, code: string, status: number, details?: Record<string, unknown>) {
    super(message)
    this.name = 'ApiClientError'
    this.code = code
    this.status = status
    this.details = details
  }
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      qs.set(k, String(v))
    }
  }
  const encoded = qs.toString()
  return encoded ? `?${encoded}` : ''
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!res.ok) {
    let payload: ApiErrorPayload | null = null
    try {
      payload = (await res.json()) as ApiErrorPayload
    } catch {
      payload = null
    }
    const msg = payload?.error?.message ?? `Request failed with status ${res.status}`
    const code = payload?.error?.code ?? 'HTTP_ERROR'
    throw new ApiClientError(msg, code, res.status, payload?.error?.details)
  }

  return (await res.json()) as T
}

export const api = {
  // Stores & Suppliers
  getStores: () => request<Store[]>('/stores'),
  createStore: (body: { name: string; initial_capital: string }) =>
    request<Store>('/stores', { method: 'POST', body: JSON.stringify(body) }),
  getSuppliers: () => request<Supplier[]>('/suppliers'),

  // Products
  getProducts: (params: {
    search?: string
    category?: string
    supplier_id?: number | null
    sort_by?: string
    sort_dir?: string
    page?: number
    page_size?: number
  } = {}) => request<PaginatedResponse<Product>>(`/products${buildQuery(params)}`),

  createProduct: (body: {
    sku: string
    name: string
    description: string
    category: string
    icon: string
    supplier_id: number | null
    base_purchase_price: string
    base_selling_price: string
    base_demand: string
  }) => request<Product>('/products', { method: 'POST', body: JSON.stringify(body) }),

  // Inventory
  getInventory: (params: {
    store_id?: number | null
    search?: string
    category?: string
    stock_status?: string
    sort_by?: string
    sort_dir?: string
    page?: number
    page_size?: number
  } = {}) => request<PaginatedResponse<InventoryItem>>(`/inventory${buildQuery(params)}`),

  // Purchases & Sales
  createPurchase: (body: {
    store_id: number
    supplier_id?: number | null
    items: Array<{ product_id: number; quantity: number; unit_price?: string }>
    description?: string
  }) => request<Operation>('/purchases', { method: 'POST', body: JSON.stringify(body) }),

  createSale: (body: {
    store_id: number
    items: Array<{ product_id: number; quantity: number; unit_price?: string }>
    description?: string
  }) => request<Operation>('/sales', { method: 'POST', body: JSON.stringify(body) }),

  // Operations
  getOperations: (params: {
    store_id?: number | null
    operation_type?: string
    source?: string
    search?: string
    sort_by?: string
    sort_dir?: string
    page?: number
    page_size?: number
  } = {}) => request<PaginatedResponse<Operation>>(`/operations${buildQuery(params)}`),

  getOperation: (id: number) => request<Operation>(`/operations/${id}`),

  // Finance
  getFinanceSummary: (storeId?: number | null) =>
    request<FinanceSummary>(`/finance/summary${buildQuery({ store_id: storeId })}`),

  getFinanceTransactions: (params: {
    store_id?: number | null
    transaction_type?: string
    page?: number
    page_size?: number
  } = {}) => request<PaginatedResponse<FinanceTransaction>>(`/finance/transactions${buildQuery(params)}`),

  getDailyFinance: (storeId?: number | null) =>
    request<DailyFinancePoint[]>(`/finance/daily${buildQuery({ store_id: storeId })}`),

  reconcileFinance: (storeId?: number | null) =>
    request<FinanceReconciliation>(`/finance/reconcile${buildQuery({ store_id: storeId })}`),

  createOperatingExpense: (body: { store_id: number; amount: string; description: string }) =>
    request<Operation>('/finance/expenses', { method: 'POST', body: JSON.stringify(body) }),

  createOwnerWithdrawal: (body: { store_id: number; amount: string; description: string }) =>
    request<Operation>('/finance/withdrawals', { method: 'POST', body: JSON.stringify(body) }),

  // Simulation
  runSimulation: (body: { days: number; seed?: number | null; run_automation_daily: boolean }) =>
    request<SimulationRunResponse>('/simulation/run', { method: 'POST', body: JSON.stringify(body) }),

  getGameDays: (limit = 30) => request<GameDay[]>(`/simulation/days${buildQuery({ limit })}`),

  // Automation
  getAutomationRules: (storeId?: number | null) =>
    request<AutomationRule[]>(`/automation/rules${buildQuery({ store_id: storeId })}`),

  createAutomationRule: (body: {
    name: string
    store_id: number
    product_id: number
    minimum_quantity: number
    reorder_quantity: number
    is_active: boolean
  }) => request<AutomationRule>('/automation/rules', { method: 'POST', body: JSON.stringify(body) }),

  updateAutomationRule: (
    ruleId: number,
    body: { name?: string; minimum_quantity?: number; reorder_quantity?: number; is_active?: boolean }
  ) =>
    request<AutomationRule>(`/automation/rules/${ruleId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  deleteAutomationRule: (ruleId: number) =>
    request<{ message: string }>(`/automation/rules/${ruleId}`, { method: 'DELETE' }),

  runAutomationCheck: (storeId?: number | null) =>
    request<AutomationCheckResponse>(`/automation/check${buildQuery({ store_id: storeId })}`, {
      method: 'POST',
    }),

  getAutomationLogs: (storeId?: number | null, limit = 50) =>
    request<AutomationLog[]>(`/automation/logs${buildQuery({ store_id: storeId, limit })}`),

  // Demand Adaptation
  getDemandProfiles: (storeId?: number | null) =>
    request<DemandProfile[]>(`/demand/profiles${buildQuery({ store_id: storeId })}`),

  getDemandLogs: (storeId?: number | null, limit = 60) =>
    request<DemandAdaptationLog[]>(`/demand/logs${buildQuery({ store_id: storeId, limit })}`),

  adaptDemand: (body: { store_id?: number | null; alpha?: string; lookback_days: number }) =>
    request<DemandAdaptResponse>('/demand/adapt', { method: 'POST', body: JSON.stringify(body) }),

  resetDemand: (body: { store_id?: number | null; product_id?: number | null }) =>
    request<DemandResetResponse>('/demand/reset', { method: 'POST', body: JSON.stringify(body) }),

  // Business Progression
  getProgressionStatus: () => request<ProgressionStatus>('/progression/status'),
  upgradeStage: () => request<ProgressionStatus>('/progression/upgrade', { method: 'POST' }),
  getNetworkAnalytics: () => request<NetworkAnalytics>('/progression/network'),
}
