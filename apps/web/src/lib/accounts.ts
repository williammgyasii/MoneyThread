/** An account as people tell them apart: Plaid Checking ••0000. */
export function accountLabel(account: { name: string; mask: string | null }): string {
  return account.mask ? `${account.name} ••${account.mask}` : account.name
}
