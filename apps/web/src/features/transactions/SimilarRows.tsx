import type { FiledCategory } from '@/features/categories/schemas'
import { muted, panel, panelTitle } from '@/lib/ui'
import { useSimilarTransactions } from './api'
import type { ColumnChoice } from './columnChoice'
import type { Transaction, TransactionsView } from './schemas'
import { TransactionsTable } from './TransactionsTable'

type Props = {
  view: TransactionsView
  onOpen: (id: string) => void
  onPick: (transaction: Transaction, category: FiledCategory | null) => void
  onDelete: (transaction: Transaction, deleted: boolean) => void
  columns: ColumnChoice
}

/** Rows that mean what the search means but don't share its letters, best first. Nothing found, or the lookup
failing, shows nothing: the letter matches above are the answer then. */
export function SimilarRows({ view, onOpen, onPick, onDelete, columns }: Props) {
  const { currentData, isFetching } = useSimilarTransactions(view)

  if (isFetching && !currentData) return <p className={`${muted} mt-4`}>Looking for similar…</p>
  if (!currentData || currentData.rows.length === 0) return null
  return (
    <section aria-labelledby="similar-heading" className={`${panel} mt-4`}>
      <h2 id="similar-heading" className={panelTitle}>
        Similar
      </h2>
      <TransactionsTable
        transactions={currentData.rows}
        label="Similar"
        onOpen={onOpen}
        onPick={onPick}
        onDelete={onDelete}
        columns={columns}
      />
    </section>
  )
}
