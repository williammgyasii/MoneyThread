import { useState } from 'react'
import { muted, panel, plainButton, quietButton } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { RuleForm } from './RuleForm'
import { ruleFromRow } from './rules'
import type { FiledCategory } from './schemas'

type Props = {
  row: { name: string; merchant_name: string | null; shown_name: string }
  category: FiledCategory
  onClose: () => void
}

/** After a pick: offers to file every row like this one there, with the rule filled in from the row. */
export function RuleOffer({ row, category, onClose }: Props) {
  const [making, setMaking] = useState(false)
  const [said, setSaid] = useState<string | null>(null)

  if (said) {
    return (
      <div className={cn(panel, 'mb-4 flex items-center justify-between gap-3 py-2.5')}>
        <p role="status" className={muted}>
          {said}
        </p>
        <button type="button" className={quietButton} onClick={onClose}>
          Close
        </button>
      </div>
    )
  }
  if (making) {
    return (
      <div className="mb-4">
        <RuleForm initial={ruleFromRow(row, category.id)} onDone={setSaid} onCancel={onClose} />
      </div>
    )
  }
  return (
    <div className={cn(panel, 'mb-4 flex flex-wrap items-center justify-between gap-3 py-2.5')}>
      <p className={muted}>
        Filed {row.shown_name} in {category.name}.
      </p>
      <div className="flex gap-2">
        <button type="button" className={quietButton} onClick={onClose}>
          Not now
        </button>
        <button type="button" aria-label={`Always file rows like this in ${category.name}`} className={plainButton} onClick={() => setMaking(true)}>
          Always file rows like this here?
        </button>
      </div>
    </div>
  )
}
