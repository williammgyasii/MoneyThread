import { useState, type FormEvent } from 'react'
import { ArchiveIcon, ArchiveRestoreIcon, ChevronDownIcon, ChevronUpIcon, Trash2Icon } from 'lucide-react'
import { muted, notice, panel, quietButton } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { useAddCategoryMutation, useChangeCategoryMutation, useGetCategoriesQuery, useRemoveCategoryMutation } from './api'
import { CATEGORY_TYPES, TYPE_LABELS, type Category, type CategoryType } from './schemas'

type Save = (name: string) => Promise<unknown>
type Tell = (problem: unknown, name: string, kept?: string) => void

/** His categories under their type, for adding, renaming, ordering, moving and archiving. The page and the panel share it. */
export function CategoriesEditor() {
  const { data: categories } = useGetCategoriesQuery()
  const [showArchived, setShowArchived] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  // `kept`: what a 409 means for a delete or an archive, in place of the taken-name message.
  const tell: Tell = (error, name, kept) =>
    setProblem(statusOf(error) === 409 ? (kept ?? `There’s already one named “${name}”.`) : 'Couldn’t save that. Try again.')

  return (
    <div className="grid gap-6">
      <label className={cn(muted, 'flex items-center gap-2 justify-self-start')}>
        <input type="checkbox" checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} />
        Show archived
      </label>
      {problem && (
        <p role="alert" className={notice}>
          {problem}
        </p>
      )}
      {(categories?.types ?? []).map(({ type, categories: listed }) => (
        <TypeSection
          key={type}
          type={type}
          listed={listed}
          showArchived={showArchived}
          tell={tell}
          clear={() => setProblem(null)}
        />
      ))}
    </div>
  )
}

type SectionProps = {
  type: CategoryType
  listed: Category[]
  showArchived: boolean
  tell: Tell
  clear: () => void
}

function TypeSection({ type, listed, showArchived, tell, clear }: SectionProps) {
  const [changeCategory] = useChangeCategoryMutation()
  const [addCategory] = useAddCategoryMutation()
  const [removeCategory] = useRemoveCategoryMutation()
  const headingId = `categories-${type}`
  const shown = listed.filter((category) => showArchived || !category.archived)
  const position = (neighbour: Category) => listed.indexOf(neighbour)

  return (
    <section aria-labelledby={headingId} className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-2">
      <h2 id={headingId} className="text-base font-semibold">
        {TYPE_LABELS[type]}
      </h2>
      <div className={cn(panel, 'grid grid-cols-[minmax(0,1fr)] gap-0.5 p-2')}>
        {shown.map((category, i) => (
          <div key={category.id} className={cn('flex min-w-0 items-center gap-1', category.archived && 'opacity-60')}>
            <span aria-hidden className="ml-1 size-2.5 shrink-0 rounded-full" style={{ backgroundColor: category.color }} />
            <NameField
              label={`Rename ${category.name}`}
              name={category.name}
              save={(name) => changeCategory({ id: category.id, name }).unwrap()}
              tell={tell}
              clear={clear}
            />
            <select
              aria-label={`Type for ${category.name}`}
              value={type}
              onChange={(event) => changeCategory({ id: category.id, type: event.target.value as CategoryType })}
              className="max-w-28 rounded-lg bg-transparent px-1 py-1 text-xs text-ink-muted hover:bg-raised"
            >
              {CATEGORY_TYPES.map((other) => (
                <option key={other} value={other}>
                  {TYPE_LABELS[other]}
                </option>
              ))}
            </select>
            <Order
              name={category.name}
              up={shown[i - 1] && (() => changeCategory({ id: category.id, position: position(shown[i - 1]) }))}
              down={shown[i + 1] && (() => changeCategory({ id: category.id, position: position(shown[i + 1]) }))}
            />
            <ArchiveButton
              name={category.name}
              archived={category.archived}
              onClick={() =>
                changeCategory({ id: category.id, archived: !category.archived })
                  .unwrap()
                  .then(clear, (error) => tell(error, category.name, `${category.name} catches rows nothing else fits, so it can’t be archived.`))
              }
            />
            {category.archived && (
              <DeleteButton
                name={category.name}
                onClick={() =>
                  removeCategory(category.id)
                    .unwrap()
                    .then(clear, (error) =>
                      tell(error, category.name, `${category.name} still has rows, rules or bank categories filed in it, so it stays archived.`),
                    )
                }
              />
            )}
          </div>
        ))}
        <AddField
          label={`New category in ${TYPE_LABELS[type]}`}
          placeholder="Add a category"
          save={(name) => addCategory({ type, name }).unwrap()}
          tell={tell}
          clear={clear}
        />
      </div>
    </section>
  )
}

