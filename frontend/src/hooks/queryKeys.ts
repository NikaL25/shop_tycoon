/**
 * Centralized TanStack Query key registry for Shop Tycoon.
 * Every query and targeted mutation invalidation MUST reference keys from this module.
 */

export interface InventoryListFilters {
  storeId: number | null
  search: string
  category: string
  stockStatus: string
  sortBy: string
  sortDir: 'asc' | 'desc'
  page: number
}

export interface OperationsListFilters {
  storeId: number | null
  opType: string
  source: string
  search: string
  sortBy: string
  sortDir: 'asc' | 'desc'
  page: number
}

export const queryKeys = {
  auth: {
    all: ['auth'] as const,
    me: () => ['auth', 'me'] as const,
  },
  stores: {
    all: ['stores'] as const,
  },
  suppliers: {
    all: ['suppliers'] as const,
  },
  products: {
    all: ['products'] as const,
    catalog: () => ['products', 'catalog'] as const,
  },
  inventory: {
    all: ['inventory'] as const,
    world: (storeId?: number | null) => ['inventory', 'world', storeId ?? 'all'] as const,
    storeWorld: (storeId?: number | null) =>
      ['inventory', 'store-world', storeId ?? 'all'] as const,
    market: (storeId?: number | null) => ['inventory', 'market', storeId ?? 'all'] as const,
    pos: (storeId?: number | null) => ['inventory', 'pos', storeId ?? 'all'] as const,
    list: (filters: InventoryListFilters) =>
      [
        'inventory',
        'list',
        filters.storeId ?? 'all',
        filters.search,
        filters.category,
        filters.stockStatus,
        filters.sortBy,
        filters.sortDir,
        filters.page,
      ] as const,
  },
  operations: {
    all: ['operations'] as const,
    recent: (storeId?: number | null) => ['operations', 'recent', storeId ?? 'all'] as const,
    list: (filters: OperationsListFilters) =>
      [
        'operations',
        'list',
        filters.storeId ?? 'all',
        filters.opType,
        filters.source,
        filters.search,
        filters.sortBy,
        filters.sortDir,
        filters.page,
      ] as const,
  },
  finance: {
    all: ['finance'] as const,
    summary: (storeId?: number | null) => ['finance', 'summary', storeId ?? 'all'] as const,
    daily: (storeId?: number | null) => ['finance', 'daily', storeId ?? 'all'] as const,
    reconcile: (storeId?: number | null) => ['finance', 'reconcile', storeId ?? 'all'] as const,
  },
  simulation: {
    all: ['simulation'] as const,
    days: (limit: number) => ['simulation', 'days', limit] as const,
  },
  automation: {
    all: ['automation'] as const,
    rules: (storeId?: number | null) => ['automation', 'rules', storeId ?? 'all'] as const,
    logs: (storeId?: number | null) => ['automation', 'logs', storeId ?? 'all'] as const,
  },
  demand: {
    all: ['demand'] as const,
    profiles: (storeId?: number | null) => ['demand', 'profiles', storeId ?? 'all'] as const,
    logs: (storeId?: number | null) => ['demand', 'logs', storeId ?? 'all'] as const,
  },
  progression: {
    status: ['progression'] as const,
    network: ['network'] as const,
  },
} as const
