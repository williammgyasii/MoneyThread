import {
  columnVisibilityFeature,
  createColumnHelper,
  rowSortingFeature,
  tableFeatures,
  useTable,
  type SortingState,
  type Updater,
} from '@tanstack/react-table'
import { Fragment, useMemo } from 'react'
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { CategoryBadge } from '@/components/CategoryBadge'
import { Logo } from '@/components/Logo'
import { CategoryPicker } from '@/features/categories/CategoryPicker'
import type { FiledCategory } from '@/features/categories/schemas'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDate } from '@/lib/dates'
import { formatAmount, formatBalance } from '@/lib/money'
import { weekLabel, type Week } from '@/lib/weeks'
import { clashBadge, money, moneyIn, newBadge, pendingBadge } from '@/lib/ui'
import { categoryColor, categoryName } from './category'
import type { ColumnChoice } from './columnChoice'
import { isNew } from './isNew'
import { rowTime } from './rowTime'
import type { Transaction, TransactionSort, TransactionsView, WeekTotal } from './schemas'
import { RowMenu } from './RowMenu'
import { transferLabel } from './transfer'
import { accountLabel } from '@/lib/accounts'

const features = tableFeatures({ rowSortingFeature, columnVisibilityFeature })
const column = createColumnHelper<typeof features, Transaction>()

type OnPick = (transaction: Transaction, category: FiledCategory | null) => void

