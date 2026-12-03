import type { Account, BankLink } from '../api/schemas'
import { formatMoment } from '../dates'
import { formatBalance } from '../money'

type Props = {
  bankLinks: BankLink[]
  accounts: Account[]
  onUnlink: (bankLink: BankLink) => void
}

export function AccountsList({ bankLinks, accounts, onUnlink }: Props) {
  return (
    <section aria-label="Accounts" className="panel">
      <h2>Accounts</h2>
      {bankLinks.map((bankLink) => (
        <div key={bankLink.id} className="bank">
          <div className="bank-header">
            <h3>{bankLink.institution_name}</h3>
            <button
              type="button"
              className="button quiet"
              aria-label={`Unlink ${bankLink.institution_name}`}
              onClick={() => onUnlink(bankLink)}
            >
              Unlink
            </button>
          </div>
          <ul className="rows">
            {accounts
              .filter((account) => account.bank_link_id === bankLink.id)
              .map((account) => (
                <li key={account.id} className="row">
                  <span className="row-main">
                    <span>{account.mask ? `${account.name} ••${account.mask}` : account.name}</span>
                    <span className="row-sub">
                      {[account.subtype ?? account.type, account.balance_as_of && `as of ${formatMoment(account.balance_as_of)}`]
                        .filter(Boolean)
                        .join(' · ')}
                    </span>
                  </span>
                  <span className={`money ${Number(account.current_balance) < 0 ? 'out' : ''}`}>
                    {formatBalance(account.current_balance, account.iso_currency_code)}
                  </span>
                </li>
              ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
