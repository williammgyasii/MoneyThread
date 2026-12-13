import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '@/app/store/store'
import { accountsApi } from './api'

const goodLedger = {
  bank_links: [
    {
      id: 'bl-1',
      institution_name: 'First Platypus Bank',
      last_synced_at: '2026-12-02T23:00:00Z',
      logo_url: '/api/bank-links/bl-1/logo',
      primary_color: '#1f8ad1',
      plaid_checked_at: null,
      needs_login: false,
    },
  ],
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
}

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

async function loadLedger() {
  const store = makeStore()
  return store.dispatch(accountsApi.endpoints.getLedger.initiate())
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

  it('WHEN a balance comes as a number instead of a string of cents THEN the load fails', async () => {
    answer({ ...goodLedger, accounts: [{ ...goodLedger.accounts[0], current_balance: -410 }] })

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
})
