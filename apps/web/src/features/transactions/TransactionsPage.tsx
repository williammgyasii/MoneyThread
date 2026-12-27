import { useCallback, useMemo, useState } from 'react'
import { ListFilter, Trash2, Users } from 'lucide-react'
import { useShell } from '@/app/layout/useShell'
import { Skeleton } from '@/components/ui/skeleton'
import { RuleOffer } from '@/features/categories/RuleOffer'
import { RulesPanel } from '@/features/categories/RulesPanel'
import { PayersSheet } from '@/features/payers/PayersSheet'
import type { FiledCategory } from '@/features/categories/schemas'
import { menuButton, muted, notice, pageTitle, panel, plainButton, quietButton } from '@/lib/ui'
import { weeksOf } from '@/lib/weeks'
import { useGetTransactionsInfiniteQuery, useGetTransactionWeeksQuery, usePickCategoryMutation, useSetDeletedMutation } from './api'
import { useColumnChoice } from './columnChoice'
import { ColumnsMenu } from './ColumnsMenu'
import { FilterBar } from './FilterBar'
import { hasFilters, NO_FILTERS } from './filters'
import { LoadMore } from './LoadMore'
import { MoneyTabs } from './MoneyTabs'
import type { Transaction, TransactionsView } from './schemas'
import { SimilarRows } from './SimilarRows'
import { TransactionSearch } from './TransactionSearch'
import { TransactionSheet } from './TransactionSheet'
import { TransactionsTable, type WeekHeader } from './TransactionsTable'
import { useTransactionsView } from './useTransactionsView'

const NO_ROWS: Transaction[] = []
const LOADING_ROWS = 8

function emptyMessage(q: string, filtered: boolean) {
  if (q && filtered) return `No transactions match “${q}” with these filters.`
  if (q) return `No transactions match “${q}”.`
  if (filtered) return 'No transactions match these filters.'
  return 'No transactions yet. Plaid can take a minute after linking; press Refresh.'
}

function countLabel(shown: number, total: number) {
  const noun = total === 1 ? 'transaction' : 'transactions'
  return shown < total ? `${shown.toLocaleString()} of ${total.toLocaleString()} ${noun}` : `${total.toLocaleString()} ${noun}`
}

// Weeks split the rows only in one month and in date order; a search also finds rows by meaning, which no week adds up.
function useWeekHeaders(view: TransactionsView): WeekHeader[] | undefined {
  const { months } = view.filters
  const shown = months.length === 1 && view.sort === 'date' && view.q === ''
  const { data } = useGetTransactionWeeksQuery(view.filters, { skip: !shown })
  return useMemo(
    () => (shown ? weeksOf(months[0]).map((week) => ({ ...week, total: data?.weeks.find((total) => total.start === week.start) })) : undefined),
    [shown, months, data],
  )
}

