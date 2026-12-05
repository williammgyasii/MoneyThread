import type { ReactNode } from 'react'
import { ChevronDown, X } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { Checkbox } from '@/components/ui/checkbox'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { categoryLook } from '@/lib/categories'
import { formatDate, localDay } from '@/lib/dates'
import { quietButton } from '@/lib/ui'
import { useGetTransactionFacetsQuery } from './api'
import { DATE_PRESETS, datePreset, NO_FILTERS, type TransactionFilters } from './filters'
import type { TransactionFacets } from './schemas'

type Props = {
  filters: TransactionFilters
  onChange: (filters: TransactionFilters) => void
}

const menuButton =
  'inline-flex items-center gap-1.5 rounded-lg bg-surface px-2.5 py-1.5 text-sm ring-1 ring-line transition-colors hover:bg-raised aria-expanded:bg-raised'
const option = 'flex cursor-pointer items-center gap-2.5 rounded-md px-1.5 py-1.5 text-sm hover:bg-raised'
const segment =
  'flex-1 rounded-md px-2 py-1 text-xs text-ink-muted transition-colors hover:text-ink aria-pressed:bg-surface aria-pressed:text-ink aria-pressed:shadow-sm'

function toggled(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}

function accountLabel(account: { name: string; mask: string | null }) {
  return account.mask ? `${account.name} ••${account.mask}` : account.name
}

function Menu({ label, count, children }: { label: string; count: number; children: ReactNode }) {
  return (
    <Popover>
      <PopoverTrigger className={menuButton}>
        {label}
        {count > 0 && (
          <span aria-hidden className="rounded bg-ink px-1 text-[10px] font-semibold text-surface">
            {count}
          </span>
        )}
        <ChevronDown aria-hidden className="size-3.5 text-ink-muted" />
      </PopoverTrigger>
      <PopoverContent align="start" className="max-h-80 w-72 overflow-y-auto">
        {children}
      </PopoverContent>
    </Popover>
  )
}

function Segments<T>({ label, value, choices, onPick }: { label: string; value: T; choices: [T, string][]; onPick: (value: T) => void }) {
  return (
    <div role="group" aria-label={label} className="flex gap-1 rounded-lg bg-raised p-0.5">
      {choices.map(([choice, words]) => (
        <button key={words} type="button" aria-pressed={choice === value} className={segment} onClick={() => onPick(choice)}>
          {words}
        </button>
      ))}
    </div>
  )
}

function dateLabel(from: string | null, to: string | null): string {
  const today = localDay()
  const preset = DATE_PRESETS.find(({ id }) => {
    const range = datePreset(id, today)
    return range.from === from && range.to === to
  })
  if (preset) return preset.label
  if (from && to) return `${formatDate(from)} – ${formatDate(to)}`
  return from ? `From ${formatDate(from)}` : `Until ${formatDate(to!)}`
}

type Chip = { key: string; label: string; without: TransactionFilters }

function chipsFor(filters: TransactionFilters, facets: TransactionFacets | undefined): Chip[] {
  const chips: Chip[] = []
  for (const id of filters.accounts) {
    const account = facets?.accounts.find((a) => a.id === id)
    chips.push({ key: `account-${id}`, label: account ? accountLabel(account) : 'An account', without: { ...filters, accounts: filters.accounts.filter((a) => a !== id) } })
  }
  for (const category of filters.categories) {
    const label = categoryLook(category)?.label ?? category
    chips.push({ key: `category-${category}`, label, without: { ...filters, categories: filters.categories.filter((c) => c !== category) } })
  }
  if (filters.direction) {
    chips.push({ key: 'direction', label: filters.direction === 'in' ? 'Money in' : 'Money out', without: { ...filters, direction: null } })
  }
  if (filters.pending !== null) {
    chips.push({ key: 'pending', label: filters.pending ? 'Pending' : 'Settled', without: { ...filters, pending: null } })
  }
  if (filters.from || filters.to) {
    chips.push({ key: 'dates', label: dateLabel(filters.from, filters.to), without: { ...filters, from: null, to: null } })
  }
  if (filters.hideTransfers) {
    chips.push({ key: 'transfers', label: 'No moves between my accounts', without: { ...filters, hideTransfers: false } })
  }
  return chips
}

