import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, Info, RotateCcw, Sliders } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { invalidateKeys } from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card, ConfirmDialog } from '../components/ui/ui'
import { formatDateTime } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function DemandPage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const qc = useQueryClient()

  const [alpha, setAlpha] = useState('0.30')
  const [lookback, setLookback] = useState(5)
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false)

  const { data: profiles = [] } = useQuery({
    queryKey: queryKeys.demand.profiles(selectedStoreId),
    queryFn: () => api.getDemandProfiles(selectedStoreId),
  })
  const { data: logs = [] } = useQuery({
    queryKey: queryKeys.demand.logs(selectedStoreId),
    queryFn: () => api.getDemandLogs(selectedStoreId, 50),
  })

  const adaptMutation = useMutation({
    mutationFn: () =>
      api.adaptDemand({
        store_id: selectedStoreId,
        alpha,
        lookback_days: lookback,
      }),
    onSuccess: (res) => {
      void invalidateKeys(qc, [queryKeys.demand.all])
      notify(
        'success',
        `Adapted ${res.adapted_count} Forecast(s)`,
        `Updated using exponential smoothing (alpha=${res.alpha_used}) over ${res.lookback_days} day(s). Future simulations will use the new forecasts.`
      )
    },
    onError: (err) => {
      notify('error', 'Adaptation Failed', err instanceof ApiClientError ? err.message : 'Error')
    },
  })

  const resetMutation = useMutation({
    mutationFn: () => api.resetDemand({ store_id: selectedStoreId }),
    onSuccess: (res) => {
      setResetConfirmOpen(false)
      void invalidateKeys(qc, [queryKeys.demand.all])
      notify('info', 'Forecasts Reset', res.message)
    },
    onError: (err) => {
      setResetConfirmOpen(false)
      notify('error', 'Reset Failed', err instanceof ApiClientError ? err.message : 'Error')
    },
  })

  const chartData = profiles.slice(0, 10).map((p) => ({
    name: p.product_name.length > 14 ? `${p.product_name.slice(0, 13)}…` : p.product_name,
    Baseline: Number(p.base_demand),
    Adapted: Number(p.current_demand),
  }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <Activity className="h-6 w-6 text-sky-400" /> Demand Forecast Adaptation
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Adjust future customer demand forecasts from real past sales without changing past operations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs">
            <Sliders className="h-3.5 w-3.5 text-sky-400" />
            <span className="text-slate-400">Alpha:</span>
            <select
              value={alpha}
              onChange={(e) => setAlpha(e.target.value)}
              className="bg-transparent font-mono-num font-bold text-white focus:outline-none"
            >
              <option value="0.20" className="bg-slate-900">0.20 (Smooth)</option>
              <option value="0.30" className="bg-slate-900">0.30 (Default)</option>
              <option value="0.50" className="bg-slate-900">0.50 (Fast)</option>
            </select>
            <span className="text-slate-600">|</span>
            <span className="text-slate-400">Days:</span>
            <input
              type="number"
              min={1}
              max={30}
              value={lookback}
              onChange={(e) => setLookback(Math.max(1, Math.min(30, Number(e.target.value))))}
              className="w-12 bg-slate-950 rounded px-1.5 py-0.5 text-center font-mono-num text-white"
            />
          </div>

          <button
            onClick={() => adaptMutation.mutate()}
            disabled={adaptMutation.isPending}
            className="rounded-xl bg-sky-500 px-4 py-2.5 text-xs font-bold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            {adaptMutation.isPending ? 'Adapting...' : 'Adapt Forecasts Now'}
          </button>

          <button
            onClick={() => setResetConfirmOpen(true)}
            className="flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2.5 text-xs font-semibold text-slate-300 hover:bg-slate-800"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Baseline
          </button>
        </div>
      </div>

      {/* Honest Formula Explanation Card */}
      <div className="flex items-start gap-3 rounded-2xl border border-sky-500/25 bg-sky-950/20 p-4 text-xs text-sky-100 leading-relaxed">
        <Info className="h-4 w-4 shrink-0 text-sky-400 mt-0.5" />
        <div>
          <strong className="text-white">How this works (Exponential Smoothing — not an AI model):</strong>{' '}
          Each product&apos;s forecast updates using the statistical formula{' '}
          <code className="rounded bg-slate-900 px-1.5 py-0.5 font-mono-num text-sky-300">
            D_new = alpha × A + (1 − alpha) × D_old
          </code>
          , where <strong>A</strong> is average actual daily sales over the selected lookback window and{' '}
          <strong>D_old</strong> is the previous forecast. Past sales are never recalculated; only future simulated days use the updated forecast.
        </div>
      </div>

      {/* Baseline vs Adapted Chart */}
      {chartData.length > 0 && (
        <Card className="p-5">
          <h3 className="text-base font-bold text-white mb-4">Baseline vs Adapted Daily Demand</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#64748b" fontSize={10} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '12px',
                    fontSize: '12px',
                  }}
                />
                <Legend />
                <Bar dataKey="Baseline" fill="#475569" radius={[5, 5, 0, 0]} />
                <Bar dataKey="Adapted" fill="#38bdf8" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {/* Current Profiles Table */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h3 className="font-bold text-white text-sm">Active Demand Profiles</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/70 uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Store</th>
                <th className="px-4 py-3 text-right">Base Forecast</th>
                <th className="px-4 py-3 text-right">Current Forecast</th>
                <th className="px-4 py-3 text-right">Change vs Base</th>
                <th className="px-4 py-3 text-right">Alpha</th>
                <th className="px-4 py-3 text-right">Last Adapted Day</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {profiles.map((p) => {
                const pct = Number(p.change_vs_base_percent)
                return (
                  <tr key={p.id} className="hover:bg-slate-800/20">
                    <td className="px-4 py-3 font-semibold text-white">{p.product_name}</td>
                    <td className="px-4 py-3 text-slate-400">{p.store_name}</td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-400">
                      {p.base_demand} /day
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num font-bold text-sky-300">
                      {p.current_demand} /day
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Badge tone={pct > 0 ? 'emerald' : pct < 0 ? 'amber' : 'slate'}>
                        {pct > 0 ? `+${p.change_vs_base_percent}%` : `${p.change_vs_base_percent}%`}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                      {p.adaptation_factor}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-400">
                      {p.last_adapted_day > 0 ? `Day ${p.last_adapted_day}` : 'Baseline'}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Adaptation History Log */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h3 className="font-bold text-white text-sm">Adaptation History Log</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/70 uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3 text-right">Old Forecast</th>
                <th className="px-4 py-3 text-right">Actual Sales</th>
                <th className="px-4 py-3 text-right">New Forecast</th>
                <th className="px-4 py-3 text-right">Alpha</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No adaptations run yet. Simulate a few days and click &quot;Adapt Forecasts Now&quot;.
                  </td>
                </tr>
              ) : (
                logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-800/20">
                    <td className="px-4 py-3 font-semibold text-white">
                      {l.product_name}
                      <span className="ml-1 text-slate-500">({l.store_name})</span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-400">
                      {l.previous_demand}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-amber-300">
                      {l.actual_demand}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num font-bold text-sky-300">
                      {l.new_demand}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                      {l.adaptation_factor}
                    </td>
                    <td className="px-4 py-3 text-slate-300 max-w-md">{l.reason}</td>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                      {formatDateTime(l.created_at)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <ConfirmDialog
        open={resetConfirmOpen}
        title="Reset Demand Parameters to Baseline?"
        message="This will restore current_demand back to base_demand and reset alpha to 0.30. All past sales, operations, and adaptation history logs will be preserved."
        confirmLabel="Reset Parameters"
        confirmTone="amber"
        loading={resetMutation.isPending}
        onConfirm={() => resetMutation.mutate()}
        onCancel={() => setResetConfirmOpen(false)}
      />
    </div>
  )
}
