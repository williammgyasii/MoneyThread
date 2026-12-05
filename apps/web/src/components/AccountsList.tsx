import type { Account, BankLink } from '../api/schemas'
import { formatMoment } from '../dates'
import { formatBalance } from '../money'
import { money, panel, quietButton, row, rowMain, rows, rowSub, rowTitle } from '../ui'

type Props = {
  bankLinks: BankLink[]
  accounts: Account[]
  onUnlink: ((bankLink: BankLink) => void) | null
}

export function AccountsList({ bankLinks, accounts, onUnlink }: Props) {
  return (
    <section aria-label="Accounts" className={panel}>
      <div className="space-y-5">
        {bankLinks.map((bankLink) => (
          <div key={bankLink.id}>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">{bankLink.institution_name}</h3>
              {onUnlink && (
                <button
                  type="button"
                  className={quietButton}
                  aria-label={`Unlink ${bankLink.institution_name}`}
                  onClick={() => onUnlink(bankLink)}
                >
                  Unlink
                </button>
              )}
            </div>
            <ul className={rows}>
              {accounts
                .filter((account) => account.bank_link_id === bankLink.id)
                .map((account) => (
                  <li key={account.id} className={row}>
                    <span className={rowMain}>
                      <span className={rowTitle}>
                        {account.mask ? `${account.name} ••${account.mask}` : account.name}
                      </span>
                      <span className={rowSub}>
                        {[
                          account.subtype ?? account.type,
                          account.balance_as_of && `as of ${formatMoment(account.balance_as_of)}`,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </span>
                    </span>
                    <span className={money}>{formatBalance(account.current_balance, account.iso_currency_code)}</span>
                  </li>
                ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}
