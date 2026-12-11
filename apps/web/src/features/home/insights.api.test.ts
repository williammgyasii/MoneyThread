import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '@/app/store/store'
import { homeApi } from './api'

const cashFlow = { months: [{ month: '2026-11', money_in: '2500.00', money_out: '-5.40' }] }
const spending = { month: '2026-12', total: '-32.00', categories: [{ id: 'c-groceries', amount: '-30.00' }, { id: null, amount: '-2.00' }] }
const calendar = {
  month: '2026-12',
  days: [{ date: '2026-12-04', spent: '-80.00', items: [{ kind: 'bill', name: 'Plaid Credit Card', amount: null, category_id: null, stream_id: null, state: null, transaction_id: null }] }],
}

const history = {
  range: '1W',
  points: [{ date: '2026-12-03', net_worth: '7160.65', estimated: false }],
  change: '0.00',
  change_percent: null,
}

const seen: string[] = []

function answer(body: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (request: Request) => {
      seen.push(new URL(request.url).pathname + new URL(request.url).search)
      return new Response(JSON.stringify(body), { status: 200 })
    }),
  )
}

const load = {
  cashFlow: () => makeStore().dispatch(homeApi.endpoints.getCashFlow.initiate('2026-12-03')),
  spending: () => makeStore().dispatch(homeApi.endpoints.getSpending.initiate('2026-12-03')),
  calendar: () => makeStore().dispatch(homeApi.endpoints.getCalendar.initiate({ month: '2026-12', today: '2026-12-03' })),
  history: () => makeStore().dispatch(homeApi.endpoints.getNetWorthHistory.initiate({ range: '1W', today: '2026-12-03' })),
}

afterEach(() => {
  vi.unstubAllGlobals()
  seen.length = 0
})

describe('the dashboard tiles check what the API sends', () => {
  it('WHEN each answer has the agreed shape THEN it is returned as is, asked for with the reader’s date', async () => {
    answer(cashFlow)
    expect((await load.cashFlow()).data).toEqual(cashFlow)
    answer(spending)
    expect((await load.spending()).data).toEqual(spending)
    answer(calendar)
    expect((await load.calendar()).data).toEqual(calendar)
    answer(history)
    expect((await load.history()).data).toEqual(history)

    expect(seen).toEqual([
      '/api/cash-flow?today=2026-12-03',
      '/api/spending?today=2026-12-03',
      '/api/calendar?month=2026-12&today=2026-12-03',
      '/api/net-worth/history?range=1W&today=2026-12-03',
    ])
  })

  it.each([
    ['cash flow with money as a number', () => load.cashFlow(), { months: [{ month: '2026-11', money_in: 2500, money_out: '-5.40' }] }],
    ['cash flow with a month that is not a month', () => load.cashFlow(), { months: [{ ...cashFlow.months[0], month: 'Nov' }] }],
    ['spending with no total', () => load.spending(), { ...spending, total: undefined }],
    ['a calendar day spent as a number', () => load.calendar(), { ...calendar, days: [{ ...calendar.days[0], spent: -80 }] }],
    ['a history point with no estimate mark', () => load.history(), { ...history, points: [{ date: '2026-12-03', net_worth: '1.00' }] }],
    ['a history change percent as a number', () => load.history(), { ...history, change_percent: 5.5 }],
    ['a calendar item of an unknown kind', () => load.calendar(), { ...calendar, days: [{ ...calendar.days[0], items: [{ ...calendar.days[0].items[0], kind: 'loan' }] }] }],
  ])('WHEN it is %s THEN the load fails', async (_label, run, body) => {
    answer(body)

    expect((await run()).isError).toBe(true)
  })
})
