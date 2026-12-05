import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '../store/store'
import { dashboardApi } from './dashboardApi'

const good = {
  net_worth: '7160.65',
  cash: '12170.00',
  investments: '0.00',
  credit_owed: '-5430.00',
  loans_owed: '0.00',
  as_of: '2026-12-03T07:10:00+00:00',
}

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

async function loadDashboard() {
  return makeStore().dispatch(dashboardApi.endpoints.getDashboard.initiate())
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('the dashboard response is checked before the page sees it', () => {
  it('WHEN it has the agreed shape THEN it is returned as is', async () => {
    answer(good)

    expect((await loadDashboard()).data).toEqual(good)
  })

  it('WHEN no balance has a time yet THEN that is allowed', async () => {
    answer({ ...good, as_of: null })

    expect((await loadDashboard()).isSuccess).toBe(true)
  })

  it.each([
    ['net worth as a number', { net_worth: 7160.65 }],
    ['no cash', { cash: undefined }],
    ['a time that is not a time', { as_of: 'this morning' }],
  ])('WHEN it has %s THEN the load fails', async (_label, change) => {
    answer({ ...good, ...change })

    expect((await loadDashboard()).isError).toBe(true)
  })
})
