import { useGetLiabilitiesQuery } from '../api/moneyDetailsApi'
import type { Liability } from '../api/schemas'
import { formatDay } from '../dates'
import { formatBalance } from '../money'
import { money, muted, overdueBadge, panel, row, rowMain, rows, rowSub, rowTitle, rowTitleWithTag } from '../ui'

const KIND_LABELS: Record<Liability['kind'], string> = {
  credit: 'Credit card',
  student: 'Student loan',
  mortgage: 'Mortgage',
}

function rate(bill: Liability): string | null {
  if (bill.interest_rate_percent === null) return null
  return `${bill.interest_rate_percent}% ${bill.kind === 'credit' ? 'APR' : 'interest'}`
}

/** Credit card and loan bills, soonest due first. */
export function BillsList() {
  const { data, isError } = useGetLiabilitiesQuery()
  const empty = data !== undefined && data.liabilities.length === 0

  return (
    <section aria-label="Bills" className={panel}>
      {isError && <p className={muted}>Couldn't load your bills. Press Refresh to try again.</p>}
      {empty && <p className={muted}>None of your banks has shared a credit card or loan bill yet.</p>}
      {data && !empty && (
        <ul className={rows}>
          {data.liabilities.map((bill) => {
            const details = [
              KIND_LABELS[bill.kind],
              bill.institution_name,
              bill.next_payment_due_date && `Due ${formatDay(bill.next_payment_due_date)}`,
              bill.minimum_payment && `min ${formatBalance(bill.minimum_payment, bill.iso_currency_code)}`,
              rate(bill),
            ]
            return (
              <li key={bill.account_id} className={row}>
                <span className={rowMain}>
                  <span className={rowTitleWithTag}>
                    <span className={rowTitle}>{bill.mask ? `${bill.account_name} ••${bill.mask}` : bill.account_name}</span>
                    {bill.is_overdue && <span className={overdueBadge}>Overdue</span>}
                  </span>
                  <span className={rowSub}>{details.filter(Boolean).join(' · ')}</span>
                </span>
                <span className={money} title="Last statement balance">
                  {formatBalance(bill.last_statement_balance, bill.iso_currency_code)}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
