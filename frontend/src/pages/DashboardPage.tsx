import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Coins,
  Package,
  Play,
  Receipt,
  ShoppingBag,
  Sparkles,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, ApiClientError } from '../services/api'
import {
  useDailyFinance,
  useFinanceSummary,
  useProgression,
  useRunSimulation,
  useStores,
} from '../hooks/useShopData'
import { Badge, Card, KpiCard } from '../components/ui/ui'
import { StoreWorldCanvas } from '../components/store/StoreWorldCanvas'
import {
  formatDateTime,
  formatMoney,
  formatOperationType,
  formatSignedMoney,
} from '../utils/format'
import { useNavigate } from 'react-router-dom'
import { useLayoutContext } from '../components/layout/AppLayout'
import { queryKeys } from '../hooks/queryKeys'
import { useToast } from '../components/common/ToastProvider'

export function DashboardPage() {
  const { selectedStoreId } = useLayoutContext()
  const navigate = useNavigate()
  const { notify } = useToast()
  const { data: stores = [] } = useStores()
  const { data: summary } = useFinanceSummary(selectedStoreId)
  const { data: daily = [] } = useDailyFinance(selectedStoreId)
  const { data: progression } = useProgression()

  const activeStore =
    stores.find((s) => s.id === selectedStoreId) ?? stores[0]

  const { data: invPage } = useQuery({
    queryKey: queryKeys.inventory.world(activeStore?.id),
    queryFn: () => api.getInventory({ store_id: activeStore?.id, page_size: 100 }),
    enabled: Boolean(activeStore?.id),
  })

  const { data: opsPage } = useQuery({
    queryKey: queryKeys.operations.recent(selectedStoreId),
    queryFn: () => api.getOperations({ store_id: selectedStoreId, page: 1, page_size: 6 }),
  })

  const [simDays, setSimDays] = useState(3)
  const [seedInput, setSeedInput] = useState('')
  const runSim = useRunSimulation()

  const handleSimulate = () => {
    const parsedSeed = seedInput.trim() ? Number(seedInput.trim()) : null
    if (seedInput.trim() && (Number.isNaN(parsedSeed) || parsedSeed! < 0)) {
      notify('error', 'Invalid Seed', 'Seed must be a positive whole number or left blank.')
      return
    }
    runSim.mutate(
      { days: simDays, seed: parsedSeed, run_automation_daily: true },
      {
        onSuccess: (res) => {
          notify(
            'success',
            `Simulated ${res.days_simulated} Game Day(s) (Seed #${res.seed_used})`,
            `${res.total_customers} visitors, ${res.total_successful_sales} sales, ${formatMoney(res.total_revenue)} revenue, ${res.automation_triggers} auto-reorder(s).`
          )
        },
        onError: (err) => {
          const msg = err instanceof ApiClientError ? err.message : 'Simulation failed.'
          notify('error', 'Simulation Error', msg)
        },
      }
    )
  }

  const chartData = daily.map((d) => ({
    day: `Day ${d.day_number}`,
    Revenue: Number(d.revenue),
    Profit: Number(d.net_profit),
    Expenses: Number(d.operating_expenses) + Number(d.cogs),
  }))

  const nextStageInfo = progression?.stages.find((s) => s.stage === progression.next_stage)
  const nextStagePct = nextStageInfo?.conditions.length
    ? Math.round(
        nextStageInfo.conditions.reduce((acc, c) => acc + c.progress_percent, 0) /
          nextStageInfo.conditions.length
      )
    : 100

  const totalUnitsAll = selectedStoreId
    ? activeStore?.total_units_in_stock ?? 0
    : stores.reduce((sum, s) => sum + s.total_units_in_stock, 0)

  return (
    <div className="space-y-6">
      {/* Header + Quick Simulation Bar */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-white">
              Business Command Center
            </h1>
            {progression && (
              <Badge tone="violet">
                <Sparkles className="h-3 w-3" /> {progression.current_stage_title} · Day{' '}
                {progression.current_day}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Track live cash, real profit, shelf stock, and customer demand across{' '}
            <strong className="text-slate-200">{summary?.store_name ?? 'your business'}</strong>.
          </p>
        </div>

        {/* Inline Simulation Launcher */}
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-emerald-500/30 bg-slate-900/90 p-2.5 shadow-lg w-full lg:w-auto">
          <div className="flex items-center gap-1 rounded-xl bg-slate-950 p-1">
            {[1, 3, 5].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setSimDays(d)}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                  simDays === d
                    ? 'bg-emerald-500 text-slate-950'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                +{d}d
              </button>
            ))}
          </div>
          <input
            type="text"
            value={seedInput}
            onChange={(e) => setSeedInput(e.target.value)}
            placeholder="Seed (optional)"
            className="min-w-0 flex-1 sm:flex-none sm:w-28 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="button"
            disabled={runSim.isPending}
            onClick={handleSimulate}
            className="w-full sm:w-auto flex items-center justify-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 shadow-md shadow-emerald-500/20 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            {runSim.isPending ? 'Simulating...' : `Simulate ${simDays} Day${simDays > 1 ? 's' : ''}`}
          </button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Cash Balance"
          value={formatMoney(summary?.cash_balance)}
          subtext={`Initial capital: ${formatMoney(summary?.initial_capital)}`}
          accent="emerald"
          icon={<Wallet className="h-5 w-5 text-emerald-400" />}
        />
        <KpiCard
          label="Total Revenue"
          value={formatMoney(summary?.revenue)}
          subtext={`${summary?.total_sales_count ?? 0} completed sales`}
          accent="amber"
          icon={<TrendingUp className="h-5 w-5 text-amber-400" />}
        />
        <KpiCard
          label="Net Profit"
          value={formatMoney(summary?.net_profit)}
          subtext={`Gross margin: ${summary?.gross_margin_percent ?? '0.00'}% · OpEx: ${formatMoney(summary?.operating_expenses)}`}
          accent={Number(summary?.net_profit ?? 0) >= 0 ? 'sky' : 'rose'}
          icon={<Coins className="h-5 w-5 text-sky-400" />}
        />
        <KpiCard
          label="Stock & Visitors"
          value={`${totalUnitsAll} units`}
          subtext={`Stock value: ${formatMoney(summary?.inventory_value)} · ${summary?.total_customers ?? 0} customers`}
          accent="violet"
          icon={<Users className="h-5 w-5 text-violet-400" />}
        />
      </div>

      {/* Visual Store World + Growth Progress */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <StoreWorldCanvas
            store={activeStore}
            inventory={invPage?.items ?? []}
            currentDay={progression?.current_day ?? 0}
            recentCustomers={summary?.total_customers ?? 0}
            compact
            onNavigate={(path) => navigate(path)}
          />
        </div>

        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-violet-400">
                Business Growth
              </span>
              <Badge tone={progression?.can_upgrade ? 'emerald' : 'slate'}>
                {progression?.can_upgrade
                  ? 'Upgrade Ready!'
                  : progression?.next_stage_title
                    ? `Next: ${progression.next_stage_title}`
                    : 'Max Stage'}
              </Badge>
            </div>
            <h3 className="mt-2 text-lg font-bold text-white">
              {progression?.current_stage_title ?? 'Street Stall'}
            </h3>
            <p className="mt-1 text-xs text-slate-400">
              {nextStageInfo
                ? `Complete the milestones below to unlock ${nextStageInfo.title}.`
                : 'You unlocked the Retail Chain! Open new branches anytime.'}
            </p>

            {/* Overall progress bar */}
            <div className="mt-4">
              <div className="flex justify-between text-xs mb-1.5">
                <span className="text-slate-400">Milestone Completion</span>
                <span className="font-mono-num font-bold text-violet-300">{nextStagePct}%</span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-violet-500 to-emerald-400 transition-all duration-500"
                  style={{ width: `${nextStagePct}%` }}
                />
              </div>
            </div>

            {nextStageInfo && (
              <div className="mt-4 space-y-2">
                {nextStageInfo.conditions.slice(0, 4).map((c) => (
                  <div key={c.key} className="flex items-center justify-between text-xs">
                    <span className={c.met ? 'text-emerald-300' : 'text-slate-400'}>
                      {c.met ? '✓ ' : '• '}
                      {c.label}
                    </span>
                    <span className="font-mono-num text-slate-200">
                      {c.current_value} / {c.target_value}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-5 grid grid-cols-2 gap-2.5 pt-4 border-t border-slate-800">
            <button
              onClick={() => navigate('/purchases')}
              className="flex items-center justify-center gap-1.5 rounded-xl bg-slate-800 px-3 py-2.5 text-xs font-semibold text-white hover:bg-slate-700"
            >
              <ShoppingBag className="h-3.5 w-3.5 text-emerald-400" /> Order Stock
            </button>
            <button
              onClick={() => navigate('/growth')}
              className="flex items-center justify-center gap-1.5 rounded-xl bg-violet-500/20 border border-violet-500/40 px-3 py-2.5 text-xs font-semibold text-violet-200 hover:bg-violet-500/30"
            >
              Growth Plan <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </Card>
      </div>

      {/* Revenue Chart + Recent Events */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Card className="p-5 xl:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-amber-400" /> Daily Sales & Net Profit
              </h3>
              <p className="text-xs text-slate-400">
                Revenue, total costs (COGS + OpEx), and net profit by simulated game day
              </p>
            </div>
            <button
              onClick={() => navigate('/finance')}
              className="flex items-center gap-1 text-xs font-semibold text-emerald-400 hover:text-emerald-300"
            >
              Full Finance Report <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {chartData.length === 0 ? (
            <div className="flex h-60 flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-950/40 text-center p-6">
              <Play className="h-8 w-8 text-emerald-400 mb-2" />
              <p className="text-sm font-semibold text-slate-200">No simulated days yet</p>
              <p className="mt-1 text-xs text-slate-400 max-w-sm">
                Click <strong>Simulate 3 Days</strong> above to open your store to daily customers and populate your sales chart.
              </p>
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="day" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} tickFormatter={(v) => `$${v}`} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                    formatter={(value: number) => formatMoney(value)}
                  />
                  <Bar dataKey="Revenue" fill="#f97316" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Expenses" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Profit" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        {/* Recent Operations */}
        <Card className="p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <Receipt className="h-4 w-4 text-sky-400" /> Recent Events
            </h3>
            <button
              onClick={() => navigate('/operations')}
              className="text-xs font-semibold text-sky-400 hover:text-sky-300"
            >
              View all
            </button>
          </div>
          <div className="space-y-2.5 flex-1">
            {(opsPage?.items ?? []).map((op) => {
              const delta = Number(op.balance_delta)
              return (
                <div
                  key={op.id}
                  onClick={() => navigate('/operations')}
                  className="cursor-pointer rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 transition hover:border-slate-700"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white truncate">
                      {formatOperationType(op.operation_type)}
                    </span>
                    <span
                      className={`font-mono-num text-xs font-bold ${
                        delta >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {formatSignedMoney(op.balance_delta)}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400 line-clamp-1">{op.description}</p>
                  <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-500">
                    <span>
                      {op.store_name} · {op.source}
                    </span>
                    <span>{formatDateTime(op.created_at)}</span>
                  </div>
                </div>
              )
            })}
            {(opsPage?.items ?? []).length === 0 && (
              <p className="text-xs text-slate-500">No operations recorded yet.</p>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
