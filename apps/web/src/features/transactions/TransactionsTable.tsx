import { createColumnHelper, rowSortingFeature, tableFeatures, useTable, type SortingState, type Updater } from '@tanstack/react-table'
import { useMemo } from 'react'
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { categoryLook } from '@/lib/categories'
import { formatDate } from '@/lib/dates'
import { formatAmount, formatBalance } from '@/lib/money'
import { money, moneyIn, newBadge, pendingBadge } from '@/lib/ui'
import { CategoryBadge } from './CategoryBadge'
import { isNewSince } from './newSince'
import type { Transaction, TransactionSort, TransactionsView } from './schemas'
import { transferLabel } from './transfer'

const features = tableFeatures({ rowSortingFeature })
const column = createColumnHelper<typeof features, Transaction>()

// Dates and amounts start newest and biggest; names start at A. `lastVisit` marks the rows that are new since it.
const columnsSince = (lastVisit: string | null) => column.columns([
  column.accessor('date', {
    header: 'Date',
    sortDescFirst: true,
    cell: ({ row }) => <span className="text-ink-muted">{formatDate(row.original.date)}</span>,
  }),
  column.accessor((transaction) => transaction.merchant_name ?? transaction.name, {
    id: 'name',
    header: 'Description',
    sortDescFirst: false,
    cell: ({ row }) => <Description transaction={row.original} isNew={isNewSince(row.original, lastVisit)} />,
  }),
  column.accessor('category', {
    header: 'Category',
    enableSorting: false,
    cell: ({ row }) => <CategoryBadge category={row.original.category} />,
  }),
  column.accessor((transaction) => transaction.account.name, {
    id: 'account',
    header: 'Account',
    enableSorting: false,
    cell: ({ row }) => <AccountCell transaction={row.original} />,
  }),
  column.accessor('amount', {
    header: 'Amount',
    sortDescFirst: true,
    cell: ({ row }) => (
      <span className={Number(row.original.amount) < 0 ? money : moneyIn}>
        {formatAmount(row.original.amount, row.original.iso_currency_code)}
      </span>
    ),
  }),
  column.accessor('balance_after', {
    header: 'Balance',
    enableSorting: false,
    cell: ({ row }) => (
      <span className={`${money} text-ink-muted`}>
        {formatBalance(row.original.balance_after, row.original.iso_currency_code)}
      </span>
    ),
  }),
])

// Each column's width and alignment, on its header and its cells alike. On a phone only date, description and
// amount stay; the category moves under the description.
const LAYOUT: Record<string, string> = {
  date: 'w-[5.5rem] text-xs sm:w-28 sm:text-sm',
  name: '',
  category: 'hidden w-44 md:table-cell',
  account: 'hidden w-52 lg:table-cell',
  amount: 'w-28 text-right',
  balance_after: 'hidden w-28 text-right sm:table-cell',
}

function Description({ transaction, isNew }: { transaction: Transaction; isNew: boolean }) {
  const shown = transaction.merchant_name ?? transaction.name
  const transfer = transferLabel(transaction)
  return (
    <span className="flex min-w-0 items-center gap-2.5">
      <Logo src={transaction.logo_url} name={shown} color={categoryLook(transaction.category)?.color ?? null} tone="soft" />
      <span className="flex min-w-0 flex-col">
        <span className="flex min-w-0 items-center">
          {/* The row opens on a click anywhere; this button is the way in from the keyboard. */}
          <button type="button" className="truncate rounded-sm text-left focus-visible:outline-2 focus-visible:outline-ink" title={shown}>
            {shown}
          </button>
          {isNew && <span className={`${newBadge} hidden md:inline`}>New</span>}
          {transaction.pending && <span className={`${pendingBadge} hidden md:inline`}>Pending</span>}
        </span>
        {/* On a phone the tags move under the name, so a short name isn't squeezed to one letter. */}
        {transfer ? (
          <span className="truncate text-xs text-ink-muted">
            {isNew && <span className="text-brand md:hidden">New · </span>}
            {transaction.pending && <span className="text-warn md:hidden">Pending · </span>}
            {transfer}
          </span>
        ) : (
          <span className="truncate text-xs text-ink-muted md:hidden">
            {isNew && <span className="text-brand">New · </span>}
            {transaction.pending && <span className="text-warn">Pending · </span>}
            {categoryLook(transaction.category)?.label}
          </span>
        )}
      </span>
    </span>
  )
}

