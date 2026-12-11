import type { Account, AccountHistory } from './schemas'

export type Change = { amount: number; owedOrHeld: 'up' | 'down'; good: boolean }

/** How the balance moved since the range's first day: by how much, whether what's held or owed went up, and if that's good. */
export function accountChange(account: Account, history: AccountHistory | undefined): Change | null {
  const first = history?.points[0]
  if (!first || account.current_balance === null) return null
  const now = Number(account.current_balance)
  const then = Number(first.balance)
  const moved = Math.round((now - then) * 100) / 100
  if (moved === 0) return null
  return { amount: Math.abs(moved), owedOrHeld: Math.abs(now) >= Math.abs(then) ? 'up' : 'down', good: moved > 0 }
}

export type AccountGroup = { key: string; label: string; accounts: Account[]; total: number; change: number }

// Plaid's account types, in the order a money page reads them; any other type goes under Other.
const GROUPS: [string, string][] = [
  ['depository', 'Cash'],
  ['credit', 'Credit cards'],
  ['loan', 'Loans'],
  ['investment', 'Investments'],
]

/** Accounts by type, each group with its balance and how much it moved (positive is better off). */
export function groupAccounts(accounts: Account[], histories: Map<string, AccountHistory>): AccountGroup[] {
  const known = new Set(GROUPS.map(([type]) => type))
  const groups = [...GROUPS, ['other', 'Other'] as [string, string]].map(([key, label]) => {
    const listed = accounts.filter((a) => (key === 'other' ? !known.has(a.type) : a.type === key))
    const total = listed.reduce((sum, a) => sum + Number(a.current_balance ?? 0), 0)
    const change = listed.reduce((sum, a) => {
      const first = histories.get(a.id)?.points[0]
      return first && a.current_balance !== null ? sum + Number(a.current_balance) - Number(first.balance) : sum
    }, 0)
    return { key, label, accounts: listed, total: Math.round(total * 100) / 100, change: Math.round(change * 100) / 100 }
  })
  return groups.filter((g) => g.accounts.length > 0)
}

export type BankGroup = { name: string; accounts: Account[]; total: number }

/** A group's accounts by bank, A to Z, so every Capital One account sits together. */
export function byBank(accounts: Account[]): BankGroup[] {
  const banks = new Map<string, Account[]>()
  for (const account of accounts) banks.set(account.institution_name, [...(banks.get(account.institution_name) ?? []), account])
  return [...banks]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([name, listed]) => ({ name, accounts: listed, total: Math.round(listed.reduce((sum, a) => sum + Number(a.current_balance ?? 0), 0) * 100) / 100 }))
}
