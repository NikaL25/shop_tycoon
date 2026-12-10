import React, { useState } from 'react'
import {
  AlertCircle,
  Banknote,
  CheckCircle2,
  Coins,
  Info,
  Package,
  RefreshCw,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
  Wallet,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiClientError } from '../services/api'
import {
  useCreateExpense,
  useCreateWithdrawal,
  useDailyFinance,
  useFinanceSummary,
  useReconciliation,
  useStores,
} from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card, KpiCard, Modal } from '../components/ui/ui'
import { formatDateTime, formatMoney } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function FinancePage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const { data: stores = [] } = useStores()
  const { data: summary } = useFinanceSummary(selectedStoreId)
  const { data: daily = [] } = useDailyFinance(selectedStoreId)
  const { data: recon, refetch: refetchRecon, isFetching: checkingRecon } = useReconciliation(selectedStoreId)

  const [withdrawOpen, setWithdrawOpen] = useState(false)
  const [expenseOpen, setExpenseOpen] = useState(false)

  const defaultStoreId = selectedStoreId ?? stores[0]?.id ?? 1
  const [wStoreId, setWStoreId] = useState<number>(defaultStoreId)
  const [wAmount, setWAmount] = useState('100.00')
  const [wDesc, setWDesc] = useState('Owner personal payout')

  const [eStoreId, setEStoreId] = useState<number>(defaultStoreId)
  const [eAmount, setEAmount] = useState('25.00')
  const [eDesc, setEDesc] = useState('Local neighborhood flyers')

  const createWithdrawal = useCreateWithdrawal()
  const createExpense = useCreateExpense()

  const handleWithdraw = (e: React.FormEvent) => {
    e.preventDefault()
    createWithdrawal.mutate(
      { store_id: wStoreId || defaultStoreId, amount: wAmount, description: wDesc },
      {
        onSuccess: (op) => {
          setWithdrawOpen(false)
          notify(
            'success',
            'Owner Withdrawal Completed',
            `Withdrew ${formatMoney(op.total_amount)}. Store cash is now ${formatMoney(op.balance_after)}. Net profit was not affected.`
          )
        },
        onError: (err) => {
          notify('error', 'Withdrawal Declined', err instanceof ApiClientError ? err.message : 'Error')
        },
      }
    )
  }

  const handleExpense = (e: React.FormEvent) => {
    e.preventDefault()
    createExpense.mutate(
      { store_id: eStoreId || defaultStoreId, amount: eAmount, description: eDesc },
      {
        onSuccess: (op) => {
          setExpenseOpen(false)
          notify(
            'success',
            'Operating Expense Recorded',
            `Paid ${formatMoney(op.total_amount)} for "${op.description}".`
          )
        },
        onError: (err) => {
          notify('error', 'Expense Failed', err instanceof ApiClientError ? err.message : 'Error')
        },
      }
    )
  }

  const chartData = daily.map((d) => ({
    day: `Day ${d.day_number}`,
    Revenue: Number(d.revenue),
    GrossProfit: Number(d.gross_profit),
    NetProfit: Number(d.net_profit),
  }))

  return (
    <div className="space-y-6">
      {/* Header + Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white">Finance & Accounting Audit</h1>
          <p className="mt-1 text-sm text-slate-400">
            Clear separation between Cash Flow, Inventory Value, Accrual Profit, and Owner Withdrawals.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={() => {
              setEStoreId(selectedStoreId ?? stores[0]?.id ?? 1)
              setExpenseOpen(true)
            }}
            className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-slate-800"
          >
            <TrendingDown className="h-4 w-4 text-rose-400" /> Record Expense
          </button>
          <button
            onClick={() => {
              setWStoreId(selectedStoreId ?? stores[0]?.id ?? 1)
              setWithdrawOpen(true)
            }}
            className="flex items-center gap-1.5 rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-bold text-slate-950 hover:bg-amber-400"
          >
            <Banknote className="h-4 w-4" /> Take Owner Payout
          </button>
        </div>
      </div>

      {/* Primary Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Cash Balance"
          value={formatMoney(summary?.cash_balance)}
          subtext={`Opening capital: ${formatMoney(summary?.initial_capital)}`}
          accent="emerald"
          icon={<Wallet className="h-5 w-5 text-emerald-400" />}
        />
        <KpiCard
          label="Revenue"
          value={formatMoney(summary?.revenue)}
          subtext={`COGS: ${formatMoney(summary?.cogs)} · Gross Profit: ${formatMoney(summary?.gross_profit)}`}
          accent="amber"
          icon={<TrendingUp className="h-5 w-5 text-amber-400" />}
        />
        <KpiCard
          label="Net Profit (P&L)"
          value={formatMoney(summary?.net_profit)}
          subtext={`Operating expenses: ${formatMoney(summary?.operating_expenses)}`}
          accent={Number(summary?.net_profit ?? 0) >= 0 ? 'sky' : 'rose'}
          icon={<Coins className="h-5 w-5 text-sky-400" />}
        />
        <KpiCard
          label="Owner Withdrawals"
          value={formatMoney(summary?.owner_withdrawals)}
          subtext="Tracked separately (not a business expense)"
          accent="violet"
          icon={<Banknote className="h-5 w-5 text-violet-400" />}
        />
      </div>

      {/* Detailed P&L + Balance Sheet Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="text-base font-bold text-white">Profit & Loss Statement (Accrual)</h3>
          <p className="mt-0.5 text-xs text-slate-400">
            Profit is calculated when products are sold, not when stock is bought.
          </p>
          <div className="mt-4 space-y-2.5 text-sm">
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-300">Sales Revenue</span>
              <span className="font-mono-num font-bold text-emerald-400">
                {formatMoney(summary?.revenue)}
              </span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-400">− Cost of Goods Sold (COGS)</span>
              <span className="font-mono-num text-rose-300">
                −{formatMoney(summary?.cogs)}
              </span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2 font-semibold">
              <span className="text-white">= Gross Profit ({summary?.gross_margin_percent ?? '0'}%)</span>
              <span className="font-mono-num text-white">
                {formatMoney(summary?.gross_profit)}
              </span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-400">− Operating Expenses (Rent, Utilities, Promo)</span>
              <span className="font-mono-num text-rose-300">
                −{formatMoney(summary?.operating_expenses)}
              </span>
            </div>
            <div className="flex justify-between pt-1 text-base font-extrabold">
              <span className="text-sky-300">= Net Profit</span>
              <span className="font-mono-num text-sky-300">
                {formatMoney(summary?.net_profit)}
              </span>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-base font-bold text-white">Cash Flow & Stock Position</h3>
          <p className="mt-0.5 text-xs text-slate-400">
            How every dollar entered and left your store cash register.
          </p>
          <div className="mt-4 space-y-2.5 text-sm">
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-300">+ Initial Capital</span>
              <span className="font-mono-num text-slate-200">{formatMoney(summary?.initial_capital)}</span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-300">+ Cash from Sales</span>
              <span className="font-mono-num text-emerald-400">+{formatMoney(summary?.revenue)}</span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-400">− Supplier Purchases (Moves to Inventory)</span>
              <span className="font-mono-num text-amber-300">−{formatMoney(summary?.purchases_total)}</span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-400">− Operating Expenses</span>
              <span className="font-mono-num text-rose-300">−{formatMoney(summary?.operating_expenses)}</span>
            </div>
            <div className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-400">− Owner Withdrawals</span>
              <span className="font-mono-num text-violet-300">−{formatMoney(summary?.owner_withdrawals)}</span>
            </div>
            <div className="flex justify-between pt-1 text-base font-extrabold">
              <span className="text-emerald-400">= Current Cash Balance</span>
              <span className="font-mono-num text-emerald-400">
                {formatMoney(summary?.cash_balance)}
              </span>
            </div>
            <div className="mt-2 flex items-center justify-between rounded-xl bg-slate-950/70 px-3 py-2 text-xs">
              <span className="flex items-center gap-1.5 text-slate-300">
                <Package className="h-3.5 w-3.5 text-amber-400" /> Current Inventory Value (Asset)
              </span>
              <span className="font-mono-num font-bold text-amber-300">
                {formatMoney(summary?.inventory_value)}
              </span>
            </div>
          </div>
        </Card>
      </div>

      {/* Plain-English Accounting Explanation */}
      {summary?.accounting_explanation && (
        <div className="flex items-start gap-3 rounded-2xl border border-sky-500/25 bg-sky-950/20 p-4 text-xs text-sky-100 leading-relaxed">
          <Info className="h-4 w-4 shrink-0 text-sky-400 mt-0.5" />
          <p>{summary.accounting_explanation}</p>
        </div>
      )}

      {/* Daily Profit Trend Chart */}
      {chartData.length > 0 && (
        <Card className="p-5">
          <h3 className="text-base font-bold text-white mb-4">Daily Revenue & Profit Trend</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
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
                  formatter={(v: number) => formatMoney(v)}
                />
                <Area type="monotone" dataKey="Revenue" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.18} />
                <Area type="monotone" dataKey="GrossProfit" stroke="#38bdf8" fill="#38bdf8" fillOpacity={0.16} />
                <Area type="monotone" dataKey="NetProfit" stroke="#10b981" fill="#10b981" fillOpacity={0.22} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {/* 6-Point Live Financial Reconciliation Audit */}
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                recon?.is_balanced
                  ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                  : 'bg-rose-500/15 text-rose-400 border border-rose-500/30'
              }`}
            >
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-bold text-white">Financial Reconciliation Audit</h3>
                <Badge tone={recon?.is_balanced ? 'emerald' : 'rose'}>
                  {recon?.is_balanced ? 'ALL CHECKS PASSED' : 'DISCREPANCY DETECTED'}
                </Badge>
              </div>
              <p className="text-xs text-slate-400">
                {recon?.summary_note} {recon ? `· Last verified ${formatDateTime(recon.checked_at)}` : ''}
              </p>
            </div>
          </div>
          <button
            onClick={() => refetchRecon()}
            disabled={checkingRecon}
            className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${checkingRecon ? 'animate-spin' : ''}`} />
            Re-run Audit
          </button>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {(recon?.checks ?? []).map((chk) => (
            <div
              key={chk.check_name}
              className={`rounded-xl border p-3.5 text-xs ${
                chk.passed
                  ? 'border-emerald-500/25 bg-emerald-950/10'
                  : 'border-rose-500/40 bg-rose-950/20'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-white flex items-center gap-1.5">
                  {chk.passed ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-rose-400" />
                  )}
                  {chk.check_name}
                </span>
                <span className="font-mono-num text-[11px] text-slate-300">Diff: {chk.difference}</span>
              </div>
              <p className="mt-1.5 text-slate-400">{chk.note}</p>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] font-mono-num text-slate-300">
                <span>Expected: {chk.expected}</span>
                <span>Actual: {chk.actual}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Owner Withdrawal Modal */}
      <Modal
        open={withdrawOpen}
        onClose={() => setWithdrawOpen(false)}
        title="Take Owner Payout (Withdrawal)"
        subtitle="Withdraw cash from a store for yourself. This lowers store cash but does NOT reduce Net Profit."
      >
        <form onSubmit={handleWithdraw} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Store</label>
            <select
              value={wStoreId}
              onChange={(e) => setWStoreId(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              {stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} (Available: {formatMoney(s.cash_balance)})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Amount ($)</label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={wAmount}
              onChange={(e) => setWAmount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono-num text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Note</label>
            <input
              required
              value={wDesc}
              onChange={(e) => setWDesc(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setWithdrawOpen(false)}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createWithdrawal.isPending}
              className="rounded-xl bg-amber-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-amber-400"
            >
              {createWithdrawal.isPending ? 'Processing...' : 'Confirm Payout'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Operating Expense Modal */}
      <Modal
        open={expenseOpen}
        onClose={() => setExpenseOpen(false)}
        title="Record Operating Expense"
        subtitle="Rent, repairs, utilities, or marketing costs reduce both Cash Balance and Net Profit."
      >
        <form onSubmit={handleExpense} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Store</label>
            <select
              value={eStoreId}
              onChange={(e) => setEStoreId(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              {stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} (Available: {formatMoney(s.cash_balance)})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Amount ($)</label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={eAmount}
              onChange={(e) => setEAmount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono-num text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Description</label>
            <input
              required
              value={eDesc}
              onChange={(e) => setEDesc(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setExpenseOpen(false)}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createExpense.isPending}
              className="rounded-xl bg-rose-500 px-4 py-2 text-sm font-bold text-white hover:bg-rose-400"
            >
              {createExpense.isPending ? 'Saving...' : 'Pay Expense'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
