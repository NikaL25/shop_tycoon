import React, { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Minus, Play, Plus, ShoppingBag, Trash2 } from 'lucide-react'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { useCreateSale, useRunSimulation, useStores } from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card } from '../components/ui/ui'
import { formatMoney, getProductEmoji } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function SalesPage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const { data: stores = [] } = useStores()
  const [storeId, setStoreId] = useState<number | null>(selectedStoreId)
  const activeStore = stores.find((s) => s.id === (storeId ?? selectedStoreId)) ?? stores[0]

  const [basket, setBasket] = useState<Record<number, number>>({})
  const [simDays, setSimDays] = useState(5)
  const [seed, setSeed] = useState('42')

  const { data: invPage } = useQuery({
    queryKey: queryKeys.inventory.pos(activeStore?.id),
    queryFn: () => api.getInventory({ store_id: activeStore?.id, page_size: 100 }),
    enabled: Boolean(activeStore?.id),
  })

  const createSale = useCreateSale()
  const runSim = useRunSimulation()

  const adjustBasket = (productId: number, delta: number) => {
    setBasket((prev) => {
      const next = (prev[productId] ?? 0) + delta
      if (next <= 0) {
        const copy = { ...prev }
        delete copy[productId]
        return copy
      }
      return { ...prev, [productId]: next }
    })
  }

  const basketLines = useMemo(() => {
    const all = invPage?.items ?? []
    return Object.entries(basket)
      .map(([pid, qty]) => {
        const item = all.find((i) => i.product_id === Number(pid))
        if (!item) return null
        return {
          item,
          qty,
          subtotal: Number(item.base_selling_price) * qty,
          exceedsStock: qty > item.quantity,
        }
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)
  }, [basket, invPage?.items])

  const basketTotal = basketLines.reduce((acc, l) => acc + l.subtotal, 0)
  const hasStockWarning = basketLines.some((l) => l.exceedsStock)

  const handleCheckout = () => {
    if (!activeStore || basketLines.length === 0) return
    createSale.mutate(
      {
        store_id: activeStore.id,
        items: basketLines.map((l) => ({ product_id: l.item.product_id, quantity: l.qty })),
        description: `Manual POS checkout (${basketLines.length} product line(s))`,
      },
      {
        onSuccess: (op) => {
          setBasket({})
          notify(
            'success',
            'Sale Completed!',
            `Collected ${formatMoney(op.total_amount)}. Cash balance is now ${formatMoney(op.balance_after)}.`
          )
        },
        onError: (err) => {
          notify(
            'error',
            'Sale Rejected (Atomic Protection)',
            err instanceof ApiClientError ? err.message : 'Unable to complete sale.'
          )
        },
      }
    )
  }

  const handleBatchSim = () => {
    const parsedSeed = seed.trim() ? Number(seed.trim()) : null
    runSim.mutate(
      { days: simDays, seed: parsedSeed, run_automation_daily: true },
      {
        onSuccess: (res) => {
          notify(
            'success',
            `Simulated Days ${res.start_day}–${res.end_day}`,
            `${res.total_successful_sales} sales, ${res.total_missed_sales} missed demands, ${formatMoney(res.total_revenue)} revenue.`
          )
        },
        onError: (err) => {
          notify('error', 'Simulation Failed', err instanceof ApiClientError ? err.message : 'Error')
        },
      }
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <ShoppingBag className="h-6 w-6 text-sky-400" /> Point of Sale & Traffic Simulator
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Ring up direct customer purchases or simulate multiple busy store days at once.
          </p>
        </div>

        <select
          value={activeStore?.id ?? ''}
          onChange={(e) => setStoreId(Number(e.target.value))}
          className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-semibold text-white"
        >
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} ({s.total_units_in_stock} units in stock)
            </option>
          ))}
        </select>
      </div>

      {/* Multi-Day Traffic Generator Banner */}
      <Card className="p-4 border-emerald-500/30 bg-gradient-to-r from-emerald-950/40 via-slate-900 to-slate-900">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h3 className="text-sm font-bold text-white">Generate Multi-Day Customer Flow</h3>
            <p className="text-xs text-slate-400">
              Creates real sales through SalesService using each product&apos;s current demand forecast. Same seed = identical results.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-xs text-slate-400">Days:</label>
            <input
              type="number"
              min={1}
              max={30}
              value={simDays}
              onChange={(e) => setSimDays(Math.max(1, Math.min(30, Number(e.target.value))))}
              className="w-16 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm font-mono-num text-white"
            />
            <label className="text-xs text-slate-400">Seed:</label>
            <input
              type="text"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              placeholder="Random"
              className="w-24 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm font-mono-num text-white"
            />
            <button
              onClick={handleBatchSim}
              disabled={runSim.isPending}
              className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              {runSim.isPending ? 'Running...' : 'Run Simulation'}
            </button>
          </div>
        </div>
      </Card>

      {/* POS Grid + Customer Basket */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:col-span-2">
          {(invPage?.items ?? []).map((item) => {
            const qty = basket[item.product_id] ?? 0
            return (
              <Card
                key={item.id}
                className={`p-4 ${
                  item.quantity === 0 ? 'opacity-65' : qty > 0 ? 'border-sky-500/60' : ''
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-800 text-xl">
                      {getProductEmoji(item.icon, item.category)}
                    </span>
                    <div>
                      <h4 className="font-bold text-white text-sm">{item.product_name}</h4>
                      <span className="font-mono-num text-xs font-semibold text-emerald-400">
                        {formatMoney(item.base_selling_price)} each
                      </span>
                    </div>
                  </div>
                  <Badge tone={item.quantity === 0 ? 'rose' : item.is_low_stock ? 'amber' : 'emerald'}>
                    Stock: {item.quantity}
                  </Badge>
                </div>

                <div className="mt-3 flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => adjustBasket(item.product_id, -1)}
                      disabled={qty === 0}
                      className="rounded-lg border border-slate-700 bg-slate-950 p-1.5 text-slate-300 hover:bg-slate-800 disabled:opacity-30"
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="w-8 text-center font-mono-num text-sm font-bold text-white">
                      {qty}
                    </span>
                    <button
                      type="button"
                      onClick={() => adjustBasket(item.product_id, 1)}
                      className="rounded-lg border border-slate-700 bg-slate-950 p-1.5 text-slate-200 hover:bg-slate-800"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <span className="text-xs text-slate-400">
                    {qty > item.quantity ? (
                      <span className="text-rose-400 font-semibold">Exceeds stock!</span>
                    ) : qty > 0 ? (
                      <span className="font-mono-num text-white font-bold">
                        {formatMoney(qty * Number(item.base_selling_price))}
                      </span>
                    ) : (
                      'Tap + to add'
                    )}
                  </span>
                </div>
              </Card>
            )
          })}
        </div>

        {/* Customer Checkout Basket */}
        <div>
          <Card className="sticky top-6 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="font-bold text-white">Customer Basket</h3>
              {basketLines.length > 0 && (
                <button
                  onClick={() => setBasket({})}
                  className="text-xs text-slate-400 hover:text-rose-400 flex items-center gap-1"
                >
                  <Trash2 className="h-3 w-3" /> Clear
                </button>
              )}
            </div>

            <div className="mt-3 space-y-2 max-h-72 overflow-y-auto">
              {basketLines.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-500">
                  Select products to ring up a customer sale.
                </p>
              ) : (
                basketLines.map(({ item, qty, subtotal, exceedsStock }) => (
                  <div
                    key={item.product_id}
                    className={`flex items-center justify-between rounded-xl px-3 py-2 text-xs ${
                      exceedsStock
                        ? 'border border-rose-500/50 bg-rose-950/30'
                        : 'bg-slate-950/70'
                    }`}
                  >
                    <div>
                      <p className="font-semibold text-white">{item.product_name}</p>
                      <p className="text-slate-400">
                        {qty} × {formatMoney(item.base_selling_price)} (avail: {item.quantity})
                      </p>
                    </div>
                    <span className="font-mono-num font-bold text-emerald-400">
                      {formatMoney(subtotal)}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="mt-4 border-t border-slate-800 pt-4">
              <div className="flex justify-between text-base font-bold text-white">
                <span>Total Sale</span>
                <span className="font-mono-num text-emerald-400">{formatMoney(basketTotal)}</span>
              </div>
              {hasStockWarning && (
                <p className="mt-2 text-xs text-rose-300">
                  One or more items exceed available stock. Submitting will trigger our atomic stock guard and abort the entire sale safely.
                </p>
              )}
              <button
                type="button"
                disabled={basketLines.length === 0 || createSale.isPending}
                onClick={handleCheckout}
                className="mt-4 w-full rounded-xl bg-sky-500 py-3 text-sm font-bold text-slate-950 hover:bg-sky-400 disabled:opacity-40"
              >
                {createSale.isPending ? 'Processing Sale...' : 'Complete Customer Sale'}
              </button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
