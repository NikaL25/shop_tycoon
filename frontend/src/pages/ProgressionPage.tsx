import React, { useState } from 'react'
import { Building2, CheckCircle2, Lock, Plus, Rocket, Sparkles } from 'lucide-react'
import { ApiClientError } from '../services/api'
import {
  useCreateStore,
  useNetworkAnalytics,
  useProgression,
  useUpgradeStage,
} from '../hooks/useShopData'
import { Badge, Card, Modal } from '../components/ui/ui'
import { formatMoney, formatStoreType } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function ProgressionPage() {
  const { notify } = useToast()
  const { data: progression } = useProgression()
  const { data: network } = useNetworkAnalytics()
  const upgradeStage = useUpgradeStage()
  const createStore = useCreateStore()

  const [branchOpen, setBranchOpen] = useState(false)
  const [branchName, setBranchName] = useState('Downtown Express Market')
  const [branchCapital, setBranchCapital] = useState('1200.00')

  const handleUpgrade = () => {
    upgradeStage.mutate(undefined, {
      onSuccess: (res) => {
        notify(
          'success',
          `Congratulations! Unlocked ${res.current_stage_title}`,
          'Your store layout, traffic multiplier, and business capabilities have been upgraded!'
        )
      },
      onError: (err) => {
        notify('error', 'Upgrade Locked', err instanceof ApiClientError ? err.message : 'Error')
      },
    })
  }

  const handleCreateBranch = (e: React.FormEvent) => {
    e.preventDefault()
    createStore.mutate(
      { name: branchName, initial_capital: branchCapital },
      {
        onSuccess: (store) => {
          setBranchOpen(false)
          setBranchName('')
          notify(
            'success',
            `Opened ${store.name}!`,
            `New branch initialized with ${formatMoney(store.cash_balance)} capital and its own independent inventory & demand profiles.`
          )
        },
        onError: (err) => {
          notify('error', 'Cannot Open Branch', err instanceof ApiClientError ? err.message : 'Error')
        },
      }
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <Rocket className="h-6 w-6 text-violet-400" /> Business Growth & Retail Network
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Grow from a Street Stall to a Neighborhood Shop and expand into a multi-branch Retail Chain.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          {progression?.can_upgrade && (
            <button
              onClick={handleUpgrade}
              disabled={upgradeStage.isPending}
              className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-violet-500 to-emerald-500 px-5 py-2.5 text-sm font-bold text-slate-950 shadow-lg hover:opacity-95"
            >
              <Sparkles className="h-4 w-4" />
              {upgradeStage.isPending
                ? 'Upgrading...'
                : `Upgrade to ${progression.next_stage_title}`}
            </button>
          )}
          <button
            onClick={() => setBranchOpen(true)}
            disabled={!progression?.can_open_new_store}
            className="flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-4 py-2.5 text-sm font-semibold text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Plus className="h-4 w-4" /> Open New Store Branch
          </button>
        </div>
      </div>

      {/* 3-Stage Progression Cards */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {(progression?.stages ?? []).map((st, idx) => (
          <Card
            key={st.stage}
            className={`p-5 flex flex-col justify-between ${
              st.is_current
                ? 'border-violet-500/70 bg-gradient-to-b from-violet-950/30 to-slate-900'
                : st.unlocked
                  ? 'border-emerald-500/30'
                  : 'opacity-90'
            }`}
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Stage {idx + 1}
                </span>
                {st.is_current ? (
                  <Badge tone="violet">Current Stage</Badge>
                ) : st.unlocked ? (
                  <Badge tone="emerald">Completed</Badge>
                ) : (
                  <Badge tone="slate">
                    <Lock className="h-3 w-3" /> Locked
                  </Badge>
                )}
              </div>

              <h3 className="mt-2 text-lg font-extrabold text-white">{st.title}</h3>
              <p className="mt-1 text-xs text-slate-400">{st.subtitle}</p>

              {/* Unlocked Perks */}
              <div className="mt-4 space-y-1.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                  Unlocked Features
                </p>
                {st.perks.map((perk) => (
                  <p key={perk} className="text-xs text-slate-300 flex items-start gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400 mt-0.5" />
                    <span>{perk}</span>
                  </p>
                ))}
              </div>

              {/* Milestone Conditions */}
              {st.conditions.length > 0 && (
                <div className="mt-5 space-y-2.5 border-t border-slate-800 pt-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Unlock Requirements
                  </p>
                  {st.conditions.map((cond) => (
                    <div key={cond.key}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className={cond.met ? 'text-emerald-300 font-medium' : 'text-slate-300'}>
                          {cond.met ? '✓ ' : ''}
                          {cond.label}
                        </span>
                        <span className="font-mono-num text-slate-200">
                          {cond.current_value} / {cond.target_value}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className={`h-full rounded-full transition-all ${
                            cond.met ? 'bg-emerald-400' : 'bg-violet-500'
                          }`}
                          style={{ width: `${cond.progress_percent}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        ))}
      </div>

      {/* Multi-Store Network Analytics */}
      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <Building2 className="h-4 w-4 text-emerald-400" /> Retail Network Analytics (
              {network?.total_stores ?? 0} / {progression?.max_stores_allowed ?? 1} Stores)
            </h3>
            <p className="text-xs text-slate-400">
              Combined performance across all stores. Each branch tracks independent cash, stock, automation, and demand.
            </p>
          </div>
          {network && (
            <div className="flex flex-wrap gap-3 text-xs font-mono-num">
              <span className="text-emerald-400 font-bold">
                Total Cash: {formatMoney(network.total_cash_balance)}
              </span>
              <span className="text-amber-300 font-bold">
                Total Revenue: {formatMoney(network.total_revenue)}
              </span>
              <span className="text-sky-300 font-bold">
                Total Net Profit: {formatMoney(network.total_net_profit)}
              </span>
            </div>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/70 uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Store Name</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3 text-right">Cash Balance</th>
                <th className="px-4 py-3 text-right">Revenue</th>
                <th className="px-4 py-3 text-right">Net Profit</th>
                <th className="px-4 py-3 text-right">Inventory Value</th>
                <th className="px-4 py-3 text-right">Units</th>
                <th className="px-4 py-3 text-right">Sales</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {(network?.stores ?? []).map((row) => (
                <tr key={row.store_id} className="hover:bg-slate-800/20">
                  <td className="px-4 py-3 font-bold text-white">{row.store_name}</td>
                  <td className="px-4 py-3">
                    <Badge tone="sky">
                      Lvl {row.level} · {formatStoreType(row.store_type)}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num font-bold text-emerald-400">
                    {formatMoney(row.cash_balance)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num text-amber-300">
                    {formatMoney(row.revenue)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num text-sky-300">
                    {formatMoney(row.net_profit)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num text-slate-200">
                    {formatMoney(row.inventory_value)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                    {row.units_in_stock}
                  </td>
                  <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                    {row.sales_count}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Open New Store Branch Modal */}
      <Modal
        open={branchOpen}
        onClose={() => setBranchOpen(false)}
        title="Open New Retail Chain Branch"
        subtitle="Creates an independent store with its own ledger, inventory, automation rules, and demand forecasts."
      >
        <form onSubmit={handleCreateBranch} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Branch Name</label>
            <input
              required
              value={branchName}
              onChange={(e) => setBranchName(e.target.value)}
              placeholder="e.g. Harbor Plaza Market"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Opening Capital Investment ($)
            </label>
            <input
              type="number"
              step="50"
              min="100"
              max="50000"
              required
              value={branchCapital}
              onChange={(e) => setBranchCapital(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono-num text-white"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setBranchOpen(false)}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createStore.isPending}
              className="rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
            >
              {createStore.isPending ? 'Opening...' : 'Launch Branch'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
