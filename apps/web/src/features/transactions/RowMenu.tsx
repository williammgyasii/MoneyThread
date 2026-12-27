import { useRef, useState } from 'react'
import { MoreHorizontal } from 'lucide-react'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Popover, PopoverContent } from '@/components/ui/popover'
import { useAnswerRecurringMutation, useGetRecurringQuery } from '@/features/planning/api'
import { MakeRecurring } from '@/features/planning/MakeRecurring'
import type { RecurringStream } from '@/features/planning/schemas'
import { streamFor } from '@/features/planning/streams'
import { flatMenu, menuOption, plainButton, primaryButton, quietButton } from '@/lib/ui'
import { useSaveNoteMutation } from './api'
import type { Transaction } from './schemas'

const MAX_NOTE_LENGTH = 500

type Props = {
  transaction: Transaction
  // true deletes it, false restores it.
  onDelete: (transaction: Transaction, deleted: boolean) => void
}

/** The ⋯ on a row: his own words about it ("Paid for Makena on camp"), saying it repeats, and
deleting it from his list and totals. */
export function RowMenu({ transaction, onDelete }: Props) {
  const anchor = useRef<HTMLSpanElement>(null)
  const [noteOpen, setNoteOpen] = useState(false)
  const [text, setText] = useState('')
  const [saveNote] = useSaveNoteMutation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [marking, setMarking] = useState<{ current: RecurringStream | undefined } | null>(null)
  const { data: recurring, isLoading } = useGetRecurringQuery(undefined, { skip: !menuOpen })
  const [answer] = useAnswerRecurringMutation()
  const stream = streamFor(recurring, transaction)
  const name = transaction.shown_name

  function openNote() {
    setText(transaction.note ?? '')
    setNoteOpen(true)
  }

  function save(note: string) {
    setNoteOpen(false)
    void saveNote({ id: transaction.id, note })
  }

  return (
    // The row opens on a click anywhere; clicks in here, the menu's and the note's included, stay here.
    <span ref={anchor} className="inline-flex" onClick={(event) => event.stopPropagation()} onKeyDown={(event) => event.stopPropagation()}>
      <DropdownMenu open={menuOpen} onOpenChange={setMenuOpen}>
        <DropdownMenuTrigger aria-label={`More for ${name}`} className={quietButton}>
          <MoreHorizontal aria-hidden className="size-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className={`${flatMenu} w-40`}>
          <DropdownMenuItem className={menuOption} onClick={openNote}>
            {transaction.note ? 'Edit note' : 'Add note'}
          </DropdownMenuItem>
          {!transaction.deleted && (!stream || stream.yours) && (
            <DropdownMenuItem className={menuOption} disabled={isLoading} onClick={() => setMarking({ current: stream })}>
              {stream ? 'Edit recurring' : 'Make recurring'}
            </DropdownMenuItem>
          )}
          {!transaction.deleted && stream && (
            <DropdownMenuItem className={menuOption} onClick={() => void answer({ id: stream.id, recurring: false })}>
              Stop recurring
            </DropdownMenuItem>
          )}
          {transaction.deleted ? (
            <DropdownMenuItem className={menuOption} onClick={() => onDelete(transaction, false)}>
              Restore
            </DropdownMenuItem>
          ) : (
            <DropdownMenuItem className={menuOption} onClick={() => onDelete(transaction, true)}>
              Delete
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      <Popover open={noteOpen} onOpenChange={setNoteOpen}>
        <PopoverContent anchor={anchor} align="start" className={`${flatMenu} w-80 gap-2 p-3`}>
          <label className="grid gap-1 text-xs font-medium text-ink-muted">
            Note
            <textarea
              value={text}
              maxLength={MAX_NOTE_LENGTH}
              rows={3}
              placeholder="What was it for? e.g. Paid for Makena on camp"
              onChange={(event) => setText(event.target.value)}
              className="resize-none rounded-md bg-surface p-2 text-sm text-ink ring-1 ring-line focus-visible:outline-2 focus-visible:outline-ink"
            />
          </label>
          <div className="flex items-center justify-end gap-2">
            {transaction.note && (
              <button type="button" className={`${plainButton} mr-auto`} onClick={() => save('')}>
                Remove note
              </button>
            )}
            <button type="button" className={primaryButton} disabled={text.trim() === (transaction.note ?? '')} onClick={() => save(text)}>
              Save note
            </button>
          </div>
        </PopoverContent>
      </Popover>
      <Popover open={marking !== null} onOpenChange={(open) => !open && setMarking(null)}>
        <PopoverContent anchor={anchor} align="start" className={`${flatMenu} w-80 p-3`}>
          {marking && <MakeRecurring transaction={transaction} current={marking.current} />}
        </PopoverContent>
      </Popover>
    </span>
  )
}
