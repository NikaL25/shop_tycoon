import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate, useOutletContext } from 'react-router-dom'
import {
  Activity,
  Bot,
  LayoutDashboard,
  LogOut,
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
import { useAuth } from '../auth/AuthProvider'
import { useFinanceSummary, useProgression, useStores } from '../../hooks/useShopData'
import { formatMoney } from '../../utils/format'

export interface LayoutOutletContext {
  selectedStoreId: number | null
  setSelectedStoreId: (id: number | null) => void
}

export function useLayoutContext(): LayoutOutletContext {
  return useOutletContext<LayoutOutletContext>()
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/stores', label: 'Store World', icon: StoreIcon },
  { to: '/inventory', label: 'Inventory', icon: Package },
  { to: '/purchases', label: 'Suppliers', icon: Truck },
  { to: '/sales', label: 'Sales & Sim', icon: ShoppingBag },
  { to: '/finance', label: 'Finance', icon: Wallet },
  { to: '/operations', label: 'Operations', icon: Receipt },
  { to: '/automation', label: 'Automation', icon: Bot },
  { to: '/demand', label: 'Demand', icon: Activity },
  { to: '/growth', label: 'Growth', icon: Rocket },
]

export function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [selectedStoreId, setSelectedStoreId] = useState<number | null>(null)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const { data: stores = [] } = useStores()
  const { data: summary } = useFinanceSummary(selectedStoreId)
  const { data: progression } = useProgression()

  // Close mobile drawer and scroll to top on route transitions
  useEffect(() => {
    setMobileMenuOpen(false)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [location.pathname])

  // Reset store filter if selected store does not exist in current user's stores
  useEffect(() => {
    if (selectedStoreId !== null && stores.length > 0 && !stores.some((s) => s.id === selectedStoreId)) {
      setSelectedStoreId(null)
    }
  }, [selectedStoreId, stores])

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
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
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm'
                      : 'text-slate-400 hover:bg-slate-900 hover:text-white border border-transparent'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
                {item.to === '/growth' && progression?.can_upgrade && (
                  <span className="ml-auto h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                )}
              </NavLink>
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

          {user && (
            <div className="mt-3 pt-2.5 border-t border-slate-800 flex items-center justify-between gap-2">
              <span className="truncate text-[11px] text-slate-400" title={user.email}>
                {user.email}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] font-semibold text-slate-300 hover:border-rose-500/50 hover:text-rose-300 transition shrink-0"
                title="Sign out"
              >
                <LogOut className="h-3 w-3" />
                Logout
              </button>
            </div>
          )}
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
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                        isActive
                          ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                          : 'text-slate-400 hover:bg-slate-900 hover:text-white'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </NavLink>
                )
              })}
            </nav>

            {user && (
              <div className="mt-3 pt-3 border-t border-slate-800 flex items-center justify-between gap-2">
                <span className="truncate text-xs text-slate-400">{user.email}</span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-300 hover:text-rose-300"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Logout
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Top Mobile Header */}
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
          <Outlet context={{ selectedStoreId, setSelectedStoreId }} />
        </main>
      </div>
    </div>
  )
}
