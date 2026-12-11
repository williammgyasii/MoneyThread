import { useId, useState, type KeyboardEvent, type ReactNode } from 'react'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { flatMenu, quietButton } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { useGetCategoriesQuery } from './api'
import { CategoriesPanel } from './CategoriesPanel'
import { categoriesById, TYPE_LABELS, type FiledCategory } from './schemas'

type Props = {
  // The trigger's name for a screen reader: "Category: Restaurants".
  label: string
  value: FiledCategory | null
  // He filed the row himself, so it can be handed back to his rules.
  pickedByHand: boolean
  onPick: (category: FiledCategory | null) => void
  className?: string
  children: ReactNode
}

/** His categories in a flat, rounded menu that sits in the page: type to narrow, arrows to move, Enter to pick. */
export function CategoryPicker({ label, value, pickedByHand, onPick, className, children }: Props) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(-1)
  const [editing, setEditing] = useState(false)
  const { data: categories } = useGetCategoriesQuery()
  const listId = useId()

  const wanted = query.trim().toLowerCase()
  const sections = (categories?.types ?? [])
    .map(({ type, categories: listed }) => ({
      type,
      categories: listed.filter((category) => !category.archived && category.name.toLowerCase().includes(wanted)),
    }))
    .filter((section) => section.categories.length > 0)
  const options = sections.flatMap((section) => section.categories)
  const named = categoriesById(categories)

  function changeOpen(next: boolean) {
    setOpen(next)
    setQuery('')
    setActive(-1)
  }

  function pick(category: FiledCategory | null) {
    changeOpen(false)
    if (category === null || category.id !== value?.id) onPick(category)
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((current) => Math.max(0, Math.min(options.length - 1, current + step)))
    }
    if (event.key === 'Enter' && options[active]) {
      event.preventDefault()
      pick(named.get(options[active].id) ?? null)
    }
  }

  return (
    <Popover open={open} onOpenChange={changeOpen}>
      <PopoverTrigger
        aria-label={label}
        className={cn('max-w-full rounded-md text-left focus-visible:outline-2 focus-visible:outline-ink', className)}
        onClick={(event) => event.stopPropagation()}
      >
        {children}
      </PopoverTrigger>
      <PopoverContent align="start" className={cn(flatMenu, 'w-72 gap-1 p-1.5')}>
        {/* The menu lives outside the row in the page, but its clicks still reach the row through React. */}
        <div className="grid gap-1" onClick={(event) => event.stopPropagation()}>
          <input
            role="combobox"
            aria-label="Find a category"
            aria-expanded="true"
            aria-controls={listId}
            aria-activedescendant={options[active] ? `${listId}-${options[active].id}` : undefined}
            autoFocus
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setActive(-1)
            }}
            onKeyDown={onKeyDown}
            placeholder="Find a category"
            className="rounded-xl bg-raised px-3 py-2 text-sm text-ink outline-none placeholder:text-ink-muted focus-visible:ring-2 focus-visible:ring-line"
          />
          <div id={listId} role="listbox" aria-label="Categories" className="max-h-72 overflow-y-auto">
            {sections.length === 0 && <p className="px-2 py-3 text-sm text-ink-muted">No category matches “{query}”.</p>}
            {sections.map(({ type, categories: shown }) => (
              <div key={type} role="group" aria-label={TYPE_LABELS[type]}>
                <div aria-hidden className="px-2 pt-2 pb-0.5 text-[11px] font-semibold tracking-wide text-ink-muted uppercase">
                  {TYPE_LABELS[type]}
                </div>
                {shown.map((category) => {
                  const index = options.indexOf(category)
                  return (
                    <div
                      key={category.id}
                      id={`${listId}-${category.id}`}
                      role="option"
                      aria-selected={category.id === value?.id}
                      data-active={index === active || undefined}
                      onMouseEnter={() => setActive(index)}
                      onClick={() => pick(named.get(category.id) ?? null)}
                      className="flex cursor-pointer items-center gap-2 truncate rounded-lg px-2 py-1.5 text-sm aria-selected:font-medium data-active:bg-raised"
                    >
                      <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ backgroundColor: category.color }} />
                      {category.name}
                    </div>
                  )
                })}
              </div>
            ))}
          </div>
          <div className="grid border-t border-line pt-1">
            {pickedByHand && (
              <button type="button" className={cn(quietButton, 'text-left')} onClick={() => pick(null)}>
                Let my rules decide
              </button>
            )}
            <button
              type="button"
              className={cn(quietButton, 'text-left')}
              onClick={() => {
                changeOpen(false)
                setEditing(true)
              }}
            >
              Edit categories…
            </button>
          </div>
        </div>
      </PopoverContent>
      {/* Like the menu, the panel's clicks and keys would otherwise reach the row and open its sheet. */}
      <div className="contents" onClick={(event) => event.stopPropagation()} onKeyDown={(event) => event.stopPropagation()}>
        <CategoriesPanel open={editing} onOpenChange={setEditing} />
      </div>
    </Popover>
  )
}