// Dates and amounts start newest and biggest; names start at A.
const columnsFor = (onPick: OnPick) => column.columns([
  column.accessor('date', {
    header: 'Date',
    sortDescFirst: true,
    cell: ({ row }) => <When transaction={row.original} />,
  }),
  column.accessor((transaction) => transaction.merchant_name ?? transaction.name, {
    id: 'name',
    header: 'Description',
    sortDescFirst: false,
    cell: ({ row }) => <Description transaction={row.original} isNew={isNew(row.original)} />,
  }),
  column.accessor('category', {
    header: 'Category',
    enableSorting: false,
    cell: ({ row }) => <CategoryCell transaction={row.original} onPick={onPick} />,
  }),
  column.accessor((transaction) => transaction.account.name, {
    id: 'account',
    header: 'Account',
    enableSorting: false,
    cell: ({ row }) => <AccountCell transaction={row.original} />,
  }),
  column.accessor('authorized_date', {
    id: 'paid_on',
    header: 'Paid on',
    enableSorting: false,
    cell: ({ row }) => (
      <span className="text-ink-muted">{row.original.authorized_date ? formatDate(row.original.authorized_date) : ''}</span>
    ),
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
  paid_on: 'hidden w-28 md:table-cell',
  amount: 'w-28 text-right',
  balance_after: 'hidden w-28 text-right sm:table-cell',
}

function CategoryCell({ transaction, onPick }: { transaction: Transaction; onPick: OnPick }) {
  const { category } = transaction
  return (
    <CategoryPicker
      label={`Category: ${category?.name ?? 'none yet'}`}
      value={category}
      pickedByHand={transaction.category_set_by === 'you'}
      onPick={(picked) => onPick(transaction, picked)}
      className="flex hover:opacity-80"
    >
      {category ? <CategoryBadge {...category} /> : <span className="text-ink-muted">Choose…</span>}
      {transaction.rule_clash.length > 1 && <span className={clashBadge}>{transaction.rule_clash.length} rules match</span>}
    </CategoryPicker>
  )
}

function When({ transaction }: { transaction: Transaction }) {
  const time = rowTime(transaction)
  return (
    <span className="flex flex-col text-ink-muted">
      <span className="truncate">{formatDate(transaction.date)}</span>
      {time && <span className="truncate text-xs text-ink-muted/80">{time}</span>}
    </span>
  )
}

function Description({ transaction, isNew }: { transaction: Transaction; isNew: boolean }) {
  const shown = transaction.merchant_name ?? transaction.name
  const transfer = transferLabel(transaction)
  return (
    <span className="flex min-w-0 items-center gap-2.5">
      <Logo src={transaction.logo_url} name={shown} color={categoryColor(transaction)} tone="soft" />
      <span className="flex min-w-0 flex-col">
        <span className="flex min-w-0 items-center">
          {/* The row opens on a click anywhere; this button is the way in from the keyboard. */}
          <button type="button" className="truncate rounded-sm text-left focus-visible:outline-2 focus-visible:outline-ink" title={shown}>
            {shown}
          </button>
          {isNew && <span className={`${newBadge} hidden md:inline`}>New</span>}
          {transaction.pending && <span className={`${pendingBadge} hidden md:inline`}>Pending</span>}
        </span>
        {transaction.note && (
          <span className="truncate text-xs italic text-ink-muted" title={transaction.note}>
            {transaction.note}
          </span>
        )}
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
            {categoryName(transaction)}
          </span>
        )}
      </span>
    </span>
  )
}

function AccountCell({ transaction: { account, bank } }: { transaction: Transaction }) {
  const label = accountLabel(account)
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

type Order = Pick<TransactionsView, 'sort' | 'dir'>

// A week of the tagged month; its money in and out once the API has added them up.
export type WeekHeader = Week & { total?: WeekTotal }

function WeekRow({ week, span }: { week: WeekHeader; span: number }) {
  const { total } = week
  return (
    <TableRow data-week={week.start} className="border-line bg-raised/50 hover:bg-raised/50">
      <TableCell colSpan={span} className="py-1.5">
        <span className="flex flex-wrap items-baseline gap-x-4 gap-y-0.5 text-xs">
          <span className="font-medium text-ink">{weekLabel(week)}</span>
          {total && Number(total.money_in) !== 0 && <span className={moneyIn}>In {formatAmount(total.money_in, null)}</span>}
          {total && Number(total.money_out) !== 0 && (
            <span className={`${money} text-ink-muted`}>Out {formatAmount(total.money_out, null)}</span>
          )}
        </span>
      </TableCell>
    </TableRow>
  )
}

function weekOf(weeks: WeekHeader[], date: string): WeekHeader | undefined {
  return weeks.find((week) => week.start <= date && date <= week.end)
}

type Props = {
  transactions: Transaction[]
  label?: string
  // Left out, the rows keep the order they came in and the headers are plain labels.
  order?: { current: Order; onSort: (order: Order) => void }
  onOpen: (id: string) => void
  onPick: OnPick
  onDelete: (transaction: Transaction, deleted: boolean) => void
  columns: ColumnChoice
  // Given, each week's first row has a header line above it; only when the rows run by date.
  weeks?: WeekHeader[]
}

/** The rows the server already sorted; a header click asks the server for the other order. */
export function TransactionsTable({ transactions, label = 'Transactions', order, onOpen, onPick, onDelete, columns: shown, weeks }: Props) {
  const columns = useMemo(() => columnsFor(onPick), [onPick])
  const sorting: SortingState = order ? [{ id: order.current.sort, desc: order.current.dir === 'desc' }] : []

  function changeSorting(updater: Updater<SortingState>) {
    const [first] = typeof updater === 'function' ? updater(sorting) : updater
    if (first) order?.onSort({ sort: first.id as TransactionSort, dir: first.desc ? 'desc' : 'asc' })
  }

  const table = useTable({
    features,
    columns,
    data: transactions,
    getRowId: (transaction) => transaction.id,
    state: { sorting, columnVisibility: shown },
    onSortingChange: changeSorting,
    manualSorting: true,
    enableSortingRemoval: false,
    enableMultiSort: false,
  })

  return (
    <Table aria-label={label} className="table-fixed">
      <TableHeader>
        {table.getHeaderGroups().map((group) => (
          <TableRow key={group.id} className="border-line hover:bg-transparent">
            <TableHead className="w-8 px-1">
              <span className="sr-only">More</span>
            </TableHead>
            {group.headers.filter((header) => header.column.getIsVisible()).map((header) => {
              const sorted = header.column.getIsSorted()
              return (
                <TableHead
                  key={header.id}
                  aria-sort={sorted ? (sorted === 'asc' ? 'ascending' : 'descending') : undefined}
                  className={`${LAYOUT[header.column.id]} text-xs font-medium text-ink-muted`}
                >
                  {order && header.column.getCanSort() ? (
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
        {table.getRowModel().rows.map((row, index, all) => {
          const week = weeks && weekOf(weeks, row.original.date)
          const startsWeek = week !== undefined && (index === 0 || weekOf(weeks!, all[index - 1].original.date) !== week)
          return (
            <Fragment key={row.id}>
              {startsWeek && <WeekRow week={week} span={table.getVisibleLeafColumns().length + 1} />}
              <TableRow className="cursor-pointer border-line hover:bg-raised/60" onClick={() => onOpen(row.id)}>
                <TableCell className="w-8 px-1 py-2.5">
                  <RowMenu transaction={row.original} onDelete={onDelete} />
                </TableCell>
                {row.getVisibleCells().map((cell) => (
                  <TableCell key={cell.id} className={`${LAYOUT[cell.column.id]} truncate py-2.5`}>
                    <table.FlexRender cell={cell} />
                  </TableCell>
                ))}
              </TableRow>
            </Fragment>
          )
        })}
      </TableBody>
    </Table>
  )
}

