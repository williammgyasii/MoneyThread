import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Provider } from 'react-redux'
import App from './App'
import type { Account, BankLink, Ledger, Transaction } from './api/schemas'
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

let ledger: Ledger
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

  it('WHEN you press Refresh THEN it syncs the banks and reloads the lists', async () => {
    ledger = { bank_links: [platypus], accounts: [checking], transactions: [uber] }
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    await waitFor(() => expect(calls).toContain('POST /api/bank-links/sync'))
    await waitFor(() => expect(calls.filter((c) => c.startsWith('GET /api/ledger'))).toHaveLength(2))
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
