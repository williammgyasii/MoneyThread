import { useEffect, useState, type FormEvent } from 'react'
import { muted, panel, plainButton, primaryButton } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { useAddRuleMutation, useChangeRuleMutation, useGetCategoriesQuery, usePreviewRuleMutation } from './api'
import { rowCount } from './rules'
import { RULE_FIELDS, RULE_MATCHES, TYPE_LABELS, type RuleDraft } from './schemas'

const FIELD_LABELS = { description: 'Description', merchant: 'Merchant' }
// Long enough that typing a word asks once, not per key.
const PREVIEW_WAIT_MS = 300

type Props = {
  initial: RuleDraft
  // The rule being edited; none for a new one.
  ruleId?: string
  onDone: (message: string) => void
  onCancel: () => void
}

/** One rule: what to look at, how, the text, and where matching rows go; says how many rows it moves before saving. */
export function RuleForm({ initial, ruleId, onDone, onCancel }: Props) {
  const [draft, setDraft] = useState<RuleDraft>({
    field: initial.field,
    match: initial.match,
    value: initial.value,
    category_id: initial.category_id,
  })
  const [failed, setFailed] = useState(false)
  const { data: categories } = useGetCategoriesQuery()
  const [preview] = usePreviewRuleMutation()
  // The count with the draft it was asked for, so a slow answer for older text never shows.
  const [counted, setCounted] = useState<{ draft: RuleDraft; moves: number } | null>(null)
  const [addRule, adding] = useAddRuleMutation()
  const [changeRule, changing] = useChangeRuleMutation()
  const ready = draft.value.trim() !== '' && draft.category_id !== ''

  useEffect(() => {
    if (!ready) return
    const wait = setTimeout(() => {
      preview({ ...draft, ...(ruleId ? { id: ruleId } : {}) })
        .unwrap()
        .then(({ moves }) => setCounted({ draft, moves }))
        .catch(() => setCounted(null))
    }, PREVIEW_WAIT_MS)
    return () => clearTimeout(wait)
  }, [draft, ready, ruleId, preview])

  const set = (change: Partial<RuleDraft>) => setDraft((current) => ({ ...current, ...change }))

  async function save(event: FormEvent) {
    event.preventDefault()
    setFailed(false)
    try {
      const { moved } = ruleId ? await changeRule({ id: ruleId, ...draft }).unwrap() : await addRule(draft).unwrap()
      onDone(`Rule saved. It moved ${rowCount(moved)}.`)
    } catch {
      setFailed(true)
    }
  }

  const field = 'rounded-lg bg-raised px-2 py-1.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-line'
  return (
    <form aria-label={ruleId ? 'Edit rule' : 'New rule'} onSubmit={save} className={cn(panel, 'grid gap-3')}>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className={muted}>When the</span>
        <select aria-label="Look at" value={draft.field} onChange={(e) => set({ field: e.target.value as RuleDraft['field'] })} className={field}>
          {RULE_FIELDS.map((option) => (
            <option key={option} value={option}>
              {FIELD_LABELS[option]}
            </option>
          ))}
        </select>
        <select aria-label="How" value={draft.match} onChange={(e) => set({ match: e.target.value as RuleDraft['match'] })} className={field}>
          {RULE_MATCHES.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
        <input
          aria-label="Text to match"
          value={draft.value}
          onChange={(e) => set({ value: e.target.value })}
          placeholder="taptap"
          className={cn(field, 'min-w-40 flex-1')}
        />
      </div>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className={muted}>file it in</span>
        <select aria-label="File in" value={draft.category_id} onChange={(e) => set({ category_id: e.target.value })} className={field}>
          <option value="" disabled>
            Choose a category
          </option>
          {(categories?.types ?? []).map(({ type, categories: listed }) => (
            <optgroup key={type} label={TYPE_LABELS[type]}>
              {listed
                .filter((category) => !category.archived)
                .map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status" className={muted}>
          {failed ? 'Couldn’t save the rule. Try again.' : ready && counted?.draft === draft ? `Moves ${rowCount(counted.moves)}` : ''}
        </p>
        <div className="flex gap-2">
          <button type="button" className={plainButton} onClick={onCancel}>
            Cancel
          </button>
          <button type="submit" className={primaryButton} disabled={!ready || adding.isLoading || changing.isLoading}>
            Save rule
          </button>
        </div>
      </div>
    </form>
  )
}
