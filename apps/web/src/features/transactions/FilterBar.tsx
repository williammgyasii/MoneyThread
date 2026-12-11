import type { ReactNode } from 'react'
import { ChevronDown, X } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { MonthTags } from '@/components/MonthTags'
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { flatMenu, menuButton, menuOption as option, quietButton } from '@/lib/ui'
import { useGetCategoriesQuery } from '@/features/categories/api'
import { categoriesById, TYPE_LABELS, type Categories, type FiledCategory } from '@/features/categories/schemas'
import { useGetTransactionFacetsQuery } from './api'
import { hasFilters, NO_FILTERS, type TransactionFilters } from './filters'
import type { TransactionFacets } from './schemas'

type Props = {
  filters: TransactionFilters
  onChange: (filters: TransactionFilters) => void
}

const groupLabel = 'px-2 pt-1 text-[11px] font-semibold tracking-wide text-ink-muted uppercase'
const separator = 'mx-0 my-1.5 bg-line'
// Room on the right for the tick; highlighted the way a hovered option is.
const item = `${option} pr-8 focus:bg-raised`

function toggled(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}

function accountLabel(account: { name: string; mask: string | null }) {
  return account.mask ? `${account.name} ••${account.mask}` : account.name
}

function Menu({ label, count, children }: { label: string; count: number; children: ReactNode }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className={menuButton}>
        {label}
        {count > 0 && (
          <span aria-hidden className="rounded bg-ink px-1 text-[10px] font-semibold text-surface">
            {count}
          </span>
        )}
        <ChevronDown aria-hidden className="size-3.5 text-ink-muted" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className={`${flatMenu} max-h-80 w-72 gap-0.5`}>
        {children}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function Choices<T extends string>({ label, value, choices, onPick }: { label: string; value: T; choices: [T, string][]; onPick: (value: T) => void }) {
  return (
    <DropdownMenuRadioGroup value={value} onValueChange={(picked: T) => onPick(picked)}>
      <DropdownMenuLabel className={groupLabel}>{label}</DropdownMenuLabel>
      {choices.map(([choice, words]) => (
        <DropdownMenuRadioItem key={choice} value={choice} closeOnClick={false} className={item}>
          {words}
        </DropdownMenuRadioItem>
      ))}
    </DropdownMenuRadioGroup>
  )
}

type Chip = { key: string; label: string; without: TransactionFilters }

function chipsFor(filters: TransactionFilters, facets: TransactionFacets | undefined, named: Map<string, FiledCategory>): Chip[] {
  const chips: Chip[] = []
  for (const id of filters.accounts) {
    const account = facets?.accounts.find((a) => a.id === id)
    chips.push({ key: `account-${id}`, label: account ? accountLabel(account) : 'An account', without: { ...filters, accounts: filters.accounts.filter((a) => a !== id) } })
  }
  for (const id of filters.categories) {
    const label = named.get(id)?.name ?? 'A category'
    chips.push({ key: `category-${id}`, label, without: { ...filters, categories: filters.categories.filter((c) => c !== id) } })
  }
  if (filters.direction) {
    chips.push({ key: 'direction', label: filters.direction === 'in' ? 'Money in' : 'Money out', without: { ...filters, direction: null } })
  }
  if (filters.pending !== null) {
    chips.push({ key: 'pending', label: filters.pending ? 'Pending' : 'Settled', without: { ...filters, pending: null } })
  }
  if (filters.hideTransfers) {
    chips.push({ key: 'transfers', label: 'No moves between my accounts', without: { ...filters, hideTransfers: false } })
  }
  return chips
}

type CategoryChoicesProps = {
  categories: Categories | undefined
  facets: TransactionFacets | undefined
  picked: string[]
  onToggle: (id: string) => void
}

/** His categories that hold rows, under their type, each with how many rows it holds. */
function CategoryChoices({ categories, facets, picked, onToggle }: CategoryChoicesProps) {
  const counts = new Map(facets?.categories.map(({ id, count }) => [id, count]))
  const used = (categories?.types ?? [])
    .map(({ type, categories: listed }) => ({ type, listed: listed.filter((category) => counts.has(category.id)) }))
    .filter(({ listed }) => listed.length > 0)
  return used.map(({ type, listed }, index) => (
    <DropdownMenuGroup key={type}>
      {index > 0 && <DropdownMenuSeparator className={separator} />}
      <DropdownMenuLabel className={groupLabel}>{TYPE_LABELS[type]}</DropdownMenuLabel>
      {listed.map((category) => (
        <DropdownMenuCheckboxItem key={category.id} checked={picked.includes(category.id)} onCheckedChange={() => onToggle(category.id)} className={item}>
          <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ backgroundColor: category.color }} />
          <span className="flex-1 truncate">{category.name}</span>
          <span className="text-xs tabular-nums text-ink-muted">{counts.get(category.id)}</span>
        </DropdownMenuCheckboxItem>
      ))}
    </DropdownMenuGroup>
  ))
}

