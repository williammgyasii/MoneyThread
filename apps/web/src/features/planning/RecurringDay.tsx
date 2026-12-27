import { useState } from 'react'
import { MoreHorizontal } from 'lucide-react'
import { useShell } from '@/app/layout/useShell'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import type { FiledCategory } from '@/features/categories/schemas'
import type { CalendarItem } from '@/features/home/schemas'
import { usePickCategoryMutation } from '@/features/transactions/api'
import { TransactionSheet } from '@/features/transactions/TransactionSheet'
import { formatDay } from '@/lib/dates'
import { DUE_STATE } from '@/lib/dueState'
import { formatAmount } from '@/lib/money'
import { badge, billBadge, expenseBadge, flatMenu, incomeBadge, menuOption, money, moneyIn, muted, quietButton, row, rowMain, rows, rowSub, rowTitle, rowTitleWithTag } from '@/lib/ui'
import { useAnswerRecurringMutation } from './api'
import type { RecurringStream } from './schemas'
import { StreamPaymentsSheet } from './StreamPaymentsSheet'
import { frequencyLabel } from './streams'

type Props = {
  label: string
  due: CalendarItem[]
  streams: Map<string, RecurringStream>
  named: Map<string, FiledCategory>
  color: (item: CalendarItem) => string
  onClose: () => void
}

function tagFor(item: CalendarItem) {
  if (item.kind === 'bill') return <span className={billBadge}>Bill</span>
  return Number(item.amount) > 0 ? <span className={incomeBadge}>Income</span> : <span className={expenseBadge}>Expense</span>
}

function categoryTag(item: CalendarItem, named: Map<string, FiledCategory>) {
  if (item.kind === 'bill') return null
  const category = item.category_id ? named.get(item.category_id) : undefined
  if (!category) return <span className={`${badge} ml-1 bg-raised text-ink-muted`}>No category</span>
  return (
    <span className={`${badge} ml-1 text-ink`} style={{ backgroundColor: `${category.color}26` }}>
      {category.name}
    </span>
  )
}

/** "Into Plaid Checking · Monthly · last Nov 15 · next Dec 15", leaving out what isn't known. */
function detailsFor(item: CalendarItem, stream: RecurringStream | undefined) {
  if (!stream) return item.kind === 'bill' ? 'Card or loan bill' : ''
  return [
    item.state === 'paid' && `${Number(item.amount) > 0 ? 'Into' : 'From'} ${stream.account_name}`,
    item.state === 'late' && 'Banks can take a day or two',
    frequencyLabel(stream.frequency),
    `last ${formatDay(stream.last_date)}`,
    stream.predicted_next_date && `next ${formatDay(stream.predicted_next_date)}`,
  ]
    .filter(Boolean)
    .join(' · ')
}

/** One day picked on the calendar: what is due on it, each marked income or expense, its payments, and a way to say
it isn't recurring or that he stopped it. */
export function RecurringDay({ label, due, streams, named, color, onClose }: Props) {
  const [answer] = useAnswerRecurringMutation()
  const [viewing, setViewing] = useState<RecurringStream | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  const { ledger } = useShell()
  const [pickCategory] = usePickCategoryMutation()

  return (
    <section aria-label={label} className="mt-4 rounded-xl bg-raised/60 p-3 ring-1 ring-line">
      <div className="mb-1 flex items-center justify-between">
        <h3 className="text-sm font-semibold">{label}</h3>
        <button type="button" className={quietButton} onClick={onClose}>
          Close
        </button>
      </div>
      {due.length === 0 ? (
        <p className={`${muted} py-2 text-sm`}>Nothing due.</p>
      ) : (
        <ul aria-label="Due" className={rows}>
          {due.map((item, i) => {
            const stream = item.stream_id ? streams.get(item.stream_id) : undefined
            return (
              <li key={i} className={row}>
                <span aria-hidden className="size-3 shrink-0 rounded-full" style={{ backgroundColor: color(item) }} />
                <span className={rowMain}>
                  <span className={rowTitleWithTag}>
                    <span className={rowTitle}>{item.name}</span>
                    {tagFor(item)}
                    {categoryTag(item, named)}
                    {item.state && <span className={`${DUE_STATE[item.state].tag} ml-1`}>{DUE_STATE[item.state].word}</span>}
                  </span>
                  <span className={rowSub}>{detailsFor(item, stream)}</span>
                  {stream?.purpose && <span className={rowSub}>{stream.purpose}</span>}
                </span>
                {item.amount !== null && (
                  <span className={`${Number(item.amount) > 0 ? moneyIn : money} shrink-0`}>{formatAmount(item.amount, 'USD')}</span>
                )}
                {stream && (
                  <DropdownMenu>
                    <DropdownMenuTrigger aria-label={`More for ${item.name}`} className={`${quietButton} shrink-0`}>
                      <MoreHorizontal aria-hidden className="size-4" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className={`${flatMenu} w-44`}>
                      {item.transaction_id && (
                        <DropdownMenuItem className={menuOption} onClick={() => setOpenId(item.transaction_id)}>
                          View transaction
                        </DropdownMenuItem>
                      )}
                      <DropdownMenuItem className={menuOption} onClick={() => setViewing(stream)}>
                        Related transactions
                      </DropdownMenuItem>
                      <DropdownMenuItem className={menuOption} onClick={() => void answer({ id: stream.id, recurring: false })}>
                        Not recurring
                      </DropdownMenuItem>
                      <DropdownMenuItem className={menuOption} onClick={() => void answer({ id: stream.id, recurring: false, cancelled: true })}>
                        Cancelled
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                )}
              </li>
            )
          })}
        </ul>
      )}
      <StreamPaymentsSheet stream={viewing} onClose={() => setViewing(null)} />
      <TransactionSheet
        openId={openId}
        row={undefined}
        onClose={() => setOpenId(null)}
        onOpen={setOpenId}
        bankLinks={ledger.bank_links}
        onPick={(transaction, category) => void pickCategory({ id: transaction.id, category })}
      />
    </section>
  )
}
