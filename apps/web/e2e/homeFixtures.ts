import type { Page } from '@playwright/test'

// Home answers from fixtures so every run draws the same numbers; the ledger is the API's own.
const today = new Date().toLocaleDateString('en-CA')
export const thisMonth = today.slice(0, 7)

export const dashboard = {
  net_worth: '7160.65',
  cash: '12170.00',
  investments: '23631.98',
  credit_owed: '-5430.00',
  loans_owed: '-23211.33',
  as_of: '2026-12-03T07:10:00Z',
}

export const historyChange = { change: '160.65', change_percent: '2.3' }

function historyPoints(days: number) {
  return Array.from({ length: days }, (_, i) => {
    const date = new Date(Date.now() - (days - 1 - i) * 86_400_000).toLocaleDateString('en-CA')
    const worth = i === days - 1 ? 7160.65 : 7000 + Math.round(Math.sin(i / 3) * 180 + i * 6)
    return { date, net_worth: worth.toFixed(2), estimated: i < days / 3 }
  })
}

const cashFlow = {
  months: [
    { month: '2026-07', money_in: '4200.00', money_out: '-3100.00' },
    { month: '2026-08', money_in: '4200.00', money_out: '-3650.25' },
    { month: '2026-09', money_in: '4350.00', money_out: '-2980.10' },
    { month: '2026-10', money_in: '4200.00', money_out: '-4120.40' },
    { month: '2026-11', money_in: '5100.00', money_out: '-3305.75' },
    { month: '2026-12', money_in: '1400.00', money_out: '-640.20' },
  ],
}

export const spending = {
  month: thisMonth,
  total: '-640.20',
  categories: [
    { id: 'fixture-eating-out', amount: '-250.10' },
    { id: 'fixture-transport', amount: '-140.00' },
    { id: 'fixture-entertainment', amount: '-95.49' },
    { id: 'fixture-shopping', amount: '-90.00' },
    { id: 'fixture-health', amount: '-40.00' },
    { id: null, amount: '-24.61' },
  ],
}

const notAStream = { category_id: null, stream_id: null, transaction_id: null, state: null }

const calendar = {
  month: thisMonth,
  days: [
    { date: `${thisMonth}-01`, spent: '-80.00', items: [] },
    { date: `${thisMonth}-02`, spent: '-6.40', items: [] },
    { date: `${thisMonth}-03`, spent: '-1240.00', items: [] },
    {
      date: `${thisMonth}-04`,
      spent: '-64.00',
      items: [{ kind: 'bill', name: 'Plaid Credit Card', amount: '-35.00', ...notAStream }],
    },
    { date: `${thisMonth}-12`, spent: null, items: [{ kind: 'recurring', name: 'Payroll', amount: '2500.00', ...notAStream, state: 'upcoming' }] },
    { date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', ...notAStream, state: 'upcoming' }] },
  ],
}

export async function answerHomeWithFixtures(page: Page) {
  await page.route(/\/api\/dashboard(\?|$)/, (route) => route.fulfill({ json: dashboard }))
  await page.route('**/api/net-worth/history?*', (route) => {
    const range = new URL(route.request().url()).searchParams.get('range')
    return route.fulfill({ json: { range, points: historyPoints(31), ...historyChange } })
  })
  await page.route('**/api/cash-flow?*', (route) => route.fulfill({ json: cashFlow }))
  await page.route('**/api/spending?*', (route) => route.fulfill({ json: spending }))
  await page.route('**/api/calendar?*', (route) => {
    const month = new URL(route.request().url()).searchParams.get('month')
    return route.fulfill({ json: month === thisMonth ? calendar : { month, days: [] } })
  })
}
