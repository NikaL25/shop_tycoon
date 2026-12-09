import React, { useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  Activity,
  Bot,
  LayoutDashboard,
  Menu,
  Package,
  Receipt,
  Rocket,
  ShoppingBag,
  Store as StoreIcon,
  Truck,
  Wallet,
  X,
} from 'lucide-react'
import { ToastProvider } from '../components/ToastProvider'
import { useFinanceSummary, useProgression, useStores } from '../hooks/useShopData'
import { formatMoney } from '../components/format'
import { DashboardPage } from '../pages/DashboardPage'
import { StoreWorldPage } from '../pages/StoreWorldPage'
import { InventoryPage } from '../pages/InventoryPage'
import { PurchasesPage } from '../pages/PurchasesPage'
import { SalesPage } from '../pages/SalesPage'
import { FinancePage } from '../pages/FinancePage'
import { OperationsPage } from '../pages/OperationsPage'
import { AutomationPage } from '../pages/AutomationPage'
import { DemandPage } from '../pages/DemandPage'
import { ProgressionPage } from '../pages/ProgressionPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'store', label: 'Store World', icon: StoreIcon },
  { id: 'inventory', label: 'Inventory', icon: Package },
  { id: 'purchases', label: 'Suppliers', icon: Truck },
  { id: 'sales', label: 'Sales & Sim', icon: ShoppingBag },
  { id: 'finance', label: 'Finance', icon: Wallet },
  { id: 'operations', label: 'Operations', icon: Receipt },
  { id: 'automation', label: 'Automation', icon: Bot },
  { id: 'demand', label: 'Demand', icon: Activity },
  { id: 'progression', label: 'Growth', icon: Rocket },
]

function AppShell() {
  const initialPage = (() => {
    const param = new URLSearchParams(window.location.search).get('page')
    return param && NAV_ITEMS.some((i) => i.id === param) ? param : 'dashboard'
  })()
  const [page, setPage] = useState<string>(initialPage)
  const [selectedStoreId, setSelectedStoreId] = useState<number | null>(null)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const { data: stores = [] } = useStores()
  const { data: summary } = useFinanceSummary(selectedStoreId)
  const { data: progression } = useProgression()

  const navigate = (next: string) => {
    setPage(next)
    setMobileMenuOpen(false)
    const url = new URL(window.location.href)
    url.searchParams.set('page', next)
    window.history.replaceState({}, '', url.toString())
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex overflow-x-hidden">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-slate-800/90 bg-slate-950/95 px-4 py-5">
        <div className="flex items-center gap-3 px-2 pb-5 border-b border-slate-800/80">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-400 to-sky-500 text-slate-950 font-black shadow-lg shadow-emerald-500/20">
            ST
          </div>
          <div>
            <h1 className="text-base font-extrabold tracking-tight text-white">Shop Tycoon</h1>
            <p className="text-[11px] text-slate-400">From Stall to Retail Chain</p>
          </div>
        </div>

        {/* Store Scope Switcher */}
        <div className="mt-4 px-1">
          <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
            Active Store View
          </label>
          <select
            value={selectedStoreId ?? 'all'}
            onChange={(e) =>
              setSelectedStoreId(e.target.value === 'all' ? null : Number(e.target.value))
            }
            className="w-full rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 focus:border-emerald-500 focus:outline-none"
          >
            <option value="all">All Stores ({stores.length})</option>
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        {/* Navigation Links */}
        <nav className="mt-5 flex-1 space-y-1 overflow-y-auto pr-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = page === item.id
            return (
              <button
                key={item.id}
                onClick={() => navigate(item.id)}
                className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-white border border-transparent'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
                {item.id === 'progression' && progression?.can_upgrade && (
                  <span className="ml-auto h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                )}
              </button>
            )
          })}
        </nav>

        {/* Footer Balance Chip */}
        <div className="mt-4 rounded-2xl border border-slate-800 bg-slate-900/90 p-3.5">
          <div className="flex items-center justify-between text-[11px] text-slate-400">
            <span>{progression?.current_stage_title ?? 'Street Stall'}</span>
            <span className="font-mono-num text-violet-300">Day {progression?.current_day ?? 0}</span>
          </div>
          <div className="mt-1 text-lg font-extrabold font-mono-num text-emerald-400">
            {formatMoney(summary?.cash_balance)}
          </div>
          <p className="text-[10px] text-slate-500">Live verified ledger cash</p>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        >
          <div
            className="h-full w-72 border-r border-slate-800 bg-slate-950 p-4 flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-4 border-b border-slate-800">
              <span className="text-base font-extrabold text-white">Shop Tycoon</span>
              <button
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:text-white"
                aria-label="Close menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-3">
              <select
                value={selectedStoreId ?? 'all'}
                onChange={(e) =>
                  setSelectedStoreId(e.target.value === 'all' ? null : Number(e.target.value))
                }
                className="w-full rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200"
              >
                <option value="all">All Stores ({stores.length})</option>
                {stores.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <nav className="mt-4 flex-1 space-y-1 overflow-y-auto">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon
                const active = page === item.id
                return (
                  <button
                    key={item.id}
                    onClick={() => navigate(item.id)}
                    className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                      active
                        ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                        : 'text-slate-400 hover:bg-slate-900 hover:text-white'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </button>
                )
              })}
            </nav>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Top Mobile / Compact Header */}
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-800/80 bg-slate-950/90 px-4 py-3 backdrop-blur-md lg:hidden">
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-xl border border-slate-800 bg-slate-900 p-2 text-slate-200"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <p className="text-sm font-extrabold text-white">Shop Tycoon</p>
              <p className="text-[10px] text-slate-400">
                {progression?.current_stage_title ?? 'Street Stall'} · Day {progression?.current_day ?? 0}
              </p>
            </div>
          </div>
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 font-mono-num text-xs font-bold text-emerald-300">
            {formatMoney(summary?.cash_balance)}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {page === 'dashboard' && (
            <DashboardPage selectedStoreId={selectedStoreId} onNavigate={navigate} />
          )}
          {page === 'store' && (
            <StoreWorldPage
              selectedStoreId={selectedStoreId}
              onSelectStore={setSelectedStoreId}
              onNavigate={navigate}
            />
          )}
          {page === 'inventory' && <InventoryPage selectedStoreId={selectedStoreId} />}
          {page === 'purchases' && <PurchasesPage selectedStoreId={selectedStoreId} />}
          {page === 'sales' && <SalesPage selectedStoreId={selectedStoreId} />}
          {page === 'finance' && <FinancePage selectedStoreId={selectedStoreId} />}
          {page === 'operations' && <OperationsPage selectedStoreId={selectedStoreId} />}
          {page === 'automation' && <AutomationPage selectedStoreId={selectedStoreId} />}
          {page === 'demand' && <DemandPage selectedStoreId={selectedStoreId} />}
          {page === 'progression' && <ProgressionPage />}
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AppShell />
      </ToastProvider>
    </QueryClientProvider>
  )
}
