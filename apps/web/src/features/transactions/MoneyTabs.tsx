import type { TransactionFilters } from './filters'

type Tab = { label: string; direction: TransactionFilters['direction'] }

const TABS: Tab[] = [
  { label: 'All', direction: null },
  { label: 'Income', direction: 'in' },
  { label: 'Expenses', direction: 'out' },
]

/** All, Income or Expenses. Income and Expenses leave out moves between his own accounts, which aren't either. */
export function MoneyTabs({ filters, onChange }: { filters: TransactionFilters; onChange: (filters: TransactionFilters) => void }) {
  return (
    <div role="tablist" aria-label="Income and expenses" className="mb-3 inline-flex gap-1 rounded-xl bg-raised p-1">
      {TABS.map(({ label, direction }) => {
        const selected = filters.direction === direction
        const tone = direction === 'in' ? 'text-gain' : direction === 'out' ? 'text-loss' : 'text-ink'
        return (
          <button
            key={label}
            type="button"
            role="tab"
            aria-selected={selected}
            className={`rounded-lg px-3 py-1 text-sm font-medium transition-colors ${selected ? `bg-surface shadow-sm ${tone}` : 'text-ink-muted hover:text-ink'}`}
            onClick={() => onChange({ ...filters, direction, hideTransfers: direction !== null })}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}
