export function formatMoney(value: string | number | undefined | null): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '$0.00'
  const sign = num < 0 ? '-' : ''
  return `${sign}$${Math.abs(num).toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function formatSignedMoney(value: string | number | undefined | null): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '$0.00'
  const prefix = num > 0 ? '+' : num < 0 ? '-' : ''
  return `${prefix}$${Math.abs(num).toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatOperationType(type: string): string {
  const labels: Record<string, string> = {
    initial_capital: 'Initial Capital',
    purchase: 'Supplier Purchase',
    sale: 'Customer Sale',
    operating_expense: 'Operating Expense',
    owner_withdrawal: 'Owner Withdrawal',
  }
  return labels[type] ?? type
}

export function formatStoreType(type: string): string {
  const labels: Record<string, string> = {
    kiosk: 'Street Stall',
    shop: 'Neighborhood Shop',
    chain_branch: 'Chain Branch',
  }
  return labels[type] ?? type
}

export function getProductEmoji(icon: string, category: string): string {
  const byIcon: Record<string, string> = {
    coffee: '☕',
    citrus: '🍊',
    droplets: '🫧',
    croissant: '🥐',
    wheat: '🍞',
    cake: '🧁',
    cookie: '🥜',
    flame: '🥔',
    apple: '🍎',
    milk: '🥛',
  }
  if (byIcon[icon]) return byIcon[icon]
  const byCat: Record<string, string> = {
    Beverages: '🥤',
    Bakery: '🥐',
    Snacks: '🍿',
    'Fresh Produce': '🥬',
    Dairy: '🧀',
  }
  return byCat[category] ?? '📦'
}
