import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../services/api'

export function useInvalidateAll() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries()
  }
}

export function useStores() {
  return useQuery({ queryKey: ['stores'], queryFn: api.getStores })
}

export function useSuppliers() {
  return useQuery({ queryKey: ['suppliers'], queryFn: api.getSuppliers })
}

export function useProgression() {
  return useQuery({ queryKey: ['progression'], queryFn: api.getProgressionStatus })
}

export function useNetworkAnalytics() {
  return useQuery({ queryKey: ['network'], queryFn: api.getNetworkAnalytics })
}

export function useFinanceSummary(storeId?: number | null) {
  return useQuery({
    queryKey: ['finance', 'summary', storeId ?? 'all'],
    queryFn: () => api.getFinanceSummary(storeId),
  })
}

export function useDailyFinance(storeId?: number | null) {
  return useQuery({
    queryKey: ['finance', 'daily', storeId ?? 'all'],
    queryFn: () => api.getDailyFinance(storeId),
  })
}

export function useReconciliation(storeId?: number | null) {
  return useQuery({
    queryKey: ['finance', 'reconcile', storeId ?? 'all'],
    queryFn: () => api.reconcileFinance(storeId),
  })
}

export function useGameDays(limit = 30) {
  return useQuery({
    queryKey: ['simulation', 'days', limit],
    queryFn: () => api.getGameDays(limit),
  })
}

export function useRunSimulation() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.runSimulation,
    onSuccess: invalidateAll,
  })
}

export function useCreatePurchase() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createPurchase,
    onSuccess: invalidateAll,
  })
}

export function useCreateSale() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createSale,
    onSuccess: invalidateAll,
  })
}

export function useCreateWithdrawal() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createOwnerWithdrawal,
    onSuccess: invalidateAll,
  })
}

export function useCreateExpense() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createOperatingExpense,
    onSuccess: invalidateAll,
  })
}

export function useUpgradeStage() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.upgradeStage,
    onSuccess: invalidateAll,
  })
}

export function useCreateStore() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createStore,
    onSuccess: invalidateAll,
  })
}
