import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowUpDown, Plus, Search } from 'lucide-react'
import { api, ApiClientError } from '../services/api'
import { queryKeys } from '../hooks/queryKeys'
import { invalidateKeys, useStores, useSuppliers } from '../hooks/useShopData'
import { useLayoutContext } from '../components/layout/AppLayout'
import { Badge, Card, Modal, PaginationBar } from '../components/ui/ui'
import { formatMoney, getProductEmoji } from '../utils/format'
import { useToast } from '../components/common/ToastProvider'

const CATEGORIES = ['Beverages', 'Bakery', 'Snacks', 'Fresh Produce', 'Dairy']

export function InventoryPage() {
  const { selectedStoreId } = useLayoutContext()
  const { notify } = useToast()
  const qc = useQueryClient()
  const { data: stores = [] } = useStores()
  const { data: suppliers = [] } = useSuppliers()

  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [stockStatus, setStockStatus] = useState('')
  const [sortBy, setSortBy] = useState('product_name')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')
  const [page, setPage] = useState(1)
  const [addOpen, setAddOpen] = useState(false)

  // New Product form
  const [sku, setSku] = useState('')
  const [name, setName] = useState('')
  const [desc, setDesc] = useState('')
  const [newCat, setNewCat] = useState('Beverages')
  const [supplierId, setSupplierId] = useState<string>('')
  const [buyPrice, setBuyPrice] = useState('1.50')
  const [sellPrice, setSellPrice] = useState('3.50')
  const [baseDemand, setBaseDemand] = useState('4.00')

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.inventory.list({
      storeId: selectedStoreId,
      search,
      category,
      stockStatus,
      sortBy,
      sortDir,
      page,
    }),
    queryFn: () =>
      api.getInventory({
        store_id: selectedStoreId,
        search: search || undefined,
        category: category || undefined,
        stock_status: stockStatus || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 12,
      }),
  })

  const createProd = useMutation({
    mutationFn: api.createProduct,
    onSuccess: (prod) => {
      void invalidateKeys(qc, [
        queryKeys.products.all,
        queryKeys.inventory.all,
        queryKeys.demand.all,
      ])
      setAddOpen(false)
      setSku('')
      setName('')
      setDesc('')
      notify('success', 'Product Added', `${prod.name} (${prod.sku}) is now in your catalog.`)
    },
    onError: (err) => {
      notify('error', 'Could not add product', err instanceof ApiClientError ? err.message : 'Error')
    },
  })

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(col)
      setSortDir('asc')
    }
    setPage(1)
  }

  const handleAddSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    createProd.mutate({
      sku,
      name,
      description: desc,
      category: newCat,
      icon: 'package',
      supplier_id: supplierId ? Number(supplierId) : suppliers[0]?.id ?? null,
      base_purchase_price: buyPrice,
      base_selling_price: sellPrice,
      base_demand: baseDemand,
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white">Inventory & Product Catalog</h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitor shelf stock, weighted average cost, selling prices, and potential revenue.
          </p>
        </div>
        <button
          onClick={() => setAddOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-slate-950 hover:bg-emerald-400"
        >
          <Plus className="h-4 w-4" /> Add Product
        </button>
      </div>

      {/* Filters Toolbar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder="Search name, SKU, category..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:border-emerald-500 focus:outline-none"
          >
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            value={stockStatus}
            onChange={(e) => {
              setStockStatus(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:border-emerald-500 focus:outline-none"
          >
            <option value="">All Stock Levels</option>
            <option value="in_stock">In Stock</option>
            <option value="low">Low Stock (&lt; 8)</option>
            <option value="out">Out of Stock (0)</option>
          </select>

          <div className="flex items-center justify-end text-xs text-slate-400">
            Showing <strong className="mx-1 text-white">{data?.total ?? 0}</strong> stock rows
            {selectedStoreId && (
              <span className="ml-1 text-emerald-400">
                ({stores.find((s) => s.id === selectedStoreId)?.name})
              </span>
            )}
          </div>
        </div>
      </Card>

      {/* Inventory Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">
                  <button
                    onClick={() => toggleSort('product_name')}
                    className="flex items-center gap-1 hover:text-white"
                  >
                    Product <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Store</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3 text-right">
                  <button
                    onClick={() => toggleSort('quantity')}
                    className="ml-auto flex items-center gap-1 hover:text-white"
                  >
                    Stock <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">Avg Cost</th>
                <th className="px-4 py-3 text-right">
                  <button
                    onClick={() => toggleSort('selling_price')}
                    className="ml-auto flex items-center gap-1 hover:text-white"
                  >
                    Sell Price <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">Stock Value</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {isLoading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    Loading inventory...
                  </td>
                </tr>
              ) : (data?.items ?? []).length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    No inventory items match your filters.
                  </td>
                </tr>
              ) : (
                data!.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/30 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-800 text-base">
                          {getProductEmoji(item.icon, item.category)}
                        </span>
                        <div>
                          <p className="font-semibold text-white">{item.product_name}</p>
                          <p className="text-xs text-slate-500 font-mono-num">{item.sku}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">{item.store_name}</td>
                    <td className="px-4 py-3">
                      <Badge tone="slate">{item.category}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num font-bold text-white">
                      {item.quantity}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-300">
                      {item.quantity > 0 ? formatMoney(item.avg_unit_cost) : formatMoney(item.base_purchase_price)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-emerald-300 font-semibold">
                      {formatMoney(item.base_selling_price)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono-num text-slate-200">
                      {formatMoney(item.stock_value)}
                    </td>
                    <td className="px-4 py-3">
                      {item.quantity === 0 ? (
                        <Badge tone="rose">Out of Stock</Badge>
                      ) : item.is_low_stock ? (
                        <Badge tone="amber">Low Stock</Badge>
                      ) : (
                        <Badge tone="emerald">Healthy</Badge>
                      )}
                    </td>
                  </tr>
                ))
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

      {/* Add Product Modal */}
      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add New Catalog Product"
        subtitle="New products are automatically added to every store's inventory and demand tracker."
      >
        <form onSubmit={handleAddSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">SKU Code</label>
              <input
                required
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                placeholder="e.g. BEV-010"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Product Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Iced Green Tea"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Category</label>
              <select
                value={newCat}
                onChange={(e) => setNewCat(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Supplier</label>
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Buy Price ($)</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={buyPrice}
                onChange={(e) => setBuyPrice(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white font-mono-num"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Sell Price ($)</label>
              <input
                type="number"
                step="0.01"
                min="0.02"
                required
                value={sellPrice}
                onChange={(e) => setSellPrice(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white font-mono-num"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Daily Demand</label>
              <input
                type="number"
                step="0.5"
                min="0.5"
                required
                value={baseDemand}
                onChange={(e) => setBaseDemand(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white font-mono-num"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Short Description</label>
            <input
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="Optional description for the product card"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setAddOpen(false)}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createProd.isPending}
              className="rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
            >
              {createProd.isPending ? 'Saving...' : 'Create Product'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
