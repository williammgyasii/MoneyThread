import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Provider } from 'react-redux'
import App from './App'
import type { Account, Ledger } from '@/features/accounts/schemas'
import type { BankLink } from '@/features/banks/schemas'
import type { Calendar, CashFlow, Dashboard, NetWorthHistory, Spending } from '@/features/home/schemas'
import type { Liability, Recurring, RecurringStream } from '@/features/planning/schemas'
import type { Transaction, TransactionDetail, TransactionFacets } from '@/features/transactions/schemas'
import { categoryLook } from '@/lib/categories'
import { localDay } from '@/lib/dates'
import { makeStore } from '@/app/store/store'

type PlaidConfig = { token: string | null; receivedRedirectUri?: string; onSuccess: (t: string, m: unknown) => void }

const plaid = vi.hoisted(() => ({ opened: [] as { token: string | null; receivedRedirectUri?: string }[] }))

vi.mock('react-plaid-link', () => ({
  usePlaidLink: ({ token, receivedRedirectUri, onSuccess }: PlaidConfig) => ({
    ready: token !== null,
    open: () => {
      plaid.opened.push({ token, receivedRedirectUri })
      onSuccess('public-sandbox-1', { institution: { institution_id: 'ins_109508', name: 'First Platypus Bank' } })
    },
  }),
}))

const platypus: BankLink = {
  id: 'bl-1',
  institution_name: 'First Platypus Bank',
  last_synced_at: '2026-12-02T23:00:00Z',
  logo_url: '/api/bank-links/bl-1/logo',
  primary_color: '#1f8ad1',
  plaid_checked_at: null,
}

const checking: Account = {
  id: 'a-1',
  bank_link_id: 'bl-1',
  institution_name: 'First Platypus Bank',
  name: 'Plaid Checking',
  mask: '0000',
  type: 'depository',
  subtype: 'checking',
  current_balance: '110.00',
  available_balance: '100.00',
  iso_currency_code: 'USD',
  balance_as_of: null,
}

const creditCard: Account = {
  ...checking,
  id: 'a-2',
  name: 'Plaid Credit Card',
  mask: '3333',
  type: 'credit',
  subtype: 'credit card',
  current_balance: '-410.00',
  available_balance: null,
}

const uber: Transaction = {
  id: 't-1',
  date: '2026-11-30',
  authorized_date: '2026-11-29',
  name: 'Uber 063015 SF**POOL**',
  merchant_name: 'Uber',
  amount: '-5.40',
  iso_currency_code: 'USD',
  category: 'TRANSPORTATION',
  category_detailed: 'TRANSPORTATION_TAXIS_AND_RIDE_SHARES',
  pending: false,
  logo_url: 'https://plaid-merchant-logos.plaid.com/uber_1060.png',
  payment_channel: 'in store',
  balance_after: '110.00',
  account: { id: 'a-1', name: 'Plaid Checking', mask: '0000' },
  bank: { id: 'bl-1', name: 'First Platypus Bank', logo_url: '/api/bank-links/bl-1/logo', primary_color: '#1f8ad1' },
  first_seen_at: null,
  counterpart: null,
}

const toSavings: Transaction = {
  ...uber,
  id: 't-3',
  name: 'TRANSFER TO SAVINGS',
  merchant_name: null,
  amount: '-200.00',
  category: 'TRANSFER_OUT',
  category_detailed: 'TRANSFER_OUT_SAVINGS',
  logo_url: null,
  counterpart: { id: 't-4', account: { id: 'a-3', name: 'SoFi Savings', mask: '8238' } },
}

const fromChecking: Transaction = {
  ...toSavings,
  id: 't-4',
  name: 'TRANSFER FROM CHECKING',
  amount: '200.00',
  category: 'TRANSFER_IN',
  category_detailed: 'TRANSFER_IN_SAVINGS',
  account: { id: 'a-3', name: 'SoFi Savings', mask: '8238' },
  counterpart: { id: 't-3', account: { id: 'a-1', name: 'Plaid Checking', mask: '0000' } },
}

function detailOf(row: Transaction): TransactionDetail {
  return {
    ...row,
    account: { ...row.account, type: 'depository', subtype: null },
    balance_before: null,
    datetime: null,
    authorized_datetime: null,
    website: null,
    category_confidence: null,
    original_description: null,
    location: null,
    payment_meta: null,
    counterparties: null,
    changed_at: '2026-12-01T15:00:00+00:00',
  }
}

const uberDetail: TransactionDetail = {
  ...uber,
  account: { ...uber.account, type: 'depository', subtype: 'checking' },
  balance_before: '115.40',
  datetime: '2026-11-30T18:04:00+00:00',
  authorized_datetime: null,
  website: 'uber.com',
  category_confidence: 'VERY_HIGH',
  original_description: 'UBER *TRIP 063015 SF',
  location: { city: 'San Francisco', region: 'CA', address: null },
  payment_meta: { payment_method: 'card', reference_number: null },
  counterparties: [{ name: 'Uber', type: 'merchant' }],
  changed_at: '2026-12-01T15:00:00+00:00',
}

const facets: TransactionFacets = {
  accounts: [
    { id: 'a-1', name: 'Plaid Checking', mask: '0000', bank: uber.bank },
    { id: 'a-2', name: 'Plaid Credit Card', mask: '3333', bank: uber.bank },
  ],
  categories: [
    { category: 'FOOD_AND_DRINK', count: 12 },
    { category: 'TRANSPORTATION', count: 4 },
  ],
}

const payroll: Transaction = {
  ...uber,
  id: 't-2',
  date: '2026-11-29',
  name: 'Payroll',
  merchant_name: null,
  amount: '2500.00',
  category: 'INCOME',
  logo_url: null,
  balance_after: '115.40',
}

