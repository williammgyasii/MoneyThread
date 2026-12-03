import { useGetLiabilitiesQuery } from '../api/moneyDetailsApi'
import type { Liability } from '../api/schemas'
import { formatDay } from '../dates'
import { formatBalance } from '../money'

const KIND_LABELS: Record<Liability['kind'], string> = {
  credit: 'Credit card',
  student: 'Student loan',
  mortgage: 'Mortgage',
}

function rate(bill: Liability): string | null {
  if (bill.interest_rate_percent === null) return null
  return `${bill.interest_rate_percent}% ${bill.kind === 'credit' ? 'APR' : 'interest'}`
}

/** Credit card and loan bills, soonest due first; nothing at all when no account has one. */
export function BillsList() {
  const { data, isError } = useGetLiabilitiesQuery()

  if (isError) {
    return (
      <section aria-label="Bills" className="panel">
        <h2>Bills</h2>
        <p className="muted">Couldn't load your bills. Press Refresh to try again.</p>
      </section>
    )
  }
  if (!data || data.liabilities.length === 0) return null

  return (
    <section aria-label="Bills" className="panel">
      <h2>Bills</h2>
      <ul className="rows">
        {data.liabilities.map((bill) => {
          const details = [
            KIND_LABELS[bill.kind],
            bill.institution_name,
            bill.next_payment_due_date && `Due ${formatDay(bill.next_payment_due_date)}`,
            bill.minimum_payment && `min ${formatBalance(bill.minimum_payment, bill.iso_currency_code)}`,
            rate(bill),
          ]
          return (
            <li key={bill.account_id} className="row">
              <span className="row-main">
                <span>
                  {bill.mask ? `${bill.account_name} ••${bill.mask}` : bill.account_name}
                  {bill.is_overdue && <span className="badge overdue">Overdue</span>}
                </span>
                <span className="row-sub">{details.filter(Boolean).join(' · ')}</span>
              </span>
              <span className="money" title="Last statement balance">
                {formatBalance(bill.last_statement_balance, bill.iso_currency_code)}
              </span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
