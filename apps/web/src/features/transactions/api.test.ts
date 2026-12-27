import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '@/app/store/store'
import { asksForSimilar, transactionsApi } from './api'
import { NO_FILTERS } from './filters'
import type { TransactionsView } from './schemas'

const uber = {
  id: 't-1',
  date: '2026-11-30',
  authorized_date: null,
  name: 'Uber 063015 SF**POOL**',
  merchant_name: 'Uber',
  shown_name: 'Uber',
  amount: '-5.40',
  iso_currency_code: 'USD',
  category: {
    id: 'c-taxis',
    name: 'Taxis and ride shares',
    type: 'expense',
    color: '#7c6cf0',
    icon: 'car',
  },
  category_set_by: 'plaid',
  rule_clash: [],
  note: null,
  deleted: false,
  plaid_category: 'TRANSPORTATION',
  plaid_category_detailed: null,
  pending: false,
  logo_url: null,
  payment_channel: 'online',
  balance_after: '-410.00',
  account: { id: 'a-1', name: 'Plaid Credit Card', mask: '3333' },
  bank: { id: 'bl-1', name: 'First Platypus Bank', logo_url: null, primary_color: '#1f8ad1' },
  first_seen_at: null,
  time: '2026-11-30T14:12:00+00:00',
  counterpart: null,
}

const goodPage = { transactions: [uber], total: 1, next_cursor: null }

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

async function loadRecent() {
  return makeStore().dispatch(transactionsApi.endpoints.getRecentTransactions.initiate())
}

function withTransaction(change: Record<string, unknown>) {
  return { ...goodPage, transactions: [{ ...uber, ...change }] }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('transaction pages are checked before the page sees them', () => {
  it('WHEN a page has the agreed shape THEN it is returned as is', async () => {
    answer(goodPage)

    const result = await loadRecent()

    expect(result.isSuccess).toBe(true)
    expect(result.data).toEqual(goodPage)
  })

  it('WHEN an amount comes as a number instead of a string of cents THEN the load fails', async () => {
    answer(withTransaction({ amount: -5.4 }))

    expect((await loadRecent()).isError).toBe(true)
  })

  it.each(['-5.4', '-5.400', '5,40', 'abc', ''])('WHEN an amount is %j THEN the load fails', async (amount) => {
    answer(withTransaction({ amount }))

    expect((await loadRecent()).isError).toBe(true)
  })

  it('WHEN a date is not a calendar day THEN the load fails', async () => {
    answer(withTransaction({ date: '30/11/2026' }))

    expect((await loadRecent()).isError).toBe(true)
  })

  it('WHEN a field the page reads is missing THEN the load fails', async () => {
    const { account: _dropped, ...withoutAccount } = uber
    answer({ ...goodPage, transactions: [withoutAccount] })

    expect((await loadRecent()).isError).toBe(true)
  })

  it('WHEN the page leaves out where the next one starts THEN the load fails', async () => {
    const { next_cursor: _dropped, ...withoutCursor } = goodPage
    answer(withoutCursor)

    expect((await loadRecent()).isError).toBe(true)
  })
})

describe('similar rows are asked for with the table’s search and filters', () => {
  const rides: TransactionsView = { sort: 'date', dir: 'desc', q: 'rides', filters: { ...NO_FILTERS, accounts: ['a-1'] } }

  async function loadSimilar(view: TransactionsView) {
    return makeStore().dispatch(transactionsApi.endpoints.getSimilarTransactions.initiate(view))
  }

  it('WHEN Similar loads THEN it asks /transactions/similar with the search and the same filters', async () => {
    answer({ rows: [uber] })

    await loadSimilar(rides)

    const asked = new URL((vi.mocked(fetch).mock.calls[0][0] as Request).url)
    expect(asked.pathname).toBe('/api/transactions/similar')
    expect(asked.searchParams.get('q')).toBe('rides')
    expect(asked.searchParams.getAll('account')).toEqual(['a-1'])
  })

  it('WHEN the answer has the agreed shape THEN its rows come back in the order given', async () => {
    const lyft = { ...uber, id: 't-2', merchant_name: 'Lyft', shown_name: 'Lyft' }
    answer({ rows: [lyft, uber] })

    const result = await loadSimilar(rides)

    expect(result.data?.rows.map((row) => row.id)).toEqual(['t-2', 't-1'])
  })

  it('WHEN a row is missing a field the table reads THEN the load fails', async () => {
    const { account: _dropped, ...withoutAccount } = uber
    answer({ rows: [withoutAccount] })

    expect((await loadSimilar(rides)).isError).toBe(true)
  })

  it.each([
    ['', false],
    ['ub', false],
    ['  ub  ', false],
    ['ube', true],
    ['rides', true],
  ])('WHEN the search is %j THEN asking for similar is %s', (q, asks) => {
    expect(asksForSimilar(q)).toBe(asks)
  })
})
