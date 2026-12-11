import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useGetTransactionsInfiniteQuery } from '@/features/transactions/api'
import { LoadMore } from '@/features/transactions/LoadMore'
import type { TransactionsView } from '@/features/transactions/schemas'
import { formatDay } from '@/lib/dates'
import { formatAmount } from '@/lib/money'
import { money, moneyIn, muted, notice } from '@/lib/ui'

/** The rows a category's amount adds up: settled, in the tagged months, newest first. */
function categoryView(categoryId: string, months: string[]): TransactionsView {
  return {
    sort: 'date',
    dir: 'desc',
    q: '',
    filters: { accounts: [], categories: [categoryId], direction: null, pending: false, months, hideTransfers: false },
  }
}

/** Every row in a category as a small table; the next page loads near its end. */
export function CategoryRows({ categoryId, name, months }: { categoryId: string; name: string; months: string[] }) {
  const { data, isLoading, isError, isFetchNextPageError, hasNextPage, isFetchingNextPage, fetchNextPage } =
    useGetTransactionsInfiniteQuery(categoryView(categoryId, months))
  const transactions = data?.pages.flatMap((page) => page.transactions) ?? []

  if (isError && !isFetchNextPageError) return <p className={notice}>These rows didn’t load. Try again in a moment.</p>
  if (isLoading) return <p className={muted}>Loading…</p>
  if (transactions.length === 0) return <p className={muted}>No settled rows in these months.</p>
  return (
    <>
      <Table aria-label={`Transactions in ${name}`}>
        <TableHeader>
          <TableRow>
            <TableHead className="w-16">Date</TableHead>
            <TableHead>Name</TableHead>
            <TableHead className="text-right">Amount</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {transactions.map((transaction) => (
            <TableRow key={transaction.id}>
              <TableCell className="text-xs text-ink-muted">{formatDay(transaction.date)}</TableCell>
              <TableCell className="max-w-0 truncate">{transaction.merchant_name ?? transaction.name}</TableCell>
              <TableCell className={`text-right ${Number(transaction.amount) < 0 ? money : moneyIn}`}>
                {formatAmount(transaction.amount, transaction.iso_currency_code)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <LoadMore hasMore={hasNextPage} loading={isFetchingNextPage} failed={isFetchNextPageError} onMore={() => void fetchNextPage()} />
    </>
  )
}
