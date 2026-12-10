import React, { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertCircle, Minus, Plus, Search, ShoppingCart, Trash2, Truck } from 'lucide-react'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { useCreatePurchase, useStores, useSuppliers } from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card, ConfirmDialog } from '../components/ui/ui'
import { formatMoney, getProductEmoji } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

export function PurchasesPage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const { data: stores = [] } = useStores()
  const { data: suppliers = [] } = useSuppliers()

  const [storeId, setStoreId] = useState<number | null>(selectedStoreId)
  const activeStore = stores.find((s) => s.id === (storeId ?? selectedStoreId)) ?? stores[0]

  const [supplierFilter, setSupplierFilter] = useState<number | null>(null)
  const [search, setSearch] = useState('')
  const [cart, setCart] = useState<Record<number, number>>({})
  const [confirmOpen, setConfirmOpen] = useState(false)

  const { data: invPage } = useQuery({
    queryKey: queryKeys.inventory.market(activeStore?.id),
    queryFn: () => api.getInventory({ store_id: activeStore?.id, page_size: 100 }),
    enabled: Boolean(activeStore?.id),
  })

  const createPurchase = useCreatePurchase()

  const catalogItems = useMemo(() => {
    const items = invPage?.items ?? []
    return items.filter((item) => {
      if (supplierFilter && item.supplier_id !== supplierFilter) return false
      if (search.trim()) {
        const q = search.toLowerCase()
        return (
          item.product_name.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q) ||
          item.sku.toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [invPage?.items, supplierFilter, search])

  const adjustCart = (productId: number, delta: number) => {
    setCart((prev) => {
      const next = (prev[productId] ?? 0) + delta
      if (next <= 0) {
        const copy = { ...prev }
        delete copy[productId]
        return copy
      }
      return { ...prev, [productId]: Math.min(500, next) }
    })
  }

  const cartLines = useMemo(() => {
    const all = invPage?.items ?? []
    return Object.entries(cart)
      .map(([pid, qty]) => {
        const item = all.find((i) => i.product_id === Number(pid))
        if (!item) return null
        return {
          item,
          qty,
          subtotal: Number(item.base_purchase_price) * qty,
        }
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)
  }, [cart, invPage?.items])

  const cartTotal = cartLines.reduce((acc, l) => acc + l.subtotal, 0)
  const cashAvailable = Number(activeStore?.cash_balance ?? 0)
  const overBudget = cartTotal > cashAvailable

  const submitOrder = () => {
    if (!activeStore || cartLines.length === 0) return
    createPurchase.mutate(
      {
        store_id: activeStore.id,
        supplier_id: supplierFilter,
        items: cartLines.map((l) => ({
          product_id: l.item.product_id,
          quantity: l.qty,
        })),
        description: `Wholesale market delivery (${cartLines.length} product line(s))`,
      },
      {
        onSuccess: (op) => {
          setCart({})
          setConfirmOpen(false)
          notify(
            'success',
            'Delivery Received!',
            `Paid ${formatMoney(op.total_amount)}. New balance: ${formatMoney(op.balance_after)}. Stock updated immediately.`
          )
        },
        onError: (err) => {
          setConfirmOpen(false)
          notify(
            'error',
            'Purchase Cancelled',
            err instanceof ApiClientError ? err.message : 'Unable to complete purchase.'
          )
        },
      }
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <Truck className="h-6 w-6 text-emerald-400" /> Wholesale Supplier Market
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Order stock directly from wholesale suppliers. Buying stock moves cash into Inventory Value.
          </p>
        </div>

        {/* Store destination selector */}
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400">Deliver to:</span>
          <select
            value={activeStore?.id ?? ''}
            onChange={(e) => setStoreId(Number(e.target.value))}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-semibold text-white"
          >
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({formatMoney(s.cash_balance)})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Supplier Tabs + Search */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setSupplierFilter(null)}
            className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              supplierFilter === null
                ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300'
                : 'border-slate-800 bg-slate-900 text-slate-400 hover:text-white'
            }`}
          >
            All Suppliers
          </button>
          {suppliers.map((sup) => (
            <button
              key={sup.id}
              onClick={() => setSupplierFilter(sup.id)}
              className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                supplierFilter === sup.id
                  ? 'border-emerald-500 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-800 bg-slate-900 text-slate-400 hover:text-white'
              }`}
            >
              {sup.name}
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search wholesale items..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-white placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Main Layout: Supermarket Product Cards + Sticky Cart */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:col-span-2">
          {catalogItems.map((item) => {
            const qtyInCart = cart[item.product_id] ?? 0
            return (
              <Card
                key={item.id}
                className={`p-4 transition ${
                  qtyInCart > 0 ? 'border-emerald-500/60 bg-slate-900' : 'hover:border-slate-700'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-800/90 text-2xl border border-slate-700/80">
                      {getProductEmoji(item.icon, item.category)}
                    </div>
                    <div>
                      <h3 className="font-bold text-white">{item.product_name}</h3>
                      <p className="text-xs text-slate-400">{item.supplier_name ?? item.category}</p>
                    </div>
                  </div>
                  <Badge tone={item.quantity === 0 ? 'rose' : item.is_low_stock ? 'amber' : 'emerald'}>
                    In stock: {item.quantity}
                  </Badge>
                </div>

                <div className="mt-4 flex items-center justify-between rounded-xl bg-slate-950/70 px-3 py-2 text-xs">
                  <div>
                    <span className="text-slate-500">Wholesale Cost</span>
                    <p className="font-mono-num text-sm font-bold text-amber-300">
                      {formatMoney(item.base_purchase_price)}
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-slate-500">Retail Price</span>
                    <p className="font-mono-num text-sm font-bold text-emerald-400">
                      {formatMoney(item.base_selling_price)}
                    </p>
                  </div>
                </div>

                <div className="mt-3.5 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => adjustCart(item.product_id, -5)}
                      disabled={qtyInCart === 0}
                      className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-30"
                    >
                      -5
                    </button>
                    <button
                      type="button"
                      onClick={() => adjustCart(item.product_id, -1)}
                      disabled={qtyInCart === 0}
                      className="rounded-lg border border-slate-700 bg-slate-950 p-1.5 text-slate-300 hover:bg-slate-800 disabled:opacity-30"
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="w-8 text-center font-mono-num text-sm font-bold text-white">
                      {qtyInCart}
                    </span>
                    <button
                      type="button"
                      onClick={() => adjustCart(item.product_id, 1)}
                      className="rounded-lg border border-slate-700 bg-slate-950 p-1.5 text-slate-200 hover:bg-slate-800"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => adjustCart(item.product_id, 10)}
                      className="rounded-lg bg-emerald-500/20 border border-emerald-500/40 px-2.5 py-1.5 text-xs font-bold text-emerald-300 hover:bg-emerald-500/30"
                    >
                      +10
                    </button>
                  </div>

                  {qtyInCart > 0 && (
                    <span className="font-mono-num text-xs font-bold text-white">
                      {formatMoney(Number(item.base_purchase_price) * qtyInCart)}
                    </span>
                  )}
                </div>
              </Card>
            )
          })}
        </div>

        {/* Sticky Order Cart */}
        <div>
          <Card className="sticky top-6 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="font-bold text-white flex items-center gap-2">
                <ShoppingCart className="h-4 w-4 text-emerald-400" /> Delivery Order
              </h3>
              {cartLines.length > 0 && (
                <button
                  onClick={() => setCart({})}
                  className="text-xs text-slate-400 hover:text-rose-400 flex items-center gap-1"
                >
                  <Trash2 className="h-3 w-3" /> Clear
                </button>
              )}
            </div>

            <div className="mt-3 space-y-2.5 max-h-72 overflow-y-auto">
              {cartLines.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-500">
                  Add products on the left to build a wholesale order.
                </p>
              ) : (
                cartLines.map(({ item, qty, subtotal }) => (
                  <div
                    key={item.product_id}
                    className="flex items-center justify-between rounded-xl bg-slate-950/70 px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-white">{item.product_name}</p>
                      <p className="text-slate-400">
                        {qty} × {formatMoney(item.base_purchase_price)}
                      </p>
                    </div>
                    <span className="font-mono-num font-bold text-amber-300">
                      {formatMoney(subtotal)}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="mt-4 space-y-2 border-t border-slate-800 pt-4 text-sm">
              <div className="flex justify-between text-slate-400">
                <span>Store Cash Available</span>
                <span className="font-mono-num font-semibold text-emerald-400">
                  {formatMoney(cashAvailable)}
                </span>
              </div>
              <div className="flex justify-between text-base font-bold text-white">
                <span>Order Total</span>
                <span className="font-mono-num">{formatMoney(cartTotal)}</span>
              </div>
            </div>

            {overBudget && (
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
                <span>
                  Order total exceeds store cash balance by{' '}
                  <strong>{formatMoney(cartTotal - cashAvailable)}</strong>. Reduce quantities or
                  earn more revenue first.
                </span>
              </div>
            )}

            <button
              type="button"
              disabled={cartLines.length === 0 || createPurchase.isPending}
              onClick={() => setConfirmOpen(true)}
              className={`mt-4 w-full rounded-xl py-3 text-sm font-bold transition disabled:opacity-40 ${
                overBudget
                  ? 'bg-rose-500/20 border border-rose-500/50 text-rose-200 hover:bg-rose-500/30'
                  : 'bg-emerald-500 text-slate-950 hover:bg-emerald-400'
              }`}
            >
              {overBudget ? 'Try Order (Will Show Balance Guard)' : 'Confirm & Receive Delivery'}
            </button>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Confirm Wholesale Purchase"
        message={`Order ${cartLines.reduce((a, b) => a + b.qty, 0)} units for ${formatMoney(cartTotal)} to be delivered to ${activeStore?.name ?? 'store'}?`}
        confirmLabel="Pay & Receive Stock"
        loading={createPurchase.isPending}
        onConfirm={submitOrder}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  )
}
