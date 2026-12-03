import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Provider } from 'react-redux'
import App from './App'
import type { Account, BankLink, Ledger, Liability, Recurring, RecurringStream, Transaction } from './api/schemas'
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

let ledger: Ledger
let liabilities: unknown
let recurring: Recurring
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
      if (call === 'GET /api/me') return json({ email: 'williammgyasii@gmail.com' })
      if (call.startsWith('GET /api/ledger')) return json(ledger)
      if (call === 'GET /api/liabilities') return json(liabilities)
      if (call === 'GET /api/recurring') return json(recurring)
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

  it('WHEN you link a bank through Plaid THEN its accounts and transactions appear', async () => {
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Link a bank' }))

    expect(await screen.findByText('Plaid Checking ••0000')).toBeInTheDocument()
    expect(screen.getByText('Uber')).toBeInTheDocument()
    expect(bodies['POST /api/bank-links']).toEqual({
      public_token: 'public-sandbox-1',
      institution_id: 'ins_109508',
      institution_name: 'First Platypus Bank',
    })
  })

  it('WHEN you start linking THEN the link token is saved, in case an OAuth bank sends you back', async () => {
    fakeApi()
    const saved = vi.spyOn(Storage.prototype, 'setItem')
    renderApp()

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

    expect(await screen.findByText('Plaid Checking ••0000')).toBeInTheDocument()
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
    renderApp()

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText('$110.00')).toBeInTheDocument()
    expect(within(accounts).getByText('-$410.00')).toBeInTheDocument()
  })

  it('WHEN transactions are shown THEN spending is negative, income positive, newest first', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber, payroll] }
    fakeApi()
    renderApp()

    const list = await screen.findByRole('region', { name: 'Transactions' })
    const rows = within(list).getAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('Uber')
    expect(rows[0]).toHaveTextContent('-$5.40')
    expect(rows[0]).toHaveTextContent('Transportation')
    expect(rows[1]).toHaveTextContent('Payroll')
    expect(rows[1]).toHaveTextContent('+$2,500.00')
  })

  it('WHEN you press Refresh THEN it syncs the banks and reloads the lists, bills and recurring', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(calls).toContain('POST /api/bank-links/sync'))
    await waitFor(() => expect(calls.filter((c) => c.startsWith('GET /api/ledger'))).toHaveLength(2))
    await waitFor(() => expect(calls.filter((c) => c === 'GET /api/liabilities')).toHaveLength(2))
    await waitFor(() => expect(calls.filter((c) => c === 'GET /api/recurring')).toHaveLength(2))
  })

  it('WHEN a balance was asked of the bank live THEN the account says as of when', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, balance_as_of: '2026-12-03T06:04:00Z' }], transactions: [] }
    fakeApi()
    renderApp()

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).getByText(/as of Dec 3, 1:04 AM/)).toBeInTheDocument()
  })

  it('WHEN a balance is the one cached at the last sync THEN no time is claimed for it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    fakeApi()
    renderApp()

    const accounts = await screen.findByRole('region', { name: 'Accounts' })
    expect(within(accounts).queryByText(/as of/)).not.toBeInTheDocument()
  })

  it('WHEN a card has a bill THEN Bills shows when it is due, the minimum and the APR', async () => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard], transactions: [] }
    liabilities = { liabilities: [cardBill] }
    fakeApi()
    renderApp()

    const bills = await screen.findByRole('region', { name: 'Bills' })
    const [bill] = within(bills).getAllByRole('listitem')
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
    renderApp()

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(within(bills).getByText('Overdue')).toBeInTheDocument()
  })

  it('WHEN a loan has a bill THEN it says what kind of loan and its interest rate', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    liabilities = {
      liabilities: [{ ...cardBill, kind: 'student', account_name: 'Plaid Student Loan', mask: '7777', interest_rate_percent: '5.25' }],
    }
    fakeApi()
    renderApp()

    const [loan] = within(await screen.findByRole('region', { name: 'Bills' })).getAllByRole('listitem')
    expect(loan).toHaveTextContent('Student loan')
    expect(loan).toHaveTextContent('5.25% interest')
  })

  it('WHEN no account has a bill THEN there is no Bills section', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    fakeApi()
    renderApp()

    await screen.findByRole('region', { name: 'Accounts' })
    await waitFor(() => expect(calls).toContain('GET /api/liabilities'))
    expect(screen.queryByRole('region', { name: 'Bills' })).not.toBeInTheDocument()
  })

  it('WHEN money comes and goes on a schedule THEN Recurring lists it, how often, and the monthly totals', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    recurring = { streams: [pay, netflix], monthly_in: '5416.67', monthly_out: '-15.49' }
    fakeApi()
    renderApp()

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
    renderApp()

    const section = await screen.findByRole('region', { name: 'Recurring' })
    const [cardRow] = await within(section).findAllByRole('listitem')
    expect(cardRow).toHaveTextContent('CREDIT CARD PAYMENT')
    expect(within(cardRow).getByText('Transfer')).toHaveClass('badge')
    expect(section).toHaveTextContent('Out -$15.49 a month')
    expect(section).toHaveTextContent('Transfers between your accounts are not counted')
  })

  it('WHEN no stream is a transfer THEN the totals carry no transfer note', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    recurring = { streams: [netflix], monthly_in: '0.00', monthly_out: '-15.49' }
    fakeApi()
    renderApp()

    const section = await screen.findByRole('region', { name: 'Recurring' })
    await within(section).findByText('Netflix')
    expect(section).not.toHaveTextContent('Transfers between your accounts')
  })

  it('WHEN nothing recurs yet THEN Recurring says Plaid needs more history', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [] }
    fakeApi()
    renderApp()

    const section = await screen.findByRole('region', { name: 'Recurring' })
    expect(await within(section).findByText(/needs a few months of transactions/i)).toBeInTheDocument()
  })

  it('WHEN the bills answer has the wrong shape THEN the rest of the page still shows and Bills says it could not load', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    liabilities = { liabilities: [{ ...cardBill, minimum_payment: 35 }] }
    fakeApi()
    renderApp()

    const bills = await screen.findByRole('region', { name: 'Bills' })
    expect(await within(bills).findByText(/couldn.t load your bills/i)).toBeInTheDocument()
    expect(screen.getByText('Uber')).toBeInTheDocument()
    expect(screen.queryByText('min 35')).not.toBeInTheDocument()
  })

  it('WHEN you unlink a bank and confirm THEN it disappears', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(await screen.findByText(/link a bank to see your accounts/i)).toBeInTheDocument()
    expect(calls).toContain('DELETE /api/bank-links/bl-1')
  })

  it('WHEN you start to unlink but cancel THEN nothing is removed', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    renderApp()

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
