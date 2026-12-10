import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bot, Play, Plus, Power, Trash2 } from 'lucide-react'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { invalidateKeys, useRunAutomationCheck, useStores } from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card, Modal } from '../components/ui/ui'
import { formatDateTime, formatMoney } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function AutomationPage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const qc = useQueryClient()
  const { data: stores = [] } = useStores()

  const { data: productsPage } = useQuery({
    queryKey: queryKeys.products.catalog(),
    queryFn: () => api.getProducts({ page_size: 100 }),
  })
  const { data: rules = [] } = useQuery({
    queryKey: queryKeys.automation.rules(selectedStoreId),
    queryFn: () => api.getAutomationRules(selectedStoreId),
  })
  const { data: logs = [] } = useQuery({
    queryKey: queryKeys.automation.logs(selectedStoreId),
    queryFn: () => api.getAutomationLogs(selectedStoreId, 50),
  })

  const [createOpen, setCreateOpen] = useState(false)
  const [name, setName] = useState('Auto-Restock Artisan Coffee')
  const [storeId, setStoreId] = useState<number>(selectedStoreId ?? stores[0]?.id ?? 1)
  const [productId, setProductId] = useState<number>(1)
  const [minQty, setMinQty] = useState(10)
  const [reorderQty, setReorderQty] = useState(30)

  const createRule = useMutation({
    mutationFn: api.createAutomationRule,
    onSuccess: (r) => {
      void invalidateKeys(qc, [queryKeys.automation.all])
      setCreateOpen(false)
      notify('success', 'Rule Created', `"${r.name}" will reorder ${r.reorder_quantity}x ${r.product_name} when stock < ${r.minimum_quantity}.`)
    },
    onError: (err) => {
      notify('error', 'Rule Error', err instanceof ApiClientError ? err.message : 'Error')
    },
  })

  const toggleRule = useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      api.updateAutomationRule(id, { is_active }),
    onSuccess: () => {
      void invalidateKeys(qc, [queryKeys.automation.all])
      notify('info', 'Rule Updated', 'Automation rule status changed.')
    },
  })

  const deleteRule = useMutation({
    mutationFn: api.deleteAutomationRule,
    onSuccess: () => {
      void invalidateKeys(qc, [queryKeys.automation.all])
      notify('info', 'Rule Deleted', 'Automation rule removed.')
    },
  })

  const runCheckMutation = useRunAutomationCheck()
  const runCheck = {
    isPending: runCheckMutation.isPending,
    mutate: () =>
      runCheckMutation.mutate(selectedStoreId, {
        onSuccess: (res) => {
          notify(
            res.failed_count > 0 ? 'info' : 'success',
            'Automation Check Complete',
            `Checked ${res.checked_rules} rule(s): ${res.executed_count} executed, ${res.failed_count} failed, ${res.skipped_count} healthy.`
          )
        },
        onError: (err) => {
          notify('error', 'Check Failed', err instanceof ApiClientError ? err.message : 'Error')
        },
      }),
  }

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault()
    createRule.mutate({
      name,
      store_id: storeId || stores[0]?.id || 1,
      product_id: productId || productsPage?.items[0]?.id || 1,
      minimum_quantity: minQty,
      reorder_quantity: reorderQty,
      is_active: true,
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <Bot className="h-6 w-6 text-violet-400" /> Auto-Reorder Automation
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Automatically order stock through PurchaseService whenever inventory drops below your threshold.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={() => runCheck.mutate()}
            disabled={runCheck.isPending}
            className="flex items-center gap-1.5 rounded-xl border border-violet-500/40 bg-violet-500/15 px-4 py-2.5 text-sm font-semibold text-violet-200 hover:bg-violet-500/25 disabled:opacity-50"
          >
            <Play className="h-4 w-4 fill-current" />
            {runCheck.isPending ? 'Checking Rules...' : 'Run Rules Check Now'}
          </button>
          <button
            onClick={() => {
              setStoreId(selectedStoreId ?? stores[0]?.id ?? 1)
              setProductId(productsPage?.items[0]?.id ?? 1)
              setCreateOpen(true)
            }}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-slate-950 hover:bg-emerald-400"
          >
            <Plus className="h-4 w-4" /> New Rule
          </button>
        </div>
      </div>

      {/* Rules List */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h3 className="font-bold text-white text-sm">Configured Reorder Rules ({rules.length})</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Rule Name</th>
                <th className="px-4 py-3">Store & Product</th>
                <th className="px-4 py-3">Condition</th>
                <th className="px-4 py-3 text-right">Current Stock</th>
                <th className="px-4 py-3 text-right">Order Cost</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {rules.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No automation rules yet. Create one like: &quot;If Artisan Coffee &lt; 10, reorder 30 units&quot;.
                  </td>
                </tr>
              ) : (
                rules.map((rule) => (
                  <tr key={rule.id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3 font-semibold text-white">{rule.name}</td>
                    <td className="px-4 py-3 text-xs">
                      <p className="text-slate-200 font-medium">{rule.product_name}</p>
                      <p className="text-slate-500">{rule.store_name}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      If stock &lt; <strong className="text-amber-300">{rule.minimum_quantity}</strong> → order{' '}
                      <strong className="text-emerald-300">{rule.reorder_quantity}</strong>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num">
                      <span
                        className={`font-bold ${
                          rule.needs_reorder ? 'text-rose-400' : 'text-emerald-400'
                        }`}
                      >
                        {rule.current_stock}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-200">
                      {formatMoney(rule.estimated_order_cost)}
                    </td>
                    <td className="px-4 py-3">
                      {!rule.is_active ? (
                        <Badge tone="slate">Paused</Badge>
                      ) : rule.needs_reorder ? (
                        <Badge tone="amber">Ready to Trigger</Badge>
                      ) : (
                        <Badge tone="emerald">Monitoring</Badge>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => toggleRule.mutate({ id: rule.id, is_active: !rule.is_active })}
                          className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
                          title={rule.is_active ? 'Pause rule' : 'Enable rule'}
                        >
                          <Power className={`h-3.5 w-3.5 ${rule.is_active ? 'text-emerald-400' : 'text-slate-500'}`} />
                        </button>
                        <button
                          onClick={() => deleteRule.mutate(rule.id)}
                          className="rounded-lg border border-slate-700 p-1.5 text-rose-400 hover:bg-rose-950/50"
                          title="Delete rule"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Execution Logs */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h3 className="font-bold text-white text-sm">Automation Execution History</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/70 uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Rule</th>
                <th className="px-4 py-3">Store / Product</th>
                <th className="px-4 py-3 text-right">Stock at Check</th>
                <th className="px-4 py-3 text-right">Qty</th>
                <th className="px-4 py-3 text-right">Cost</th>
                <th className="px-4 py-3">Result</th>
                <th className="px-4 py-3">Details / Reason</th>
                <th className="px-4 py-3">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    No automation triggers recorded yet.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-800/20">
                    <td className="px-4 py-3 font-semibold text-white">{log.rule_name}</td>
                    <td className="px-4 py-3 text-slate-300">
                      {log.product_name} <span className="text-slate-500">({log.store_name})</span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                      {log.stock_at_check}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-white">
                      {log.requested_quantity}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-amber-300">
                      {formatMoney(log.estimated_cost)}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={log.status === 'EXECUTED' ? 'emerald' : 'rose'}>
                        {log.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-slate-300 max-w-sm">{log.message}</td>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                      {formatDateTime(log.created_at)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* New Rule Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Auto-Reorder Rule"
        subtitle="When stock falls below Minimum Quantity, the system places a real order via PurchaseService."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Rule Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Store</label>
              <select
                value={storeId}
                onChange={(e) => setStoreId(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                {stores.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Product</label>
              <select
                value={productId}
                onChange={(e) => setProductId(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                {(productsPage?.items ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({formatMoney(p.base_purchase_price)})
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Trigger When Stock Below
              </label>
              <input
                type="number"
                min={1}
                max={1000}
                required
                value={minQty}
                onChange={(e) => setMinQty(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono-num text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Reorder Quantity
              </label>
              <input
                type="number"
                min={1}
                max={2000}
                required
                value={reorderQty}
                onChange={(e) => setReorderQty(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono-num text-white"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createRule.isPending}
              className="rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
            >
              {createRule.isPending ? 'Creating...' : 'Save Rule'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
