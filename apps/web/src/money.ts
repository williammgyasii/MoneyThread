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