export function TransactionsPage() {
  const { ledger } = useShell()
  const { view, changeView, openId, openTransaction, closeTransaction } = useTransactionsView()
  const { data, currentData, isLoading, isError, isFetchNextPageError, hasNextPage, isFetchingNextPage, fetchNextPage } =
    useGetTransactionsInfiniteQuery(view)
  // After a new sort or search, `data` still holds the last view's rows; they stay, dimmed, until the new ones come.
  const stale = data !== undefined && currentData === undefined
  const transactions = useMemo(() => data?.pages.flatMap((page) => page.transactions) ?? NO_ROWS, [data])
  const total = data?.pages.at(-1)?.total ?? 0
  const filtered = hasFilters(view.filters)
  const weeks = useWeekHeaders(view)
  const [columns, showColumn] = useColumnChoice()
  const [pickCategory] = usePickCategoryMutation()
  const [pickFailed, setPickFailed] = useState<string | null>(null)
  const [offer, setOffer] = useState<{ row: Transaction; category: FiledCategory } | null>(null)
  const [rulesOpen, setRulesOpen] = useState(false)
  const [payersOpen, setPayersOpen] = useState(false)
  const [setDeleted] = useSetDeletedMutation()
  const [justDeleted, setJustDeleted] = useState<Transaction | null>(null)
  const onDelete = useCallback(
    (transaction: Transaction, deleted: boolean) => {
      setJustDeleted(deleted ? transaction : null)
      void setDeleted({ id: transaction.id, deleted })
    },
    [setDeleted],
  )
  const onPick = useCallback(
    (transaction: Transaction, category: FiledCategory | null) => {
      setPickFailed(null)
      setOffer(null)
      pickCategory({ id: transaction.id, category })
        .unwrap()
        .then(() => category && setOffer({ row: transaction, category }))
        .catch(() => {
          const name = transaction.shown_name
          const before = transaction.category ? ` It's back to ${transaction.category.name}.` : ''
          setPickFailed(`Couldn't save the category for ${name}.${before}`)
        })
    },
    [pickCategory],
  )

  return (
    <>
      <h1 className={pageTitle}>Transactions</h1>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <TransactionSearch q={view.q} onSearch={(q) => changeView({ q }, { replace: true })} />
        <div className="flex items-center gap-3">
          {data && (
            <p aria-live="polite" className={`${muted} ${stale ? 'opacity-50' : ''}`}>
              {countLabel(transactions.length, total)}
            </p>
          )}
          <button type="button" className={menuButton} onClick={() => setRulesOpen(true)}>
            <ListFilter aria-hidden className="size-3.5 text-ink-muted" />
            Rules
          </button>
          <button type="button" className={menuButton} onClick={() => setPayersOpen(true)}>
            <Users aria-hidden className="size-3.5 text-ink-muted" />
            Payers
          </button>
          <button
            type="button"
            aria-pressed={view.filters.deleted}
            className={menuButton}
            onClick={() => changeView({ filters: { ...view.filters, deleted: !view.filters.deleted } })}
          >
            <Trash2 aria-hidden className="size-3.5 text-ink-muted" />
            Deleted
          </button>
          <ColumnsMenu choice={columns} onShow={showColumn} />
        </div>
      </div>
      <MoneyTabs filters={view.filters} onChange={(filters) => changeView({ filters })} />
      <FilterBar filters={view.filters} onChange={(filters) => changeView({ filters })} />
      {pickFailed && (
        <p role="alert" className={`${notice} mb-4`}>
          {pickFailed}
        </p>
      )}
      {justDeleted && (
        <div className={`${panel} mb-4 flex items-center justify-between gap-3 py-2.5`}>
          <p role="status" className={muted}>
            Deleted {justDeleted.shown_name}. It’s left out of your totals.
          </p>
          <button type="button" className={plainButton} onClick={() => onDelete(justDeleted, false)}>
            Undo
          </button>
        </div>
      )}
      <RulesPanel open={rulesOpen} onOpenChange={setRulesOpen} />
      <PayersSheet open={payersOpen} onOpenChange={setPayersOpen} />
      {offer && <RuleOffer key={offer.row.id} row={offer.row} category={offer.category} onClose={() => setOffer(null)} />}
      <section
        aria-label="Transaction list"
        aria-busy={stale}
        className={`${panel} transition-opacity duration-200 ${stale ? 'opacity-50' : ''}`}
      >
        {isLoading && (
          <div className="space-y-3 py-2" aria-label="Loading transactions">
            {Array.from({ length: LOADING_ROWS }, (_, i) => (
              <Skeleton key={i} className="h-6 w-full" />
            ))}
          </div>
        )}
        {isError && !data && <p className={muted}>Couldn't load your transactions. Press Refresh to try again.</p>}
        {data && transactions.length === 0 && (
          <div className="flex flex-wrap items-center gap-3">
            <p className={muted}>{emptyMessage(view.q, filtered)}</p>
            {filtered && (
              <button type="button" className={quietButton} onClick={() => changeView({ filters: NO_FILTERS })}>
                Clear filters
              </button>
            )}
          </div>
        )}
        {transactions.length > 0 && (
          <>
            <TransactionsTable
              transactions={transactions}
              order={{ current: view, onSort: (order) => changeView(order) }}
              onOpen={openTransaction}
              onPick={onPick}
              onDelete={onDelete}
              columns={columns}
              weeks={weeks}
            />
            <LoadMore
              hasMore={hasNextPage && !stale}
              loading={isFetchingNextPage}
              failed={isFetchNextPageError}
              onMore={() => void fetchNextPage()}
            />
          </>
        )}
      </section>
      <SimilarRows view={view} onOpen={openTransaction} onPick={onPick} onDelete={onDelete} columns={columns} />
      <TransactionSheet
        openId={openId}
        row={transactions.find((t) => t.id === openId)}
        onClose={closeTransaction}
        onOpen={openTransaction}
        bankLinks={ledger.bank_links}
        onPick={onPick}
      />
    </>
  )
}