const cardBill: Liability = {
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

const netflix: RecurringStream = {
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

const cardPayment: RecurringStream = {
  ...netflix,
  id: 'rs-3',
  description: 'CREDIT CARD PAYMENT',
  merchant_name: null,
  average_amount: '-640.50',
  monthly_amount: '-640.50',
  category: 'LOAN_PAYMENTS',
  is_transfer: true,
}

const pay: RecurringStream = {
  ...netflix,
  id: 'rs-2',
  direction: 'inflow',
  description: 'PAYROLL',
  merchant_name: null,
  frequency: 'BIWEEKLY',
  average_amount: '2500.00',
  monthly_amount: '5416.67',
  predicted_next_date: null,
  category: 'INCOME',
}

const nothingRecurs: Recurring = { streams: [], monthly_in: '0.00', monthly_out: '0.00' }

const nothingYet: Dashboard = {
  net_worth: '0.00',
  cash: '0.00',
  investments: '0.00',
  credit_owed: '0.00',
  loans_owed: '0.00',
  as_of: null,
}

const worth: Dashboard = {
  net_worth: '7160.65',
  cash: '12170.00',
  investments: '23631.98',
  credit_owed: '-5430.00',
  loans_owed: '-23211.33',
  as_of: '2026-12-03T07:10:00Z',
}

const aMonthOfWorth: NetWorthHistory = {
  range: '1M',
  points: [
    { date: '2026-11-03', net_worth: '7000.00', estimated: true },
    { date: '2026-11-20', net_worth: '7100.00', estimated: true },
    { date: '2026-12-03', net_worth: '7160.65', estimated: false },
  ],
  change: '160.65',
  change_percent: '2.3',
}

const thisMonth = localDay().slice(0, 7)

const sixMonths: CashFlow = {
  months: [
    { month: '2026-07', money_in: '0.00', money_out: '0.00' },
    { month: '2026-08', money_in: '0.00', money_out: '0.00' },
    { month: '2026-09', money_in: '0.00', money_out: '0.00' },
    { month: '2026-10', money_in: '0.00', money_out: '-80.00' },
    { month: '2026-11', money_in: '2500.00', money_out: '-5.40' },
    { month: '2026-12', money_in: '0.00', money_out: '-32.00' },
  ],
}

const decemberSpending: Spending = {
  month: '2026-12',
  total: '-32.00',
  categories: [
    { category: 'FOOD_AND_DRINK', amount: '-20.00' },
    { category: 'TRANSPORTATION', amount: '-12.00' },
  ],
}

const dueThisMonth: Calendar = {
  month: thisMonth,
  days: [
    { date: `${thisMonth}-02`, spent: '-80.00', items: [] },
    { date: `${thisMonth}-03`, spent: '-1240.00', items: [] },
    { date: `${thisMonth}-04`, spent: null, items: [{ kind: 'bill', name: 'Plaid Credit Card', amount: '-35.00', is_transfer: false }] },
    { date: `${thisMonth}-09`, spent: null, items: [{ kind: 'recurring', name: 'CARD PAYMENT', amount: '-640.50', is_transfer: true }] },
  ],
}

let ledger: Ledger
let transactions: Transaction[]
let details: TransactionDetail[]
// The reader's previous visit to Transactions, as the API keeps it; a POST moves it to now.
let lastVisit: string | null
let transactionsAnswer: unknown
// Set to hold /api/transactions answers back until the test lets them go.
let transactionsGate: Promise<void> | null
let liabilities: unknown
let recurring: Recurring
let dashboard: unknown
let cashFlow: unknown
let spending: unknown
let calendar: unknown
let history: unknown
let me: { email: string; bank_links_locked: boolean }
let calls: string[]
let bodies: Record<string, unknown>

function renderApp() {
  render(
    <Provider store={makeStore()}>
      <App />
    </Provider>,
  )
}

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(body === null ? null : JSON.stringify(body), { status }))
}

// Pages the way the API does: `cursor` is where the next page starts, `q` matches the name or merchant.
function transactionsPage(params: URLSearchParams) {
  const q = params.get('q')?.toLowerCase()
  const matching = q ? transactions.filter((t) => `${t.name} ${t.merchant_name ?? ''}`.toLowerCase().includes(q)) : transactions
  const size = Number(params.get('page_size') ?? 50)
  const start = Number(params.get('cursor') ?? 0)
  const next = start + size < matching.length ? String(start + size) : null
  return { transactions: matching.slice(start, start + size), total: matching.length, next_cursor: next }
}

function fakeApi(options: { failWith?: number } = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (request: Request) => {
      const { pathname, search } = new URL(request.url)
      const call = `${request.method} ${pathname}${search}`
      calls.push(call)
      const text = await request.clone().text()
      if (text) bodies[call] = JSON.parse(text)
      if (options.failWith) return json({ detail: 'boom' }, options.failWith)
      if (call === 'GET /api/me') return json(me)
      if (call.startsWith('GET /api/ledger')) return json(ledger)
      if (pathname === '/api/transactions/facets') return json(facets)
      if (call === 'GET /api/transactions/seen') return json({ seen_at: lastVisit })
      if (call === 'POST /api/transactions/seen') {
        lastVisit = new Date().toISOString()
        return json(null, 204)
      }
      if (pathname.startsWith('/api/transactions/')) {
        const detail = details.find((d) => pathname === `/api/transactions/${d.id}`)
        return detail ? json(detail) : json({ detail: 'no such transaction' }, 404)
      }
      if (pathname === '/api/transactions' && transactionsGate) await transactionsGate
      if (pathname === '/api/transactions') return json(transactionsAnswer ?? transactionsPage(new URL(request.url).searchParams))
      if (call === 'GET /api/liabilities') return json(liabilities)
      if (call === 'GET /api/recurring') return json(recurring)
      if (call.startsWith('GET /api/dashboard')) return json(dashboard)
      if (call.startsWith('GET /api/cash-flow')) return json(cashFlow)
      if (call.startsWith('GET /api/spending')) return json(spending)
      if (call.startsWith('GET /api/net-worth/history')) return json(history)
      if (call.startsWith('GET /api/calendar')) {
        const month = new URL(request.url).searchParams.get('month')
        return json(month === thisMonth ? calendar : { month, days: [] })
      }
      if (call === 'POST /api/link-token') return json({ link_token: 'link-sandbox-1' })
      if (call === 'POST /api/bank-links') {
        ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
        return json({ bank_link: platypus, sync: { accounts: 2, upserted: 2, removed: 0 } }, 201)
      }
      if (call === 'POST /api/bank-links/sync') return json({ accounts: 2, upserted: 0, removed: 0 })
      if (call === 'DELETE /api/bank-links/bl-1') {
        ledger = { bank_links: [], accounts: [] }
        return json(null, 204)
      }
      return json({ detail: `unexpected ${call}` }, 500)
    }),
  )
}

