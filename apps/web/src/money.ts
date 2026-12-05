const formatters = new Map<string, Intl.NumberFormat>()

function formatter(currency: string, signDisplay: 'auto' | 'exceptZero'): Intl.NumberFormat {
  const key = `${currency}:${signDisplay}`
  let cached = formatters.get(key)
  if (!cached) {
    cached = new Intl.NumberFormat('en-US', { style: 'currency', currency, signDisplay })
    formatters.set(key, cached)
  }
  return cached
}

/** A balance: -$410.00 for what is owed, $110.00 otherwise. */
export function formatBalance(amount: string | null, currency: string | null): string {
  return amount === null ? '—' : formatter(currency ?? 'USD', 'auto').format(Number(amount))
}

/** A transaction: -$5.40 for money out, +$2,500.00 for money in. */
export function formatAmount(amount: string, currency: string | null): string {
  return formatter(currency ?? 'USD', 'exceptZero').format(Number(amount))
}

/** TRANSPORTATION → Transportation, FOOD_AND_DRINK → Food and drink. */
export function formatCategory(category: string | null): string | null {
  if (!category) return null
  const words = category.toLowerCase().replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** A day's spending in a calendar cell: $80, $1.2k, $13k; the sign is dropped, the cell is all money out. */
export function formatCompact(amount: string): string {
  const size = Math.abs(Number(amount))
  if (size < 999.5) return `$${Math.round(size)}`
  const thousands = size / 1000
  return thousands < 9.95 ? `$${Number(thousands.toFixed(1))}k` : `$${Math.round(thousands)}k`
}

/** How much net worth moved over a range, and by what percent of where it started: +$160.65 (2.3%). */
export function formatChange(change: string, percent: string | null): string {
  const amount = formatAmount(change, 'USD')
  return percent === null ? amount : `${amount} (${percent}%)`
}
