import React, { useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bot, Play, ShoppingBag, ShoppingCart, Sparkles } from 'lucide-react'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import {
  useFinanceSummary,
  useGameDays,
  useProgression,
  useRunAutomationCheck,
  useRunSimulation,
  useStores,
} from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { StoreWorldCanvas } from '../components/store/StoreWorldCanvas'
import { Badge, Card } from '../components/ui/ui'
import { formatMoney, formatStoreType } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function StoreWorldPage() {
  const { selectedStoreId, setSelectedStoreId } = useLayoutContext()
  const { storeId: routeStoreIdParam } = useParams<{ storeId?: string }>()
  const navigate = useNavigate()
  const { notify } = useToast()

  const { data: stores = [] } = useStores()
  const { data: progression } = useProgression()
  const { data: days = [] } = useGameDays(5)

  const routeStoreId = routeStoreIdParam ? Number(routeStoreIdParam) : null
  const resolvedStoreId =
    routeStoreId && !Number.isNaN(routeStoreId) ? routeStoreId : selectedStoreId

  useEffect(() => {
    if (routeStoreId && !Number.isNaN(routeStoreId) && stores.some((s) => s.id === routeStoreId)) {
      if (selectedStoreId !== routeStoreId) {
        setSelectedStoreId(routeStoreId)
      }
    }
  }, [routeStoreId, stores, selectedStoreId, setSelectedStoreId])

  const activeStore = stores.find((s) => s.id === resolvedStoreId) ?? stores[0]
  const { data: summary } = useFinanceSummary(activeStore?.id)

  const { data: invPage } = useQuery({
    queryKey: queryKeys.inventory.storeWorld(activeStore?.id),
    queryFn: () => api.getInventory({ store_id: activeStore?.id, page_size: 100 }),
    enabled: Boolean(activeStore?.id),
  })

  const runSim = useRunSimulation()
  const runAutoCheck = useRunAutomationCheck()

  const handleQuickDay = () => {
    runSim.mutate(
      { days: 1, run_automation_daily: true },
      {
        onSuccess: (res) => {
          notify(
            'success',
            `Day ${res.end_day} Completed`,
            `${res.total_customers} visitors, ${res.total_successful_sales} sales, ${formatMoney(res.total_revenue)} revenue.`
          )
        },
        onError: (err) => {
          notify('error', 'Simulation failed', err instanceof ApiClientError ? err.message : 'Error')
        },
      }
    )
  }

  const handleQuickAuto = () => {
    runAutoCheck.mutate(activeStore?.id, {
      onSuccess: (res) => {
        notify(
          res.failed_count > 0 ? 'info' : 'success',
          'Automation Check Finished',
          `Executed: ${res.executed_count}, Failed: ${res.failed_count}, Skipped: ${res.skipped_count}.`
        )
      },
      onError: (err) => {
        notify('error', 'Automation failed', err instanceof ApiClientError ? err.message : 'Error')
      },
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white">Interactive Store World</h1>
          <p className="mt-1 text-sm text-slate-400">
            Watch your retail space grow from a street stall into a thriving retail chain.
          </p>
        </div>

        {/* Store Selector Pills */}
        <div className="flex flex-wrap items-center gap-2">
          {stores.map((s) => (
            <button
              key={s.id}
              onClick={() => {
                setSelectedStoreId(s.id)
                navigate(`/stores/${s.id}`)
              }}
              className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                activeStore?.id === s.id
                  ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-800 bg-slate-900 text-slate-400 hover:text-white'
              }`}
            >
              {s.name} · {formatMoney(s.cash_balance)}
            </button>
          ))}
        </div>
      </div>

      <StoreWorldCanvas
        store={activeStore}
        inventory={invPage?.items ?? []}
        currentDay={progression?.current_day ?? 0}
        recentCustomers={summary?.total_customers ?? 0}
        onNavigate={(path) => navigate(path)}
      />

      {/* Action Bar */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <button
          onClick={handleQuickDay}
          disabled={runSim.isPending}
          className="flex items-center justify-center gap-2 rounded-2xl bg-emerald-500 px-4 py-3.5 text-sm font-bold text-slate-950 shadow-lg shadow-emerald-500/20 hover:bg-emerald-400 disabled:opacity-50"
        >
          <Play className="h-4 w-4 fill-current" />
          {runSim.isPending ? 'Opening Store...' : 'Simulate Next Day'}
        </button>
        <button
          onClick={() => navigate('/purchases')}
          className="flex items-center justify-center gap-2 rounded-2xl border border-slate-700 bg-slate-900 px-4 py-3.5 text-sm font-semibold text-white hover:bg-slate-800"
        >
          <ShoppingCart className="h-4 w-4 text-amber-400" /> Order from Suppliers
        </button>
        <button
          onClick={() => navigate('/sales')}
          className="flex items-center justify-center gap-2 rounded-2xl border border-slate-700 bg-slate-900 px-4 py-3.5 text-sm font-semibold text-white hover:bg-slate-800"
        >
          <ShoppingBag className="h-4 w-4 text-sky-400" /> Open POS Register
        </button>
        <button
          onClick={handleQuickAuto}
          disabled={runAutoCheck.isPending}
          className="flex items-center justify-center gap-2 rounded-2xl border border-violet-500/40 bg-violet-500/15 px-4 py-3.5 text-sm font-semibold text-violet-200 hover:bg-violet-500/25 disabled:opacity-50"
        >
          <Bot className="h-4 w-4 text-violet-300" /> Run Auto-Reorder Check
        </button>
      </div>

      {/* Store Info + Latest Simulated Days */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="text-base font-bold text-white flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-400" /> Active Store Profile
          </h3>
          {activeStore && (
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-xl bg-slate-950/70 p-3 border border-slate-800">
                <span className="text-xs text-slate-400">Format</span>
                <p className="mt-1 font-semibold text-white">{formatStoreType(activeStore.store_type)}</p>
              </div>
              <div className="rounded-xl bg-slate-950/70 p-3 border border-slate-800">
                <span className="text-xs text-slate-400">Daily Rent & Utilities</span>
                <p className="mt-1 font-mono-num font-semibold text-amber-300">
                  {formatMoney(activeStore.daily_operating_cost)} / day
                </p>
              </div>
              <div className="rounded-xl bg-slate-950/70 p-3 border border-slate-800">
                <span className="text-xs text-slate-400">Store Cash</span>
                <p className="mt-1 font-mono-num font-semibold text-emerald-400">
                  {formatMoney(activeStore.cash_balance)}
                </p>
              </div>
              <div className="rounded-xl bg-slate-950/70 p-3 border border-slate-800">
                <span className="text-xs text-slate-400">Store Net Profit</span>
                <p className="mt-1 font-mono-num font-semibold text-sky-400">
                  {formatMoney(summary?.net_profit)}
                </p>
              </div>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="text-base font-bold text-white">Recent Game Days</h3>
          <div className="mt-3 space-y-2.5">
            {days.length === 0 ? (
              <p className="text-xs text-slate-400">
                No game days simulated yet. Click "Simulate Next Day" to start!
              </p>
            ) : (
              days.map((d) => (
                <div
                  key={d.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <span className="font-bold text-white">Day {d.day_number}</span>
                    <span className="ml-2 text-slate-400">
                      {d.total_customers} visitors · {d.successful_sales} sales
                    </span>
                    {d.missed_sales > 0 && (
                      <Badge tone="amber"> {d.missed_sales} missed</Badge>
                    )}
                  </div>
                  <div className="font-mono-num font-bold text-emerald-400">
                    {formatMoney(d.total_revenue)} rev
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
