import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { QueryClient, QueryKey } from '@tanstack/react-query'
import { api } from '../services/api'
import { queryKeys } from './queryKeys'

/**
 * Invalidate only the exact list of affected query keys for a mutation.
 */
export async function invalidateKeys(qc: QueryClient, keys: readonly QueryKey[]): Promise<void> {
  await Promise.all(keys.map((queryKey) => qc.invalidateQueries({ queryKey })))
}

export function useStores() {
  return useQuery({ queryKey: queryKeys.stores.all, queryFn: api.getStores })
}

export function useSuppliers() {
  return useQuery({ queryKey: queryKeys.suppliers.all, queryFn: api.getSuppliers })
}

export function useProgression() {
  return useQuery({
    queryKey: queryKeys.progression.status,
    queryFn: api.getProgressionStatus,
  })
}

export function useNetworkAnalytics() {
  return useQuery({
    queryKey: queryKeys.progression.network,
    queryFn: api.getNetworkAnalytics,
  })
}

export function useFinanceSummary(storeId?: number | null) {
  return useQuery({
    queryKey: queryKeys.finance.summary(storeId),
    queryFn: () => api.getFinanceSummary(storeId),
  })
}

export function useDailyFinance(storeId?: number | null) {
  return useQuery({
    queryKey: queryKeys.finance.daily(storeId),
    queryFn: () => api.getDailyFinance(storeId),
  })
}

export function useReconciliation(storeId?: number | null) {
  return useQuery({
    queryKey: queryKeys.finance.reconcile(storeId),
    queryFn: () => api.reconcileFinance(storeId),
  })
}

export function useGameDays(limit = 30) {
  return useQuery({
    queryKey: queryKeys.simulation.days(limit),
    queryFn: () => api.getGameDays(limit),
  })
}

export function useRunSimulation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.runSimulation,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.inventory.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.simulation.all,
        queryKeys.automation.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useCreatePurchase() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.createPurchase,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.inventory.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.automation.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useCreateSale() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.createSale,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.inventory.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.automation.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useCreateWithdrawal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.createOwnerWithdrawal,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useCreateExpense() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.createOperatingExpense,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useUpgradeStage() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.upgradeStage,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useCreateStore() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.createStore,
    onSuccess: () =>
      invalidateKeys(qc, [
        queryKeys.stores.all,
        queryKeys.inventory.all,
        queryKeys.operations.all,
        queryKeys.finance.all,
        queryKeys.demand.all,
        queryKeys.progression.status,
        queryKeys.progression.network,
      ]),
  })
}

export function useRunAutomationCheck() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (storeId?: number | null) => api.runAutomationCheck(storeId),
    onSuccess: (res) => {
      if (res.executed_count > 0) {
        return invalidateKeys(qc, [
          queryKeys.automation.all,
          queryKeys.stores.all,
          queryKeys.inventory.all,
          queryKeys.operations.all,
          queryKeys.finance.all,
          queryKeys.progression.status,
          queryKeys.progression.network,
        ])
      }
      return invalidateKeys(qc, [queryKeys.automation.all])
    },
  })
}
