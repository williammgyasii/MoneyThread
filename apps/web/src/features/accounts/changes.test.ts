import { describe, expect, it } from 'vitest'
import { accountChange, byBank, groupAccounts } from './changes'
import type { Account, AccountHistory } from './schemas'

const account = (id: string, type: string, balance: string | null): Account => ({
  id,
  bank_link_id: 'bl-1',
  institution_name: 'First Platypus Bank',
  name: id,
  mask: null,
  type,
  subtype: null,
  current_balance: balance,
  available_balance: null,
  iso_currency_code: 'USD',
  balance_as_of: null,
})

const history = (id: string, first: string): AccountHistory => ({
  id,
  points: [
    { date: '2026-12-03', balance: first, estimated: false },
    { date: '2026-12-10', balance: '0', estimated: false },
  ],
})

describe('accountChange', () => {
  it('WHEN a card is paid down $120 THEN it owes less and that is good', () => {
    expect(accountChange(account('savor', 'credit', '-1680.61'), history('savor', '-1800.61'))).toEqual({ amount: 120, owedOrHeld: 'down', good: true })
  })

  it('WHEN checking gets a paycheck THEN it holds more and that is good', () => {
    expect(accountChange(account('checking', 'depository', '3776.20'), history('checking', '776.20'))).toEqual({ amount: 3000, owedOrHeld: 'up', good: true })
  })

  it('WHEN there is no history or no balance THEN there is no change to show', () => {
    expect(accountChange(account('a', 'depository', '10.00'), undefined)).toBeNull()
    expect(accountChange(account('a', 'depository', null), history('a', '5.00'))).toBeNull()
  })
})

describe('groupAccounts', () => {
  it('WHEN accounts are grouped THEN cash, cards, loans and investments come in that order, each with its total and change', () => {
    const accounts = [account('loan', 'loan', '-3700.00'), account('card', 'credit', '-100.00'), account('cash', 'depository', '50.00'), account('cash2', 'depository', '25.00')]
    const histories = new Map([['loan', history('loan', '-3766.00')], ['cash', history('cash', '40.00')]])

    const groups = groupAccounts(accounts, histories)

    expect(groups.map((g) => [g.label, g.total, g.change])).toEqual([
      ['Cash', 75, 10],
      ['Credit cards', -100, 0],
      ['Loans', -3700, 66],
    ])
  })
})

describe('byBank', () => {
  it('WHEN a group holds accounts at two banks THEN each bank comes once, A to Z, with its accounts and their total', () => {
    const at = (id: string, bank: string, balance: string) => ({ ...account(id, 'depository', balance), institution_name: bank })
    const banks = byBank([at('360', 'Capital One', '100.00'), at('chase', 'Chase', '40.00'), at('savings', 'Capital One', '25.50')])

    expect(banks.map((b) => [b.name, b.accounts.map((a) => a.id), b.total])).toEqual([
      ['Capital One', ['360', 'savings'], 125.5],
      ['Chase', ['chase'], 40],
    ])
  })
})
