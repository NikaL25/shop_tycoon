import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowUpDown, Eye, Search } from 'lucide-react'
import { api } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { useLayoutContext } from '../components/layout/AppLayout'
import type { Operation } from '../types/api'
import { Badge, Card, Modal, PaginationBar } from '../components/ui/ui'
import {
  formatDateTime,
  formatMoney,
  formatOperationType,
  formatSignedMoney,
} from '../utils/format'

export function OperationsPage() {
  const { selectedStoreId } = useLayoutContext()
  const [search, setSearch] = useState('')
  const [opType, setOpType] = useState('')
  const [source, setSource] = useState('')
  const [sortBy, setSortBy] = useState('created_at')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(1)
  const [selectedOp, setSelectedOp] = useState<Operation | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.operations.list({
      storeId: selectedStoreId,
      opType,
      source,
      search,
      sortBy,
      sortDir,
      page,
    }),
    queryFn: () =>
      api.getOperations({
        store_id: selectedStoreId,
        operation_type: opType || undefined,
        source: source || undefined,
        search: search || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 15,
      }),
  })

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(col)
      setSortDir('desc')
    }
    setPage(1)
  }

  const typeTone = (t: string) => {
    if (t === 'sale') return 'emerald'
    if (t === 'purchase') return 'amber'
    if (t === 'owner_withdrawal') return 'violet'
    if (t === 'operating_expense') return 'rose'
    return 'sky'
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-white">Operations Audit Log</h1>
        <p className="mt-1 text-sm text-slate-400">
          Inspect every purchase, sale, expense, and withdrawal with exact balance and stock changes.
        </p>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder="Search description..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-white placeholder:text-slate-500"
            />
          </div>

          <select
            value={opType}
            onChange={(e) => {
              setOpType(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
          >
            <option value="">All Operation Types</option>
            <option value="sale">Customer Sales</option>
            <option value="purchase">Supplier Purchases</option>
            <option value="operating_expense">Operating Expenses</option>
            <option value="owner_withdrawal">Owner Withdrawals</option>
            <option value="initial_capital">Initial Capital</option>
          </select>

          <select
            value={source}
            onChange={(e) => {
              setSource(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
          >
            <option value="">All Sources</option>
            <option value="manual">Manual</option>
            <option value="simulation">Simulation</option>
            <option value="automation">Automation</option>
            <option value="system">System</option>
          </select>

          <div className="flex items-center justify-end text-xs text-slate-400">
            Total operations: <strong className="ml-1 text-white">{data?.total ?? 0}</strong>
          </div>
        </div>
      </Card>

      {/* Operations Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">
                  <button onClick={() => toggleSort('id')} className="flex items-center gap-1 hover:text-white">
                    ID <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Type & Source</th>
                <th className="px-4 py-3">Store</th>
                <th className="px-4 py-3">Summary</th>
                <th className="px-4 py-3 text-right">
                  <button
                    onClick={() => toggleSort('total_amount')}
                    className="ml-auto flex items-center gap-1 hover:text-white"
                  >
                    Cash Impact <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">Balance After</th>
                <th className="px-4 py-3">
                  <button
                    onClick={() => toggleSort('created_at')}
                    className="flex items-center gap-1 hover:text-white"
                  >
                    Date <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    Loading operations...
                  </td>
                </tr>
              ) : (data?.items ?? []).length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    No operations found matching your filters.
                  </td>
                </tr>
              ) : (
                data!.items.map((op) => {
                  const delta = Number(op.balance_delta)
                  return (
                    <tr key={op.id} className="hover:bg-slate-800/30 transition-colors">
                      <td className="px-4 py-3 font-mono-num text-xs text-slate-400">#{op.id}</td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone={typeTone(op.operation_type)}>
                            {formatOperationType(op.operation_type)}
                          </Badge>
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-slate-400">
                            {op.source}
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-300">{op.store_name}</td>
                      <td className="px-4 py-3 text-xs text-slate-200 max-w-xs truncate">
                        {op.description}
                        {op.items.length > 0 && (
                          <span className="ml-1.5 text-slate-500">({op.items.length} line item(s))</span>
                        )}
                      </td>
                      <td
                        className={`px-4 py-3 text-right font-mono-num font-bold ${
                          delta >= 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {formatSignedMoney(op.balance_delta)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono-num text-xs text-slate-300">
                        {formatMoney(op.balance_after)}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400 whitespace-nowrap">
                        {formatDateTime(op.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => setSelectedOp(op)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-800"
                        >
                          <Eye className="h-3.5 w-3.5" /> Inspect
                        </button>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
        {data && (
          <PaginationBar
            page={data.page}
            totalPages={data.total_pages}
            total={data.total}
            onPageChange={setPage}
          />
        )}
      </Card>

      {/* Operation Detail Modal */}
      <Modal
        open={Boolean(selectedOp)}
        onClose={() => setSelectedOp(null)}
        title={selectedOp ? `Operation #${selectedOp.id} — ${formatOperationType(selectedOp.operation_type)}` : ''}
        subtitle={selectedOp ? `${selectedOp.store_name} · ${formatDateTime(selectedOp.created_at)}` : ''}
        maxWidth="max-w-2xl"
      >
        {selectedOp && (
          <div className="space-y-4 text-sm">
            <p className="rounded-xl bg-slate-950 p-3 text-xs text-slate-300 border border-slate-800">
              {selectedOp.description}
            </p>

            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                <span className="text-slate-400">Balance Before</span>
                <p className="mt-1 font-mono-num text-sm font-bold text-slate-200">
                  {formatMoney(selectedOp.balance_before)}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                <span className="text-slate-400">Cash Impact</span>
                <p
                  className={`mt-1 font-mono-num text-sm font-bold ${
                    Number(selectedOp.balance_delta) >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {formatSignedMoney(selectedOp.balance_delta)}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                <span className="text-slate-400">Balance After</span>
                <p className="mt-1 font-mono-num text-sm font-bold text-white">
                  {formatMoney(selectedOp.balance_after)}
                </p>
              </div>
            </div>

            {selectedOp.items.length > 0 && (
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                  Affected Products & Stock Changes
                </h4>
                <div className="overflow-x-auto rounded-xl border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-950 text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Product</th>
                        <th className="px-3 py-2 text-right">Qty</th>
                        <th className="px-3 py-2 text-right">Unit Price</th>
                        <th className="px-3 py-2 text-right">Cost Snapshot</th>
                        <th className="px-3 py-2 text-right">Stock Change</th>
                        <th className="px-3 py-2 text-right">Line Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {selectedOp.items.map((it) => (
                        <tr key={it.id}>
                          <td className="px-3 py-2 font-medium text-white">{it.product_name}</td>
                          <td className="px-3 py-2 text-right font-mono-num">{it.quantity}</td>
                          <td className="px-3 py-2 text-right font-mono-num">
                            {formatMoney(it.unit_price)}
                          </td>
                          <td className="px-3 py-2 text-right font-mono-num text-slate-400">
                            {formatMoney(it.unit_cost_snapshot)}
                          </td>
                          <td className="px-3 py-2 text-right font-mono-num text-sky-300">
                            {it.stock_before} → {it.stock_after}
                          </td>
                          <td className="px-3 py-2 text-right font-mono-num font-bold text-white">
                            {formatMoney(it.total_amount)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  )
}
