import { useState } from 'react'
import { ChevronDownIcon, ChevronUpIcon, PencilIcon, Trash2Icon } from 'lucide-react'
import { clashBadge, muted, panel, plainButton, quietButton } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { useChangeRuleMutation, useGetCategoriesQuery, useGetRulesQuery, useRemoveRuleMutation } from './api'
import { CategoryBadge } from '@/components/CategoryBadge'
import { RuleForm } from './RuleForm'
import { rowCount, ruleSummary, ruleTest } from './rules'
import { categoriesById, type Rule } from './schemas'

const BLANK = { field: 'description', match: 'contains', value: '', category_id: '' } as const

/** His rules in order (the first that matches a row files it), with each overlap marked so he can fix it. */
export function RulesList() {
  const { data: rules = [] } = useGetRulesQuery()
  const { data: categories } = useGetCategoriesQuery()
  const [changeRule] = useChangeRuleMutation()
  const [removeRule] = useRemoveRuleMutation()
  // 'new' for a blank form, a rule's id for its edit form.
  const [editing, setEditing] = useState<string | null>(null)
  const [said, setSaid] = useState<string | null>(null)
  const named = categoriesById(categories)
  const summary = (rule: Rule) => ruleSummary(rule, named.get(rule.category_id)?.name)

  function done(message: string) {
    setEditing(null)
    setSaid(message)
  }

  async function remove(rule: Rule) {
    try {
      const { moved } = await removeRule(rule.id).unwrap()
      setSaid(`Rule deleted. ${rowCount(moved)} went back.`)
    } catch {
      setSaid('Couldn’t delete the rule. Try again.')
    }
  }

  return (
    <div className="grid grid-cols-1 gap-3">
      <div className="flex items-start justify-between gap-3">
        <p className={muted}>The first rule that matches a row files it. A category you pick by hand beats every rule.</p>
        <button type="button" className={cn(plainButton, 'shrink-0')} onClick={() => setEditing('new')}>
          Add a rule
        </button>
      </div>
      {said && (
        <p role="status" className={muted}>
          {said}
        </p>
      )}
      {editing === 'new' && <RuleForm initial={BLANK} onDone={done} onCancel={() => setEditing(null)} />}
      <ol aria-label="Rules" className={cn(panel, 'grid grid-cols-1 divide-y divide-line p-0', rules.length === 0 && 'hidden')}>
        {rules.map((rule, i) =>
          editing === rule.id ? (
            <li key={rule.id} className="p-2">
              <RuleForm initial={rule} ruleId={rule.id} onDone={done} onCancel={() => setEditing(null)} />
            </li>
          ) : (
            <li key={rule.id} className="flex items-start gap-3 px-3 py-2.5 text-sm hover:bg-raised/60">
              <span data-rule-place className="w-5 shrink-0 pt-px text-center text-xs tabular-nums text-ink-muted">
                {i + 1}
              </span>
              <div className="grid min-w-0 flex-1 gap-1.5">
                <p data-rule-summary title={summary(rule)} className="truncate">
                  <span className="text-ink-muted">{ruleTest(rule)}</span> “{rule.value}”
                </p>
                <div className="flex min-w-0 items-center gap-2">
                  <span aria-hidden className="text-ink-muted">
                    →
                  </span>
                  <span data-rule-category className="min-w-0">
                    {categories &&
                      (named.get(rule.category_id) ? (
                        <CategoryBadge {...named.get(rule.category_id)!} />
                      ) : (
                        <span className={muted}>a category that’s gone</span>
                      ))}
                  </span>
                  {rule.clashes_with.length > 0 && (
                    <span
                      className={cn(clashBadge, 'ml-0 shrink-0')}
                      title={`Also matches the rows of: ${rule.clashes_with
                        .map((id) => rules.find((other) => other.id === id))
                        .flatMap((other) => (other ? [summary(other)] : []))
                        .join('; ')}`}
                    >
                      Clashes with {rule.clashes_with.length} {rule.clashes_with.length === 1 ? 'rule' : 'rules'}
                    </span>
                  )}
                  <span className="ml-auto flex shrink-0 items-center">
                    <button type="button" aria-label="Move rule up" disabled={i === 0} onClick={() => changeRule({ id: rule.id, position: i - 1 })} className={cn(quietButton, 'disabled:opacity-30')}>
                      <ChevronUpIcon className="size-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label="Move rule down"
                      disabled={i === rules.length - 1}
                      onClick={() => changeRule({ id: rule.id, position: i + 1 })}
                      className={cn(quietButton, 'disabled:opacity-30')}
                    >
                      <ChevronDownIcon className="size-3.5" />
                    </button>
                    <button type="button" aria-label="Edit rule" title="Edit" onClick={() => setEditing(rule.id)} className={quietButton}>
                      <PencilIcon className="size-3.5" />
                    </button>
                    <button type="button" aria-label="Delete rule" title="Delete" onClick={() => remove(rule)} className={cn(quietButton, 'hover:text-loss')}>
                      <Trash2Icon className="size-3.5" />
                    </button>
                  </span>
                </div>
              </div>
            </li>
          ),
        )}
      </ol>
    </div>
  )
}
