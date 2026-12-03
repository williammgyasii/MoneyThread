import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '../store/store'
import { ledgerApi } from './ledgerApi'

const goodLedger = {
  bank_links: [{ id: 'bl-1', institution_name: 'First Platypus Bank', last_synced_at: '2026-12-02T23:00:00Z' }],
  accounts: [
    {
      id: 'a-1',
      bank_link_id: 'bl-1',
      institution_name: 'First Platypus Bank',
      name: 'Plaid Credit Card',
      mask: '3333',
      type: 'credit',
      subtype: 'credit card',
      current_balance: '-410.00',
      available_balance: null,
      iso_currency_code: 'USD',
      balance_as_of: '2026-12-03T06:04:00+00:00',
    },
  ],
  transactions: [
    {
      id: 't-1',
      account_id: 'a-1',
      account_name: 'Plaid Credit Card',
      date: '2026-11-30',
      name: 'Uber 063015 SF**POOL**',
      merchant_name: 'Uber',
      amount: '-5.40',
      iso_currency_code: 'USD',
      category: 'TRANSPORTATION',
      pending: false,
    },
  ],
}

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

async function loadLedger() {
  const store = makeStore()
  return store.dispatch(ledgerApi.endpoints.getLedger.initiate())
}

function withTransaction(change: Record<string, unknown>) {
  return { ...goodLedger, transactions: [{ ...goodLedger.transactions[0], ...change }] }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('ledger responses are checked before the page sees them', () => {
  it('WHEN the ledger has the agreed shape THEN it is returned as is', async () => {
    answer(goodLedger)

    const result = await loadLedger()

    expect(result.isSuccess).toBe(true)
    expect(result.data).toEqual(goodLedger)
  })

  it('WHEN an amount comes as a number instead of a string of cents THEN the load fails', async () => {
    answer(withTransaction({ amount: -5.4 }))

    expect((await loadLedger()).isError).toBe(true)
  })

  it.each(['-5.4', '-5.400', '5,40', 'abc', ''])('WHEN an amount is %j THEN the load fails', async (amount) => {
    answer(withTransaction({ amount }))

    expect((await loadLedger()).isError).toBe(true)
  })

  it('WHEN a date is not a calendar day THEN the load fails', async () => {
    answer(withTransaction({ date: '30/11/2026' }))

    expect((await loadLedger()).isError).toBe(true)
  })

  it('WHEN a field the page reads is missing THEN the load fails', async () => {
    const { amount: _dropped, ...withoutAmount } = goodLedger.transactions[0]
    answer({ ...goodLedger, transactions: [withoutAmount] })

    expect((await loadLedger()).isError).toBe(true)
  })

  it('WHEN a balance is unknown (null) THEN that is allowed', async () => {
    answer({ ...goodLedger, accounts: [{ ...goodLedger.accounts[0], current_balance: null }] })

    expect((await loadLedger()).isSuccess).toBe(true)
  })

  it('WHEN a balance time is not a moment in time THEN the load fails', async () => {
    answer({ ...goodLedger, accounts: [{ ...goodLedger.accounts[0], balance_as_of: 'this morning' }] })

    expect((await loadLedger()).isError).toBe(true)
  })

  it('WHEN the link token answer has no token THEN linking fails', async () => {
    answer({ token: 'link-sandbox-1' })
    const store = makeStore()

    const result = await store.dispatch(ledgerApi.endpoints.createLinkToken.initiate())

    expect('error' in result).toBe(true)
  })
})
