import type {
  ApiErrorPayload,
  AuthResponse,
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
  User,
} from '../types/api'

function resolveApiBase(rawUrl?: string): string {
  const cleaned = (rawUrl ?? '').trim().replace(/\/+$/, '')
  if (!cleaned) {
    return '/api/v1'
  }
  if (/^https?:\/\//i.test(cleaned)) {
    return cleaned.endsWith('/api/v1') ? cleaned : `${cleaned}/api/v1`
  }
  return cleaned
}

const API_BASE = resolveApiBase(import.meta.env.VITE_API_BASE_URL)
const IS_CROSS_ORIGIN_API = /^https?:\/\//i.test(API_BASE)

const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

let unauthorizedHandler: (() => void) | null = null
let activeRefreshPromise: Promise<boolean> | null = null
// In-memory auth tokens for cross-origin deployments (Vercel -> Render):
// - inMemoryCsrfToken: needed because document.cookie on vercel.app cannot read csrf_token cookie set by onrender.com
// - inMemoryAccessToken: fallback Bearer token if a browser blocks 3rd-party cookies (e.g. Safari ITP / Incognito)
let inMemoryCsrfToken: string | null = null
let inMemoryAccessToken: string | null = null

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

export function clearCsrfToken(): void {
  inMemoryCsrfToken = null
  inMemoryAccessToken = null
}

function captureAuthTokens(res: Response, payload?: unknown): void {
  const headerToken = res.headers.get('X-CSRF-Token')
  if (headerToken) {
    inMemoryCsrfToken = headerToken
  }
  if (payload && typeof payload === 'object') {
    const record = payload as { csrf_token?: unknown; access_token?: unknown }
    if (typeof record.csrf_token === 'string' && record.csrf_token) {
      inMemoryCsrfToken = record.csrf_token
    }
    if (IS_CROSS_ORIGIN_API && typeof record.access_token === 'string' && record.access_token) {
      inMemoryAccessToken = record.access_token
    }
  }
}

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

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null
  const prefix = `${name}=`
  const parts = document.cookie.split(';')
  for (const part of parts) {
    const trimmed = part.trim()
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length))
    }
  }
  return null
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

function buildHeaders(method: string, extra?: HeadersInit): Headers {
  const headers = new Headers(extra)
  if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (IS_CROSS_ORIGIN_API && inMemoryAccessToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${inMemoryAccessToken}`)
  }
  if (MUTATING_METHODS.has(method.toUpperCase())) {
    const csrf = getCookie('csrf_token') || inMemoryCsrfToken
    if (csrf && !headers.has('X-CSRF-Token')) {
      headers.set('X-CSRF-Token', csrf)
    }
  }
  return headers
}

async function tryRefreshSession(): Promise<boolean> {
  if (activeRefreshPromise) {
    return activeRefreshPromise
  }
  activeRefreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: buildHeaders('POST'),
      })
      if (res.ok) {
        let body: unknown = null
        try {
          body = await res.json()
        } catch {
          body = null
        }
        captureAuthTokens(res, body)
      }
      return res.ok
    } catch {
      return false
    } finally {
      activeRefreshPromise = null
    }
  })()
  return activeRefreshPromise
}

async function request<T>(path: string, init?: RequestInit, allowRefresh = true): Promise<T> {
  const method = (init?.method ?? 'GET').toUpperCase()
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    method,
    credentials: 'include',
    headers: buildHeaders(method, init?.headers),
  })

  captureAuthTokens(res)

  if (res.status === 401 && allowRefresh && !path.startsWith('/auth/')) {
    const refreshed = await tryRefreshSession()
    if (refreshed) {
      return request<T>(path, init, false)
    }
    unauthorizedHandler?.()
  }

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

  const data = (await res.json()) as T
  captureAuthTokens(res, data)
  return data
}

export const api = {
  // Authentication
  authRegister: (body: { email: string; password: string }) =>
    request<AuthResponse>('/auth/register', { method: 'POST', body: JSON.stringify(body) }, false),

  authLogin: (body: { email: string; password: string }) =>
    request<AuthResponse>('/auth/login', { method: 'POST', body: JSON.stringify(body) }, false),

  authRefresh: () => request<AuthResponse>('/auth/refresh', { method: 'POST' }, false),

  authLogout: () => request<{ message: string }>('/auth/logout', { method: 'POST' }, false),

  authMe: () => request<User>('/auth/me', undefined, true),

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
