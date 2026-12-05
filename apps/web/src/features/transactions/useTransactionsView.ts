import { useLocation, useNavigate, useSearchParams } from 'react-router'
import { filterEntries, readFilters } from './filters'
import { TRANSACTION_SORTS, type TransactionSort, type TransactionsView } from './schemas'

const NEWEST_FIRST = { sort: 'date', dir: 'desc' } as const
// The open transaction's id; apart from the view, so opening one doesn't ask for the list again.
const OPEN = 't'
// Marks the history entry a row click added, so closing the sheet can step back over it.
type OpenedHere = { openedHere: true }

function isSort(value: string | null): value is TransactionSort {
  return TRANSACTION_SORTS.some((sort) => sort === value)
}

function isDir(value: string | null): value is TransactionsView['dir'] {
  return value === 'asc' || value === 'desc'
}

function readView(params: URLSearchParams): TransactionsView {
  const sort = params.get('sort')
  const dir = params.get('dir')
  const order = isSort(sort) && isDir(dir) ? { sort, dir } : NEWEST_FIRST
  return { ...order, q: params.get('q') ?? '', filters: readFilters(params) }
}

// Newest first is left out of the address, so the plain page stays /transactions.
function writeView({ sort, dir, q, filters }: TransactionsView): URLSearchParams {
  const params = new URLSearchParams()
  if (sort !== NEWEST_FIRST.sort || dir !== NEWEST_FIRST.dir) {
    params.set('sort', sort)
    params.set('dir', dir)
  }
  if (q) params.set('q', q)
  for (const [key, value] of filterEntries(filters)) params.append(key, value)
  return params
}

/** The page's sort, search and filters, and the open transaction, kept in the address so a reload or a shared
link shows the same view. Opening a row adds a history entry, so Back closes the sheet. */
export function useTransactionsView() {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const view = readView(params)
  const openId = params.get(OPEN)

  function write(change: Partial<TransactionsView>, open: string | null) {
    const next = writeView({ ...view, ...change })
    if (open) next.set(OPEN, open)
    return next
  }

  function changeView(change: Partial<TransactionsView>, { replace = false } = {}) {
    setParams(write(change, openId), { replace })
  }

  function openTransaction(id: string) {
    // From one open row to another replaces the entry and keeps what it was, so closing still lands on the list.
    if (openId !== null) setParams(write({}, id), { replace: true, state: location.state })
    else setParams(write({}, id), { state: { openedHere: true } satisfies OpenedHere })
  }

  function closeTransaction() {
    if ((location.state as OpenedHere | null)?.openedHere) void navigate(-1)
    else setParams(write({}, null), { replace: true })
  }

  return { view, changeView, openId, openTransaction, closeTransaction }
}
