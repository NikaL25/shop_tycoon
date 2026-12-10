import React, { useMemo, useState } from 'react'
import { AlertTriangle, ArrowRight, Package, ShoppingCart, Sparkles, Store as StoreIcon, Users } from 'lucide-react'
import type { InventoryItem, Store } from '../../types/api'
import { formatMoney, formatStoreType, getProductEmoji } from '../../utils/format'

interface StoreWorldCanvasProps {
  store: Store | undefined
  inventory: InventoryItem[]
  currentDay: number
  recentCustomers?: number
  compact?: boolean
  onNavigate?: (path: string) => void
}

interface ShelfZone {
  category: string
  label: string
  color: string
  x: number
  y: number
}

const SHELF_ZONES: ShelfZone[] = [
  { category: 'Beverages', label: 'BEVERAGES', color: '#38bdf8', x: 145, y: 120 },
  { category: 'Bakery', label: 'BAKERY', color: '#f59e0b', x: 285, y: 105 },
  { category: 'Snacks', label: 'SNACKS', color: '#f43f5e', x: 425, y: 145 },
  { category: 'Fresh Produce', label: 'PRODUCE', color: '#10b981', x: 220, y: 215 },
  { category: 'Dairy', label: 'DAIRY', color: '#a78bfa', x: 375, y: 235 },
]