type NameProps = { label: string; name: string; save: Save; tell: Tell; clear: () => void }

/** Reads as text and edits in place: Enter or leaving the field saves, Escape puts the name back. */
function NameField({ label, name, save, tell, clear }: NameProps) {
  const [value, setValue] = useState(name)

  async function commit() {
    const wanted = value.trim()
    if (!wanted || wanted === name) return setValue(name)
    try {
      await save(wanted)
      clear()
    } catch (error) {
      tell(error, wanted)
      setValue(name)
    }
  }

  return (
    <input
      aria-label={label}
      value={value}
      onChange={(event) => setValue(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === 'Enter') event.currentTarget.blur()
        if (event.key === 'Escape') setValue(name)
      }}
      className="min-w-0 flex-1 truncate rounded-lg bg-transparent px-2 py-1 text-sm outline-none hover:bg-raised focus:bg-raised"
    />
  )
}

type AddProps = { label: string; placeholder: string; save: Save; tell: Tell; clear: () => void }

function AddField({ label, placeholder, save, tell, clear }: AddProps) {
  const [value, setValue] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    const wanted = value.trim()
    if (!wanted) return
    try {
      await save(wanted)
      setValue('')
      clear()
    } catch (error) {
      tell(error, wanted)
    }
  }

  return (
    <form onSubmit={submit}>
      <input
        aria-label={label}
        value={value}
        placeholder={placeholder}
        onChange={(event) => setValue(event.target.value)}
        className="w-full rounded-lg bg-transparent px-2 py-1 text-sm outline-none placeholder:text-ink-muted hover:bg-raised focus:bg-raised"
      />
    </form>
  )
}

function Order({ name, up, down }: { name: string; up?: () => void; down?: () => void }) {
  return (
    <>
      <button type="button" aria-label={`Move ${name} up`} disabled={!up} onClick={up} className={cn(quietButton, 'disabled:opacity-30')}>
        <ChevronUpIcon className="size-3.5" />
      </button>
      <button type="button" aria-label={`Move ${name} down`} disabled={!down} onClick={down} className={cn(quietButton, 'disabled:opacity-30')}>
        <ChevronDownIcon className="size-3.5" />
      </button>
    </>
  )
}

function ArchiveButton({ name, archived, onClick }: { name: string; archived: boolean; onClick: () => void }) {
  return (
    <button type="button" aria-label={`${archived ? 'Restore' : 'Archive'} ${name}`} title={archived ? 'Restore' : 'Archive'} onClick={onClick} className={quietButton}>
      {archived ? <ArchiveRestoreIcon className="size-3.5" /> : <ArchiveIcon className="size-3.5" />}
    </button>
  )
}

function DeleteButton({ name, onClick }: { name: string; onClick: () => void }) {
  return (
    <button type="button" aria-label={`Delete ${name}`} title="Delete" onClick={onClick} className={cn(quietButton, 'hover:text-loss')}>
      <Trash2Icon className="size-3.5" />
    </button>
  )
}

function statusOf(error: unknown) {
  return typeof error === 'object' && error !== null && 'status' in error ? error.status : null
}
