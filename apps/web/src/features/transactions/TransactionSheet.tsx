import { useState, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import { CategoryBadge } from '@/components/CategoryBadge'
import { Logo } from '@/components/Logo'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { categoryLook, detailedLabel } from '@/lib/categories'
import type { BankLink } from '@/features/banks/schemas'
import { formatAgo, formatDate, formatDateTime } from '@/lib/dates'
import { formatAmount, formatBalance } from '@/lib/money'
import { eyebrow, figure, money, moneyIn, muted, pendingBadge, quietButton, transferBadge } from '@/lib/ui'
import { asWords } from '@/lib/words'
import { useGetTransactionQuery } from './api'
import { CategoryPicker } from '@/features/categories/CategoryPicker'
import type { FiledCategory } from '@/features/categories/schemas'
import { categoryColor } from './category'
import type { Transaction, TransactionDetail } from './schemas'
import { transferLabel } from './transfer'
import { accountLabel } from '@/lib/accounts'

type Props = {
  openId: string | null
  // The row as the table has it, so the top of the sheet shows before the rest arrives.
  row: Transaction | undefined
  onClose: () => void
  onOpen: (id: string) => void
  // The reader's banks, for when Plaid last reached the row's.
  bankLinks: BankLink[]
  onPick: (transaction: Transaction, category: FiledCategory | null) => void
}

/** Everything kept about one transaction, beside the table. */
export function TransactionSheet({ openId, row, onClose, onOpen, bankLinks, onPick }: Props) {
  // Keeps the last one while the sheet slides away, so it doesn't empty as it goes.
  const [shownId, setShownId] = useState(openId)
  if (openId !== null && openId !== shownId) setShownId(openId)

  return (
    <Sheet open={openId !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="gap-0 overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-md">
        {shownId !== null && (
          <SheetBody id={shownId} row={row?.id === shownId ? row : undefined} onOpen={onOpen} bankLinks={bankLinks} onPick={onPick} />
        )}
      </SheetContent>
    </Sheet>
  )
}

type BodyProps = Pick<Props, 'onOpen' | 'bankLinks' | 'onPick'> & { id: string; row: Transaction | undefined }

function SheetBody({ id, row, onOpen, bankLinks, onPick }: BodyProps) {
  const { data: detail, isError } = useGetTransactionQuery(id)
  const shown = detail ?? row

  if (isError && !shown) {
    return (
      <SheetHeader className="p-6">
        <SheetTitle>Transaction</SheetTitle>
        <SheetDescription>This transaction isn't there any more.</SheetDescription>
      </SheetHeader>
    )
  }
  if (!shown) {
    return (
      <SheetHeader className="gap-3 p-6">
        <SheetTitle className="sr-only">Transaction</SheetTitle>
        <Skeleton className="size-12 rounded-xl" />
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-9 w-1/3" />
      </SheetHeader>
    )
  }

  const name = shown.merchant_name ?? shown.name
  return (
    <>
      <SheetHeader className="gap-4 border-b border-line p-6">
        <Logo src={shown.logo_url} name={name} color={categoryColor(shown)} tone="soft" className="size-12 rounded-xl text-lg" />
        <div className="min-w-0">
          <SheetTitle className="truncate text-lg font-semibold">{name}</SheetTitle>
          <SheetDescription>{formatDate(shown.date)}</SheetDescription>
        </div>
        <div className="flex items-center gap-3">
          <span className={`${figure} text-3xl ${Number(shown.amount) < 0 ? money : moneyIn}`}>
            {formatAmount(shown.amount, shown.iso_currency_code)}
          </span>
          {shown.pending ? (
            <span className={`${pendingBadge} ml-0`}>Pending</span>
          ) : (
            <span className={`${transferBadge} ml-0`}>Settled</span>
          )}
          {shown.deleted && <span className={`${pendingBadge} ml-0`}>Deleted</span>}
        </div>
        {shown.deleted && <p className={muted}>Left out of your totals. Restore it from the ⋯ in Deleted.</p>}
        {shown.pending && <p className={muted}>Not in the balance until it settles.</p>}
        {shown.counterpart && (
          <div role="group" aria-label="Transfer" className="flex items-center justify-between gap-3 rounded-xl bg-raised/60 px-3 py-2.5">
            <span className="min-w-0 truncate">{transferLabel(shown)}</span>
            <button type="button" className={quietButton} onClick={() => shown.counterpart && onOpen(shown.counterpart.id)}>
              Open the other side
            </button>
          </div>
        )}
      </SheetHeader>
      {detail ? <Details detail={detail} bankLinks={bankLinks} onPick={onPick} /> : <Skeleton className="m-6 h-40" />}
    </>
  )
}

function plaidWords({ plaid_category, plaid_category_detailed }: TransactionDetail): string | null {
  const words = [categoryLook(plaid_category)?.label, detailedLabel(plaid_category, plaid_category_detailed)]
  return words.filter(Boolean).join(' · ') || null
}

function Details({ detail, bankLinks, onPick }: { detail: TransactionDetail } & Pick<Props, 'bankLinks' | 'onPick'>) {
  const currency = detail.iso_currency_code
  const account = accountLabel(detail.account)
  const checkedAt = bankLinks.find((bank) => bank.id === detail.bank.id)?.plaid_checked_at
  const authorized = detail.authorized_datetime
    ? formatDateTime(detail.authorized_datetime)
    : detail.authorized_date && detail.authorized_date !== detail.date
      ? formatDate(detail.authorized_date)
      : null

  return (
    <div className="divide-y divide-line">
      {detail.note && (
        <section aria-label="Your note" className="p-6">
          <h3 className={`${eyebrow} mb-2`}>Your note</h3>
          <p className="text-sm whitespace-pre-wrap break-words">{detail.note}</p>
        </section>
      )}
      {detail.balance_after !== null && detail.balance_before !== null && (
        <dl role="group" aria-label="Balance" className="grid grid-cols-2 gap-3 p-6">
          <Tile label="Before" value={formatBalance(detail.balance_before, currency)} />
          <Tile label="After" value={formatBalance(detail.balance_after, currency)} />
        </dl>
      )}
      <Section
        title="When"
        rows={[
          ['Posted', detail.datetime ? formatDateTime(detail.datetime) : formatDate(detail.date)],
          ['Authorized', authorized],
          ['Seen by MoneyThread', detail.first_seen_at ? formatDateTime(detail.first_seen_at) : 'Not recorded'],
          ['Changed', changedSinceSeen(detail) ? formatDateTime(detail.changed_at) : null],
        ]}
      />
      <Section
        title="Category"
        rows={[
          [
            'Category',
            <CategoryPicker
              key="category"
              label={`Category: ${detail.category?.name ?? 'none yet'}`}
              value={detail.category}
              pickedByHand={detail.category_set_by === 'you'}
              onPick={(category) => onPick(detail, category)}
              className="inline-flex"
            >
              {detail.category ? <CategoryBadge {...detail.category} /> : <span className="text-ink-muted">Choose…</span>}
            </CategoryPicker>,
          ],
          ['Plaid says', plaidWords(detail)],
          ['Confidence', detail.category_confidence && asWords(detail.category_confidence)],
        ]}
      />
      <Section
        title="Account"
        rows={[
          [
            'Bank',
            <span key="bank" className="flex items-center justify-end gap-2">
              <Logo src={detail.bank.logo_url} name={detail.bank.name} color={detail.bank.primary_color} tone="solid" className="size-5 text-[10px]" />
              {detail.bank.name}
            </span>,
          ],
          ['Account', account],
          ['Type', asWords(detail.account.subtype ?? detail.account.type)],
          ['Plaid checked', checkedAt && <span title={formatDateTime(checkedAt)}>{formatAgo(checkedAt)}</span>],
        ]}
      />
      <Section
        title="Merchant"
        rows={[
          ['Website', detail.website && <Website host={detail.website} />],
          ...(detail.counterparties ?? []).map(counterparty),
        ]}
      />
      <Section
        title="Payment"
        rows={[
          ['Channel', detail.payment_channel && asWords(detail.payment_channel)],
          ['Location', place(detail.location)],
          ...paymentDetails(detail.payment_meta),
        ]}
      />
      {detail.original_description && (
        <section className="p-6">
          <h3 className={`${eyebrow} mb-3`}>From the bank</h3>
          <p className="rounded-lg bg-raised px-3 py-2 font-mono text-xs break-all">{detail.original_description}</p>
        </section>
      )}
    </div>
  )
}

/** Whether Plaid changed the row after first sending it; rows from before first_seen_at was kept can't say. */
function changedSinceSeen({ first_seen_at, changed_at }: TransactionDetail): boolean {
  return first_seen_at !== null && Date.parse(changed_at) > Date.parse(first_seen_at)
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-raised/60 p-3">
      <dt className={eyebrow}>{label}</dt>
      <dd className={`${figure} mt-1 text-lg`}>{value}</dd>
    </div>
  )
}

type Row = [label: string, value: ReactNode]

/** A titled list of the rows that have a value; with none, nothing is drawn. */
function Section({ title, rows }: { title: string; rows: Row[] }) {
  const shown = rows.filter(([, value]) => value !== null && value !== undefined && value !== '')
  if (shown.length === 0) return null
  return (
    <section className="p-6">
      <h3 className={`${eyebrow} mb-3`}>{title}</h3>
      <dl className="space-y-2.5 text-sm">
        {shown.map(([label, value], i) => (
          <div key={`${label}-${i}`} className="flex items-baseline justify-between gap-4">
            <dt className="shrink-0 text-ink-muted">{label}</dt>
            <dd className="min-w-0 text-right break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** Who else is on the transaction: Merchant Uber, Financial institution Chase. */
function counterparty(party: Record<string, unknown>): Row {
  const label = typeof party.type === 'string' ? asWords(party.type) : 'Counterparty'
  return [label, typeof party.name === 'string' ? party.name : null]
}

// Plaid sends a bare host (uber.com); anything else isn't made a link.
const HOST = /^[a-z0-9-]+(\.[a-z0-9-]+)+$/i

function Website({ host }: { host: string }) {
  if (!HOST.test(host)) return host
  return (
    <a href={`https://${host}`} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 underline-offset-2 hover:underline">
      {host}
      <ExternalLink aria-hidden className="size-3.5" />
    </a>
  )
}

function place(location: Record<string, unknown> | null): string | null {
  if (!location) return null
  const parts = ['address', 'city', 'region', 'postal_code']
    .map((key) => location[key])
    .filter((part): part is string => typeof part === 'string' && part !== '')
  return parts.length > 0 ? parts.join(', ') : null
}

/** Plaid's payment details that are set, as labelled lines: Payment method Card, Reference number 0123. */
function paymentDetails(meta: Record<string, unknown> | null): Row[] {
  if (!meta) return []
  return Object.entries(meta)
    .filter((entry): entry is [string, string] => typeof entry[1] === 'string' && entry[1] !== '')
    .map(([key, value]) => [asWords(key), key === 'payment_method' ? asWords(value) : value])
}
