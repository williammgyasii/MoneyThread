export type TransactionFilters = {
  accounts: string[]
  // Ids of his categories.
  categories: string[]
  direction: 'in' | 'out' | null
  pending: boolean | null
  // Calendar months as 2026-12, in the order he tagged them; none means every month.
  months: string[]
  // Moves between the reader's own accounts, which count the same money twice.
  hideTransfers: boolean
  // Only the payments Plaid counted in this recurring stream.
  stream: string | null
  // Only the rows he deleted, instead of only the ones he didn't.
  deleted: boolean
}

export const NO_FILTERS: TransactionFilters = {
  accounts: [],
  categories: [],
  direction: null,
  pending: null,
  months: [],
  hideTransfers: false,
  stream: null,
  deleted: false,
}

const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/

/** The filters as the address and the API both write them: account=a-1&account=a-2&direction=out… */
export function filterEntries(filters: TransactionFilters): [string, string][] {
  const entries: [string, string][] = [
    ...filters.accounts.map((id): [string, string] => ['account', id]),
    ...filters.categories.map((category): [string, string] => ['category', category]),
  ]
  if (filters.direction) entries.push(['direction', filters.direction])
  if (filters.pending !== null) entries.push(['pending', String(filters.pending)])
  entries.push(...filters.months.map((month): [string, string] => ['month', month]))
  if (filters.hideTransfers) entries.push(['transfers', 'hide'])
  if (filters.stream) entries.push(['stream', filters.stream])
  if (filters.deleted) entries.push(['deleted', 'true'])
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
    months: params.getAll('month').filter((month) => MONTH.test(month)),
    hideTransfers: params.get('transfers') === 'hide',
    stream: params.get('stream') || null,
    deleted: params.get('deleted') === 'true',
  }
}

export function hasFilters(filters: TransactionFilters): boolean {
  return filterEntries(filters).length > 0
}