/** The months he tags, menus to narrow the list, and a chip for each menu filter that is on. */
export function FilterBar({ filters, onChange }: Props) {
  const { data: facets } = useGetTransactionFacetsQuery(filters.months)
  const { data: categories } = useGetCategoriesQuery()
  const chips = chipsFor(filters, facets, categoriesById(categories))
  const types = [filters.direction, filters.pending, filters.hideTransfers || null].filter((f) => f !== null).length

  return (
    <div className="mb-4 space-y-3">
      <MonthTags selected={filters.months} onChange={(months) => onChange({ ...filters, months })} />
      <div className="flex flex-wrap items-center gap-2">
        <Menu label="Account" count={filters.accounts.length}>
          {facets?.accounts.map((account) => (
            <DropdownMenuCheckboxItem
              key={account.id}
              checked={filters.accounts.includes(account.id)}
              onCheckedChange={() => onChange({ ...filters, accounts: toggled(filters.accounts, account.id) })}
              className={item}
            >
              <Logo src={account.bank.logo_url} name={account.bank.name} color={account.bank.primary_color} tone="solid" className="size-5 text-[10px]" />
              <span className="truncate">{accountLabel(account)}</span>
            </DropdownMenuCheckboxItem>
          ))}
        </Menu>
        <Menu label="Category" count={filters.categories.length}>
          <CategoryChoices
            categories={categories}
            facets={facets}
            picked={filters.categories}
            onToggle={(id) => onChange({ ...filters, categories: toggled(filters.categories, id) })}
          />
        </Menu>
        <Menu label="Type" count={types}>
          <Choices
            label="Money"
            value={filters.direction ?? 'all'}
            choices={[['all', 'All'], ['in', 'Money in'], ['out', 'Money out']]}
            onPick={(picked) => onChange({ ...filters, direction: picked === 'all' ? null : picked })}
          />
          <DropdownMenuSeparator className={separator} />
          <Choices
            label="Status"
            value={filters.pending === null ? 'any' : filters.pending ? 'pending' : 'settled'}
            choices={[['any', 'Any status'], ['pending', 'Pending'], ['settled', 'Settled']]}
            onPick={(picked) => onChange({ ...filters, pending: picked === 'any' ? null : picked === 'pending' })}
          />
          <DropdownMenuSeparator className={separator} />
          <DropdownMenuCheckboxItem
            checked={filters.hideTransfers}
            onCheckedChange={(checked) => onChange({ ...filters, hideTransfers: checked })}
            className={item}
          >
            Hide moves between my accounts
          </DropdownMenuCheckboxItem>
        </Menu>
      </div>
      {hasFilters(filters) && (
        <div className="flex flex-wrap items-center gap-2">
          {chips.length > 0 && (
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
          )}
          <button type="button" className={quietButton} onClick={() => onChange(NO_FILTERS)}>
            Clear all
          </button>
        </div>
      )}
    </div>
  )
}
