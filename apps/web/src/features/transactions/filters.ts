export type TransactionFilters = {
  accounts: string[]
  // Plaid primary categories.
  categories: string[]
  direction: 'in' | 'out' | null
  pending: boolean | null
  // Calendar days, both ends included.
  from: string | null
  to: string | null
  // Moves between the reader's own accounts, which count the same money twice.
  hideTransfers: boolean
}

export const NO_FILTERS: TransactionFilters = {
  accounts: [],
  categories: [],
  direction: null,
  pending: null,
  from: null,
  to: null,
  hideTransfers: false,
}

const DAY = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/

function day(value: string | null): string | null {
  return value !== null && DAY.test(value) ? value : null
}

/** The filters as the address and the API both write them: account=a-1&account=a-2&direction=out… */
export function filterEntries(filters: TransactionFilters): [string, string][] {
  const entries: [string, string][] = [
    ...filters.accounts.map((id): [string, string] => ['account', id]),
    ...filters.categories.map((category): [string, string] => ['category', category]),
  ]
  if (filters.direction) entries.push(['direction', filters.direction])
  if (filters.pending !== null) entries.push(['pending', String(filters.pending)])
  if (filters.from) entries.push(['from', filters.from])
  if (filters.to) entries.push(['to', filters.to])
  if (filters.hideTransfers) entries.push(['transfers', 'hide'])
  return entries
}

/** Filters from the address; a value the API would refuse is left out rather than sent. */
export function readFilters(params: URLSearchParams): TransactionFilters {
  const direction = params.get('direction')
  const pending = params.get('pending')
  return {
    accounts: params.getAll('account'),
    categories: params.getAll('category'),
    direction: direction === 'in' || direction === 'out' ? direction : null,
    pending: pending === 'true' ? true : pending === 'false' ? false : null,
    from: day(params.get('from')),
    to: day(params.get('to')),
    hideTransfers: params.get('transfers') === 'hide',
  }
}

export function hasFilters(filters: TransactionFilters): boolean {
  return filterEntries(filters).length > 0
}

export const DATE_PRESETS = [
  { id: 'this-month', label: 'This month' },
  { id: 'last-month', label: 'Last month' },
  { id: 'last-30-days', label: 'Last 30 days' },
  { id: 'this-year', label: 'This year' },
] as const

export type DatePreset = (typeof DATE_PRESETS)[number]['id']

function iso(date: Date): string {
  return date.toISOString().slice(0, 10)
}

/** The days a preset covers, counted from `today` (the reader's own calendar day). */
export function datePreset(preset: DatePreset, today: string): { from: string; to: string } {
  const now = new Date(`${today}T00:00:00Z`)
  const year = now.getUTCFullYear()
  const month = now.getUTCMonth()
  switch (preset) {
    case 'this-month':
      return { from: iso(new Date(Date.UTC(year, month, 1))), to: today }
    case 'last-month':
      return { from: iso(new Date(Date.UTC(year, month - 1, 1))), to: iso(new Date(Date.UTC(year, month, 0))) }
    case 'last-30-days':
      return { from: iso(new Date(Date.UTC(year, month, now.getUTCDate() - 29))), to: today }
    case 'this-year':
      return { from: `${year}-01-01`, to: today }
  }
}