beforeEach(() => {
  ledger = { bank_links: [], accounts: [] }
  transactions = [uber, payroll]
  details = [uberDetail]
  lastVisit = null
  transactionsAnswer = null
  transactionsGate = null
  liabilities = { liabilities: [] }
  recurring = nothingRecurs
  dashboard = nothingYet
  cashFlow = { months: [] }
  spending = { month: thisMonth, total: '0.00', categories: [] }
  calendar = { month: thisMonth, days: [] }
  history = { range: '1M', points: [{ date: localDay(), net_worth: '0.00', estimated: false }], change: '0.00', change_percent: null }
  me = { email: 'williammgyasii@gmail.com', bank_links_locked: false }
  calls = []
  bodies = {}
  plaid.opened = []
  localStorage.clear()
  window.history.replaceState(null, '', '/')
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('App', () => {
  it('WHEN nothing is linked yet THEN it invites you to link a bank', async () => {
    fakeApi()
    renderApp()

    expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Link a bank' })).toBeInTheDocument()
  })

  it('WHEN a bank has a logo THEN the accounts page shows it beside the bank’s name', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')

    const heading = await screen.findByRole('heading', { name: 'First Platypus Bank' })
    expect(heading.closest('.flex')?.querySelector('img')).toHaveAttribute('src', '/api/bank-links/bl-1/logo')
  })

  it('WHEN Plaid says when it last reached a bank THEN the accounts page says how long ago, with the time on hover', async () => {
    const checked = new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString()
    ledger = { bank_links: [{ ...platypus, plaid_checked_at: checked }], accounts: [checking] }
    fakeApi()
    openAt('/accounts')

    const freshness = await screen.findByText('Plaid checked 3 h ago')
    expect(freshness).toHaveAttribute('title', expect.stringContaining('Plaid last reached First Platypus Bank'))
  })

  it('WHEN Plaid has not said yet THEN the accounts page says nothing about it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')

    await screen.findByRole('heading', { name: 'First Platypus Bank' })
    expect(screen.queryByText(/Plaid checked/)).not.toBeInTheDocument()
  })

  it('WHEN you link a bank through Plaid THEN its accounts appear', async () => {
    fakeApi()
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Link a bank' }))

    expect(await screen.findByText('Plaid Checking ••0000')).toBeInTheDocument()
    expect(bodies['POST /api/bank-links']).toEqual({
      public_token: 'public-sandbox-1',
      institution_id: 'ins_109508',
      institution_name: 'First Platypus Bank',
    })
  })

  it('WHEN you start linking THEN the link token is saved, in case an OAuth bank sends you back', async () => {
    fakeApi()
    const saved = vi.spyOn(Storage.prototype, 'setItem')
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Link a bank' }))

    await screen.findByText('Plaid Checking ••0000')
    expect(saved).toHaveBeenCalledWith('moneythread.linkToken', 'link-sandbox-1')
    expect(localStorage.getItem('moneythread.linkToken')).toBeNull()
  })

  it('WHEN an OAuth bank sends you back THEN Link reopens with the saved token and the bank is linked', async () => {
    localStorage.setItem('moneythread.linkToken', 'link-production-1')
    window.history.replaceState(null, '', '/oauth-return?oauth_state_id=state-1')
    fakeApi()
    renderApp()

    expect(await screen.findByText('Uber')).toBeInTheDocument()
    expect(plaid.opened).toEqual([
      { token: 'link-production-1', receivedRedirectUri: 'http://localhost:3000/oauth-return?oauth_state_id=state-1' },
    ])
    expect(calls).not.toContain('POST /api/link-token')
    expect(window.location.pathname).toBe('/')
    expect(localStorage.getItem('moneythread.linkToken')).toBeNull()
  })

  it('WHEN you land on the OAuth return page with no saved token THEN you are sent home and Link stays shut', async () => {
    window.history.replaceState(null, '', '/oauth-return?oauth_state_id=stale')
    fakeApi()
    renderApp()

    expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
    await waitFor(() => expect(window.location.pathname).toBe('/'))
    expect(plaid.opened).toEqual([])
  })

  it('WHEN accounts are shown THEN balances are money and what is owed is negative', async () => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText('$110.00')).toBeInTheDocument()
    expect(within(accounts).getByText('-$410.00')).toBeInTheDocument()
  })

  it('WHEN you press Refresh on the Dashboard THEN it syncs the banks and reloads every tile', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    renderApp()
    const tiles = ['/api/ledger', '/api/dashboard', '/api/recurring', '/api/transactions', '/api/cash-flow', '/api/spending', '/api/calendar', '/api/net-worth/history']
    const asked = (tile: string) => calls.filter((c) => c.startsWith(`GET ${tile}`))
    for (const tile of tiles) await waitFor(() => expect(asked(tile)).toHaveLength(1))

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(calls).toContain('POST /api/bank-links/sync'))
    for (const tile of tiles) await waitFor(() => expect(asked(tile)).toHaveLength(2))
  })

  it('WHEN a balance was asked of the bank live THEN the account says as of when', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, balance_as_of: '2026-12-03T06:04:00Z' }] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText(/as of Dec 3, 1:04 AM/)).toBeInTheDocument()
  })

  it('WHEN a balance is the one cached at the last sync THEN no time is claimed for it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).queryByText(/as of/)).not.toBeInTheDocument()
  })

  it('WHEN a card has a bill THEN Bills shows when it is due, the minimum and the APR', async () => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    liabilities = { liabilities: [cardBill] }
    fakeApi()
    openAt('/bills')

    const bills = await screen.findByRole('region', { name: 'Bills' })
    const [bill] = await within(bills).findAllByRole('listitem')
    expect(bill).toHaveTextContent('Plaid Credit Card ••3333')
    expect(bill).toHaveTextContent('First Platypus Bank')
    expect(bill).toHaveTextContent('Due Dec 4')
    expect(bill).toHaveTextContent('min $35.00')
    expect(bill).toHaveTextContent('29.99% APR')
    expect(bill).toHaveTextContent('$640.50')
    expect(bill).not.toHaveTextContent('Overdue')
  })

  it('WHEN a bill is overdue THEN it says so', async () => {
    ledger = { bank_links: [platypus], accounts: [creditCard] }
    liabilities = { liabilities: [{ ...cardBill, is_overdue: true }] }
    fakeApi()
    openAt('/bills')

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(await within(bills).findByText('Overdue')).toBeInTheDocument()
  })

  it('WHEN a loan has a bill THEN it says what kind of loan and its interest rate', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    liabilities = {
      liabilities: [{ ...cardBill, kind: 'student', account_name: 'Plaid Student Loan', mask: '7777', interest_rate_percent: '5.25' }],
    }
    fakeApi()
    openAt('/bills')

    const [loan] = await within(await screen.findByRole('region', { name: 'Bills' })).findAllByRole('listitem')
    expect(loan).toHaveTextContent('Student loan')
    expect(loan).toHaveTextContent('5.25% interest')
  })

  it('WHEN money comes and goes on a schedule THEN Recurring lists it, how often, and the monthly totals', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [pay, netflix], monthly_in: '5416.67', monthly_out: '-15.49' }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    await within(section).findByText('Netflix')
    expect(section).toHaveTextContent('In +$5,416.67 a month')
    expect(section).toHaveTextContent('Out -$15.49 a month')
    const [payRow, netflixRow] = within(section).getAllByRole('listitem')
    expect(payRow).toHaveTextContent('PAYROLL')
    expect(payRow).toHaveTextContent('Every 2 weeks')
    expect(payRow).toHaveTextContent('+$2,500.00')
    expect(netflixRow).toHaveTextContent('Monthly')
    expect(netflixRow).toHaveTextContent('next Dec 15')
    expect(netflixRow).toHaveTextContent('-$15.49')
    expect(netflixRow).not.toHaveTextContent('Transfer')
  })

  it('WHEN a stream only moves money between your own accounts THEN it is marked Transfer and the totals say transfers are left out', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [cardPayment, netflix], monthly_in: '0.00', monthly_out: '-15.49' }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    const [cardRow] = await within(section).findAllByRole('listitem')
    expect(cardRow).toHaveTextContent('CREDIT CARD PAYMENT')
    expect(within(cardRow).getByText('Transfer')).toBeInTheDocument()
    expect(section).toHaveTextContent('Out -$15.49 a month')
    expect(section).toHaveTextContent('Transfers between your accounts are not counted')
  })

  it('WHEN no stream is a transfer THEN the totals carry no transfer note', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], monthly_in: '0.00', monthly_out: '-15.49' }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    await within(section).findByText('Netflix')
    expect(section).not.toHaveTextContent('Transfers between your accounts')
  })

  it('WHEN nothing recurs yet THEN Recurring says Plaid needs more history', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    expect(await within(section).findByText(/needs a few months of transactions/i)).toBeInTheDocument()
  })

  it('WHEN the bills answer has the wrong shape THEN Bills says it could not load instead of showing wrong numbers', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    liabilities = { liabilities: [{ ...cardBill, minimum_payment: 35 }] }
    fakeApi()
    openAt('/bills')

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(await within(bills).findByText(/couldn.t load your bills/i)).toBeInTheDocument()
    expect(screen.queryByText('min 35')).not.toBeInTheDocument()
  })

  it('WHEN you unlink a bank and confirm THEN it disappears', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
    expect(calls).toContain('DELETE /api/bank-links/bl-1')
  })

  it('WHEN this is a copy of prod THEN Accounts offers no Unlink, so a real bank cannot be removed from here', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    me = { ...me, bank_links_locked: true }
    fakeApi()
    openAt('/accounts')

    expect(await screen.findByText('Plaid Checking ••0000')).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain('GET /api/me'))
    expect(screen.queryByRole('button', { name: /^Unlink/ })).not.toBeInTheDocument()
  })

  it('WHEN you start to unlink but cancel THEN nothing is removed', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(calls).not.toContain('DELETE /api/bank-links/bl-1')
    expect(screen.getByText('Plaid Checking ••0000')).toBeInTheDocument()
  })

  it('WHEN the API answers with the wrong shape THEN it says so instead of showing wrong numbers', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, current_balance: 110 as unknown as string }] }
    fakeApi()
    renderApp()

    expect(await screen.findByRole('alert')).toHaveTextContent(/couldn.t load your money/i)
    expect(screen.queryByText('$110.00')).not.toBeInTheDocument()
  })

  it('WHEN the API fails THEN it says so instead of showing nothing', async () => {
    fakeApi({ failWith: 503 })
    renderApp()

    expect(await screen.findByRole('alert')).toHaveTextContent(/couldn.t load your money/i)
  })
})

