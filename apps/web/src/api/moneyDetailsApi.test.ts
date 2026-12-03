import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '../store/store'
import { moneyDetailsApi } from './moneyDetailsApi'

const goodBill = {
  account_id: 'a-2',
  account_name: 'Plaid Credit Card',
  mask: '3333',
  institution_name: 'First Platypus Bank',
  kind: 'credit',
  minimum_payment: '35.00',
  next_payment_due_date: '2026-12-04',
  last_statement_balance: '640.50',
  interest_rate_percent: '29.99',
  is_overdue: false,
  iso_currency_code: 'USD',
}

const goodStream = {
  id: 'rs-1',
  account_name: 'Plaid Checking',
  direction: 'outflow',
  description: 'NETFLIX.COM',
  merchant_name: 'Netflix',
  frequency: 'MONTHLY',
  average_amount: '-15.49',
  monthly_amount: '-15.49',
  iso_currency_code: 'USD',
  last_date: '2026-11-15',
  predicted_next_date: '2026-12-15',
  category: 'ENTERTAINMENT',
  is_transfer: false,
}

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

async function loadBills() {
  return makeStore().dispatch(moneyDetailsApi.endpoints.getLiabilities.initiate())
}

async function loadRecurring() {
  return makeStore().dispatch(moneyDetailsApi.endpoints.getRecurring.initiate())
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('bill and recurring responses are checked before the page sees them', () => {
  it('WHEN bills have the agreed shape THEN they are returned as is', async () => {
    answer({ liabilities: [goodBill] })

    const result = await loadBills()

    expect(result.data).toEqual({ liabilities: [goodBill] })
  })

  it('WHEN a bank leaves a bill field empty THEN that is allowed', async () => {
    const empty = { minimum_payment: null, next_payment_due_date: null, interest_rate_percent: null, is_overdue: null }
    answer({ liabilities: [{ ...goodBill, ...empty }] })

    expect((await loadBills()).isSuccess).toBe(true)
  })

  it.each([
    ['a minimum payment as a number', { minimum_payment: 35 }],
    ['an APR as a number', { interest_rate_percent: 29.99 }],
    ['an APR with a percent sign', { interest_rate_percent: '29.99%' }],
    ['a kind we do not know', { kind: 'payday' }],
  ])('WHEN a bill has %s THEN the load fails', async (_label, change) => {
    answer({ liabilities: [{ ...goodBill, ...change }] })

    expect((await loadBills()).isError).toBe(true)
  })

  it('WHEN recurring money has the agreed shape THEN it is returned as is', async () => {
    const body = { streams: [goodStream], monthly_in: '0.00', monthly_out: '-15.49' }
    answer(body)

    expect((await loadRecurring()).data).toEqual(body)
  })

  it('WHEN Plaid cannot say how often a stream repeats THEN it has no monthly amount, and that is allowed', async () => {
    answer({ streams: [{ ...goodStream, frequency: 'UNKNOWN', monthly_amount: null }], monthly_in: '0.00', monthly_out: '0.00' })

    expect((await loadRecurring()).isSuccess).toBe(true)
  })

  it.each([
    ['a total as a number', { monthly_out: -15.49 }],
    ['no totals', { monthly_in: undefined }],
  ])('WHEN recurring money has %s THEN the load fails', async (_label, change) => {
    answer({ streams: [goodStream], monthly_in: '0.00', monthly_out: '-15.49', ...change })

    expect((await loadRecurring()).isError).toBe(true)
  })

  it.each([
    ['no transfer mark', { is_transfer: undefined }],
    ['a transfer mark as text', { is_transfer: 'yes' }],
  ])('WHEN a stream has %s THEN the load fails', async (_label, change) => {
    answer({ streams: [{ ...goodStream, ...change }], monthly_in: '0.00', monthly_out: '-15.49' })

    expect((await loadRecurring()).isError).toBe(true)
  })

  it('WHEN a stream goes neither in nor out THEN the load fails', async () => {
    answer({ streams: [{ ...goodStream, direction: 'sideways' }], monthly_in: '0.00', monthly_out: '0.00' })

    expect((await loadRecurring()).isError).toBe(true)
  })
})