function AccountCell({ transaction: { account, bank } }: { transaction: Transaction }) {
  const label = account.mask ? `${account.name} ••${account.mask}` : account.name
  return (
    <span className="flex min-w-0 items-center gap-2" title={`${bank.name} · ${label}`}>
      <Logo src={bank.logo_url} name={bank.name} color={bank.primary_color} tone="solid" className="size-5 text-[10px]" />
      <span className="truncate text-ink-muted">{label}</span>
    </span>
  )
}

function SortIcon({ sorted }: { sorted: false | 'asc' | 'desc' }) {
  const Icon = sorted === 'asc' ? ArrowUp : sorted === 'desc' ? ArrowDown : ChevronsUpDown
  return <Icon aria-hidden className={`size-3.5 ${sorted ? 'text-ink' : 'text-ink-muted/60'}`} />
}

type Props = {
  transactions: Transaction[]
  view: TransactionsView
  onSort: (order: Pick<TransactionsView, 'sort' | 'dir'>) => void
  onOpen: (id: string) => void
  // The reader's previous visit; rows first seen after it are tagged New.
  lastVisit: string | null
}

/** The rows the server already sorted; a header click asks the server for the other order. */
export function TransactionsTable({ transactions, view, onSort, onOpen, lastVisit }: Props) {
  const columns = useMemo(() => columnsSince(lastVisit), [lastVisit])
  const sorting: SortingState = [{ id: view.sort, desc: view.dir === 'desc' }]

  function changeSorting(updater: Updater<SortingState>) {
    const [first] = typeof updater === 'function' ? updater(sorting) : updater
    if (first) onSort({ sort: first.id as TransactionSort, dir: first.desc ? 'desc' : 'asc' })
  }

  const table = useTable({
    features,
    columns,
    data: transactions,
    getRowId: (transaction) => transaction.id,
    state: { sorting },
    onSortingChange: changeSorting,
    manualSorting: true,
    enableSortingRemoval: false,
    enableMultiSort: false,
  })

  return (
    <Table aria-label="Transactions" className="table-fixed">
      <TableHeader>
        {table.getHeaderGroups().map((group) => (
          <TableRow key={group.id} className="border-line hover:bg-transparent">
            {group.headers.map((header) => {
              const sorted = header.column.getIsSorted()
              return (
                <TableHead
                  key={header.id}
                  aria-sort={sorted ? (sorted === 'asc' ? 'ascending' : 'descending') : undefined}
                  className={`${LAYOUT[header.column.id]} text-xs font-medium text-ink-muted`}
                >
                  {header.column.getCanSort() ? (
                    <button
                      type="button"
                      onClick={header.column.getToggleSortingHandler()}
                      className="inline-flex items-center gap-1 rounded-md py-1 transition-colors hover:text-ink"
                    >
                      <table.FlexRender header={header} />
                      <SortIcon sorted={sorted} />
                    </button>
                  ) : (
                    <table.FlexRender header={header} />
                  )}
                </TableHead>
              )
            })}
          </TableRow>
        ))}
      </TableHeader>
      <TableBody>
        {table.getRowModel().rows.map((row) => (
          <TableRow key={row.id} className="cursor-pointer border-line hover:bg-raised/60" onClick={() => onOpen(row.id)}>
            {row.getAllCells().map((cell) => (
              <TableCell
                key={cell.id}
                className={`${LAYOUT[cell.column.id]} truncate py-2.5`}
              >
                <table.FlexRender cell={cell} />
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