const PAGES = ['Home', 'Accounts', 'Transactions', 'Recurring', 'Bills']
const GREETING = /^Good (morning|afternoon|evening)$/

function openAt(path: string) {
  window.history.replaceState(null, '', path)
  renderApp()
}

function sidebar() {
  return screen.getByRole('navigation', { name: 'Main' })
}

describe('App shell', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    liabilities = { liabilities: [cardBill] }
    recurring = { streams: [netflix], monthly_in: '0.00', monthly_out: '-15.49' }
  })

  it('WHEN the app opens at / THEN the sidebar lists every page and Home is the current one', async () => {
    fakeApi()
    openAt('/')

    await screen.findByRole('navigation', { name: 'Main' })
    const links = within(sidebar()).getAllByRole('link')
    expect(links.map((link) => link.textContent)).toEqual(PAGES)
    expect(within(sidebar()).getByRole('link', { name: 'Home' })).toHaveAttribute('aria-current', 'page')
    expect(within(sidebar()).getByRole('link', { name: 'Accounts' })).not.toHaveAttribute('aria-current')
  })

  it('WHEN you click Transactions THEN the transactions show and the address is /transactions', async () => {
    fakeApi()
    openAt('/')

    await userEvent.click(await within(await screen.findByRole('navigation', { name: 'Main' })).findByRole('link', { name: 'Transactions' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Transactions' })).toBeInTheDocument()
    expect(await screen.findByText('Uber')).toBeInTheDocument()
    expect(window.location.pathname).toBe('/transactions')
    expect(within(sidebar()).getByRole('link', { name: 'Transactions' })).toHaveAttribute('aria-current', 'page')
  })

  it.each([
    ['/accounts', 'Accounts', 'Plaid Checking ••0000'],
    ['/transactions', 'Transactions', 'Uber'],
    ['/recurring', 'Recurring', 'Netflix'],
    ['/bills', 'Bills', 'Due Dec 4'],
  ])('WHEN you open %s directly THEN the %s page shows', async (path, title, content) => {
    fakeApi()
    openAt(path)

    expect(await screen.findByRole('heading', { level: 1, name: title })).toBeInTheDocument()
    expect(await screen.findByText(content, { exact: false })).toBeInTheDocument()
  })

  it('WHEN you open Bills and no bank has shared a bill THEN it says so instead of showing nothing', async () => {
    liabilities = { liabilities: [] }
    fakeApi()
    openAt('/bills')

    expect(await screen.findByText(/none of your banks has shared a credit card or loan bill/i)).toBeInTheDocument()
  })

  it('WHEN you open an address that does not exist THEN you land on Home, greeted', async () => {
    fakeApi()
    openAt('/nowhere')

    expect(await screen.findByRole('heading', { level: 1, name: GREETING })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/')
  })

  it('WHEN you collapse the sidebar THEN it says so and every link keeps its name', async () => {
    fakeApi()
    openAt('/')

    const collapse = await screen.findByRole('button', { name: 'Collapse sidebar' })
    expect(collapse).toHaveAttribute('aria-expanded', 'true')
    await userEvent.click(collapse)

    const expand = screen.getByRole('button', { name: 'Expand sidebar' })
    expect(expand).toHaveAttribute('aria-expanded', 'false')
    for (const page of PAGES) expect(within(sidebar()).getByRole('link', { name: page })).toBeInTheDocument()
  })

  it('WHEN you collapse the sidebar and reload THEN it is still collapsed', async () => {
    fakeApi()
    openAt('/')
    await userEvent.click(await screen.findByRole('button', { name: 'Collapse sidebar' }))
    cleanup()

    openAt('/')

    expect(await screen.findByRole('button', { name: 'Expand sidebar' })).toBeInTheDocument()
  })

  it.each(['/', '/net-worth', '/accounts', '/transactions', '/recurring', '/bills'])(
    'WHEN you are on %s THEN Refresh and Link a bank are in the sidebar, and there is no top bar',
    async (path) => {
      fakeApi()
      openAt(path)

      const sidebar = await screen.findByRole('complementary')
      expect(await within(sidebar).findByRole('button', { name: 'Refresh' })).toBeInTheDocument()
      expect(within(sidebar).getByRole('button', { name: 'Link a bank' })).toBeInTheDocument()
      expect(screen.queryByRole('banner')).not.toBeInTheDocument()
    },
  )

  it('WHEN this is a copy of prod THEN the sidebar offers Refresh but not Link a bank', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    me = { ...me, bank_links_locked: true }
    fakeApi()
    openAt('/accounts')

    const sidebar = await screen.findByRole('complementary')
    expect(await within(sidebar).findByRole('button', { name: 'Refresh' })).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain('GET /api/me'))
    expect(within(sidebar).queryByRole('button', { name: 'Link a bank' })).not.toBeInTheDocument()
  })

  it.each(['/', '/accounts', '/transactions', '/recurring', '/bills'])(
    'WHEN no bank is linked and you are on %s THEN it invites you to link one',
    async (path) => {
      ledger = { bank_links: [], accounts: [] }
      fakeApi()
      openAt(path)

      expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Refresh' })).not.toBeInTheDocument()
    },
  )
})

function region(name: string) {
  return screen.findByRole('region', { name })
}

