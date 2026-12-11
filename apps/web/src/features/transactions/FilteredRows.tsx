import { ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { accountLabel } from '@/lib/accounts'
import { formatDay } from '@/lib/dates'
import { formatAmount } from '@/lib/money'
import { money, moneyIn, muted, notice, quietButton } from '@/lib/ui'
import { useGetTransactionsInfiniteQuery } from './api'
import { NO_FILTERS } from './filters'
import { LoadMore } from './LoadMore'
import type { TransactionsView } from './schemas'

type Filters = Partial<TransactionsView['filters']>

/** The settled rows a sheet adds up, newest first, as a small table; the next page loads near its end. Each row
leads to its full details on Transactions. */
export function FilteredRows({ label, filters, empty }: { label: string; filters: Filters; empty: string }) {
  const view: TransactionsView = { sort: 'date', dir: 'desc', q: '', filters: { ...NO_FILTERS, pending: false, ...filters } }
  const { data, isLoading, isError, isFetchNextPageError, hasNextPage, isFetchingNextPage, fetchNextPage } = useGetTransactionsInfiniteQuery(view)
  const transactions = data?.pages.flatMap((page) => page.transactions) ?? []

  if (isError && !isFetchNextPageError) return <p className={notice}>These rows didn’t load. Try again in a moment.</p>
  if (isLoading) return <p className={muted}>Loading…</p>
  if (transactions.length === 0) return <p className={muted}>{empty}</p>
  return (
    <>
      <Table aria-label={label}>
        <TableHeader>
          <TableRow>
            <TableHead className="w-16">Date</TableHead>
            <TableHead>Name</TableHead>
            <TableHead>Account</TableHead>
            <TableHead className="text-right">Amount</TableHead>
            <TableHead className="w-8">
              <span className="sr-only">Open</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {transactions.map((transaction) => (
            <TableRow key={transaction.id}>
              <TableCell className="text-xs text-ink-muted">{formatDay(transaction.date)}</TableCell>
              <TableCell className="max-w-0 truncate" title={transaction.merchant_name ?? transaction.name}>
                {transaction.merchant_name ?? transaction.name}
              </TableCell>
              <TableCell className="max-w-0 truncate text-xs text-ink-muted" title={accountLabel(transaction.account)}>
                {accountLabel(transaction.account)}
              </TableCell>
              <TableCell className={`text-right ${Number(transaction.amount) < 0 ? money : moneyIn}`}>
                {formatAmount(transaction.amount, transaction.iso_currency_code)}
              </TableCell>
              <TableCell className="px-1">
                <Link
                  to={`/transactions?t=${transaction.id}`}
                  aria-label={`Go to transaction ${transaction.merchant_name ?? transaction.name}`}
                  title="Go to transaction"
                  className={quietButton}
                >
                  <ArrowUpRight aria-hidden className="size-4" />
                </Link>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <LoadMore hasMore={hasNextPage} loading={isFetchingNextPage} failed={isFetchNextPageError} onMore={() => void fetchNextPage()} />
    </>
  )
}
