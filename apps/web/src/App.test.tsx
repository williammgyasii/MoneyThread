import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Provider } from 'react-redux'
import App from './App'
import type {
  Account,
  BankLink,
  Calendar,
  CashFlow,
  Dashboard,
  Ledger,
  Liability,
  NetWorthHistory,
  Recurring,
  RecurringStream,
  Spending,
  Transaction,
} from './api/schemas'
import { localDay } from './dates'
import { makeStore } from './store/store'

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

const platypus: BankLink = { id: 'bl-1', institution_name: 'First Platypus Bank', last_synced_at: '2026-12-02T23:00:00Z' }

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
  account_id: 'a-1',
  account_name: 'Plaid Checking',
  date: '2026-11-30',
  name: 'Uber 063015 SF**POOL**',
  merchant_name: 'Uber',
  amount: '-5.40',
  iso_currency_code: 'USD',
  category: 'TRANSPORTATION',
  pending: false,
}

const payroll: Transaction = {
  ...uber,
  id: 't-2',
  date: '2026-11-29',
  name: 'Payroll',
  merchant_name: null,
  amount: '2500.00',
  category: 'INCOME',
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
        ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [uber, payroll] }
        return json({ bank_link: platypus, sync: { accounts: 2, upserted: 2, removed: 0 } }, 201)
      }
      if (call === 'POST /api/bank-links/sync') return json({ accounts: 2, upserted: 0, removed: 0 })
      if (call === 'DELETE /api/bank-links/bl-1') {
        ledger = { bank_links: [], accounts: [], transactions: [] }
        return json(null, 204)
      }
      return json({ detail: `unexpected ${call}` }, 500)
    }),
  )
}

beforeEach(() => {
  ledger = { bank_links: [], accounts: [], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText('$110.00')).toBeInTheDocument()
    expect(within(accounts).getByText('-$410.00')).toBeInTheDocument()
  })

  it('WHEN transactions are shown THEN spending is negative, income positive, newest first', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber, payroll] }
    fakeApi()
    openAt('/transactions')

    const list = await screen.findByRole('region', { name: 'Transactions' })
    const rows = within(list).getAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('Uber')
    expect(rows[0]).toHaveTextContent('-$5.40')
    expect(rows[0]).toHaveTextContent('Transportation')
    expect(rows[1]).toHaveTextContent('Payroll')
    expect(rows[1]).toHaveTextContent('+$2,500.00')
  })

  it('WHEN you press Refresh on the Dashboard THEN it syncs the banks and reloads every tile', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(calls).toContain('POST /api/bank-links/sync'))
    await waitFor(() => expect(calls.filter((c) => c.startsWith('GET /api/ledger'))).toHaveLength(2))
    await waitFor(() => expect(calls.filter((c) => c.startsWith('GET /api/dashboard'))).toHaveLength(2))
    await waitFor(() => expect(calls.filter((c) => c === 'GET /api/recurring')).toHaveLength(2))
    for (const tile of ['/api/cash-flow', '/api/spending', '/api/calendar', '/api/net-worth/history']) {
      await waitFor(() => expect(calls.filter((c) => c.startsWith(`GET ${tile}`))).toHaveLength(2))
    }
  })

  it('WHEN a balance was asked of the bank live THEN the account says as of when', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, balance_as_of: '2026-12-03T06:04:00Z' }], transactions: [] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText(/as of Dec 3, 1:04 AM/)).toBeInTheDocument()
  })

  it('WHEN a balance is the one cached at the last sync THEN no time is claimed for it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    fakeApi()
    openAt('/accounts')

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).queryByText(/as of/)).not.toBeInTheDocument()
  })

  it('WHEN a card has a bill THEN Bills shows when it is due, the minimum and the APR', async () => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [creditCard], transactions: [] }
    liabilities = { liabilities: [{ ...cardBill, is_overdue: true }] }
    fakeApi()
    openAt('/bills')

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(await within(bills).findByText('Overdue')).toBeInTheDocument()
  })

  it('WHEN a loan has a bill THEN it says what kind of loan and its interest rate', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    recurring = { streams: [netflix], monthly_in: '0.00', monthly_out: '-15.49' }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    await within(section).findByText('Netflix')
    expect(section).not.toHaveTextContent('Transfers between your accounts')
  })

  it('WHEN nothing recurs yet THEN Recurring says Plaid needs more history', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    fakeApi()
    openAt('/recurring')

    const section = await screen.findByRole('region', { name: 'Recurring' })
    expect(await within(section).findByText(/needs a few months of transactions/i)).toBeInTheDocument()
  })

  it('WHEN the bills answer has the wrong shape THEN Bills says it could not load instead of showing wrong numbers', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    liabilities = { liabilities: [{ ...cardBill, minimum_payment: 35 }] }
    fakeApi()
    openAt('/bills')

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(await within(bills).findByText(/couldn.t load your bills/i)).toBeInTheDocument()
    expect(screen.queryByText('min 35')).not.toBeInTheDocument()
  })

  it('WHEN you unlink a bank and confirm THEN it disappears', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
    expect(calls).toContain('DELETE /api/bank-links/bl-1')
  })

  it('WHEN this is a copy of prod THEN Accounts offers no Unlink, so a real bank cannot be removed from here', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    me = { ...me, bank_links_locked: true }
    fakeApi()
    openAt('/accounts')

    expect(await screen.findByText('Plaid Checking ••0000')).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain('GET /api/me'))
    expect(screen.queryByRole('button', { name: /^Unlink/ })).not.toBeInTheDocument()
  })

  it('WHEN you start to unlink but cancel THEN nothing is removed', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    openAt('/accounts')

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(calls).not.toContain('DELETE /api/bank-links/bl-1')
    expect(screen.getByText('Plaid Checking ••0000')).toBeInTheDocument()
  })

  it('WHEN the API answers with the wrong shape THEN it says so instead of showing wrong numbers', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, current_balance: 110 as unknown as string }], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [uber, payroll] }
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
    expect(screen.getByText('Uber')).toBeInTheDocument()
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
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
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
      ledger = { bank_links: [], accounts: [], transactions: [] }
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
    ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [uber, payroll] }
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
    expect(categories.map((item) => item.textContent)).toEqual(['Food and drink$20.00', 'Transportation$12.00'])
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
    ledger = { ...ledger, transactions: many }
    fakeApi()
    openAt('/')

    const recent = await region('Recent transactions')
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