describe('Dashboard', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    recurring = { streams: [pay, netflix], monthly_in: '5416.67', monthly_out: '-15.49' }
    dashboard = worth
    cashFlow = sixMonths
    spending = decemberSpending
    calendar = dueThisMonth
    history = aMonthOfWorth
  })

  it('WHEN Home opens THEN it greets you and Overview is the current view', async () => {
    fakeApi()
    openAt('/')

    expect(await screen.findByRole('heading', { level: 1, name: GREETING })).toBeInTheDocument()
    const views = screen.getByRole('navigation', { name: 'Views' })
    expect(within(views).getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })

  it('WHEN you pick the Net worth view THEN the address is /net-worth, the chart and totals show, and Home stays current', async () => {
    fakeApi()
    openAt('/')

    await userEvent.click(within(await screen.findByRole('navigation', { name: 'Views' })).getByRole('link', { name: 'Net worth' }))

    expect(window.location.pathname).toBe('/net-worth')
    const page = await region('Net worth over time')
    expect(await within(page).findByText('+$160.65 (2.3%)')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /^Investments/ })).toHaveTextContent('$23,631.98')
    expect(within(sidebar()).getByRole('link', { name: 'Home' })).toHaveAttribute('aria-current', 'page')
  })

  it('WHEN the Dashboard opens THEN net worth leads, saying when it is as of', async () => {
    fakeApi()
    openAt('/')

    const netWorth = await region('Net worth')
    expect(await within(netWorth).findByText('$7,160.65')).toBeInTheDocument()
    expect(netWorth).toHaveTextContent('as of Dec 3, 2:10 AM')
  })

  it('WHEN net worth is below zero THEN it shows as negative', async () => {
    dashboard = { ...worth, net_worth: '-300.00' }
    fakeApi()
    openAt('/')

    expect(await within(await region('Net worth')).findByText('-$300.00')).toBeInTheDocument()
  })

  it('WHEN Home opens THEN each tile asks with your own date and month', async () => {
    fakeApi()
    openAt('/')
    await region('Calendar')

    const today = localDay()
    await waitFor(() =>
      expect(calls).toEqual(
        expect.arrayContaining([
          'GET /api/dashboard',
          `GET /api/cash-flow?today=${today}`,
          `GET /api/spending?today=${today}`,
          `GET /api/calendar?month=${thisMonth}&today=${today}`,
          `GET /api/net-worth/history?range=1M&today=${today}`,
        ]),
      ),
    )
  })

  it('WHEN Home opens THEN net worth shows how much it moved over the month, and that earlier days are estimated', async () => {
    fakeApi()
    openAt('/')

    const netWorth = await region('Net worth')
    expect(await within(netWorth).findByText('+$160.65 (2.3%)')).toBeInTheDocument()
    expect(within(netWorth).getByText('Earlier days estimated from transactions')).toBeInTheDocument()
    expect(within(netWorth).getByRole('button', { name: '1M' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN you pick another range THEN net worth asks for it and shows its change', async () => {
    fakeApi()
    openAt('/')

    const netWorth = await region('Net worth')
    await within(netWorth).findByText('+$160.65 (2.3%)')
    history = { range: '3M', points: [{ date: '2026-09-03', net_worth: '7500.00', estimated: false }, { date: '2026-12-03', net_worth: '7160.65', estimated: false }], change: '-339.35', change_percent: '-4.5' }
    await userEvent.click(within(netWorth).getByRole('button', { name: '3M' }))

    expect(await within(netWorth).findByText('-$339.35 (-4.5%)')).toBeInTheDocument()
    expect(calls).toContain(`GET /api/net-worth/history?range=3M&today=${localDay()}`)
    expect(within(netWorth).queryByText('Earlier days estimated from transactions')).not.toBeInTheDocument()
  })

  it('WHEN net worth started at zero THEN its change has no percent', async () => {
    history = { ...aMonthOfWorth, change: '7160.65', change_percent: null }
    fakeApi()
    openAt('/')

    expect(await within(await region('Net worth')).findByText('+$7,160.65')).toBeInTheDocument()
  })

  it('WHEN the Dashboard opens THEN Cash flow has each of six months with its money in and out', async () => {
    fakeApi()
    openAt('/')

    const months = await within(await region('Cash flow')).findByRole('list', { name: 'Money in and out by month' })
    const items = within(months).getAllByRole('listitem')
    expect(items).toHaveLength(6)
    expect(items[4]).toHaveTextContent('Nov 2026: in +$2,500.00, out -$5.40')
  })

  it('WHEN money was spent this month THEN Spending shows the total and each category', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Spending')
    expect(await within(tile).findByText('$32.00')).toBeInTheDocument()
    const categories = within(within(tile).getByRole('list', { name: 'Spending by category' })).getAllByRole('listitem')
    expect(categories.map((item) => item.textContent)).toEqual(['Food and drink$20.00', 'Transport$12.00'])
  })

  it('WHEN Spending lists a category THEN its dot has the same colour as on the Transactions page', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Spending')
    const [food, transport] = within(await within(tile).findByRole('list', { name: 'Spending by category' })).getAllByRole('listitem')
    expect(food.querySelector('[aria-hidden]')).toHaveStyle({ background: categoryLook('FOOD_AND_DRINK')!.color })
    expect(transport.querySelector('[aria-hidden]')).toHaveStyle({ background: categoryLook('TRANSPORTATION')!.color })
  })

  it('WHEN nothing was spent this month THEN Spending says so', async () => {
    spending = { month: thisMonth, total: '0.00', categories: [] }
    fakeApi()
    openAt('/')

    expect(await within(await region('Spending')).findByText('Nothing spent yet this month.')).toBeInTheDocument()
  })

  it('WHEN money was spent on days this month THEN the Calendar shows each day, shortened, and the month so far', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    expect(await within(tile).findByRole('button', { name: /^2 \w+, spent \$80\.00$/ })).toHaveTextContent('$80')
    expect(within(tile).getByRole('button', { name: /^3 \w+, spent \$1,240\.00$/ })).toHaveTextContent('$1.2k')
    expect(within(tile).getByText('$1,320.00')).toBeInTheDocument()
  })

  it('WHEN you pick a day you spent on THEN the Calendar says how much', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    await userEvent.click(await within(tile).findByRole('button', { name: /^2 \w+, spent/ }))

    expect(within(tile).getByText('Spent $80.00')).toBeInTheDocument()
  })

  it('WHEN you pick a day on the Calendar THEN it lists what is due that day', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    await userEvent.click(await within(tile).findByRole('button', { name: /^4 .*1 due/ }))

    const due = within(tile).getByRole('list', { name: /^Due / })
    expect(due).toHaveTextContent('Plaid Credit Card')
    expect(due).toHaveTextContent('Bill')
    expect(due).toHaveTextContent('-$35.00')
  })

  it('WHEN a recurring payment on the Calendar is your own transfer THEN it is tagged Transfer', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    await userEvent.click(await within(tile).findByRole('button', { name: /^9 .*1 due/ }))

    expect(within(tile).getByRole('list', { name: /^Due / })).toHaveTextContent('Transfer')
  })

  it('WHEN you go to the next month on the Calendar THEN it shows that month and asks for it', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    await within(tile).findByRole('button', { name: /^4 .*1 due/ })
    await userEvent.click(within(tile).getByRole('button', { name: 'Next month' }))

    const [year, month] = thisMonth.split('-').map(Number)
    const next = new Date(Date.UTC(year, month, 1))
    const nextMonth = next.toISOString().slice(0, 7)
    const title = new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(next)
    expect(await within(tile).findByRole('heading', { name: title })).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain(`GET /api/calendar?month=${nextMonth}&today=${localDay()}`))
    expect(within(tile).queryByRole('button', { name: /due/ })).not.toBeInTheDocument()
  })

  it.each([
    ['Cash', '$12,170.00'],
    ['Investments', '$23,631.98'],
    ['Credit cards', '-$5,430.00'],
    ['Loans', '-$23,211.33'],
  ])('WHEN the Dashboard opens THEN %s shows its total, and opens Accounts', async (label, total) => {
    fakeApi()
    openAt('/')

    const card = await screen.findByRole('link', { name: new RegExp(`^${label}`) })
    expect(card).toHaveTextContent(total)
    await userEvent.click(card)
    expect(await screen.findByRole('heading', { level: 1, name: 'Accounts' })).toBeInTheDocument()
  })

  it('WHEN the Dashboard opens THEN This month shows money in and out, and opens Recurring', async () => {
    fakeApi()
    openAt('/')

    const month = await region('This month')
    expect(await within(month).findByText('+$5,416.67')).toBeInTheDocument()
    expect(within(month).getByText('-$15.49')).toBeInTheDocument()
    await userEvent.click(within(month).getByRole('link', { name: 'See recurring' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Recurring' })).toBeInTheDocument()
  })

  it('WHEN there are many transactions THEN Recent shows the newest five, and See all opens Transactions', async () => {
    const many = Array.from({ length: 7 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}` }))
    transactions = many
    fakeApi()
    openAt('/')

    const recent = await region('Recent transactions')
    await waitFor(() => expect(within(recent).getAllByRole('listitem')).toHaveLength(5))
    expect(calls).toContain('GET /api/transactions?page_size=5')
    expect(within(recent).getAllByRole('listitem').map((row) => within(row).getByText(/^Shop/).textContent)).toEqual([
      'Shop 0',
      'Shop 1',
      'Shop 2',
      'Shop 3',
      'Shop 4',
    ])
    await userEvent.click(within(recent).getByRole('link', { name: 'See all' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Transactions' })).toBeInTheDocument()
  })

  it('WHEN the dashboard answer has the wrong shape THEN net worth says it could not load and the rest still shows', async () => {
    dashboard = { ...worth, net_worth: 7160.65 }
    fakeApi()
    openAt('/')

    expect(await within(await region('Net worth')).findByText(/couldn.t load your net worth/i)).toBeInTheDocument()
    expect(screen.queryByText('7160.65')).not.toBeInTheDocument()
    expect(await within(await region('Recent transactions')).findByText('Uber')).toBeInTheDocument()
  })
})

describe('Transactions page', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  function bodyRows() {
    const [, ...rows] = within(screen.getByRole('table', { name: 'Transactions' })).getAllByRole('row')
    return rows
  }

  function header(name: string) {
    return screen.getByRole('columnheader', { name: new RegExp(`^${name}`) })
  }

  it('WHEN it opens THEN it asks for the newest first and shows each date, description, account and amount, and how many there are', async () => {
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&page_size=50')
    expect(screen.getByText('2 transactions')).toBeInTheDocument()
    expect(bodyRows()[0]).toHaveTextContent('Nov 30, 2026')
    expect(bodyRows()[0]).toHaveTextContent('Uber')
    expect(bodyRows()[0]).toHaveTextContent('Transport')
    expect(bodyRows()[0]).toHaveTextContent('Plaid Checking ••0000')
    expect(bodyRows()[0]).toHaveTextContent('-$5.40')
    expect(bodyRows()[1]).toHaveTextContent('Payroll')
    expect(bodyRows()[1]).toHaveTextContent('+$2,500.00')
    expect(header('Date')).toHaveAttribute('aria-sort', 'descending')
  })

  function cell(row: HTMLElement, column: string) {
    const columns = within(screen.getByRole('table', { name: 'Transactions' })).getAllByRole('columnheader')
    const index = columns.findIndex((c) => c.textContent?.startsWith(column))
    return within(row).getAllByRole('cell')[index]
  }

  it('WHEN it opens THEN each row has a coloured category, the bank, and the balance just after it', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    expect(cell(bodyRows()[0], 'Category')).toHaveTextContent('Transport')
    expect(cell(bodyRows()[1], 'Category')).toHaveTextContent('Income')
    expect(cell(bodyRows()[0], 'Balance')).toHaveTextContent('$110.00')
    expect(cell(bodyRows()[0], 'Balance')).not.toHaveTextContent('+')
    expect(cell(bodyRows()[1], 'Balance')).toHaveTextContent('$115.40')
  })

  it('WHEN a merchant has a logo THEN it shows; WHEN it has none THEN its first letter does', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    const logo = cell(bodyRows()[0], 'Description').querySelector('img')
    expect(logo).toHaveAttribute('src', 'https://plaid-merchant-logos.plaid.com/uber_1060.png')
    expect(cell(bodyRows()[1], 'Description').querySelector('img')).toBeNull()
    expect(cell(bodyRows()[1], 'Description')).toHaveTextContent(/^P/)
  })

  it('WHEN a merchant logo will not load THEN its first letter shows instead', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    fireEvent.error(cell(bodyRows()[0], 'Description').querySelector('img')!)

    expect(cell(bodyRows()[0], 'Description').querySelector('img')).toBeNull()
    expect(cell(bodyRows()[0], 'Description')).toHaveTextContent(/^U/)
  })

  it('WHEN the bank has a logo THEN the account shows it; WHEN not THEN its initial in the bank’s colour', async () => {
    transactions = [uber, { ...payroll, bank: { ...uber.bank, logo_url: null } }]
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    expect(cell(bodyRows()[0], 'Account').querySelector('img')).toHaveAttribute('src', '/api/bank-links/bl-1/logo')
    const initial = within(cell(bodyRows()[1], 'Account')).getByText('F')
    expect(initial).toHaveStyle({ backgroundColor: '#1f8ad1' })
  })

  it('WHEN a row is pending THEN it says so in amber and has no balance yet', async () => {
    transactions = [{ ...uber, pending: true, balance_after: null }]
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(1))

    expect(within(bodyRows()[0]).getByText('Pending')).toHaveClass('text-warn')
    expect(cell(bodyRows()[0], 'Balance')).toHaveTextContent('—')
  })

  it('WHEN a description is long THEN the full text is there on hover', async () => {
    const long = 'AMAZON MARKETPLACE PMTS AMZN.COM/BILL WA 98109 ORDER 113-4459921'
    transactions = [{ ...uber, merchant_name: null, name: long }]
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(1))

    expect(within(bodyRows()[0]).getByText(long)).toHaveAttribute('title', long)
  })

  it('WHEN you click Amount THEN it asks biggest first and the address keeps it; clicking again flips it', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(within(header('Amount')).getByRole('button'))
    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=amount&dir=desc&page_size=50'))
    expect(window.location.search).toBe('?sort=amount&dir=desc')
    expect(header('Amount')).toHaveAttribute('aria-sort', 'descending')
    expect(header('Date')).not.toHaveAttribute('aria-sort')

    await userEvent.click(within(header('Amount')).getByRole('button'))
    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=amount&dir=asc&page_size=50'))
    expect(window.location.search).toBe('?sort=amount&dir=asc')
  })

  it('WHEN a new sort is on its way THEN the old rows stay but are marked busy, until the new ones arrive', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    let release = () => {}
    transactionsGate = new Promise((resolve) => (release = resolve))

    await userEvent.click(within(header('Amount')).getByRole('button'))

    const list = screen.getByRole('region', { name: 'Transaction list' })
    await waitFor(() => expect(list).toHaveAttribute('aria-busy', 'true'))
    expect(bodyRows()).toHaveLength(2)
    release()
    await waitFor(() => expect(list).toHaveAttribute('aria-busy', 'false'))
  })

  it('WHEN you click Description THEN it sorts A to Z first', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(within(header('Description')).getByRole('button'))

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=name&dir=asc&page_size=50'))
    expect(header('Description')).toHaveAttribute('aria-sort', 'ascending')
  })

  it('WHEN you type a search THEN it asks once you pause, not on every key, and the address keeps it', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.type(screen.getByRole('searchbox', { name: 'Search transactions' }), 'uber')

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&q=uber&page_size=50'))
    expect(calls.filter((c) => c.includes('q=u&') || c.includes('q=ub&') || c.includes('q=ube&'))).toEqual([])
    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    expect(screen.getByText('1 transaction')).toBeInTheDocument()
    expect(window.location.search).toBe('?q=uber')
  })

  it('WHEN nothing matches the search THEN it says so', async () => {
    fakeApi()
    openAt('/transactions?q=zzz')

    expect(await screen.findByText('No transactions match “zzz”.')).toBeInTheDocument()
  })

  it('WHEN you open an address with a sort and a search THEN the page asks for that view and shows it', async () => {
    fakeApi()
    openAt('/transactions?sort=name&dir=asc&q=pay')

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=name&dir=asc&q=pay&page_size=50'))
    expect(screen.getByRole('searchbox', { name: 'Search transactions' })).toHaveValue('pay')
    expect(header('Description')).toHaveAttribute('aria-sort', 'ascending')
  })

  it('WHEN the address has a sort the API does not know THEN it falls back to newest first', async () => {
    fakeApi()
    openAt('/transactions?sort=bogus&dir=sideways')

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&page_size=50'))
  })

  it('WHEN you scroll to the end THEN the next page loads after the last one, with no repeats', async () => {
    const observers: IntersectionObserverCallback[] = []
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        constructor(callback: IntersectionObserverCallback) {
          observers.push(callback)
        }
        observe() {}
        disconnect() {}
      },
    )
    transactions = Array.from({ length: 60 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}` }))
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(50))
    expect(screen.getByText('50 of 60 transactions')).toBeInTheDocument()

    observers.at(-1)?.([{ isIntersecting: true } as IntersectionObserverEntry], {} as IntersectionObserver)

    await waitFor(() => expect(bodyRows()).toHaveLength(60))
    expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&page_size=50&cursor=50')
    expect(new Set(bodyRows().map((row) => row.textContent)).size).toBe(60)
    expect(screen.getByText('60 transactions')).toBeInTheDocument()
  })

  it('WHEN more pages are left THEN Show more loads the next one too, for a keyboard', async () => {
    transactions = Array.from({ length: 60 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}` }))
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(50))

    await userEvent.click(screen.getByRole('button', { name: 'Show more' }))

    await waitFor(() => expect(bodyRows()).toHaveLength(60))
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
  })

  async function pick(menu: string, option: RegExp | string) {
    await userEvent.click(screen.getByRole('button', { name: menu }))
    await userEvent.click(await screen.findByRole('checkbox', { name: option }))
    await userEvent.keyboard('{Escape}')
  }

  function chips() {
    return within(screen.getByRole('list', { name: 'Active filters' }))
  }

  it('WHEN you pick an account THEN it asks for that account, the address keeps it, and a chip names it', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await pick('Account', 'Plaid Credit Card ••3333')

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&account=a-2&page_size=50'))
    expect(window.location.search).toBe('?account=a-2')
    expect(chips().getByText('Plaid Credit Card ••3333')).toBeInTheDocument()
  })

  it('WHEN you pick two categories THEN rows in either are asked for, and the menu shows how many each has', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(screen.getByRole('button', { name: 'Category' }))
    expect(await screen.findByRole('checkbox', { name: /Food and drink/ })).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: /Food and drink/ }))
    await userEvent.click(screen.getByRole('checkbox', { name: /Transport/ }))

    await waitFor(() =>
      expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&category=FOOD_AND_DRINK&category=TRANSPORTATION&page_size=50'),
    )
  })

  it('WHEN you choose money out, settled only, and hide moves between your accounts THEN all three are asked for', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(screen.getByRole('button', { name: 'Type' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Money out' }))
    await userEvent.click(screen.getByRole('button', { name: 'Settled' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Hide moves between my accounts' }))

    await waitFor(() =>
      expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&direction=out&pending=false&transfers=hide&page_size=50'),
    )
    expect(screen.getByRole('button', { name: 'Money out' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN you pick This month THEN it asks from the first to today', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(screen.getByRole('button', { name: 'Dates' }))
    await userEvent.click(await screen.findByRole('button', { name: 'This month' }))

    const today = localDay()
    await waitFor(() =>
      expect(calls).toContain(`GET /api/transactions?sort=date&dir=desc&from=${today.slice(0, 8)}01&to=${today}&page_size=50`),
    )
    expect(chips().getByText('This month')).toBeInTheDocument()
  })

  it('WHEN you open an address with filters THEN the page asks for them and a chip shows each', async () => {
    fakeApi()
    openAt('/transactions?category=FOOD_AND_DRINK&direction=in&from=2026-11-01&to=2026-11-15')

    await waitFor(() =>
      expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&category=FOOD_AND_DRINK&direction=in&from=2026-11-01&to=2026-11-15&page_size=50'),
    )
    expect(await chips().findByText('Food and drink')).toBeInTheDocument()
    expect(chips().getByText('Money in')).toBeInTheDocument()
    expect(chips().getByText('Nov 1, 2026 – Nov 15, 2026')).toBeInTheDocument()
  })

  it('WHEN you remove a chip THEN that filter goes and the others stay', async () => {
    fakeApi()
    openAt('/transactions?category=FOOD_AND_DRINK&direction=in')
    await screen.findByRole('list', { name: 'Active filters' })

    await userEvent.click(chips().getByRole('button', { name: 'Remove Money in' }))

    await waitFor(() => expect(window.location.search).toBe('?category=FOOD_AND_DRINK'))
  })

  it('WHEN nothing matches the filters THEN it says so, and Clear filters shows everything again', async () => {
    transactions = []
    fakeApi()
    openAt('/transactions?direction=in&q=tea')

    expect(await screen.findByText('No transactions match “tea” with these filters.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }))

    await waitFor(() => expect(window.location.search).toBe('?q=tea'))
  })

  it('WHEN the transactions answer has the wrong shape THEN it says it could not load instead of showing wrong numbers', async () => {
    transactionsAnswer = { transactions: [{ ...uber, amount: -5.4 }], total: 1, next_cursor: null }
    fakeApi()
    openAt('/transactions')

    expect(await screen.findByText(/couldn.t load your transactions/i)).toBeInTheDocument()
    expect(screen.queryByText('-5.4')).not.toBeInTheDocument()
  })
})

describe('New since the last visit', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  function rowOf(name: string) {
    return screen.getByRole('button', { name }).closest('tr')!
  }

  it('WHEN rows arrived after the last visit THEN only they are tagged New, and the visit is recorded', async () => {
    lastVisit = '2026-12-05T14:00:00+00:00'
    transactions = [{ ...uber, first_seen_at: '2026-12-05T18:03:00+00:00' }, { ...payroll, first_seen_at: '2026-12-01T10:00:00+00:00' }]
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('button', { name: 'Uber' })
    await waitFor(() => expect(within(rowOf('Uber')).getByText('New')).toBeInTheDocument())
    expect(within(rowOf('Payroll')).queryByText('New')).not.toBeInTheDocument()
    await waitFor(() => expect(calls).toContain('POST /api/transactions/seen'))
  })

  it('WHEN the visit has been recorded THEN the tags stay for the rest of this visit', async () => {
    lastVisit = '2026-12-05T14:00:00+00:00'
    transactions = [{ ...uber, first_seen_at: '2026-12-05T18:03:00+00:00' }]
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(calls).toContain('POST /api/transactions/seen'))
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(calls.filter((c) => c === 'POST /api/bank-links/sync')).toHaveLength(1))
    expect(within(rowOf('Uber')).getByText('New')).toBeInTheDocument()
  })

  it('WHEN the first page is still on its way THEN the visit waits behind it, so the list comes first', async () => {
    let release = () => {}
    transactionsGate = new Promise((resolve) => (release = resolve))
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(calls.some((c) => c.startsWith('GET /api/transactions?'))).toBe(true))
    expect(calls.filter((c) => c.startsWith('GET /api/transactions/seen'))).toEqual([])
    release()

    await screen.findByRole('button', { name: 'Uber' })
    await waitFor(() => expect(calls).toContain('POST /api/transactions/seen'))
    expect(calls.indexOf('GET /api/transactions/seen')).toBeLessThan(calls.indexOf('POST /api/transactions/seen'))
  })

  it('WHEN the reader has never opened Transactions THEN no row is tagged New', async () => {
    transactions = [{ ...uber, first_seen_at: '2026-12-05T18:03:00+00:00' }]
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('button', { name: 'Uber' })
    await waitFor(() => expect(calls).toContain('POST /api/transactions/seen'))
    expect(within(rowOf('Uber')).queryByText('New')).not.toBeInTheDocument()
  })
})

describe('Category badges', () => {
  it('WHEN a row has a category THEN it shows as a badge with the category\'s icon in its colour', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/transactions')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    const labels = await within(table).findAllByText('Transport')
    const badge = labels.map((label) => label.closest('[data-slot="badge"]')).find(Boolean)
    expect(badge).toBeTruthy()
    const icon = badge!.querySelector('svg')
    expect(icon).not.toBeNull()
    expect(icon).toHaveStyle({ color: categoryLook('TRANSPORTATION')!.color })
  })
})

describe('Transaction sheet', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  function sheet() {
    return screen.getByRole('dialog', { name: 'Uber' })
  }

  function address() {
    return window.location.pathname + window.location.search
  }

  it('WHEN you click a row THEN a sheet opens with everything about it, and the address names it', async () => {
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Uber' }))

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('UBER *TRIP 063015 SF')
    expect(address()).toBe('/transactions?t=t-1')
    expect(calls).toContain('GET /api/transactions/t-1')
    expect(opened).toHaveTextContent('-$5.40')
    expect(opened).toHaveTextContent('Settled')
    expect(opened).toHaveTextContent('Nov 30, 2026')
    expect(opened).toHaveTextContent('Transport')
    expect(opened).toHaveTextContent('Taxis and ride shares')
    expect(opened).toHaveTextContent('Very high')
    expect(opened).toHaveTextContent('First Platypus Bank')
    expect(opened).toHaveTextContent('Plaid Checking ••0000')
    expect(opened).toHaveTextContent('In store')
    expect(opened).toHaveTextContent('San Francisco, CA')
    expect(opened).toHaveTextContent('Card')
    expect(opened).toHaveTextContent('uber.com')
  })

  it('WHEN a settled row opens THEN it shows the balance before and after it', async () => {
    fakeApi()
    openAt('/transactions?t=t-1')

    const balances = await within(await screen.findByRole('dialog', { name: 'Uber' })).findByRole('group', { name: 'Balance' })
    expect(balances).toHaveTextContent('Before$115.40')
    expect(balances).toHaveTextContent('After$110.00')
  })

  it('WHEN a pending row opens THEN it says it is pending and not in the balance yet', async () => {
    details = [{ ...uberDetail, pending: true, balance_after: null, balance_before: null }]
    fakeApi()
    openAt('/transactions?t=t-1')

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('Pending')
    expect(opened).toHaveTextContent('Not in the balance until it settles.')
    expect(within(opened).queryByRole('group', { name: 'Balance' })).not.toBeInTheDocument()
  })

  it('WHEN a row MoneyThread saw arrive opens THEN it says when it was seen and when Plaid last changed it', async () => {
    details = [{ ...uberDetail, first_seen_at: '2026-12-05T18:03:00+00:00', changed_at: '2026-12-05T23:40:00+00:00' }]
    fakeApi()
    openAt('/transactions?t=t-1')

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('Seen by MoneyThread')
    expect(opened).toHaveTextContent(/Seen by MoneyThreadDec 5, 2026, \d+:03/)
    expect(opened).toHaveTextContent(/ChangedDec 5, 2026, \d+:40/)
  })

  it('WHEN Plaid never changed the row THEN there is no changed line', async () => {
    details = [{ ...uberDetail, first_seen_at: '2026-12-05T18:03:00+00:00', changed_at: '2026-12-05T18:03:00+00:00' }]
    fakeApi()
    openAt('/transactions?t=t-1')

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('Seen by MoneyThread')
    expect(within(opened).queryByText('Changed')).not.toBeInTheDocument()
  })

  it('WHEN the row was stored before MoneyThread kept the time THEN it says not recorded, with no changed line', async () => {
    fakeApi()
    openAt('/transactions?t=t-1')

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('Seen by MoneyThread')
    expect(opened).toHaveTextContent('Seen by MoneyThreadNot recorded')
    expect(within(opened).queryByText('Changed')).not.toBeInTheDocument()
  })

  it('WHEN Plaid says when it last reached the bank THEN the sheet says it beside the account', async () => {
    ledger = { bank_links: [{ ...platypus, plaid_checked_at: new Date(Date.now() - 45 * 60 * 1000).toISOString() }], accounts: [checking] }
    fakeApi()
    openAt('/transactions?t=t-1')

    const opened = await screen.findByRole('dialog', { name: 'Uber' })
    await within(opened).findByText('Plaid checked')
    expect(opened).toHaveTextContent('Plaid checked45 min ago')
  })

  it('WHEN you press Escape THEN the sheet closes and the address keeps the rest of the view', async () => {
    fakeApi()
    openAt('/transactions?q=ub&t=t-1')
    await screen.findByRole('dialog', { name: 'Uber' })

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(address()).toBe('/transactions?q=ub')
  })

  it('WHEN you go Back after opening a row THEN the sheet closes', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Uber' }))
    await screen.findByRole('dialog', { name: 'Uber' })

    window.history.back()

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(address()).toBe('/transactions')
  })

  it('WHEN the sheet is open and you sort THEN it stays open', async () => {
    fakeApi()
    openAt('/transactions?t=t-1')
    await screen.findByRole('dialog', { name: 'Uber' })

    fireEvent.click(screen.getByRole('button', { name: /^Amount/, hidden: true }))

    await waitFor(() => expect(address()).toBe('/transactions?sort=amount&dir=desc&t=t-1'))
    expect(sheet()).toBeInTheDocument()
  })

  it('WHEN money moves between your own accounts THEN each row says where it went or came from', async () => {
    transactions = [toSavings, fromChecking]
    fakeApi()
    openAt('/transactions')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    await within(table).findByText('To SoFi Savings ••8238')
    expect(within(table).getByText('From Plaid Checking ••0000')).toBeInTheDocument()
  })

  it('WHEN a transfer is open THEN its sheet names the other side and opens it', async () => {
    transactions = [toSavings, fromChecking]
    details = [detailOf(toSavings), detailOf(fromChecking)]
    fakeApi()
    openAt('/transactions?t=t-3')

    const opened = await screen.findByRole('dialog', { name: 'TRANSFER TO SAVINGS' })
    expect(within(opened).getByRole('group', { name: 'Transfer' })).toHaveTextContent('To SoFi Savings ••8238')

    await userEvent.click(within(opened).getByRole('button', { name: 'Open the other side' }))

    await screen.findByRole('dialog', { name: 'TRANSFER FROM CHECKING' })
    expect(address()).toBe('/transactions?t=t-4')
  })

  it('WHEN a link opened the sheet and you open the other side THEN Escape closes it and stays on the page', async () => {
    transactions = [toSavings, fromChecking]
    details = [detailOf(toSavings), detailOf(fromChecking)]
    fakeApi()
    openAt('/transactions?t=t-3')
    const opened = await screen.findByRole('dialog', { name: 'TRANSFER TO SAVINGS' })
    await userEvent.click(within(opened).getByRole('button', { name: 'Open the other side' }))
    await screen.findByRole('dialog', { name: 'TRANSFER FROM CHECKING' })

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(address()).toBe('/transactions')
  })

  it('WHEN the address names a row that is not there THEN the sheet says so', async () => {
    fakeApi()
    openAt('/transactions?t=t-9')

    const opened = await screen.findByRole('dialog', { name: 'Transaction' })
    await within(opened).findByText("This transaction isn't there any more.")
  })
})