/** Menus to narrow the list, and a chip for each filter that is on. */
export function FilterBar({ filters, onChange }: Props) {
  const { data: facets } = useGetTransactionFacetsQuery()
  const chips = chipsFor(filters, facets)
  const dates = filters.from || filters.to ? 1 : 0
  const types = [filters.direction, filters.pending, filters.hideTransfers || null].filter((f) => f !== null).length

  return (
    <div className="mb-4 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Menu label="Account" count={filters.accounts.length}>
          {facets?.accounts.map((account) => (
            <label key={account.id} className={option}>
              <Checkbox
                checked={filters.accounts.includes(account.id)}
                onCheckedChange={() => onChange({ ...filters, accounts: toggled(filters.accounts, account.id) })}
              />
              <Logo src={account.bank.logo_url} name={account.bank.name} color={account.bank.primary_color} tone="solid" className="size-5 text-[10px]" />
              <span className="truncate">{accountLabel(account)}</span>
            </label>
          ))}
        </Menu>
        <Menu label="Category" count={filters.categories.length}>
          {facets?.categories.map(({ category, count }) => {
            const look = categoryLook(category)
            return (
              <label key={category} className={option}>
                <Checkbox
                  checked={filters.categories.includes(category)}
                  onCheckedChange={() => onChange({ ...filters, categories: toggled(filters.categories, category) })}
                />
                <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ backgroundColor: look?.color }} />
                <span className="flex-1 truncate">{look?.label ?? category}</span>
                <span className="text-xs tabular-nums text-ink-muted">{count}</span>
              </label>
            )
          })}
        </Menu>
        <Menu label="Dates" count={dates}>
          <div className="grid grid-cols-2 gap-1">
            {DATE_PRESETS.map(({ id, label }) => (
              <button key={id} type="button" className={`${option} justify-center`} onClick={() => onChange({ ...filters, ...datePreset(id, localDay()) })}>
                {label}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2 border-t border-line pt-2.5">
            <label className="grid gap-1 text-xs text-ink-muted">
              From
              <input
                type="date"
                value={filters.from ?? ''}
                max={filters.to ?? undefined}
                onChange={(event) => onChange({ ...filters, from: event.target.value || null })}
                className="rounded-md bg-surface px-2 py-1 text-sm text-ink ring-1 ring-line"
              />
            </label>
            <label className="grid gap-1 text-xs text-ink-muted">
              To
              <input
                type="date"
                value={filters.to ?? ''}
                min={filters.from ?? undefined}
                onChange={(event) => onChange({ ...filters, to: event.target.value || null })}
                className="rounded-md bg-surface px-2 py-1 text-sm text-ink ring-1 ring-line"
              />
            </label>
          </div>
        </Menu>
        <Menu label="Type" count={types}>
          <Segments<TransactionFilters['direction']>
            label="Money"
            value={filters.direction}
            choices={[[null, 'All'], ['in', 'Money in'], ['out', 'Money out']]}
            onPick={(direction) => onChange({ ...filters, direction })}
          />
          <Segments<TransactionFilters['pending']>
            label="Status"
            value={filters.pending}
            choices={[[null, 'Any status'], [true, 'Pending'], [false, 'Settled']]}
            onPick={(pending) => onChange({ ...filters, pending })}
          />
          <label className={option}>
            <Checkbox checked={filters.hideTransfers} onCheckedChange={(checked) => onChange({ ...filters, hideTransfers: checked })} />
            Hide moves between my accounts
          </label>
        </Menu>
      </div>
      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <ul aria-label="Active filters" className="flex flex-wrap gap-1.5">
            {chips.map((chip) => (
              <li key={chip.key} className="inline-flex items-center gap-1 rounded-md bg-raised py-0.5 pr-0.5 pl-2 text-xs">
                <span>{chip.label}</span>
                <button
                  type="button"
                  aria-label={`Remove ${chip.label}`}
                  className="rounded p-0.5 text-ink-muted hover:bg-surface hover:text-ink"
                  onClick={() => onChange(chip.without)}
                >
                  <X aria-hidden className="size-3" />
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className={quietButton} onClick={() => onChange(NO_FILTERS)}>
            Clear all
          </button>
        </div>
      )}
    </div>
  )
}