export function StoreWorldCanvas({
  store,
  inventory,
  currentDay,
  recentCustomers = 0,
  compact = false,
  onNavigate,
}: StoreWorldCanvasProps) {
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null)

  const level = store?.level ?? 1
  const storeName = store?.name ?? 'Sunrise Corner Stall'

  const categoryStats = useMemo(() => {
    const map: Record<string, { qty: number; items: InventoryItem[]; lowCount: number }> = {}
    for (const zone of SHELF_ZONES) {
      map[zone.category] = { qty: 0, items: [], lowCount: 0 }
    }
    for (const item of inventory) {
      if (!map[item.category]) {
        map[item.category] = { qty: 0, items: [], lowCount: 0 }
      }
      map[item.category].qty += item.quantity
      map[item.category].items.push(item)
      if (item.is_low_stock) map[item.category].lowCount += 1
    }
    return map
  }, [inventory])

  const totalUnits = store?.total_units_in_stock ?? inventory.reduce((a, b) => a + b.quantity, 0)
  const storageBoxes = Math.min(9, Math.max(1, Math.ceil(totalUnits / 18)))

  const activeZones = level === 1 ? SHELF_ZONES.slice(0, 3) : SHELF_ZONES
  const selectedItems = selectedCategory ? categoryStats[selectedCategory]?.items ?? [] : []

  const stageTheme =
    level === 3
      ? {
          wallLeft: '#1e1b4b',
          wallRight: '#312e81',
          floor: '#172033',
          awningA: '#8b5cf6',
          awningB: '#f8fafc',
          badge: 'bg-violet-500/20 text-violet-300 border-violet-500/40',
          sign: 'RETAIL CHAIN FLAGSHIP',
        }
      : level === 2
        ? {
            wallLeft: '#0f2937',
            wallRight: '#153a4d',
            floor: '#162436',
            awningA: '#10b981',
            awningB: '#ecfdf5',
            badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
            sign: 'NEIGHBORHOOD SHOP',
          }
        : {
            wallLeft: '#3b2416',
            wallRight: '#54331f',
            floor: '#1b2432',
            awningA: '#f97316',
            awningB: '#fff7ed',
            badge: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
            sign: 'CORNER STREET STALL',
          }

  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-gradient-to-b from-slate-900 via-[#0d1526] to-slate-950 shadow-xl">
      {/* Top HUD bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 bg-slate-950/70 px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-400">
            <StoreIcon className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-white">{storeName}</h3>
              <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${stageTheme.badge}`}>
                Lvl {level} · {formatStoreType(store?.store_type ?? 'kiosk')}
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Click any shelf to inspect live stock · Day {currentDay}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 font-mono-num font-semibold text-emerald-300">
            <span>{formatMoney(store?.cash_balance ?? '0')}</span>
          </div>
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-slate-300">
            <Package className="h-3.5 w-3.5 text-sky-400" />
            <span className="font-mono-num font-semibold">{totalUnits}</span>
            <span className="text-slate-400">units</span>
          </div>
          <div className="hidden sm:flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-slate-300">
            <Users className="h-3.5 w-3.5 text-amber-400" />
            <span className="font-mono-num font-semibold">{recentCustomers}</span>
            <span className="text-slate-400">visitors</span>
          </div>
        </div>
      </div>

      {/* Isometric Store Scene SVG */}
      <div className={`relative w-full ${compact ? 'h-[260px] sm:h-[300px]' : 'h-[340px] sm:h-[420px]'}`}>
        <svg
          viewBox="0 0 720 380"
          className="h-full w-full select-none"
          role="img"
          aria-label={`${storeName} interactive isometric store view`}
        >
          <defs>
            <linearGradient id="bgGlow" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0f172a" />
              <stop offset="100%" stopColor="#060a13" />
            </linearGradient>
            <pattern id="floorGrid" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#1e293b" strokeWidth="0.7" />
            </pattern>
            <filter id="softGlow">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          <rect x="0" y="0" width="720" height="380" fill="url(#bgGlow)" />

          {/* Ambient decorative city lights / ground shadow */}
          <ellipse cx="360" cy="310" rx="295" ry="52" fill="#020617" opacity="0.75" />

          {/* Isometric Floor Plate (grows bigger in Level 2 & 3) */}
          <g>
            <polygon
              points={
                level === 1
                  ? '120,210 360,95 600,210 360,325'
                  : '70,205 360,65 650,205 360,345'
              }
              fill={stageTheme.floor}
              stroke="#334155"
              strokeWidth="2"
            />
            <polygon
              points={
                level === 1
                  ? '120,210 360,95 600,210 360,325'
                  : '70,205 360,65 650,205 360,345'
              }
              fill="url(#floorGrid)"
              opacity="0.45"
            />

            {/* Back-left wall */}
            <polygon
              points={
                level === 1
                  ? '120,210 360,95 360,35 120,150'
                  : '70,205 360,65 360,15 70,155'
              }
              fill={stageTheme.wallLeft}
              stroke="#475569"
              strokeWidth="1.5"
            />
            {/* Back-right wall */}
            <polygon
              points={
                level === 1
                  ? '360,95 600,210 600,150 360,35'
                  : '360,65 650,205 650,155 360,15'
              }
              fill={stageTheme.wallRight}
              stroke="#475569"
              strokeWidth="1.5"
            />

            {/* Storefront banner sign */}
            <g transform="translate(270, 32)">
              <rect
                x="0"
                y="0"
                width="180"
                height="26"
                rx="6"
                fill="#0f172a"
                stroke={stageTheme.awningA}
                strokeWidth="1.6"
                filter="url(#softGlow)"
              />
              <text
                x="90"
                y="16.5"
                textAnchor="middle"
                fill="#f8fafc"
                fontSize="10"
                fontWeight="700"
                letterSpacing="1.2"
              >
                {stageTheme.sign}
              </text>
            </g>

            {/* Striped Entrance Awning */}
            <g transform="translate(536, 192)">
              {[0, 1, 2, 3, 4, 5].map((stripe) => (
                <polygon
                  key={stripe}
                  points={`${stripe * 13},${stripe * 6} ${stripe * 13 + 13},${stripe * 6 + 6} ${stripe * 13 + 2},${stripe * 6 + 20} ${stripe * 13 - 11},${stripe * 6 + 14}`}
                  fill={stripe % 2 === 0 ? stageTheme.awningA : stageTheme.awningB}
                  opacity="0.92"
                />
              ))}
              <text x="18" y="52" fill="#94a3b8" fontSize="8.5" fontWeight="700">
                ENTRANCE
              </text>
            </g>
          </g>

          {/* Backroom Stockroom (visible boxes proportional to real totalUnits) */}
          <g transform="translate(105, 165)">
            <polygon points="0,24 58,-4 102,18 44,46" fill="#0f172a" stroke="#334155" strokeWidth="1.2" />
            <text x="18" y="8" fill="#64748b" fontSize="8" fontWeight="700">
              STORAGE
            </text>
            {Array.from({ length: storageBoxes }).map((_, idx) => {
              const col = idx % 3
              const row = Math.floor(idx / 3)
              const bx = 18 + col * 19 + row * 4
              const by = 14 + col * 6 - row * 12
              return (
                <g key={idx} transform={`translate(${bx}, ${by})`}>
                  <polygon points="0,7 9,2 18,7 9,12" fill="#d97706" />
                  <polygon points="0,7 9,12 9,22 0,17" fill="#b45309" />
                  <polygon points="18,7 9,12 9,22 18,17" fill="#92400e" />
                </g>
              )
            })}
          </g>

          {/* Interactive Product Shelves reflecting real inventory! */}
          {activeZones.map((zone) => {
            const stat = categoryStats[zone.category] ?? { qty: 0, items: [], lowCount: 0 }
            const fillSlots = Math.min(6, Math.ceil(stat.qty / 5))
            const isEmpty = stat.qty === 0
            const isLow = !isEmpty && stat.lowCount > 0
            const isSelected = selectedCategory === zone.category

            return (
              <g
                key={zone.category}
                transform={`translate(${zone.x}, ${zone.y})`}
                onClick={() =>
                  setSelectedCategory(isSelected ? null : zone.category)
                }
                className="cursor-pointer transition-transform hover:opacity-100"
              >
                {/* Shelf base */}
                <polygon
                  points="0,28 54,2 106,28 52,54"
                  fill={isSelected ? '#1e293b' : '#111827'}
                  stroke={isSelected ? zone.color : isEmpty ? '#f43f5e' : '#334155'}
                  strokeWidth={isSelected ? '2.5' : '1.4'}
                />
                <polygon
                  points="0,28 52,54 52,68 0,42"
                  fill="#0b1120"
                  stroke="#334155"
                  strokeWidth="1"
                />
                <polygon
                  points="106,28 52,54 52,68 106,42"
                  fill="#172033"
                  stroke="#334155"
                  strokeWidth="1"
                />

                {/* Stocked product blocks on shelf */}
                {Array.from({ length: fillSlots }).map((_, i) => {
                  const row = Math.floor(i / 3)
                  const col = i % 3
                  const px = 22 + col * 20 + row * 12
                  const py = 18 - col * 5 + row * 11
                  return (
                    <g key={i} transform={`translate(${px}, ${py})`}>
                      <rect
                        x="0"
                        y="0"
                        width="13"
                        height="13"
                        rx="3"
                        fill={zone.color}
                        opacity={0.92}
                      />
                      <rect x="2" y="2" width="5" height="3" rx="1" fill="#ffffff" opacity="0.35" />
                    </g>
                  )
                })}

                {/* Category floating label & stock pill */}
                <g transform="translate(8, -16)">
                  <rect
                    x="0"
                    y="0"
                    width="90"
                    height="20"
                    rx="10"
                    fill="#090e1a"
                    stroke={isEmpty ? '#f43f5e' : isLow ? '#f59e0b' : zone.color}
                    strokeWidth="1.2"
                  />
                  <text x="10" y="13" fill="#e2e8f0" fontSize="8.5" fontWeight="700">
                    {zone.label}
                  </text>
                  <text
                    x="82"
                    y="13"
                    textAnchor="end"
                    fill={isEmpty ? '#fb7185' : isLow ? '#fbbf24' : '#34d399'}
                    fontSize="9"
                    fontWeight="800"
                  >
                    {stat.qty}
                  </text>
                </g>

                {isEmpty && (
                  <g transform="translate(36, 15)" className="animate-pulse-soft">
                    <rect x="0" y="0" width="38" height="15" rx="4" fill="#be123c" />
                    <text x="19" y="10.5" textAnchor="middle" fill="#fff" fontSize="7.5" fontWeight="800">
                      EMPTY
                    </text>
                  </g>
                )}
              </g>
            )
          })}

          {/* Checkout Register Counter(s) */}
          <g transform="translate(460, 260)">
            <polygon points="0,18 42,-2 82,18 40,38" fill="#1e293b" stroke="#10b981" strokeWidth="1.5" />
            <polygon points="0,18 40,38 40,52 0,32" fill="#0f172a" />
            <polygon points="82,18 40,38 40,52 82,32" fill="#1e293b" />
            {/* POS Screen */}
            <rect x="34" y="4" width="16" height="11" rx="2" fill="#10b981" opacity="0.85" />
            {/* Cashier avatar */}
            <circle cx="24" cy="6" r="7" fill="#38bdf8" />
            <circle cx="24" cy="-3" r="4.5" fill="#fde68a" />
            <text x="41" y="64" textAnchor="middle" fill="#34d399" fontSize="8.5" fontWeight="700">
              CHECKOUT {level === 3 ? 'x2' : ''}
            </text>
          </g>

          {/* Second Checkout Lane unlocked in Stage 3 Retail Chain */}
          {level >= 3 && (
            <g transform="translate(545, 222)">
              <polygon points="0,15 32,0 64,15 32,30" fill="#1e293b" stroke="#8b5cf6" strokeWidth="1.5" />
              <rect x="25" y="4" width="13" height="9" rx="2" fill="#a78bfa" />
              <circle cx="18" cy="5" r="6" fill="#8b5cf6" />
              <circle cx="18" cy="-3" r="4" fill="#fde68a" />
            </g>
          )}

          {/* Animated Shoppers walking through the store */}
          <g transform="translate(310, 275)">
            <g className="animate-walk-1">
              <ellipse cx="0" cy="12" rx="7" ry="3.5" fill="#020617" opacity="0.6" />
              <rect x="-5" y="-2" width="10" height="12" rx="4" fill="#f97316" />
              <circle cx="0" cy="-7" r="5" fill="#fed7aa" />
            </g>
          </g>
          <g transform="translate(455, 210)">
            <g className="animate-walk-2">
              <ellipse cx="0" cy="12" rx="7" ry="3.5" fill="#020617" opacity="0.6" />
              <rect x="-5" y="-2" width="10" height="12" rx="4" fill="#10b981" />
              <circle cx="0" cy="-7" r="5" fill="#fde68a" />
            </g>
          </g>
          {level >= 2 && (
            <g transform="translate(230, 265)">
              <g className="animate-walk-3">
                <ellipse cx="0" cy="12" rx="7" ry="3.5" fill="#020617" opacity="0.6" />
                <rect x="-5" y="-2" width="10" height="12" rx="4" fill="#a855f7" />
                <circle cx="0" cy="-7" r="5" fill="#fecdd3" />
              </g>
            </g>
          )}

          {/* Floating Tycoon Badge */}
          <g className="animate-float-slow" transform="translate(22, 24)">
            <rect x="0" y="0" width="142" height="44" rx="10" fill="#0b1222" stroke="#1e293b" strokeWidth="1.2" />
            <text x="12" y="18" fill="#94a3b8" fontSize="9" fontWeight="600">
              INVENTORY VALUE
            </text>
            <text x="12" y="34" fill="#34d399" fontSize="13" fontWeight="800">
              {formatMoney(store?.inventory_value ?? '0')}
            </text>
          </g>
        </svg>

        {/* Shelf Inspector Popover when clicking a shelf */}
        {selectedCategory && (
          <div className="absolute bottom-3 left-3 right-3 sm:left-auto sm:w-80 rounded-xl border border-slate-700 bg-slate-950/95 p-3.5 shadow-2xl backdrop-blur-md">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-emerald-400" />
                <span className="text-sm font-bold text-white">{selectedCategory} Shelf</span>
              </div>
              <button
                onClick={() => setSelectedCategory(null)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="mt-2.5 space-y-2 max-h-40 overflow-y-auto">
              {selectedItems.length === 0 ? (
                <p className="text-xs text-slate-400">No products in this category yet.</p>
              ) : (
                selectedItems.map((it) => (
                  <div
                    key={it.id}
                    className="flex items-center justify-between rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs"
                  >
                    <span className="flex items-center gap-1.5 text-slate-200 font-medium">
                      <span>{getProductEmoji(it.icon, it.category)}</span>
                      {it.product_name}
                    </span>
                    <span
                      className={`font-mono-num font-bold ${
                        it.quantity === 0
                          ? 'text-rose-400'
                          : it.is_low_stock
                            ? 'text-amber-400'
                            : 'text-emerald-400'
                      }`}
                    >
                      {it.quantity} left
                    </span>
                  </div>
                ))
              )}
            </div>
            {onNavigate && (
              <div className="mt-3 flex gap-2">
                <button
                  onClick={() => onNavigate('/purchases')}
                  className="flex-1 flex items-center justify-center gap-1 rounded-lg bg-emerald-500/20 border border-emerald-500/40 py-1.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/30"
                >
                  <ShoppingCart className="h-3.5 w-3.5" /> Restock
                </button>
                <button
                  onClick={() => onNavigate('/sales')}
                  className="flex-1 flex items-center justify-center gap-1 rounded-lg bg-sky-500/20 border border-sky-500/40 py-1.5 text-xs font-semibold text-sky-300 hover:bg-sky-500/30"
                >
                  Sell <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Low Stock Alert Strip */}
      {(store?.low_stock_count ?? 0) > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-amber-500/20 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />
            <span>
              <strong>{store?.low_stock_count}</strong> product(s) are running low or out of stock in{' '}
              <strong>{storeName}</strong>.
            </span>
          </div>
          {onNavigate && (
            <button
              onClick={() => onNavigate('/purchases')}
              className="font-semibold text-amber-300 underline-offset-2 hover:underline"
            >
              Order supplies →
            </button>
          )}
        </div>
      )}
    </div>
  )
}
