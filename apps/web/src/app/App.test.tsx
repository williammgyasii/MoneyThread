import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Provider } from 'react-redux'
import App from './App'
import type { Account, Ledger } from '@/features/accounts/schemas'
import type { BankLink } from '@/features/banks/schemas'
import type { Calendar, CashFlow, Dashboard, NetWorthHistory, Spending } from '@/features/home/schemas'
import type { Liability, Recurring, RecurringStream } from '@/features/planning/schemas'
import { categoriesById, type Categories } from '@/features/categories/schemas'
import type { Transaction, TransactionDetail, TransactionFacets } from '@/features/transactions/schemas'
import type { Payers } from '@/features/payers/schemas'
import type { Budget } from '@/features/budgets/schemas'
import { addMonths, formatMonthTitle, localDay, monthTag, recentMonths } from '@/lib/dates'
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
  needs_login: false,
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

const categoryList: Categories = {
  types: [
    { type: 'income', categories: [{ id: 'c-paycheck', name: 'Paycheck', color: '#1f8f63', icon: 'banknote', archived: false }] },
    {
      type: 'expense',
      categories: [
        { id: 'c-restaurants', name: 'Restaurants', color: '#ea7a1a', icon: 'utensils', archived: false },
        { id: 'c-coffee', name: 'Coffee', color: '#ea7a1a', icon: 'utensils', archived: false },
        { id: 'c-taxis', name: 'Taxis and ride shares', color: '#7c6cf0', icon: 'car', archived: false },
      ],
    },
    { type: 'transfer', categories: [{ id: 'c-savings', name: 'Savings', color: '#64748b', icon: 'arrow-left-right', archived: false }] },
  ],
}

function filed(id: string) {
  return categoriesById(categoryList).get(id)!
}

const uber: Transaction = {
  id: 't-1',
  date: '2026-11-30',
  authorized_date: '2026-11-29',
  name: 'Uber 063015 SF**POOL**',
  merchant_name: 'Uber',
  shown_name: 'Uber',
  amount: '-5.40',
  iso_currency_code: 'USD',
  category: filed('c-taxis'),
  category_set_by: 'plaid',
  rule_clash: [],
  note: null,
  deleted: false,
  plaid_category: 'TRANSPORTATION',
  plaid_category_detailed: 'TRANSPORTATION_TAXIS_AND_RIDE_SHARES',
  pending: false,
  logo_url: 'https://plaid-merchant-logos.plaid.com/uber_1060.png',
  payment_channel: 'in store',
  balance_after: '110.00',
  account: { id: 'a-1', name: 'Plaid Checking', mask: '0000' },
  bank: { id: 'bl-1', name: 'First Platypus Bank', logo_url: '/api/bank-links/bl-1/logo', primary_color: '#1f8ad1' },
  first_seen_at: null,
  time: null,
  counterpart: null,
}

const toSavings: Transaction = {
  ...uber,
  id: 't-3',
  name: 'TRANSFER TO SAVINGS',
  merchant_name: null,
  shown_name: 'TRANSFER TO SAVINGS',
  amount: '-200.00',
  category: filed('c-savings'),
  plaid_category: 'TRANSFER_OUT',
  plaid_category_detailed: 'TRANSFER_OUT_SAVINGS',
  logo_url: null,
  counterpart: { id: 't-4', account: { id: 'a-3', name: 'SoFi Savings', mask: '8238' } },
}

const fromChecking: Transaction = {
  ...toSavings,
  id: 't-4',
  name: 'TRANSFER FROM CHECKING',
  shown_name: 'TRANSFER FROM CHECKING',
  amount: '200.00',
  plaid_category: 'TRANSFER_IN',
  plaid_category_detailed: 'TRANSFER_IN_SAVINGS',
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
    { id: 'c-restaurants', count: 12 },
    { id: 'c-taxis', count: 4 },
  ],
}

const payroll: Transaction = {
  ...uber,
  id: 't-2',
  date: '2026-11-29',
  name: 'Payroll',
  merchant_name: null,
  shown_name: 'Payroll',
  amount: '2500.00',
  category: filed('c-paycheck'),
  plaid_category: 'INCOME',
  plaid_category_detailed: 'INCOME_WAGES',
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
  shown_name: 'Netflix',
  frequency: 'MONTHLY',
  average_amount: '-15.49',
  monthly_amount: '-15.49',
  iso_currency_code: 'USD',
  last_date: '2026-11-15',
  predicted_next_date: '2026-12-15',
  category: 'ENTERTAINMENT',
  ask: false,
  cancelled: false,
  category_id: 'c-restaurants',
  yours: false,
  purpose: null,
}

const royalFarms: RecurringStream = {
  ...netflix,
  id: 'rs-4',
  description: 'ROYAL FARMS',
  merchant_name: 'Royal Farms',
  shown_name: 'Royal Farms',
  frequency: 'WEEKLY',
  average_amount: '-40.00',
  monthly_amount: '-173.33',
  predicted_next_date: '2026-12-13',
  ask: true,
}

const pay: RecurringStream = {
  ...netflix,
  id: 'rs-2',
  direction: 'inflow',
  description: 'PAYROLL',
  merchant_name: null,
  shown_name: 'PAYROLL',
  frequency: 'BIWEEKLY',
  average_amount: '2500.00',
  monthly_amount: '5416.67',
  predicted_next_date: null,
  category: 'INCOME',
}

const nothingRecurs: Recurring = { streams: [], hidden: [], monthly_in: '0.00', monthly_out: '0.00' }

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
    { id: 'c-restaurants', amount: '-20.00' },
    { id: 'c-taxis', amount: '-9.00' },
    { id: null, amount: '-3.00' },
  ],
}

const dueThisMonth: Calendar = {
  month: thisMonth,
  days: [
    { date: `${thisMonth}-02`, spent: '-80.00', items: [] },
    { date: `${thisMonth}-03`, spent: '-1240.00', items: [] },
    { date: `${thisMonth}-04`, spent: null, items: [{ kind: 'bill', name: 'Plaid Credit Card', amount: '-35.00', category_id: null, stream_id: null, state: null, transaction_id: null }] },
  ],
}

let ledger: Ledger
let transactions: Transaction[]
let details: TransactionDetail[]
let transactionsAnswer: unknown
// Set to hold /api/transactions answers back until the test lets them go.
let transactionsGate: Promise<void> | null
let pickFails: boolean
// null answers /api/transactions/similar with a 500.
let similarAnswer: { rows: Transaction[] } | null
let similarGate: Promise<void> | null
let categoryState: Categories
type Rule = { id: string; field: 'description' | 'merchant'; match: 'contains' | 'is'; value: string; category_id: string; clashes_with: string[] }
let rules: Rule[]
let liabilities: unknown
let recurring: Recurring
let markFails = false
let dashboard: unknown
let cashFlow: unknown
let spending: unknown
let totals: unknown
let summary: unknown
let budget: Budget
let budgetFails: boolean
let budgetLoadFails: boolean
let calendar: unknown
let history: unknown
let me: { email: string; bank_links_locked: boolean; coin: boolean }
// What POST /api/coin streams back, line by line; the lines after the first wait for `coinGate`.
let coinAnswer: { status: number; lines: unknown[]; detail?: string }
let coinGate: Promise<void> | null
// Holds the whole reply back, as the API does while the model picks its first page.
let coinHeld: Promise<void> | null
let calls: string[]
let weekTotals: unknown
let reconnected: boolean
let syncGate: Promise<void> | null
let downBank: string | null
let bodies: Record<string, unknown>
let payers: Payers
// Set to hold payer answers back until the test lets them go; the answer for failingAnswer gets a 500.
let answerGate: Promise<void> | null
let failingAnswer: string | null
// Set to hold /api/payers back until the test lets it go; payersFail answers it with a 500.
let payersGate: Promise<void> | null
let payersFail: boolean

function renderApp() {
  return render(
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
  const shown = transactions.filter((t) => t.deleted === (params.get('deleted') === 'true'))
  const matching = q ? shown.filter((t) => `${t.name} ${t.merchant_name ?? ''}`.toLowerCase().includes(q)) : shown
  const size = Number(params.get('page_size') ?? 50)
  const start = Number(params.get('cursor') ?? 0)
  const next = start + size < matching.length ? String(start + size) : null
  return { transactions: matching.slice(start, start + size), total: matching.length, next_cursor: next }
}

type Edit = { type?: 'income' | 'expense' | 'transfer'; name?: string; position?: number; archived?: boolean }

// Shapes `categoryState` the way the API does: a taken name is 409, archiving Other (`c-other`) is 409, a move or a
// position puts it there.
function editCategories(method: string, pathname: string, edit: Edit) {
  const all = categoryState.types.flatMap((kind) => kind.categories)
  const taken = (id?: string) =>
    edit.name !== undefined && all.some((other) => other.id !== id && other.name.toLowerCase() === edit.name!.trim().toLowerCase())
  if (method === 'POST' && pathname === '/api/categories') {
    if (taken()) return json({ detail: 'taken' }, 409)
    const added = { id: `c-${edit.name}`, name: edit.name!, color: '#a8a29e', icon: 'circle', archived: false }
    categoryState.types.find((kind) => kind.type === edit.type)!.categories.push(added)
    return json({ id: added.id }, 201)
  }
  const categoryId = pathname.match(/^\/api\/categories\/(.+)$/)?.[1]
  if (method === 'PATCH' && categoryId) {
    if (taken(categoryId)) return json({ detail: 'taken' }, 409)
    if (categoryId === 'c-other' && edit.archived) return json({ detail: 'Other catches rows nothing else fits' }, 409)
    const from = categoryState.types.find((kind) => kind.categories.some((c) => c.id === categoryId))!
    const to = categoryState.types.find((kind) => kind.type === (edit.type ?? from.type))!
    const category = from.categories.find((c) => c.id === categoryId)!
    const at = edit.position ?? (to === from ? from.categories.indexOf(category) : to.categories.length)
    from.categories.splice(from.categories.indexOf(category), 1)
    to.categories.splice(Math.min(at, to.categories.length), 0, { ...category, name: edit.name ?? category.name, archived: edit.archived ?? category.archived })
    return json({ id: categoryId })
  }
  return null
}

// How many rows a rule matches: enough for "Moves 1 row"; the API's own count is tested there.
function matchCount(rule: Omit<Rule, 'id' | 'clashes_with'>) {
  const wanted = rule.value.trim().toLowerCase()
  return transactions.filter((t) => {
    const text = (rule.field === 'merchant' ? t.merchant_name : t.name)?.toLowerCase()
    return text !== undefined && (rule.match === 'is' ? text === wanted : text.includes(wanted))
  }).length
}

function ruleAnswer(method: string, pathname: string, body: Partial<Rule> & { position?: number }) {
  const id = pathname.split('/')[3]
  if (method === 'GET') return json({ rules })
  if (pathname === '/api/category-rules/preview') return json({ moves: matchCount(body as Rule) })
  if (method === 'POST') {
    const rule = { ...(body as Rule), value: body.value!.trim(), id: `r-${rules.length + 1}`, clashes_with: [] }
    rules = [...rules, rule]
    return json({ rule, moved: matchCount(rule) }, 201)
  }
  const rule = rules.find((r) => r.id === id)!
  if (method === 'DELETE') {
    rules = rules.filter((r) => r !== rule)
    return json({ moved: matchCount(rule) })
  }
  const { position, ...change } = body
  const changed = { ...rule, ...change }
  const rest = rules.filter((r) => r !== rule)
  rest.splice(position ?? rules.indexOf(rule), 0, changed)
  rules = rest
  return json({ rule: changed, moved: 0 })
}

// Moves a category between budgeted and not, the way the API does; left is the amount less what's in.
function setBudgetAnswer(pathname: string, amount: string | null) {
  if (budgetFails) return json({ detail: 'boom' }, 500)
  const id = pathname.split('/')[3]
  const was = [...budget.budgeted, ...budget.not_budgeted].find((row) => row.category.id === id)!
  const rest = { budgeted: budget.budgeted.filter((row) => row.category.id !== id), not_budgeted: budget.not_budgeted.filter((row) => row.category.id !== id) }
  budget =
    amount === null
      ? { ...budget, ...rest, not_budgeted: [...rest.not_budgeted, { category: was.category, actual: was.actual, suggested: null }] }
      : { ...budget, ...rest, budgeted: [...rest.budgeted, { category: was.category, amount, actual: was.actual, left: (Number(amount) - Number(was.actual)).toFixed(2), standing: 'on_track' }] }
  return json({ amount })
}

async function coinStream() {
  if (coinHeld) await coinHeld
  if (coinAnswer.status !== 200) return json({ detail: coinAnswer.detail ?? "Coin isn't answering right now" }, coinAnswer.status)
  const [first, ...rest] = coinAnswer.lines.map((line) => new TextEncoder().encode(`data: ${JSON.stringify(line)}\n\n`))
  const body = new ReadableStream<Uint8Array>({
    async start(controller) {
      if (first) controller.enqueue(first)
      if (coinGate) await coinGate
      for (const line of rest) controller.enqueue(line)
      controller.close()
    },
  })
  return new Response(body, { status: 200, headers: { 'content-type': 'text/event-stream' } })
}

// Like the API: a Yes or No moves a payer from the suggestions to the answers, Undo moves it back.
function answerPayer(method: string, key: string, body: unknown) {
  const waiting = payers.suggestions.find((s) => s.payer_key === key)
  const answered = payers.answers.find((a) => a.payer_key === key)
  if (method === 'PUT' && (waiting || answered)) {
    const { names } = (waiting ?? answered)!
    payers = {
      suggestions: payers.suggestions.filter((s) => s.payer_key !== key),
      answers: [...payers.answers.filter((a) => a.payer_key !== key), { payer_key: key, names, same: (body as { same: boolean }).same }],
    }
    return json(null, 204)
  }
  if (method === 'DELETE' && answered) {
    payers = { suggestions: [...payers.suggestions, { payer_key: key, names: answered.names }], answers: payers.answers.filter((a) => a.payer_key !== key) }
    return json(null, 204)
  }
  return json({ detail: 'No such payer.' }, 404)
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
      if (call === 'POST /api/coin') return coinStream()
      if (call.startsWith('GET /api/ledger')) return json(ledger)
      if (call.startsWith('GET /api/accounts/history')) return json({ accounts: [] })
      if (request.method === 'PUT' && pathname.endsWith('/note')) {
        const { note } = JSON.parse(text) as { note: string }
        const id = pathname.split('/')[3]
        const kept = note.trim() || null
        transactions = transactions.map((t) => (t.id === id ? { ...t, note: kept } : t))
        details = details.map((d) => (d.id === id ? { ...d, note: kept } : d))
        return json({ ...(details.find((d) => d.id === id) ?? transactions.find((t) => t.id === id)), note: kept })
      }
      if (request.method === 'PUT' && pathname.endsWith('/deleted')) {
        const { deleted } = JSON.parse(text) as { deleted: boolean }
        const id = pathname.split('/')[3]
        transactions = transactions.map((t) => (t.id === id ? { ...t, deleted } : t))
        details = details.map((d) => (d.id === id ? { ...d, deleted } : d))
        return json({ ...(details.find((d) => d.id === id) ?? transactions.find((t) => t.id === id)), deleted })
      }
      if (request.method === 'PATCH' && pathname.startsWith('/api/transactions/')) {
        if (pickFails) return json({ detail: 'boom' }, 500)
        const row = transactions.find((t) => pathname === `/api/transactions/${t.id}`)!
        const { category_id } = JSON.parse(text) as { category_id: string | null }
        const picked = category_id === null ? { category: uber.category, category_set_by: 'plaid' as const } : { category: filed(category_id), category_set_by: 'you' as const }
        transactions = transactions.map((t) => (t.id === row.id ? { ...t, ...picked } : t))
        return json({ ...row, ...picked })
      }
      if (pathname === '/api/transactions/facets') return json(facets)
      if (pathname === '/api/transactions/weeks') return json(weekTotals)
      if (pathname === '/api/categories/totals') return json(totals)
      if (pathname.endsWith('/summary') && pathname.startsWith('/api/categories/')) return json(summary)
      if (pathname === '/api/budget') return budgetLoadFails ? json({ detail: 'boom' }, 500) : json({ ...budget, month: new URLSearchParams(search).get('month') })
      if (request.method === 'PUT' && pathname.endsWith('/budget')) return setBudgetAnswer(pathname, (JSON.parse(text) as { amount: string | null }).amount)
      if (call === 'GET /api/categories') return json(categoryState)
      if (pathname.startsWith('/api/category-rules')) return ruleAnswer(request.method, pathname, text ? JSON.parse(text) : {})
      if (request.method === 'DELETE' && pathname.startsWith('/api/categories/')) {
        if (pathname.endsWith('/c-coffee')) return json({ detail: 'in use' }, 409)
        for (const kind of categoryState.types) kind.categories = kind.categories.filter((c) => pathname !== `/api/categories/${c.id}`)
        return json(null, 204)
      }
      if (request.method === 'POST' || request.method === 'PATCH') {
        const edited = editCategories(request.method, pathname, text ? JSON.parse(text) : {})
        if (edited) return edited
      }
      if (pathname === '/api/transactions/similar') {
        if (similarGate) await similarGate
        return similarAnswer ? json(similarAnswer) : json({ detail: 'boom' }, 500)
      }
      if (pathname.startsWith('/api/transactions/')) {
        const detail = details.find((d) => pathname === `/api/transactions/${d.id}`)
        return detail ? json(detail) : json({ detail: 'no such transaction' }, 404)
      }
      if (pathname === '/api/transactions' && transactionsGate) await transactionsGate
      if (pathname === '/api/transactions') return json(transactionsAnswer ?? transactionsPage(new URL(request.url).searchParams))
      if (call === 'GET /api/payers' && payersGate) await payersGate
      if (call === 'GET /api/payers' && payersFail) return json({ detail: 'boom' }, 500)
      if (call === 'GET /api/payers') return json(payers)
      if (pathname.startsWith('/api/payers/') && answerGate) await answerGate
      if (pathname === `/api/payers/${encodeURIComponent(failingAnswer ?? '')}`) return json({ detail: 'boom' }, 500)
      if (pathname.startsWith('/api/payers/')) return answerPayer(request.method, decodeURIComponent(pathname.slice('/api/payers/'.length)), bodies[call])
      if (call === 'GET /api/liabilities') return json(liabilities)
      if (call === 'GET /api/recurring') return json(recurring)
      if (call === 'POST /api/recurring' && markFails) return json({ detail: 'boom' }, 500)
      if (call === 'POST /api/recurring') {
        const { transaction_id, frequency, purpose } = JSON.parse(text) as { transaction_id: string; frequency: string; purpose: string }
        const { shown_name } = transactions.find((row) => row.id === transaction_id)!
        const mark: RecurringStream = { ...netflix, id: 'mark-1', shown_name, frequency, purpose: purpose || null, yours: true, predicted_next_date: '2026-12-30' }
        recurring = { ...recurring, streams: [...recurring.streams.filter((s) => s.id !== mark.id), mark] }
        return json({ id: mark.id }, 201)
      }
      if (request.method === 'DELETE' && pathname.startsWith('/api/recurring/')) {
        recurring = { ...recurring, hidden: recurring.hidden.filter((s) => pathname !== `/api/recurring/${s.id}`) }
        return json(null, 204)
      }
      if (request.method === 'PUT' && pathname.startsWith('/api/recurring/')) {
        const answered = [...recurring.streams, ...recurring.hidden].find((s) => pathname === `/api/recurring/${s.id}/answer`)
        const others = (streams: RecurringStream[]) => streams.filter((s) => s !== answered)
        if (answered) {
          const { recurring: yes, cancelled = false } = JSON.parse(text) as { recurring: boolean; cancelled?: boolean }
          recurring = yes
            ? { ...recurring, streams: [...others(recurring.streams), { ...answered, ask: false, cancelled: false }], hidden: others(recurring.hidden) }
            : { ...recurring, streams: others(recurring.streams), hidden: [...others(recurring.hidden), { ...answered, cancelled }] }
        }
        return json(null, 204)
      }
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
      if (call === 'POST /api/bank-links/bl-1/reconnect-token') {
        reconnected = true
        return json({ link_token: 'link-update-bl-1' })
      }
      if (call === 'POST /api/bank-links/sync') {
        if (syncGate) await syncGate
        // Signing in again through Link is what lets the next refresh reach the bank.
        if (reconnected) ledger = { ...ledger, bank_links: ledger.bank_links.map((b) => ({ ...b, needs_login: false })) }
        const notSynced = ledger.bank_links.filter((b) => b.needs_login || b.id === downBank)
        return json({
          accounts: 2,
          upserted: 0,
          removed: 0,
          not_synced: notSynced.map((b) => ({ bank_link_id: b.id, institution_name: b.institution_name, needs_login: b.needs_login })),
        })
      }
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
  transactionsAnswer = null
  transactionsGate = null
  pickFails = false
  similarAnswer = { rows: [] }
  similarGate = null
  categoryState = structuredClone(categoryList)
  rules = []
  liabilities = { liabilities: [] }
  recurring = nothingRecurs
  markFails = false
  dashboard = nothingYet
  cashFlow = { months: [] }
  spending = { month: thisMonth, total: '0.00', categories: [] }
  totals = nothingSpent
  summary = taxisSummary
  budget = structuredClone(decemberBudget)
  budgetFails = false
  budgetLoadFails = false
  calendar = { month: thisMonth, days: [] }
  history = { range: '1M', points: [{ date: localDay(), net_worth: '0.00', estimated: false }], change: '0.00', change_percent: null }
  me = { email: 'williammgyasii@gmail.com', bank_links_locked: false, coin: false }
  coinAnswer = { status: 200, lines: [] }
  coinGate = null
  coinHeld = null
  calls = []
  weekTotals = { weeks: [] }
  reconnected = false
  syncGate = null
  downBank = null
  bodies = {}
  payers = { suggestions: [], answers: [] }
  answerGate = null
  failingAnswer = null
  payersGate = null
  payersFail = false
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

  it('WHEN a bank has a logo THEN the accounts page shows it once, on the bank its accounts sit under', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')

    const bank = await screen.findByRole('region', { name: `Cash at ${checking.institution_name}` })
    expect(within(bank).getByRole('button', { name: /Plaid Checking ••0000/ })).toBeInTheDocument()
    expect(bank.querySelectorAll('img')).toHaveLength(1)
    expect(bank.querySelector('img')).toHaveAttribute('src', '/api/bank-links/bl-1/logo')
  })

  it('WHEN Plaid says when it last reached a bank THEN the account’s sheet says how long ago, with the time on hover', async () => {
    const checked = new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString()
    ledger = { bank_links: [{ ...platypus, plaid_checked_at: checked }], accounts: [checking] }
    fakeApi()
    openAt('/accounts')
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

    const freshness = await within(screen.getByRole('dialog')).findByText(/Plaid checked 3 h ago/)
    expect(freshness).toHaveAttribute('title', expect.stringContaining('Plaid last reached First Platypus Bank'))
  })

  it('WHEN he picks 1W inside an account’s sheet THEN the sheet measures over a week, and so does the page behind it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))
    const sheet = await screen.findByRole('dialog')

    await userEvent.click(within(sheet).getByRole('radio', { name: '1W' }))

    expect(within(sheet).getByRole('radio', { name: '1W' })).toHaveAttribute('aria-checked', 'true')
    expect(sheet).toHaveTextContent('in 1W')
    await userEvent.keyboard('{Escape}')
    expect(await screen.findByRole('radio', { name: '1W' })).toHaveAttribute('aria-checked', 'true')
  })

  it('WHEN Plaid has not said yet THEN the account’s sheet says nothing about it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

    await screen.findByRole('dialog')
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

    expect(within(await screen.findByRole('region', { name: 'Cash' })).getAllByText('$110.00').length).toBeGreaterThan(0)
    expect(within(screen.getByRole('region', { name: 'Credit cards' })).getAllByText('-$410.00').length).toBeGreaterThan(0)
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

  it('WHEN a bank needs him to sign in again THEN a notice names it, with a Reconnect button', async () => {
    ledger = { bank_links: [{ ...platypus, needs_login: true }], accounts: [checking] }
    fakeApi()
    renderApp()

    const reconnect = await screen.findByRole('region', { name: 'Banks to reconnect' })
    expect(reconnect).toHaveTextContent('First Platypus Bank needs you to sign in again')
    expect(within(reconnect).getByRole('button', { name: 'Reconnect First Platypus Bank' })).toBeInTheDocument()
  })

  it('WHEN he reconnects a bank THEN Link opens once for that bank, the banks refresh, and the notice goes', async () => {
    ledger = { bank_links: [{ ...platypus, needs_login: true }], accounts: [checking] }
    // The refresh after Link takes a while; the page redraws meanwhile, and Link must not open again.
    let answer = () => {}
    syncGate = new Promise((resolve) => (answer = resolve))
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Reconnect First Platypus Bank' }))
    await waitFor(() => expect(calls).toContain('POST /api/bank-links/sync'))
    answer()

    await waitFor(() => expect(screen.queryByRole('region', { name: 'Banks to reconnect' })).not.toBeInTheDocument())
    expect(plaid.opened).toEqual([{ token: 'link-update-bl-1', receivedRedirectUri: undefined }])
    expect(calls).toContain('POST /api/bank-links/sync')
    expect(calls).not.toContain('POST /api/bank-links')
    expect(localStorage.getItem('moneythread.reconnectToken')).toBeNull()
  })

  it('WHEN bank links are locked THEN the notice still names the bank but offers no Reconnect', async () => {
    me = { ...me, bank_links_locked: true }
    ledger = { bank_links: [{ ...platypus, needs_login: true }], accounts: [checking] }
    fakeApi()
    renderApp()

    const reconnect = await screen.findByRole('region', { name: 'Banks to reconnect' })
    await waitFor(() => expect(within(reconnect).queryByRole('button')).not.toBeInTheDocument())
  })

  it('WHEN Refresh finds a bank that needs a sign-in THEN it says which, and that the rest are up to date', async () => {
    ledger = { bank_links: [platypus, { ...platypus, id: 'bl-2', institution_name: 'Lafayette', needs_login: true }], accounts: [checking] }
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Lafayette needs you to sign in again. Everything else is up to date.')
  })

  it('WHEN Refresh can’t reach a bank for another reason THEN it says that bank will be tried again', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    downBank = 'bl-1'
    fakeApi()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    expect(await screen.findByRole('status')).toHaveTextContent('First Platypus Bank couldn’t be reached. Try again in a minute.')
  })

  it('WHEN a balance was asked of the bank live THEN the account’s sheet says as of when', async () => {
    ledger = { bank_links: [platypus], accounts: [{ ...checking, balance_as_of: '2026-12-03T06:04:00Z' }] }
    fakeApi()
    openAt('/accounts')
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

    expect(await within(screen.getByRole('dialog')).findByText(/as of Dec 3, 1:04 AM/)).toBeInTheDocument()
  })

  it('WHEN a balance is the one cached at the last sync THEN no time is claimed for it', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/accounts')
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

    await screen.findByRole('dialog')
    expect(screen.queryByText(/as of/)).not.toBeInTheDocument()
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

  it('WHEN Plaid has only just spotted Royal Farms THEN Recurring asks if it is recurring, and Yes keeps it and stops asking', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix, royalFarms], hidden: [], monthly_in: '0.00', monthly_out: '-188.82' }
    fakeApi()
    openAt('/recurring')

    const question = await screen.findByRole('region', { name: 'Is Royal Farms recurring?' })
    expect(question).toHaveTextContent('-$40.00 · Weekly · next Dec 13')
    expect(screen.queryByRole('region', { name: 'Is Netflix recurring?' })).not.toBeInTheDocument()
    await userEvent.click(within(question).getByRole('button', { name: 'Yes, it’s recurring' }))

    await waitFor(() => expect(bodies['PUT /api/recurring/rs-4/answer']).toEqual({ recurring: true }))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Is Royal Farms recurring?' })).not.toBeInTheDocument())
    expect(screen.queryByRole('button', { name: /^Hidden/ })).not.toBeInTheDocument()
  })

  it('WHEN he says Royal Farms is not recurring THEN it is sent as no and moves to the hidden list', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix, royalFarms], hidden: [], monthly_in: '0.00', monthly_out: '-188.82' }
    fakeApi()
    openAt('/recurring')

    const question = await screen.findByRole('region', { name: 'Is Royal Farms recurring?' })
    await userEvent.click(within(question).getByRole('button', { name: 'No' }))

    await waitFor(() => expect(bodies['PUT /api/recurring/rs-4/answer']).toEqual({ recurring: false }))
    await userEvent.click(await screen.findByRole('button', { name: 'Hidden (1)' }))
    expect(screen.getByRole('list', { name: 'Not recurring' })).toHaveTextContent('Royal Farms')
  })

  it('WHEN the month has recurring payments and a bill THEN the calendar shows each on its day, in its category’s colour', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [
        { date: `${thisMonth}-04`, spent: null, items: [{ kind: 'bill', name: 'Savor', amount: '-35.00', category_id: null, stream_id: null, state: null, transaction_id: null }] },
        { date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] },
      ],
    }
    fakeApi()
    openAt('/recurring')

    const month = await screen.findByRole('region', { name: 'Recurring calendar' })
    const fifteenth = await within(month).findByRole('button', { name: /^15 .*1 due/ })
    const chip = within(fifteenth).getByText('Netflix').closest('[data-chip]')
    expect(chip).toHaveStyle({ borderLeftColor: '#ea7a1a' })
    expect(within(month).getByRole('button', { name: /^4 / })).toHaveTextContent('Savor')
  })

  it('WHEN pay came in, is due later, or is late THEN each chip and day panel says paid, upcoming or not in yet', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [pay], hidden: [], monthly_in: '5416.67', monthly_out: '0.00' }
    const payOn = (day: string, state: 'paid' | 'upcoming' | 'late') => ({
      date: `${thisMonth}-${day}`,
      spent: null,
      items: [{ kind: 'recurring' as const, name: 'PAYROLL', amount: '2500.00', category_id: null, stream_id: 'rs-2', state, transaction_id: null }],
    })
    calendar = { month: thisMonth, days: [payOn('03', 'paid'), payOn('06', 'late'), payOn('17', 'upcoming')] }
    fakeApi()
    openAt('/recurring')

    const month = await screen.findByRole('region', { name: 'Recurring calendar' })
    const chipOn = async (day: number) => within(await within(month).findByRole('button', { name: new RegExp(`^${day} .*1 due`) })).getByText('PAYROLL').closest('[data-chip]')
    expect([(await chipOn(3))?.getAttribute('data-state'), (await chipOn(6))?.getAttribute('data-state'), (await chipOn(17))?.getAttribute('data-state')]).toEqual(['paid', 'late', 'upcoming'])
    for (const [day, word] of [[3, 'Paid'], [6, 'Not in yet'], [17, 'Upcoming']] as const) {
      await userEvent.click(await within(month).findByRole('button', { name: new RegExp(`^${day} .*1 due`) }))
      const panel = await screen.findByRole('region', { name: new RegExp(`^${day} `) })
      expect(within(panel).getByText(word)).toBeInTheDocument()
    }
    expect(await chipOn(3)).toHaveTextContent('✓ PAYROLL')
    expect(await chipOn(17)).not.toHaveTextContent('✓')
  })

  it('WHEN he clicks a day THEN each thing due is tagged income or expense, with its category, how often, and when it last and next comes', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix, { ...pay, predicted_next_date: `${thisMonth}-15` }], hidden: [], monthly_in: '5416.67', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [
        {
          date: `${thisMonth}-15`,
          spent: null,
          items: [
            { kind: 'recurring', name: 'PAYROLL', amount: '2500.00', category_id: null, stream_id: 'rs-2', state: 'upcoming', transaction_id: null },
            { kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null },
          ],
        },
      ],
    }
    fakeApi()
    openAt('/recurring')

    const month = await screen.findByRole('region', { name: 'Recurring calendar' })
    const fifteenth = await within(month).findByRole('button', { name: /^15 .*2 due/ })
    await userEvent.click(fifteenth)

    expect(fifteenth).toHaveAttribute('aria-pressed', 'true')
    const day = await screen.findByRole('region', { name: /^15 / })
    const [payRow, netflixRow] = within(within(day).getByRole('list', { name: 'Due' })).getAllByRole('listitem')
    expect(within(payRow).getByText('Income')).toBeInTheDocument()
    expect(payRow).toHaveTextContent('Every 2 weeks')
    expect(within(payRow).getByText('No category')).toBeInTheDocument()
    expect(within(netflixRow).getByText('Expense')).toBeInTheDocument()
    expect(within(netflixRow).getByText('Restaurants')).toHaveStyle({ backgroundColor: 'rgba(234, 122, 26, 0.15)' })
    expect(netflixRow).toHaveTextContent('Monthly · last Nov 15 · next Dec 15')
    expect(within(day).queryByText(/went through/i)).not.toBeInTheDocument()
    await userEvent.click(within(day).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('region', { name: /^15 / })).not.toBeInTheDocument()
  })

  it('WHEN Netflix never was recurring and he says so from its day THEN it is sent as no and moves to the hidden list', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))
    const day = await screen.findByRole('region', { name: /^15 / })
    await userEvent.click(within(day).getByRole('button', { name: 'More for Netflix' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Not recurring' }))

    await waitFor(() => expect(bodies['PUT /api/recurring/rs-1/answer']).toEqual({ recurring: false }))
    expect(await screen.findByRole('button', { name: 'Hidden (1)' })).toBeInTheDocument()
  })

  it('WHEN a payment came in and he views its transaction THEN its full details open on Recurring, and closing them leaves him there', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'paid', transaction_id: 't-1' }] }],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))
    await userEvent.click(within(await screen.findByRole('region', { name: /^15 / })).getByRole('button', { name: 'More for Netflix' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'View transaction' }))

    expect(await screen.findByRole('dialog', { name: /Uber/ })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/recurring')

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog', { name: /Uber/ })).not.toBeInTheDocument())
    expect(screen.getByRole('region', { name: 'Recurring calendar' })).toBeInTheDocument()
  })

  it('WHEN a payment is still to come THEN its ⋯ has no View transaction, only Related transactions', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))
    await userEvent.click(within(await screen.findByRole('region', { name: /^15 / })).getByRole('button', { name: 'More for Netflix' }))

    expect(await screen.findByRole('menuitem', { name: 'Related transactions' })).toBeInTheDocument()
    expect(screen.queryByRole('menuitem', { name: 'View transaction' })).not.toBeInTheDocument()
  })

  it('WHEN he cancelled Netflix and says so from its day THEN it is sent as cancelled and the hidden list marks it Cancelled', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))
    await userEvent.click(within(await screen.findByRole('region', { name: /^15 / })).getByRole('button', { name: 'More for Netflix' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Cancelled' }))

    await waitFor(() => expect(bodies['PUT /api/recurring/rs-1/answer']).toEqual({ recurring: false, cancelled: true }))
    await userEvent.click(await screen.findByRole('button', { name: 'Hidden (1)' }))
    const [row] = within(screen.getByRole('list', { name: 'Not recurring' })).getAllByRole('listitem')
    expect(within(row).getByText('Cancelled')).toBeInTheDocument()
  })

  it('WHEN he opens a stream’s related transactions THEN a sheet lists the payments Plaid counted in it, each with its account', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: 'c-restaurants', stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] }],
    }
    transactionsAnswer = { transactions: [{ ...uber, merchant_name: 'Netflix', shown_name: 'Netflix', amount: '-15.49' }], total: 1, next_cursor: null }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))
    await userEvent.click(within(await screen.findByRole('region', { name: /^15 / })).getByRole('button', { name: 'More for Netflix' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Related transactions' }))

    const sheet = await screen.findByRole('dialog', { name: 'Netflix' })
    await waitFor(() => expect(calls.some((c) => c.startsWith('GET /api/transactions') && c.includes('stream=rs-1'))).toBe(true))
    const table = await within(sheet).findByRole('table', { name: 'Payments for Netflix' })
    expect(table).toHaveTextContent('Plaid Checking ••0000')
    expect(table).toHaveTextContent('-$15.49')
  })

  it('WHEN he shows a hidden stream again THEN it is sent as recurring and the hidden list empties', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [], hidden: [netflix], monthly_in: '0.00', monthly_out: '0.00' }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await screen.findByRole('button', { name: 'Hidden (1)' }))
    const hidden = screen.getByRole('list', { name: 'Not recurring' })
    expect(hidden).toHaveTextContent('Netflix')
    await userEvent.click(within(hidden).getByRole('button', { name: 'Show Netflix again' }))

    await waitFor(() => expect(bodies['PUT /api/recurring/rs-1/answer']).toEqual({ recurring: true }))
    await waitFor(() => expect(screen.queryByRole('button', { name: /^Hidden/ })).not.toBeInTheDocument())
  })

  it('WHEN the API names a stream differently from what the bank sent THEN Recurring asks about it by the API’s name', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [{ ...royalFarms, merchant_name: null, description: 'ROYAL FARMS #112 DES:POS', shown_name: 'Royal Farms' }], hidden: [], monthly_in: '0.00', monthly_out: '-173.33' }
    fakeApi()
    openAt('/recurring')

    expect(await screen.findByRole('region', { name: 'Is Royal Farms recurring?' })).toBeInTheDocument()
  })

  it('WHEN Recurring opens THEN today is picked and its day is shown', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/recurring')

    const month = await screen.findByRole('region', { name: 'Recurring calendar' })
    const today = Number(localDay().slice(8))
    expect(await within(month).findByRole('button', { name: new RegExp(`^${today} `) })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('region', { name: new RegExp(`^${today} `) })).toBeInTheDocument()
  })

  it('WHEN he has moved to another month and presses Today THEN this month comes back with today picked', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/recurring')
    const month = await screen.findByRole('region', { name: 'Recurring calendar' })

    await userEvent.click(within(month).getByRole('button', { name: 'Next month' }))
    expect(within(month).queryByRole('button', { pressed: true })).not.toBeInTheDocument()
    await userEvent.click(within(month).getByRole('button', { name: 'Today' }))

    const today = Number(localDay().slice(8))
    expect(await within(month).findByRole('button', { name: new RegExp(`^${today} `), pressed: true })).toBeInTheDocument()
  })

  it('WHEN money comes in on a calendar day THEN its chip is marked as income', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    recurring = { streams: [pay], hidden: [], monthly_in: '5416.67', monthly_out: '0.00' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-10`, spent: null, items: [{ kind: 'recurring', name: 'PAYROLL', amount: '2500.00', category_id: null, stream_id: 'rs-2', state: 'upcoming', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/recurring')

    const tenth = await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^10 .*1 due/ })
    expect(within(tenth).getByText('PAYROLL').closest('[data-chip]')).toHaveAttribute('data-income')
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
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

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
    await userEvent.click(await screen.findByRole('button', { name: /Plaid Checking ••0000/ }))

    await userEvent.click(await screen.findByRole('button', { name: 'Unlink First Platypus Bank' }))

    expect(calls).not.toContain('DELETE /api/bank-links/bl-1')
    expect(screen.getAllByText('Plaid Checking ••0000').length).toBeGreaterThan(0)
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

const PAGES = ['Home', 'Accounts', 'Transactions', 'Categories', 'Budget', 'Recurring', 'Bills']
const GREETING = /^Good (morning|afternoon|evening)$/

function openAt(path: string) {
  window.history.replaceState(null, '', path)
  return renderApp()
}

function sidebar() {
  return screen.getByRole('navigation', { name: 'Main' })
}

describe('App shell', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    liabilities = { liabilities: [cardBill] }
    recurring = { streams: [netflix], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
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
    ['/recurring', 'Recurring', 'Click a day for details'],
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
    recurring = { streams: [pay, netflix], hidden: [], monthly_in: '5416.67', monthly_out: '-15.49' }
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

  it('WHEN money was spent this month THEN Spending shows the total and each of his categories, then everything else', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Spending')
    expect(await within(tile).findByText('$32.00')).toBeInTheDocument()
    const categories = within(within(tile).getByRole('list', { name: 'Spending by category' })).getAllByRole('listitem')
    await waitFor(() =>
      expect(categories.map((item) => item.textContent)).toEqual(['Restaurants$20.00', 'Taxis and ride shares$9.00', 'Everything else$3.00']),
    )
  })

  it('WHEN Spending lists a category THEN its dot has the colour he gave it', async () => {
    fakeApi()
    openAt('/')

    const tile = await region('Spending')
    const [restaurants, taxis] = within(await within(tile).findByRole('list', { name: 'Spending by category' })).getAllByRole('listitem')
    await waitFor(() => expect(restaurants.querySelector('[aria-hidden]')).toHaveStyle({ background: '#ea7a1a' }))
    expect(taxis.querySelector('[aria-hidden]')).toHaveStyle({ background: '#7c6cf0' })
  })

  it('WHEN By category is clicked on Spending THEN Categories opens on this month', async () => {
    fakeApi()
    openAt('/')

    await userEvent.click(within(await region('Spending')).getByRole('link', { name: 'By category' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Categories' })).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain(`GET /api/categories/totals?month=${thisMonth}`))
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

  it('WHEN a recurring payment already came in THEN Home’s day says Paid', async () => {
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-03`, spent: null, items: [{ kind: 'recurring', name: 'PAYROLL', amount: '2500.00', category_id: null, stream_id: 'rs-2', state: 'paid', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/')

    const tile = await region('Calendar')
    await userEvent.click(await within(tile).findByRole('button', { name: /^3 .*1 due/ }))

    expect(within(within(tile).getByRole('list', { name: /^Due / })).getByText('Paid')).toBeInTheDocument()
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
    const many = Array.from({ length: 7 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}`, shown_name: `Shop ${i}` }))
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

  it('WHEN he adds a note from a row’s ⋯ THEN it is saved and shows under the name, and the row doesn’t open', async () => {
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    await userEvent.click(within(bodyRows()[0]).getByRole('button', { name: 'More for Uber' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Add note' }))
    await userEvent.type(await screen.findByRole('textbox', { name: 'Note' }), 'Paid for Makena on camp')
    await userEvent.click(screen.getByRole('button', { name: 'Save note' }))

    await waitFor(() => expect(bodies['PUT /api/transactions/t-1/note']).toEqual({ note: 'Paid for Makena on camp' }))
    await waitFor(() => expect(bodyRows()[0]).toHaveTextContent('Paid for Makena on camp'))
    expect(screen.queryByRole('dialog', { name: /Uber 063015/ })).not.toBeInTheDocument()
  })

  async function openMenuFor(name: string) {
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    await userEvent.click(within(bodyRows()[0]).getByRole('button', { name: `More for ${name}` }))
    // Greyed out until the recurring list is in.
    await waitFor(() => expect(screen.getByRole('menuitem', { name: /^(Make|Stop) recurring$/ })).not.toHaveAttribute('aria-disabled', 'true'))
  }

  it('WHEN he makes Uber recurring from its ⋯ THEN Monthly and what it is for are saved, and it says when the next is due', async () => {
    transactions = [{ ...uber, note: 'Rides to work' }, ...transactions.slice(1)]
    fakeApi()
    openAt('/transactions')

    await openMenuFor('Uber')
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Make recurring' }))
    expect(await screen.findByRole('combobox', { name: 'How often' })).toHaveValue('MONTHLY')
    const purpose = screen.getByRole('textbox', { name: 'What’s it for?' })
    expect(purpose).toHaveValue('Rides to work')
    await userEvent.clear(purpose)
    await userEvent.type(purpose, 'For my sister')
    await userEvent.click(screen.getByRole('button', { name: 'Make recurring' }))

    await waitFor(() =>
      expect(bodies['POST /api/recurring']).toEqual({ transaction_id: 't-1', frequency: 'MONTHLY', purpose: 'For my sister' }),
    )
    expect(await screen.findByText('Uber is on Recurring. Next one: Dec 30.')).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: /Uber 063015/ })).not.toBeInTheDocument()
  })

  it('WHEN saving it fails THEN what he typed stays and it says so', async () => {
    markFails = true
    fakeApi()
    openAt('/transactions')

    await openMenuFor('Uber')
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Make recurring' }))
    await userEvent.type(await screen.findByRole('textbox', { name: 'What’s it for?' }), 'Rides')
    await userEvent.click(screen.getByRole('button', { name: 'Make recurring' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Couldn’t save it. Try again.')
    expect(screen.getByRole('textbox', { name: 'What’s it for?' })).toHaveValue('Rides')
  })

  it('WHEN Plaid already has the name on Recurring THEN its ⋯ offers Stop recurring, not Make recurring', async () => {
    recurring = { streams: [{ ...netflix, shown_name: 'Uber' }], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    fakeApi()
    openAt('/transactions')

    await openMenuFor('Uber')
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Stop recurring' }))

    expect(screen.queryByRole('menuitem', { name: 'Edit recurring' })).not.toBeInTheDocument()
    await waitFor(() => expect(bodies['PUT /api/recurring/rs-1/answer']).toEqual({ recurring: false }))
  })

  it('WHEN he marked it himself THEN Edit recurring opens with what he chose', async () => {
    recurring = {
      streams: [{ ...netflix, id: 'mark-1', shown_name: 'Uber', frequency: 'WEEKLY', yours: true, purpose: 'Rides' }],
      hidden: [], monthly_in: '0.00', monthly_out: '-15.49',
    }
    fakeApi()
    openAt('/transactions')

    await openMenuFor('Uber')
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Edit recurring' }))

    expect(await screen.findByRole('combobox', { name: 'How often' })).toHaveValue('WEEKLY')
    expect(screen.getByRole('textbox', { name: 'What’s it for?' })).toHaveValue('Rides')
    expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument()
  })

  it('WHEN money comes in under a recurring payment’s name THEN that row isn’t taken for it', async () => {
    recurring = { streams: [{ ...netflix, shown_name: 'Uber', direction: 'inflow' }], hidden: [], monthly_in: '15.49', monthly_out: '0.00' }
    fakeApi()
    openAt('/transactions')

    await openMenuFor('Uber')

    expect(await screen.findByRole('menuitem', { name: 'Make recurring' })).toBeInTheDocument()
  })

  it('WHEN his own mark is hidden THEN Remove forgets it, and Plaid’s has no Remove', async () => {
    recurring = {
      streams: [], monthly_in: '0.00', monthly_out: '0.00',
      hidden: [{ ...netflix, id: 'mark-1', shown_name: 'Learnhub', yours: true }, royalFarms],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await screen.findByRole('button', { name: 'Hidden (2)' }))
    expect(screen.queryByRole('button', { name: 'Remove Royal Farms' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Remove Learnhub' }))

    expect(await screen.findByRole('button', { name: 'Hidden (1)' })).toBeInTheDocument()
    expect(screen.queryByText('Learnhub')).not.toBeInTheDocument()
  })

  it('WHEN a recurring payment says what it is for THEN its day shows it', async () => {
    recurring = { streams: [{ ...netflix, yours: true, purpose: 'For my sister' }], hidden: [], monthly_in: '0.00', monthly_out: '-15.49' }
    calendar = {
      month: thisMonth,
      days: [{ date: `${thisMonth}-15`, spent: null, items: [{ kind: 'recurring', name: 'Netflix', amount: '-15.49', category_id: null, stream_id: 'rs-1', state: 'upcoming', transaction_id: null }] }],
    }
    fakeApi()
    openAt('/recurring')

    await userEvent.click(await within(await screen.findByRole('region', { name: 'Recurring calendar' })).findByRole('button', { name: /^15 .*1 due/ }))

    expect(within(await screen.findByRole('region', { name: /^15 / })).getByText('For my sister')).toBeInTheDocument()
  })

  it('WHEN a row has a note THEN its ⋯ opens it to edit, Remove note clears it, and the details show it', async () => {
    transactions = [{ ...uber, note: 'Sent money to mommy' }, ...transactions.slice(1)]
    details = [{ ...uberDetail, note: 'Sent money to mommy' }]
    fakeApi()
    openAt('/transactions?t=t-1')

    expect(within(await screen.findByRole('dialog', { name: /Uber/ })).getByText('Sent money to mommy')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await userEvent.click(within(bodyRows()[0]).getByRole('button', { name: 'More for Uber' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Edit note' }))
    expect(await screen.findByRole('textbox', { name: 'Note' })).toHaveValue('Sent money to mommy')
    await userEvent.click(screen.getByRole('button', { name: 'Remove note' }))

    await waitFor(() => expect(bodies['PUT /api/transactions/t-1/note']).toEqual({ note: '' }))
    await waitFor(() => expect(bodyRows()[0]).not.toHaveTextContent('Sent money to mommy'))
  })

  it('WHEN he deletes a row from its ⋯ THEN it leaves the list, and Undo brings it back', async () => {
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    await userEvent.click(within(bodyRows()[0]).getByRole('button', { name: 'More for Uber' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Delete' }))

    await waitFor(() => expect(bodies['PUT /api/transactions/t-1/deleted']).toEqual({ deleted: true }))
    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    expect(bodyRows()[0]).not.toHaveTextContent('Uber')
    expect(screen.getByRole('status')).toHaveTextContent('Deleted Uber. It’s left out of your totals.')
    expect(screen.queryByRole('dialog', { name: /Uber 063015/ })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Undo' }))

    await waitFor(() => expect(bodies['PUT /api/transactions/t-1/deleted']).toEqual({ deleted: false }))
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
  })

  it('WHEN he opens Deleted THEN only deleted rows show, and Restore takes one back out of it', async () => {
    transactions = [{ ...uber, deleted: true }, ...transactions.slice(1)]
    details = [{ ...uberDetail, deleted: true }]
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    await userEvent.click(screen.getByRole('button', { name: 'Deleted' }))

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&deleted=true&page_size=50'))
    await waitFor(() => expect(bodyRows()[0]).toHaveTextContent('Uber'))
    expect(screen.getByRole('button', { name: /Deleted only/ })).toBeInTheDocument()
    await userEvent.click(within(bodyRows()[0]).getByRole('button', { name: 'More for Uber' }))
    expect(screen.queryByRole('menuitem', { name: 'Delete' })).not.toBeInTheDocument()
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Restore' }))

    await waitFor(() => expect(bodies['PUT /api/transactions/t-1/deleted']).toEqual({ deleted: false }))
    expect(await screen.findByText('No transactions match these filters.')).toBeInTheDocument()
  })

  it('WHEN a deleted row’s details open THEN they say it is deleted and left out of the totals', async () => {
    transactions = [{ ...uber, deleted: true }, ...transactions.slice(1)]
    details = [{ ...uberDetail, deleted: true }]
    fakeApi()
    openAt('/transactions?t=t-1')

    const sheet = await screen.findByRole('dialog', { name: /Uber/ })
    expect(await within(sheet).findByText('Deleted')).toBeInTheDocument()
    expect(within(sheet).getByText('Left out of your totals. Restore it from the ⋯ in Deleted.')).toBeInTheDocument()
  })

  it('WHEN it opens THEN it asks for the newest first and shows each date, description, account and amount, and how many there are', async () => {
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&page_size=50')
    expect(screen.getByText('2 transactions')).toBeInTheDocument()
    expect(bodyRows()[0]).toHaveTextContent('Nov 30, 2026')
    expect(bodyRows()[0]).toHaveTextContent('Uber')
    expect(bodyRows()[0]).toHaveTextContent('Taxis and ride shares')
    expect(bodyRows()[0]).toHaveTextContent('Plaid Checking ••0000')
    expect(bodyRows()[0]).toHaveTextContent('-$5.40')
    expect(bodyRows()[1]).toHaveTextContent('Payroll')
    expect(bodyRows()[1]).toHaveTextContent('+$2,500.00')
    expect(header('Date')).toHaveAttribute('aria-sort', 'descending')
  })

  it('WHEN the API names a row differently from what the bank sent THEN the table shows the API’s name', async () => {
    transactions = [{ ...payroll, name: 'NORTH HARBOR HEA DES:PAYROLL ID:XXXXX12', merchant_name: null, shown_name: 'North Harbor Health' }]
    fakeApi()
    openAt('/transactions')

    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    expect(bodyRows()[0]).toHaveTextContent('North Harbor Health')
    expect(bodyRows()[0]).not.toHaveTextContent('DES:PAYROLL')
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

    expect(cell(bodyRows()[0], 'Category')).toHaveTextContent('Taxis and ride shares')
    expect(cell(bodyRows()[1], 'Category')).toHaveTextContent('Paycheck')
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
    transactions = [{ ...uber, merchant_name: null, name: long, shown_name: long }]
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

  describe('Similar, under the letter matches', () => {
    const similarRows = () => {
      const [, ...rows] = within(screen.getByRole('table', { name: 'Similar' })).getAllByRole('row')
      return rows
    }

    it('WHEN you search "rides" THEN it asks for similar rows with the same view and shows them under a Similar heading', async () => {
      similarAnswer = { rows: [uber] }
      fakeApi()
      openAt('/transactions?q=rides&account=a-1')

      expect(await screen.findByRole('heading', { name: 'Similar' })).toBeInTheDocument()
      expect(calls).toContain('GET /api/transactions/similar?sort=date&dir=desc&q=rides&account=a-1')
      expect(similarRows()).toHaveLength(1)
      expect(within(similarRows()[0]).getByText('Uber')).toBeInTheDocument()
    })

    it('WHEN there is no search, or it is under 3 letters THEN Similar is not asked for', async () => {
      fakeApi()
      openAt('/transactions?q=ub')
      await screen.findByRole('table', { name: 'Transactions' })

      expect(calls.filter((c) => c.includes('/similar'))).toEqual([])
      expect(screen.queryByRole('heading', { name: 'Similar' })).not.toBeInTheDocument()
    })

    it('WHEN Similar is still looking THEN it says so under the table', async () => {
      let letGo = () => {}
      similarGate = new Promise((resolve) => (letGo = resolve))
      similarAnswer = { rows: [uber] }
      fakeApi()
      openAt('/transactions?q=rides')

      expect(await screen.findByText('Looking for similar…')).toBeInTheDocument()
      letGo()
      expect(await screen.findByRole('heading', { name: 'Similar' })).toBeInTheDocument()
      expect(screen.queryByText('Looking for similar…')).not.toBeInTheDocument()
    })

    it('WHEN Similar finds nothing THEN there is no Similar heading', async () => {
      fakeApi()
      openAt('/transactions?q=uber')
      await waitFor(() => expect(calls.some((c) => c.includes('/similar'))).toBe(true))

      await waitFor(() => expect(screen.queryByText('Looking for similar…')).not.toBeInTheDocument())
      expect(screen.queryByRole('heading', { name: 'Similar' })).not.toBeInTheDocument()
    })

    it('WHEN Similar fails THEN the letter matches still show and nothing is said about Similar', async () => {
      similarAnswer = null
      fakeApi()
      openAt('/transactions?q=uber')
      await waitFor(() => expect(calls.some((c) => c.includes('/similar'))).toBe(true))

      await waitFor(() => expect(screen.queryByText('Looking for similar…')).not.toBeInTheDocument())
      expect(screen.getByRole('table', { name: 'Transactions' })).toBeInTheDocument()
      expect(screen.queryByRole('heading', { name: 'Similar' })).not.toBeInTheDocument()
      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    })

    it('WHEN you click a similar row THEN its sheet opens', async () => {
      similarAnswer = { rows: [uber] }
      fakeApi()
      openAt('/transactions?q=rides')
      await screen.findByRole('heading', { name: 'Similar' })

      await userEvent.click(similarRows()[0])

      expect(await screen.findByRole('dialog', { name: 'Uber' })).toBeInTheDocument()
    })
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
    transactions = Array.from({ length: 60 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}`, shown_name: `Shop ${i}` }))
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
    transactions = Array.from({ length: 60 }, (_, i) => ({ ...uber, id: `t-${i}`, merchant_name: `Shop ${i}`, shown_name: `Shop ${i}` }))
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(50))

    await userEvent.click(screen.getByRole('button', { name: 'Show more' }))

    await waitFor(() => expect(bodyRows()).toHaveLength(60))
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
  })

  async function pick(menu: string, option: RegExp | string) {
    await userEvent.click(screen.getByRole('button', { name: menu }))
    await userEvent.click(await screen.findByRole('menuitemcheckbox', { name: option }))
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
    expect(await screen.findByRole('menuitemcheckbox', { name: /Restaurants/ })).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('menuitemcheckbox', { name: /Restaurants/ }))
    await userEvent.click(screen.getByRole('menuitemcheckbox', { name: /Taxis and ride shares/ }))

    await waitFor(() =>
      expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&category=c-restaurants&category=c-taxis&page_size=50'),
    )
  })

  it('WHEN the Category menu opens THEN it lists his categories under their type, used ones only', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(screen.getByRole('button', { name: 'Category' }))

    const menu = await screen.findByRole('menu')
    const expenses = within(menu).getByRole('group', { name: 'Expenses' })
    expect(within(expenses).getByRole('menuitemcheckbox', { name: /Restaurants/ })).toBeInTheDocument()
    expect(within(expenses).getByRole('menuitemcheckbox', { name: /Taxis and ride shares/ })).toBeInTheDocument()
    expect(screen.queryByRole('menuitemcheckbox', { name: /Coffee/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Income' })).not.toBeInTheDocument()
  })

  it('WHEN you choose settled only and hide moves between your accounts THEN both are asked for', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    await userEvent.click(screen.getByRole('button', { name: 'Type' }))
    await userEvent.click(await screen.findByRole('menuitemradio', { name: 'Settled' }))
    await userEvent.click(screen.getByRole('menuitemcheckbox', { name: 'Hide moves between my accounts' }))

    await waitFor(() => expect(calls).toContain('GET /api/transactions?sort=date&dir=desc&pending=false&transfers=hide&page_size=50'))
    expect(screen.queryByRole('menuitemradio', { name: 'Money out' })).not.toBeInTheDocument()
    expect(screen.getByRole('menuitemcheckbox', { name: 'Hide moves between my accounts' })).toHaveAttribute('aria-checked', 'true')
  })

  it.each([
    ['Income', 'direction=in&transfers=hide', '?direction=in&transfers=hide'],
    ['Expenses', 'direction=out&transfers=hide', '?direction=out&transfers=hide'],
  ])('WHEN he picks the %s tab THEN only that money is asked for, less moves between his own accounts', async (tab, asked, address) => {
    fakeApi()
    openAt('/transactions')
    const tabs = await screen.findByRole('tablist', { name: 'Income and expenses' })
    expect(within(tabs).getByRole('tab', { name: 'All' })).toHaveAttribute('aria-selected', 'true')

    await userEvent.click(within(tabs).getByRole('tab', { name: tab }))

    await waitFor(() => expect(calls).toContain(`GET /api/transactions?sort=date&dir=desc&${asked}&page_size=50`))
    expect(window.location.search).toBe(address)
    expect(within(tabs).getByRole('tab', { name: tab })).toHaveAttribute('aria-selected', 'true')
  })

  it('WHEN he goes back to the All tab THEN money both ways shows again, transfers included', async () => {
    fakeApi()
    openAt('/transactions?direction=in&transfers=hide&q=tea')

    await userEvent.click(within(await screen.findByRole('tablist', { name: 'Income and expenses' })).getByRole('tab', { name: 'All' }))

    await waitFor(() => expect(window.location.search).toBe('?q=tea'))
  })

  it('WHEN you tag last month THEN it asks for that month, and the address keeps it', async () => {
    fakeApi()
    openAt('/transactions')
    await waitFor(() => expect(bodyRows()).toHaveLength(2))

    const tags = screen.getByRole('group', { name: 'Months' })
    expect(within(tags).getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(within(tags).getByRole('button', { name: monthTag(lastMonth, localDay()) }))

    await waitFor(() => expect(calls).toContain(`GET /api/transactions?sort=date&dir=desc&month=${lastMonth}&page_size=50`))
    expect(window.location.search).toBe(`?month=${lastMonth}`)
    expect(within(tags).getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.queryByRole('button', { name: 'Dates' })).not.toBeInTheDocument()
    await waitFor(() => expect(calls).toContain(`GET /api/transactions/facets?month=${lastMonth}`))
  })

  it('WHEN you open an address with filters THEN the page asks for them, a chip shows each, and its months are tagged', async () => {
    fakeApi()
    openAt(`/transactions?category=c-restaurants&direction=in&month=${thisMonth}&month=${lastMonth}`)

    await waitFor(() =>
      expect(calls).toContain(
        `GET /api/transactions?sort=date&dir=desc&category=c-restaurants&direction=in&month=${thisMonth}&month=${lastMonth}&page_size=50`,
      ),
    )
    expect(await chips().findByText('Restaurants')).toBeInTheDocument()
    expect(chips().queryByText('Money in')).not.toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Income' })).toHaveAttribute('aria-selected', 'true')
    const tags = screen.getByRole('group', { name: 'Months' })
    expect(within(tags).getByRole('button', { name: monthTag(thisMonth, localDay()) })).toHaveAttribute('aria-pressed', 'true')
    expect(within(tags).getByRole('button', { name: monthTag(lastMonth, localDay()) })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN only months are tagged and Clear all is clicked THEN every month shows again', async () => {
    fakeApi()
    openAt(`/transactions?month=${lastMonth}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Clear all' }))

    await waitFor(() => expect(window.location.search).toBe(''))
    expect(screen.getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN you remove a chip THEN that filter goes and the others stay', async () => {
    fakeApi()
    openAt('/transactions?category=c-restaurants&pending=true')
    await screen.findByRole('list', { name: 'Active filters' })

    await userEvent.click(chips().getByRole('button', { name: 'Remove Pending' }))

    await waitFor(() => expect(window.location.search).toBe('?category=c-restaurants'))
  })

  it('WHEN nothing matches the filters THEN it says so, and Clear filters shows everything again', async () => {
    transactions = []
    fakeApi()
    openAt(`/transactions?direction=in&month=${lastMonth}&q=tea`)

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

describe('New for 24 hours, and the bank\'s time', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  function rowOf(name: string) {
    return screen.getByRole('button', { name }).closest('tr')!
  }

  const hoursAgo = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()

  it('WHEN a row was first stored under 24 hours ago THEN only it is tagged New', async () => {
    transactions = [{ ...uber, first_seen_at: hoursAgo(2) }, { ...payroll, first_seen_at: hoursAgo(25) }]
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('button', { name: 'Uber' })
    expect(within(rowOf('Uber')).getByText('New')).toBeInTheDocument()
    expect(within(rowOf('Payroll')).queryByText('New')).not.toBeInTheDocument()
  })

  it('WHEN Transactions opens THEN no visit is read or recorded', async () => {
    transactions = [{ ...uber, first_seen_at: hoursAgo(2) }]
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('button', { name: 'Uber' })
    expect(calls.filter((c) => c.includes('/api/transactions/seen'))).toEqual([])
  })

  it('WHEN the bank gave a time THEN the row shows it under the date; otherwise just the date', async () => {
    transactions = [{ ...uber, time: '2026-11-30T14:12:00+00:00' }, payroll]
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('button', { name: 'Uber' })
    expect(within(rowOf('Uber')).getByText('9:12 AM')).toBeInTheDocument()
    expect(within(rowOf('Payroll')).queryByText(/AM|PM/)).not.toBeInTheDocument()
  })
})

describe('Columns', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  const table = () => screen.findByRole('table', { name: 'Transactions' })

  it('WHEN a column is turned off THEN it is hidden, and still hidden after the page opens again', async () => {
    fakeApi()
    const first = openAt('/transactions')
    expect(within(await table()).getByRole('columnheader', { name: 'Account' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Columns' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Account' }))

    expect(within(await table()).queryByRole('columnheader', { name: 'Account' })).not.toBeInTheDocument()
    first.unmount()
    openAt('/transactions')
    expect(within(await table()).queryByRole('columnheader', { name: 'Account' })).not.toBeInTheDocument()
    expect(within(await table()).getByRole('columnheader', { name: 'Amount' })).toBeInTheDocument()
  })

  it('WHEN Paid on is turned on THEN each row shows the day it was paid, or nothing when the bank gave none', async () => {
    fakeApi()
    openAt('/transactions')
    expect(within(await table()).queryByRole('columnheader', { name: 'Paid on' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Columns' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Paid on' }))

    const uberRow = screen.getByRole('button', { name: 'Uber' }).closest('tr')!
    expect(within(await table()).getByRole('columnheader', { name: 'Paid on' })).toBeInTheDocument()
    expect(within(uberRow).getByText('Nov 29, 2026')).toBeInTheDocument()
  })
})

describe('Picking a category in the table', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  async function categoryButton(name: string) {
    const table = await screen.findByRole('table', { name: 'Transactions' })
    const row = (await within(table).findByRole('button', { name })).closest('tr')!
    return within(row).getByRole('button', { name: /^Category:/ })
  }

  it('WHEN the category is clicked THEN a flat picker opens in place, the row stays closed, and typing narrows it', async () => {
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await categoryButton('Uber'))

    const picker = await screen.findByRole('listbox', { name: 'Categories' })
    expect(picker.closest('[data-slot="popover-content"]')).toHaveClass('shadow-none', 'rounded-2xl')
    expect(screen.queryByRole('dialog', { name: 'Uber' })).not.toBeInTheDocument()
    expect(within(picker).getByRole('option', { name: /Taxis and ride shares/ })).toHaveAttribute('aria-selected', 'true')
    await userEvent.type(screen.getByRole('combobox', { name: 'Find a category' }), 'rest')
    expect(within(picker).getAllByRole('option').map((option) => option.textContent)).toEqual(['Restaurants'])
  })

  it('WHEN a category is picked THEN the row shows it at once and the pick is saved', async () => {
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await categoryButton('Uber'))
    await userEvent.click(within(await screen.findByRole('listbox', { name: 'Categories' })).getByRole('option', { name: /Restaurants/ }))

    expect(await categoryButton('Uber')).toHaveTextContent('Restaurants')
    await waitFor(() => expect(bodies['PATCH /api/transactions/t-1']).toEqual({ category_id: 'c-restaurants' }))
    expect(screen.queryByRole('listbox', { name: 'Categories' })).not.toBeInTheDocument()
  })

  it('WHEN the keys are used THEN arrows move, Enter picks, and Escape closes without a change', async () => {
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await categoryButton('Uber'))
    await screen.findByRole('listbox', { name: 'Categories' })
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('listbox', { name: 'Categories' })).not.toBeInTheDocument()
    expect(calls.filter((call) => call.startsWith('PATCH'))).toEqual([])

    await userEvent.click(await categoryButton('Uber'))
    await userEvent.type(await screen.findByRole('combobox', { name: 'Find a category' }), 'sa')
    await userEvent.keyboard('{ArrowDown}{Enter}')
    await waitFor(() => expect(bodies['PATCH /api/transactions/t-1']).toEqual({ category_id: 'c-savings' }))
  })

  it('WHEN the save fails THEN the row goes back to what it was and it says so', async () => {
    pickFails = true
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await categoryButton('Uber'))
    await userEvent.click(within(await screen.findByRole('listbox', { name: 'Categories' })).getByRole('option', { name: /Restaurants/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't save the category for Uber. It's back to Taxis and ride shares.")
    expect(await categoryButton('Uber')).toHaveTextContent('Taxis and ride shares')
  })

  it('WHEN the sheet is open THEN its category can be picked there too', async () => {
    fakeApi()
    openAt('/transactions?t=t-1')

    const sheet = await screen.findByRole('dialog', { name: 'Uber' })
    await userEvent.click(within(sheet).getByRole('button', { name: 'Category: Taxis and ride shares' }))
    await userEvent.click(within(await screen.findByRole('listbox', { name: 'Categories' })).getByRole('option', { name: /Restaurants/ }))

    await waitFor(() => expect(bodies['PATCH /api/transactions/t-1']).toEqual({ category_id: 'c-restaurants' }))
    expect(screen.getByRole('dialog', { name: 'Uber' })).toBeInTheDocument()
  })

  it('WHEN he picked a row himself THEN the picker offers to hand it back to his rules', async () => {
    transactions = [{ ...uber, category: filed('c-restaurants'), category_set_by: 'you' }, payroll]
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await categoryButton('Uber'))
    await userEvent.click(await screen.findByRole('button', { name: 'Let my rules decide' }))

    await waitFor(() => expect(bodies['PATCH /api/transactions/t-1']).toEqual({ category_id: null }))
    // Only the server knows which category his rules give it, so the row changes once the answer is back.
    await waitFor(async () => expect(await categoryButton('Uber')).toHaveTextContent('Taxis and ride shares'))
  })

  it('WHEN he hands it back while similar rows are still being looked for THEN the row changes without waiting for them', async () => {
    let letGo = () => {}
    similarGate = new Promise((resolve) => (letGo = resolve))
    transactions = [{ ...uber, category: filed('c-restaurants'), category_set_by: 'you' }, payroll]
    fakeApi()
    openAt('/transactions?q=uber')

    expect(await screen.findByText('Looking for similar…')).toBeInTheDocument()
    await userEvent.click(await categoryButton('Uber'))
    await userEvent.click(await screen.findByRole('button', { name: 'Let my rules decide' }))

    await waitFor(async () => expect(await categoryButton('Uber')).toHaveTextContent('Taxis and ride shares'))
    expect(screen.getByText('Looking for similar…')).toBeInTheDocument()
    letGo()
  })
})

describe('Category badges', () => {
  it('WHEN a row has a category THEN it shows as a badge with its icon in its colour', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/transactions')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    const labels = await within(table).findAllByText('Taxis and ride shares')
    const badge = labels.map((label) => label.closest('[data-slot="badge"]')).find(Boolean)
    expect(badge).toBeTruthy()
    const icon = badge!.querySelector('svg')
    expect(icon).not.toBeNull()
    expect(icon).toHaveStyle({ color: '#7c6cf0' })
  })

  it('WHEN a row is not filed yet THEN its category cell is empty and the phone line falls back to Plaid\'s words', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    transactions = [{ ...uber, category: null, category_set_by: null }]
    fakeApi()
    openAt('/transactions')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    await within(table).findByRole('button', { name: 'Uber' })
    expect(within(table).queryByText('Taxis and ride shares')).not.toBeInTheDocument()
    expect(within(table).getByText('Transport')).toBeInTheDocument()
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
    expect(within(opened).getByText('Taxis and ride shares').closest('[data-slot="badge"]')).toBeTruthy()
    expect(within(opened).getByText('Transport · Taxis and ride shares')).toBeInTheDocument()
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

const nothingSpent = { types: ['expense', 'income', 'transfer'].map((type) => ({ type, total: '0.00', categories: [] })) }

const decemberTotals = {
  types: [
    {
      type: 'expense',
      total: '-25.40',
      categories: [
        { id: 'c-restaurants', total: '-20.00', count: 2 },
        { id: 'c-taxis', total: '-5.40', count: 1 },
      ],
    },
    { type: 'income', total: '2500.00', categories: [{ id: 'c-paycheck', total: '2500.00', count: 1 }] },
    { type: 'transfer', total: '-200.00', categories: [{ id: 'c-savings', total: '-200.00', count: 1 }] },
  ],
}

const lastMonth = addMonths(thisMonth, -1)

const taxisSummary = {
  total: '-5.40',
  count: 1,
  average: '-5.40',
  months: [...recentMonths(localDay())].reverse().map((month) =>
    month === thisMonth ? { month, total: '-5.40', count: 1 } : { month, total: '0.00', count: 0 },
  ),
  merchants: [{ name: 'Uber', total: '-5.40', count: 1 }],
  change: { month: thisMonth, amount: '-5.40', previous_month: lastMonth, previous_amount: '0.00' },
  weeks: [] as { start: string; end: string; total: string; count: number }[],
}

async function openCategoryEditor() {
  openAt('/categories')
  await userEvent.click(await screen.findByRole('button', { name: 'Edit categories' }))
  return screen.findByRole('dialog', { name: 'Edit categories' })
}

describe('What he spent, by category', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    totals = decemberTotals
  })

  // Each category is a button that opens its sheet: name, count, amount.
  function rowsIn(typeName: string) {
    return within(screen.getByRole('region', { name: typeName }))
      .getAllByRole('button')
      .map((category) => [...category.querySelectorAll('[data-cell]')].map((cell) => cell.textContent))
  }

  async function openTaxis() {
    await userEvent.click(await screen.findByRole('button', { name: /Taxis and ride shares/ }))
    return screen.findByRole('dialog', { name: 'Taxis and ride shares' })
  }

  it('WHEN Categories opens THEN this month is tagged and each type lists its categories biggest first, with amount and count, empty ones last at $0', async () => {
    fakeApi()
    openAt('/categories')

    expect(await screen.findByRole('heading', { level: 1, name: 'Categories' })).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain(`GET /api/categories/totals?month=${thisMonth}`))
    const tags = screen.getByRole('group', { name: 'Months' })
    expect(within(tags).getAllByRole('button').map((tag) => [tag.textContent, tag.getAttribute('aria-pressed')])).toEqual([
      ['All', 'false'],
      ...recentMonths(localDay()).map((month, index) => [monthTag(month, localDay()), String(index === 0)]),
    ])
    expect(await screen.findByRole('region', { name: 'Expenses' })).toBeInTheDocument()
    expect(rowsIn('Expenses')).toEqual([
      ['Restaurants', '2', '$20.00'],
      ['Taxis and ride shares', '1', '$5.40'],
      ['Coffee', '0', '$0.00'],
    ])
    expect(rowsIn('Income')).toEqual([['Paycheck', '1', '$2,500.00']])
    expect(screen.getByRole('heading', { level: 2, name: 'Expenses' }).closest('section')).toHaveTextContent('$25.40')
  })

  it('WHEN money moves between his accounts THEN it is listed under Transfers, apart from spending', async () => {
    fakeApi()
    openAt('/categories')

    expect(await screen.findByRole('region', { name: 'Transfers' })).toBeInTheDocument()
    expect(rowsIn('Transfers')).toEqual([['Savings', '1', '-$200.00']])
    expect(screen.getByRole('heading', { level: 2, name: 'Transfers' }).closest('section')).toHaveTextContent('Not counted as spending or income')
  })

  it('WHEN a second month is tagged THEN both are added up and the address keeps them', async () => {
    fakeApi()
    openAt('/categories')

    const tags = await screen.findByRole('group', { name: 'Months' })
    await userEvent.click(within(tags).getByRole('button', { name: monthTag(lastMonth, localDay()) }))

    await waitFor(() => expect(calls).toContain(`GET /api/categories/totals?month=${thisMonth}&month=${lastMonth}`))
    expect(new URLSearchParams(window.location.search).getAll('month')).toEqual([thisMonth, lastMonth])
    expect(within(tags).getByRole('button', { name: monthTag(lastMonth, localDay()) })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN All is tagged THEN every month is added up', async () => {
    fakeApi()
    openAt('/categories')

    await userEvent.click(within(await screen.findByRole('group', { name: 'Months' })).getByRole('button', { name: 'All' }))

    await waitFor(() => expect(calls).toContain('GET /api/categories/totals'))
    expect(new URLSearchParams(window.location.search).getAll('month')).toEqual(['all'])
    expect(screen.getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('WHEN the address names months THEN the page opens on them', async () => {
    fakeApi()
    openAt(`/categories?month=${lastMonth}`)

    await waitFor(() => expect(calls).toContain(`GET /api/categories/totals?month=${lastMonth}`))
    expect(screen.getByRole('button', { name: monthTag(thisMonth, localDay()) })).toHaveAttribute('aria-pressed', 'false')
  })

  it('WHEN a category is clicked THEN its sheet opens with its figures, and the address keeps it', async () => {
    transactions = [uber]
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()

    await waitFor(() => expect(calls).toContain(`GET /api/categories/c-taxis/summary?month=${thisMonth}&today=${localDay()}`))
    expect(new URLSearchParams(window.location.search).get('open')).toBe('c-taxis')
    const figures = await within(sheet).findByRole('list', { name: 'Figures' })
    expect(within(figures).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Spent$5.40',
      'Rows1',
      'Average$5.40',
      `vs ${monthTag(lastMonth, localDay())}Nothing in ${monthTag(lastMonth, localDay())}`,
    ])
    expect(within(sheet).getByRole('figure', { name: 'By month' })).toBeInTheDocument()
    expect(within(within(sheet).getByRole('list', { name: 'Top merchants' })).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Uber1$5.40',
    ])
  })

  it('WHEN one month is tagged and the API splits it into weeks THEN the sheet draws a bar per week', async () => {
    summary = {
      ...taxisSummary,
      weeks: [
        { start: '2026-12-01', end: '2026-12-06', total: '-16.00', count: 2 },
        { start: '2026-12-07', end: '2026-12-13', total: '-30.00', count: 1 },
      ],
    }
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()

    const byWeek = await within(sheet).findByRole('figure', { name: 'By week' })
    expect(within(byWeek).getAllByRole('listitem').map((item) => item.textContent)).toEqual(['Dec 1–6: $16.00', 'Dec 7–13: $30.00'])
  })

  it('WHEN he clicks Go to transaction on a sheet row THEN Transactions opens with that row’s full details', async () => {
    transactions = [uber]
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()
    await userEvent.click(await within(sheet).findByRole('link', { name: 'Go to transaction Uber' }))

    expect(await screen.findByRole('dialog', { name: /Uber/ })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/transactions')
    expect(screen.queryByRole('dialog', { name: 'Taxis and ride shares' })).not.toBeInTheDocument()
  })

  it('WHEN the sheet opens THEN its rows are a small table of his settled rows in the tagged months, each with its account', async () => {
    transactions = [uber]
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()

    await waitFor(() =>
      expect(calls).toContain(`GET /api/transactions?sort=date&dir=desc&category=c-taxis&pending=false&month=${thisMonth}&page_size=50`),
    )
    const table = await within(sheet).findByRole('table', { name: 'Transactions in Taxis and ride shares' })
    expect(
      within(table)
        .getAllByRole('row')
        .slice(1)
        .map((row) => [...row.querySelectorAll('td')].map((cell) => cell.textContent)),
    ).toEqual([['Nov 30', 'Uber', 'Plaid Checking ••0000', '-$5.40', '']])
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Date', 'Name', 'Account', 'Amount', 'Open'])
    expect(within(sheet).getByRole('link', { name: 'See all in Transactions' })).toHaveAttribute(
      'href',
      `/transactions?category=c-taxis&pending=false&month=${thisMonth}`,
    )
  })

  it('WHEN the address names a category THEN its sheet opens on load, and closing it drops it from the address', async () => {
    transactions = [uber]
    fakeApi()
    openAt(`/categories?month=${thisMonth}&open=c-taxis`)

    expect(await screen.findByRole('dialog', { name: 'Taxis and ride shares' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(window.location.search).toBe(`?month=${thisMonth}`)
  })

  it('WHEN "See all in Transactions" is clicked THEN Transactions opens on that category’s settled rows in the tagged months', async () => {
    transactions = [uber]
    fakeApi()
    openAt('/categories')

    await userEvent.click(within(await openTaxis()).getByRole('link', { name: 'See all in Transactions' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Transactions' })).toBeInTheDocument()
    expect(window.location.search).toBe(`?category=c-taxis&pending=false&month=${thisMonth}`)
  })

  it('WHEN a category has more rows than one page THEN the next page loads at the end of its table', async () => {
    transactions = Array.from({ length: 60 }, (_, index) => ({ ...uber, id: `t-${index}` }))
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()
    await waitFor(() => expect(within(sheet).getAllByText('Uber', { selector: 'td' })).toHaveLength(50))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Show more' }))

    await waitFor(() => expect(within(sheet).getAllByText('Uber', { selector: 'td' })).toHaveLength(60))
    expect(calls).toContain(
      `GET /api/transactions?sort=date&dir=desc&category=c-taxis&pending=false&month=${thisMonth}&page_size=50&cursor=50`,
    )
  })

  it('WHEN its rows or its figures fail to load THEN the sheet says so', async () => {
    transactionsAnswer = { nothing: 'like a page' }
    summary = { nothing: 'like a summary' }
    fakeApi()
    openAt('/categories')

    const sheet = await openTaxis()

    expect(await within(sheet).findByText('These rows didn’t load. Try again in a moment.')).toBeInTheDocument()
    expect(await within(sheet).findByText('The figures didn’t load. Try again in a moment.')).toBeInTheDocument()
  })

  it('WHEN nothing is filed in the tagged months THEN it says so and still lists his categories at $0', async () => {
    totals = nothingSpent
    fakeApi()
    openAt('/categories')

    expect(await screen.findByText('Nothing filed in these months.')).toBeInTheDocument()
    expect(rowsIn('Expenses')).toContainEqual(['Coffee', '0', '$0.00'])
  })
})

describe('Shaping his categories', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  function namesIn(typeName: string) {
    return within(within(screen.getByRole('dialog', { name: 'Edit categories' })).getByRole('region', { name: typeName }))
      .queryAllByRole('textbox', { name: /^Rename / })
      .map((input) => (input as HTMLInputElement).value)
  }

  it('WHEN Edit categories is clicked THEN a panel lists his categories under Income, Expenses and Transfers', async () => {
    fakeApi()
    openAt('/')
    await userEvent.click(await screen.findByRole('link', { name: 'Categories' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Edit categories' }))

    const editor = await screen.findByRole('dialog', { name: 'Edit categories' })
    await waitFor(() =>
      expect(within(editor).getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Edit categories', 'Income', 'Expenses', 'Transfers']),
    )
    expect(namesIn('Expenses')).toEqual(['Restaurants', 'Coffee', 'Taxis and ride shares'])
  })

  it('WHEN a category is added THEN it shows last in its type', async () => {
    fakeApi()
    await openCategoryEditor()

    await userEvent.type(await screen.findByRole('textbox', { name: 'New category in Income' }), 'Second job{Enter}')

    await waitFor(() => expect(namesIn('Income')).toEqual(['Paycheck', 'Second job']))
    expect(bodies['POST /api/categories']).toEqual({ type: 'income', name: 'Second job' })
    expect(screen.getByRole('textbox', { name: 'New category in Income' })).toHaveValue('')
  })

  it('WHEN a name is already used THEN it says so and the name goes back', async () => {
    fakeApi()
    await openCategoryEditor()

    const coffee = await screen.findByRole('textbox', { name: 'Rename Coffee' })
    await userEvent.clear(coffee)
    await userEvent.type(coffee, 'restaurants{Enter}')

    expect(await screen.findByRole('alert')).toHaveTextContent('There’s already one named “restaurants”.')
    await waitFor(() => expect(screen.getByRole('textbox', { name: 'Rename Coffee' })).toHaveValue('Coffee'))
  })

  it('WHEN a category is renamed THEN the new name is saved and shown', async () => {
    fakeApi()
    await openCategoryEditor()

    const coffee = await screen.findByRole('textbox', { name: 'Rename Coffee' })
    await userEvent.clear(coffee)
    await userEvent.type(coffee, 'Coffee shops{Enter}')

    await waitFor(() => expect(bodies['PATCH /api/categories/c-coffee']).toEqual({ name: 'Coffee shops' }))
    expect(await screen.findByRole('textbox', { name: 'Rename Coffee shops' })).toBeInTheDocument()
  })

  it('WHEN a category is moved up or into another type THEN the list follows', async () => {
    fakeApi()
    await openCategoryEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Move Coffee up' }))
    await waitFor(() => expect(namesIn('Expenses')).toEqual(['Coffee', 'Restaurants', 'Taxis and ride shares']))
    expect(bodies['PATCH /api/categories/c-coffee']).toEqual({ position: 0 })
    expect(screen.getByRole('button', { name: 'Move Coffee up' })).toBeDisabled()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Type for Coffee' }), 'Transfers')
    await waitFor(() => expect(namesIn('Transfers')).toEqual(['Savings', 'Coffee']))
    expect(bodies['PATCH /api/categories/c-coffee']).toEqual({ type: 'transfer' })
  })

  it('WHEN a category is archived THEN it leaves the list and the picker, and Show archived brings it back to restore', async () => {
    fakeApi()
    await openCategoryEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Archive Coffee' }))
    await waitFor(() => expect(namesIn('Expenses')).toEqual(['Restaurants', 'Taxis and ride shares']))
    expect(bodies['PATCH /api/categories/c-coffee']).toEqual({ archived: true })

    await userEvent.click(screen.getByRole('checkbox', { name: 'Show archived' }))
    await userEvent.click(screen.getByRole('button', { name: 'Restore Coffee' }))
    await waitFor(() => expect(bodies['PATCH /api/categories/c-coffee']).toEqual({ archived: false }))
  })

  it('WHEN Other is archived THEN it stays in the list with the reason', async () => {
    categoryState.types[1].categories.push({ id: 'c-other', name: 'Other', color: '#a8a29e', icon: 'circle', archived: false })
    fakeApi()
    await openCategoryEditor()

    await userEvent.click(await screen.findByRole('button', { name: 'Archive Other' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Other catches rows nothing else fits, so it can’t be archived.')
    expect(namesIn('Expenses')).toContain('Other')
  })

  it('WHEN an archived category nothing uses is deleted THEN it goes, and one still in use stays with a reason', async () => {
    categoryState.types[1].categories = [
      { id: 'c-restaurants', name: 'Restaurants', color: '#ea7a1a', icon: 'utensils', archived: false },
      { id: 'c-coffee', name: 'Coffee', color: '#ea7a1a', icon: 'utensils', archived: true },
      { id: 'c-typo', name: 'Resturants', color: '#ea7a1a', icon: 'utensils', archived: true },
    ]
    fakeApi()
    await openCategoryEditor()

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Show archived' }))
    expect(screen.queryByRole('button', { name: 'Delete Restaurants' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Delete Resturants' }))
    await waitFor(() => expect(namesIn('Expenses')).toEqual(['Restaurants', 'Coffee']))

    await userEvent.click(screen.getByRole('button', { name: 'Delete Coffee' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Coffee still has rows, rules or bank categories filed in it, so it stays archived.')
  })

  it('WHEN Edit categories… is clicked in the picker THEN a Categories panel opens beside the table', async () => {
    fakeApi()
    openAt('/transactions')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    const row = (await within(table).findByRole('button', { name: 'Uber' })).closest('tr')!
    await userEvent.click(within(row).getByRole('button', { name: /^Category:/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Edit categories…' }))

    const panel = await screen.findByRole('dialog', { name: 'Edit categories' })
    expect(within(panel).getByRole('textbox', { name: 'Rename Coffee' })).toBeInTheDocument()
    expect(screen.queryByRole('listbox', { name: 'Categories' })).not.toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Uber' })).not.toBeInTheDocument()
  })
})

describe('Rules file rows for him', () => {
  async function openRules() {
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Rules' }))
    return screen.findByRole('dialog', { name: 'Rules' })
  }

  it('WHEN Rules is clicked on Transactions THEN a sheet opens with his rules and Add a rule', async () => {
    rules = [{ id: 'r-1', field: 'description', match: 'contains', value: 'uber', category_id: 'c-taxis', clashes_with: [] }]
    fakeApi()

    const sheet = await openRules()

    expect(await within(sheet).findByTitle('Description contains “uber” → Taxis and ride shares')).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Add a rule' })).toBeInTheDocument()
  })

  it('WHEN Edit categories opens THEN it holds his categories only, not the rules', async () => {
    fakeApi()

    const editor = await openCategoryEditor()

    expect(await within(editor).findByRole('region', { name: 'Expenses' })).toBeInTheDocument()
    expect(within(editor).queryByRole('list', { name: 'Rules' })).not.toBeInTheDocument()
    expect(within(editor).queryByRole('button', { name: 'Add a rule' })).not.toBeInTheDocument()
  })

  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  async function categoryButton(name: string) {
    const table = await screen.findByRole('table', { name: 'Transactions' })
    const row = (await within(table).findByRole('button', { name })).closest('tr')!
    return within(row).getByRole('button', { name: /^Category:/ })
  }

  async function pick(rowName: string, option: RegExp) {
    await userEvent.click(await categoryButton(rowName))
    await userEvent.click(within(await screen.findByRole('listbox', { name: 'Categories' })).getByRole('option', { name: option }))
  }

  it('WHEN two rules match a row THEN its category says "2 rules match"', async () => {
    transactions = [{ ...uber, category: filed('c-coffee'), category_set_by: 'rule', rule_clash: ['r-1', 'r-2'] }, payroll]
    fakeApi()
    openAt('/transactions')

    const row = (await categoryButton('Uber')).closest('tr')!
    expect(within(row).getByText('2 rules match')).toBeInTheDocument()
    expect(within((await categoryButton('Payroll')).closest('tr')!).queryByText(/rules match/)).not.toBeInTheDocument()
  })

  it('WHEN a category is picked THEN it offers a rule, pre-filled from the merchant, that counts its rows before saving', async () => {
    fakeApi()
    openAt('/transactions')

    await pick('Uber', /Restaurants/)
    await userEvent.click(await screen.findByRole('button', { name: 'Always file rows like this in Restaurants' }))

    const form = await screen.findByRole('form', { name: 'New rule' })
    expect(within(form).getByRole('combobox', { name: 'Look at' })).toHaveValue('merchant')
    expect(within(form).getByRole('combobox', { name: 'How' })).toHaveValue('is')
    expect(within(form).getByRole('textbox', { name: 'Text to match' })).toHaveValue('Uber')
    expect(within(form).getByRole('combobox', { name: 'File in' })).toHaveValue('c-restaurants')
    await waitFor(() => expect(within(form).getByRole('status')).toHaveTextContent('Moves 1 row'))
    await userEvent.click(within(form).getByRole('button', { name: 'Save rule' }))

    await waitFor(() =>
      expect(bodies['POST /api/category-rules']).toEqual({ field: 'merchant', match: 'is', value: 'Uber', category_id: 'c-restaurants' }),
    )
    expect(await screen.findByText('Rule saved. It moved 1 row.')).toBeInTheDocument()
    expect(screen.queryByRole('form', { name: 'New rule' })).not.toBeInTheDocument()
  })

  it('WHEN the row has no merchant THEN the rule looks for its description, and editing the text recounts', async () => {
    transactions = [uber, payroll, { ...payroll, id: 't-3', name: 'Payroll bonus', shown_name: 'Payroll bonus' }]
    fakeApi()
    openAt('/transactions')

    await pick('Payroll bonus', /Coffee/)
    await userEvent.click(await screen.findByRole('button', { name: 'Always file rows like this in Coffee' }))

    const form = await screen.findByRole('form', { name: 'New rule' })
    expect(within(form).getByRole('combobox', { name: 'Look at' })).toHaveValue('description')
    expect(within(form).getByRole('combobox', { name: 'How' })).toHaveValue('contains')
    const text = within(form).getByRole('textbox', { name: 'Text to match' })
    expect(text).toHaveValue('Payroll bonus')
    await userEvent.clear(text)
    await userEvent.type(text, 'payroll')
    await waitFor(() => expect(within(form).getByRole('status')).toHaveTextContent('Moves 2 rows'))
  })

  it('WHEN the rule form is left alone THEN it asks for the count once, not over and over', async () => {
    fakeApi()
    openAt('/transactions')

    await pick('Uber', /Restaurants/)
    await userEvent.click(await screen.findByRole('button', { name: 'Always file rows like this in Restaurants' }))
    const form = await screen.findByRole('form', { name: 'New rule' })
    await waitFor(() => expect(within(form).getByRole('status')).toHaveTextContent('Moves 1 row'))
    await new Promise((resolve) => setTimeout(resolve, 1000))

    expect(calls.filter((call) => call === 'POST /api/category-rules/preview')).toHaveLength(1)
    expect(within(form).getByRole('status')).toHaveTextContent('Moves 1 row')
  })

  it('WHEN he says Not now THEN the offer goes and nothing is saved', async () => {
    fakeApi()
    openAt('/transactions')

    await pick('Uber', /Restaurants/)
    await userEvent.click(await screen.findByRole('button', { name: 'Not now' }))

    expect(screen.queryByRole('button', { name: /^Always file rows like this/ })).not.toBeInTheDocument()
    expect(calls.filter((call) => call.startsWith('POST /api/category-rules'))).toEqual([])
  })

  it('WHEN the Rules list is opened THEN each rule reads in order, a clash is marked, and a rule can be moved, edited or deleted', async () => {
    rules = [
      { id: 'r-1', field: 'description', match: 'contains', value: 'uber', category_id: 'c-coffee', clashes_with: ['r-2'] },
      { id: 'r-2', field: 'merchant', match: 'is', value: 'Uber', category_id: 'c-restaurants', clashes_with: ['r-1'] },
      { id: 'r-3', field: 'description', match: 'contains', value: 'payroll', category_id: 'c-paycheck', clashes_with: [] },
    ]
    fakeApi()
    await openRules()

    const list = await screen.findByRole('list', { name: 'Rules' })
    const items = await within(list).findAllByRole('listitem')
    expect(items.map((item) => item.querySelector('[data-rule-summary]')?.getAttribute('title'))).toEqual([
      'Description contains “uber” → Coffee',
      'Merchant is “Uber” → Restaurants',
      'Description contains “payroll” → Paycheck',
    ])
    expect(within(items[0]).getByText('Clashes with 1 rule')).toHaveAttribute('title', 'Also matches the rows of: Merchant is “Uber” → Restaurants')
    expect(within(items[2]).queryByText(/Clashes/)).not.toBeInTheDocument()

    await userEvent.click(within(items[1]).getByRole('button', { name: 'Move rule up' }))
    await waitFor(() => expect(bodies['PATCH /api/category-rules/r-2']).toEqual({ position: 0 }))

    await userEvent.click(within(list).getAllByRole('button', { name: 'Delete rule' })[2])
    await waitFor(() => expect(calls).toContain('DELETE /api/category-rules/r-3'))
    expect(await screen.findByText('Rule deleted. 1 row went back.')).toBeInTheDocument()
  })

  it('WHEN a rule is added from the Rules list THEN it starts blank and is saved last', async () => {
    fakeApi()
    await openRules()

    await userEvent.click(await screen.findByRole('button', { name: 'Add a rule' }))
    const form = await screen.findByRole('form', { name: 'New rule' })
    await userEvent.type(within(form).getByRole('textbox', { name: 'Text to match' }), 'uber')
    await userEvent.selectOptions(within(form).getByRole('combobox', { name: 'File in' }), 'c-taxis')
    await userEvent.click(within(form).getByRole('button', { name: 'Save rule' }))

    await waitFor(() =>
      expect(bodies['POST /api/category-rules']).toEqual({ field: 'description', match: 'contains', value: 'uber', category_id: 'c-taxis' }),
    )
    const list = await screen.findByRole('list', { name: 'Rules' })
    expect(await within(list).findByTitle('Description contains “uber” → Taxis and ride shares')).toBeInTheDocument()
  })

  it('WHEN a rule is edited THEN the form opens filled in and saves the change', async () => {
    rules = [{ id: 'r-1', field: 'description', match: 'contains', value: 'uber', category_id: 'c-coffee', clashes_with: [] }]
    fakeApi()
    await openRules()

    await userEvent.click(await screen.findByRole('button', { name: 'Edit rule' }))
    const form = await screen.findByRole('form', { name: 'Edit rule' })
    const text = within(form).getByRole('textbox', { name: 'Text to match' })
    await userEvent.clear(text)
    await userEvent.type(text, 'uber 06')
    await waitFor(() => expect(bodies['POST /api/category-rules/preview']).toEqual({ field: 'description', match: 'contains', value: 'uber 06', category_id: 'c-coffee', id: 'r-1' }))
    await userEvent.click(within(form).getByRole('button', { name: 'Save rule' }))

    await waitFor(() =>
      expect(bodies['PATCH /api/category-rules/r-1']).toEqual({ field: 'description', match: 'contains', value: 'uber 06', category_id: 'c-coffee' }),
    )
  })
})

const eatingOut = { id: 'c-eating', name: 'Eating out', type: 'expense' as const, color: '#ea7a1a', icon: 'utensils' }
const transport = { id: 'c-transport', name: 'Transport', type: 'expense' as const, color: '#7c6cf0', icon: 'car' }
const groceries = { id: 'c-groceries', name: 'Groceries', type: 'expense' as const, color: '#16a34a', icon: 'cart' }
const paycheck = { id: 'c-paycheck', name: 'Paycheck', type: 'income' as const, color: '#1f8f63', icon: 'banknote' }

const decemberBudget: Budget = {
  month: thisMonth,
  budgeted: [
    { category: paycheck, amount: '4800.00', actual: '2400.00', left: '2400.00', standing: 'short' },
    { category: eatingOut, amount: '300.00', actual: '186.10', left: '113.90', standing: 'ahead' },
    { category: transport, amount: '250.00', actual: '261.40', left: '-11.40', standing: 'over' },
  ],
  not_budgeted: [{ category: groceries, actual: '148.20', suggested: '149.00' }],
  totals: {
    expense: { budgeted: '550.00', actual: '447.50', left: '102.50' },
    income: { budgeted: '4800.00', actual: '2400.00', left: '2400.00' },
  },
}

describe('Budget', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
  })

  const lineOf = (name: string) => screen.getByRole('listitem', { name })
  const unfold = async () => userEvent.click(await screen.findByRole('button', { name: /without a budget/ }))

  it('WHEN Budget is clicked under Planning THEN it asks for this month and shows each budget, the rest and the totals', async () => {
    fakeApi()
    openAt('/')

    await userEvent.click(await screen.findByRole('link', { name: 'Budget' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Budget' })).toBeInTheDocument()
    await waitFor(() => expect(calls).toContain(`GET /api/budget?month=${thisMonth}&today=${localDay()}`))
    expect(await screen.findByRole('listitem', { name: 'Eating out' })).toHaveTextContent('$186.10 of $300.00')
    expect(lineOf('Eating out')).toHaveTextContent('$113.90 left')
    expect(lineOf('Transport')).toHaveTextContent('$11.40 over')
    expect(lineOf('Paycheck')).toHaveTextContent('$2,400.00 of $4,800.00')
    expect(lineOf('Paycheck')).toHaveTextContent('$2,400.00 to come')
    const totals = screen.getByRole('region', { name: 'This month' })
    expect(totals).toHaveTextContent('Left to spend$102.50')
    expect(totals).toHaveTextContent('Spent $447.50 of $550.00')
    expect(totals).toHaveTextContent('Received$2,400.00 of $4,800.00')
    await unfold()
    const notBudgeted = screen.getByRole('region', { name: 'Not budgeted' })
    expect(within(notBudgeted).getByRole('listitem', { name: 'Groceries' })).toHaveTextContent('$148.20')
  })

  it('WHEN he sets a budget on Groceries THEN it saves and Groceries moves into Expenses', async () => {
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))
    await userEvent.clear(screen.getByRole('textbox', { name: 'Budget for Groceries' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Budget for Groceries' }), '400')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(bodies['PUT /api/categories/c-groceries/budget']).toEqual({ amount: '400.00' }))
    const expenses = await screen.findByRole('region', { name: 'Expenses' })
    expect(await within(expenses).findByRole('listitem', { name: 'Groceries' })).toHaveTextContent('$148.20 of $400.00')
  })

  it('WHEN he changes Eating out to 275.5 and later clears it THEN each is saved, and cleared it goes to Not budgeted', async () => {
    fakeApi()
    openAt('/budget')

    await userEvent.click(await screen.findByRole('button', { name: 'Change budget for Eating out' }))
    const box = screen.getByRole('textbox', { name: 'Budget for Eating out' })
    expect(box).toHaveValue('300.00')
    await userEvent.clear(box)
    await userEvent.type(box, '275.5')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(bodies['PUT /api/categories/c-eating/budget']).toEqual({ amount: '275.50' }))

    await userEvent.click(await screen.findByRole('button', { name: 'Change budget for Eating out' }))
    await userEvent.click(screen.getByRole('button', { name: 'Clear budget' }))
    await unfold()
    await waitFor(() => expect(bodies['PUT /api/categories/c-eating/budget']).toEqual({ amount: null }))
    expect(await within(screen.getByRole('region', { name: 'Not budgeted' })).findByRole('listitem', { name: 'Eating out' })).toBeInTheDocument()
  })

  it.each(['0', '-5', 'abc', '12.345'])('WHEN he types %s THEN it says what an amount looks like and saves nothing', async (typed) => {
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))
    await userEvent.clear(screen.getByRole('textbox', { name: 'Budget for Groceries' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Budget for Groceries' }), typed)
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Type an amount above $0, like 300 or 300.50.')
    expect(Object.keys(bodies).filter((call) => call.startsWith('PUT'))).toEqual([])
  })

  it('WHEN the save fails THEN it says so and the box stays open', async () => {
    budgetFails = true
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))
    await userEvent.clear(screen.getByRole('textbox', { name: 'Budget for Groceries' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Budget for Groceries' }), '400')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Couldn’t save that. Try again.')
    expect(screen.getByRole('textbox', { name: 'Budget for Groceries' })).toHaveValue('400')
  })

  it('WHEN Escape is pressed in the box THEN it closes and nothing is saved', async () => {
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))
    await userEvent.clear(screen.getByRole('textbox', { name: 'Budget for Groceries' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Budget for Groceries' }), '400{Escape}')

    expect(screen.queryByRole('textbox', { name: 'Budget for Groceries' })).not.toBeInTheDocument()
    expect(Object.keys(bodies).filter((call) => call.startsWith('PUT'))).toEqual([])
  })

  it('WHEN Eating out is spent faster than the month goes THEN its bar is amber and it says so; Transport over is red', async () => {
    fakeApi()
    openAt('/budget')

    const bar = (name: string) => within(lineOf(name)).getByRole('meter')
    expect(await screen.findByRole('listitem', { name: 'Eating out' })).toHaveTextContent('$113.90 left · on pace to go over')
    expect(bar('Eating out')).toHaveAttribute('data-standing', 'ahead')
    expect(bar('Transport')).toHaveAttribute('data-standing', 'over')
    expect(bar('Transport')).toHaveAttribute('aria-valuenow', '261.4')
    expect(bar('Paycheck')).toHaveAttribute('data-standing', 'short')
  })

  it('WHEN Paycheck has all come in THEN its bar is green and it reads All in', async () => {
    budget.budgeted[0] = { ...budget.budgeted[0], actual: '4800.00', left: '0.00', standing: 'reached' }
    fakeApi()
    openAt('/budget')

    expect(await screen.findByRole('listitem', { name: 'Paycheck' })).toHaveTextContent('All in')
    expect(within(lineOf('Paycheck')).getByRole('meter')).toHaveAttribute('data-standing', 'reached')
  })

  it('WHEN he opens Set budget on Groceries THEN the box holds its suggestion, $149', async () => {
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))

    expect(screen.getByRole('textbox', { name: 'Budget for Groceries' })).toHaveValue('149')
  })

  it('WHEN a category has nothing to go on THEN Set budget opens blank', async () => {
    budget.not_budgeted[0] = { ...budget.not_budgeted[0], suggested: null }
    fakeApi()
    openAt('/budget')

    await unfold()
    await userEvent.click(await screen.findByRole('button', { name: 'Set budget for Groceries' }))

    expect(screen.getByRole('textbox', { name: 'Budget for Groceries' })).toHaveValue('')
  })

  it('WHEN he taps last month’s tag THEN it reads that month and says so in the address; the tags run from November to this month', async () => {
    fakeApi()
    openAt('/budget')

    const tags = await screen.findByRole('radiogroup', { name: 'Month' })
    const months = within(tags).getAllByRole('radio')
    expect(months.at(-1)).toHaveTextContent(monthTag('2026-11', localDay()))
    expect(months[0]).toHaveAttribute('aria-checked', 'true')
    await userEvent.click(within(tags).getByRole('radio', { name: monthTag(lastMonth, localDay()) }))

    await waitFor(() => expect(calls).toContain(`GET /api/budget?month=${lastMonth}&today=${localDay()}`))
    expect(window.location.search).toBe(`?month=${lastMonth}`)
    expect(await screen.findByRole('region', { name: formatMonthTitle(lastMonth) })).toBeInTheDocument()
    await userEvent.click(within(tags).getByRole('radio', { name: monthTag(thisMonth, localDay()) }))
    expect(window.location.search).toBe('')
  })

  it('WHEN Budget opens on ?month= THEN it reads that month, and a month after this one or a bad one reads this month', async () => {
    fakeApi()
    openAt(`/budget?month=${lastMonth}`)
    await waitFor(() => expect(calls).toContain(`GET /api/budget?month=${lastMonth}&today=${localDay()}`))
    cleanup()

    for (const asked of [addMonths(thisMonth, 1), 'soon']) {
      calls = []
      openAt(`/budget?month=${asked}`)
      await waitFor(() => expect(calls).toContain(`GET /api/budget?month=${thisMonth}&today=${localDay()}`))
      cleanup()
    }
  })

  it('WHEN nothing has a budget yet THEN it says how to start', async () => {
    budget = { ...decemberBudget, budgeted: [], totals: { expense: { budgeted: '0.00', actual: '0.00', left: '0.00' }, income: { budgeted: '0.00', actual: '0.00', left: '0.00' } } }
    fakeApi()
    openAt('/budget')

    expect(await screen.findByText('No budgets yet. Set one on a category below.')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'This month' })).not.toBeInTheDocument()
  })

  it('WHEN the budget does not load THEN it says so', async () => {
    budgetLoadFails = true
    fakeApi()
    openAt('/budget')

    expect(await screen.findByText('The budget didn’t load. Try again in a moment.')).toBeInTheDocument()
  })
})

describe('Week by week', () => {
  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    // Payroll on Sunday Nov 29 and Uber on Monday Nov 30: two weeks of November.
    weekTotals = {
      weeks: [
        { start: '2026-11-23', end: '2026-11-29', money_in: '2500.00', money_out: '0.00', count: 1 },
        { start: '2026-11-30', end: '2026-11-30', money_in: '0.00', money_out: '-5.40', count: 1 },
      ],
    }
  })

  const weekTags = () => screen.findByRole('group', { name: 'Weeks' })

  it('WHEN one month is tagged THEN its weeks are offered, Monday to Sunday', async () => {
    fakeApi()
    openAt('/transactions?month=2026-11')

    expect(within(await weekTags()).getAllByRole('button').map((tag) => tag.textContent)).toEqual([
      'Nov 1',
      'Nov 2–8',
      'Nov 9–15',
      'Nov 16–22',
      'Nov 23–29',
      'Nov 30',
    ])
  })

  it('WHEN he picks a week THEN only that week is asked for, and picking it again asks for the whole month', async () => {
    fakeApi()
    openAt('/transactions?month=2026-11')

    await userEvent.click(within(await weekTags()).getByRole('button', { name: 'Nov 23–29' }))

    await waitFor(() => expect(calls.some((call) => call.startsWith('GET /api/transactions?') && call.includes('week=2026-11-23'))).toBe(true))
    expect(new URLSearchParams(window.location.search).get('week')).toBe('2026-11-23')
    expect(screen.getByRole('button', { name: 'Nov 23–29' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(screen.getByRole('button', { name: 'Nov 23–29' }))

    await waitFor(() => expect(new URLSearchParams(window.location.search).get('week')).toBeNull())
  })

  it('WHEN a second month is tagged THEN the weeks go, and the picked week with them', async () => {
    fakeApi()
    openAt('/transactions?month=2026-11&week=2026-11-23')

    await userEvent.click(within(await screen.findByRole('group', { name: 'Months' })).getByRole('button', { name: 'Nov' }))

    await waitFor(() => expect(screen.queryByRole('group', { name: 'Weeks' })).not.toBeInTheDocument())
    expect(new URLSearchParams(window.location.search).get('week')).toBeNull()
  })

  it('WHEN one month is tagged and the rows run by date THEN each week has a header with its money in and out', async () => {
    fakeApi()
    openAt('/transactions?month=2026-11')

    const table = await screen.findByRole('table', { name: 'Transactions' })
    const headers = () => within(table).getAllByRole('row').filter((row) => row.hasAttribute('data-week'))
    await waitFor(() => expect(headers().map((row) => row.textContent)).toEqual(['Nov 30Out -$5.40', 'Nov 23–29In +$2,500.00']))
    expect(calls).toContain('GET /api/transactions/weeks?month=2026-11')
  })

  it.each([
    ['sorted by amount', '/transactions?month=2026-11&sort=amount&dir=desc'],
    ['searching', '/transactions?month=2026-11&q=uber'],
    ['every month is shown', '/transactions'],
  ])('WHEN %s THEN the rows have no week headers', async (_, address) => {
    fakeApi()
    openAt(address)

    const table = await screen.findByRole('table', { name: 'Transactions' })
    expect(within(table).getAllByRole('row').filter((row) => row.hasAttribute('data-week'))).toEqual([])
    expect(calls.some((call) => call.startsWith('GET /api/transactions/weeks'))).toBe(false)
  })
})

describe('Coin', () => {
  const question = 'How much did I spend on Eating out in November?'
  const answered = {
    text: 'You spent $214.60 on Eating out in November.',
    used: [{ page: 'Categories', month: '2026-11' }],
    outcome: 'answered',
    from_page: [],
    note: 'From your own pages; not financial advice.',
    examples: [],
    unmatched: [] as string[],
  }
  const examples = ['How much did I spend on Eating out in November?', 'What did I spend the most on this month?']

  beforeEach(() => {
    ledger = { bank_links: [platypus], accounts: [checking, creditCard] }
    me = { ...me, coin: true }
    coinAnswer = {
      status: 200,
      lines: [
        { type: 'step', page: 'Categories', month: '2026-11' },
        { type: 'text', text: 'You spent ' },
        { type: 'text', text: '$214.60 on Eating out in November.' },
        { type: 'done', answer: answered },
      ],
    }
  })

  function coin() {
    return screen.getByRole('complementary', { name: 'Coin' })
  }

  async function ask(words: string) {
    await userEvent.type(within(coin()).getByRole('textbox', { name: 'Ask Coin' }), `${words}{Enter}`)
  }

  function earlierSent() {
    return (bodies['POST /api/coin'] as { earlier: { question: string; answer: string }[] }).earlier
  }

  it('WHEN Coin is on and he clicks Ask Coin THEN the panel opens with questions to start from', async () => {
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveFocus()
    expect(within(coin()).getByRole('button', { name: 'What did I spend the most on this month?' })).toBeInTheDocument()
  })

  it('WHEN Coin is off THEN there is no way to open it', async () => {
    me = { ...me, coin: false }
    fakeApi()
    openAt('/transactions')

    await screen.findByRole('heading', { level: 1, name: 'Transactions' })
    expect(screen.queryByRole('button', { name: 'Ask Coin' })).not.toBeInTheDocument()
  })

  it('WHEN he asks THEN it says where it is looking, the words come in, and the answer names the page it read', async () => {
    let release = () => {}
    coinGate = new Promise((resolve) => (release = resolve))
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(await within(coin()).findByText('Looking at Categories, November 2026…')).toBeInTheDocument()
    expect(bodies['POST /api/coin']).toEqual({ question, today: localDay(), page: { path: '/transactions', params: {} }, earlier: [] })
    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue('')
    release()
    expect(await within(coin()).findByText('You spent $214.60 on Eating out in November.')).toBeInTheDocument()
    expect(within(coin()).getByText('How I got this: Categories, November 2026')).toBeInTheDocument()
    expect(within(coin()).getByText('From your own pages; not financial advice.')).toBeInTheDocument()
    expect(within(coin()).queryByText(/Looking at/)).not.toBeInTheDocument()
  })

  it('WHEN he asks on a filtered page THEN the page and its filters go with the question', async () => {
    fakeApi()
    openAt('/transactions?month=2026-12&month=2026-11&q=uber')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask('How much are these?')

    await waitFor(() =>
      expect(bodies['POST /api/coin']).toMatchObject({ page: { path: '/transactions', params: { month: ['2026-12', '2026-11'], q: ['uber'] } } }),
    )
  })

  it('WHEN the answer took the month from his page THEN it says so', async () => {
    coinAnswer = {
      status: 200,
      lines: [{ type: 'done', answer: { ...answered, text: 'You spent $186.10.', used: [{ page: 'Categories', month: '2026-12' }], from_page: ['December 2026'] } }],
    }
    fakeApi()
    openAt('/transactions?month=2026-12')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask('How much did I spend on Eating out?')

    expect(await within(coin()).findByText('How I got this: Categories, December 2026 (the month on your page)')).toBeInTheDocument()
  })

  it('WHEN he goes to another page THEN the panel stays open with the answer', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('You spent $214.60 on Eating out in November.')

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'Budget' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Budget' })).toBeInTheDocument()
    expect(within(coin()).getByText('You spent $214.60 on Eating out in November.')).toBeInTheDocument()
  })

  it('WHEN he closes it THEN the panel goes', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await userEvent.click(within(coin()).getByRole('button', { name: 'Close Coin' }))

    expect(screen.queryByRole('complementary', { name: 'Coin' })).not.toBeInTheDocument()
  })

  it('WHEN he presses Enter THEN his question shows at once and Coin says it is thinking, before the API answers', async () => {
    let answer = () => {}
    coinHeld = new Promise((resolve) => (answer = resolve))
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(within(coin()).getByText(question)).toBeInTheDocument()
    expect(within(coin()).getByRole('status', { name: 'Coin is thinking' })).toBeInTheDocument()
    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue('')
    answer()
    expect(await within(coin()).findByText('You spent $214.60 on Eating out in November.')).toBeInTheDocument()
    expect(within(coin()).queryByRole('status', { name: 'Coin is thinking' })).not.toBeInTheDocument()
  })

  it('WHEN he closes Coin and opens it again THEN the conversation is still there', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('You spent $214.60 on Eating out in November.')

    await userEvent.click(within(coin()).getByRole('button', { name: 'Close Coin' }))
    await userEvent.click(screen.getByRole('button', { name: 'Ask Coin' }))

    expect(within(coin()).getByText(question)).toBeInTheDocument()
    expect(within(coin()).getByText('You spent $214.60 on Eating out in November.')).toBeInTheDocument()
  })

  it('WHEN he asks a second question THEN the first question and its answer go with it', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('You spent $214.60 on Eating out in November.')

    await ask('And in October?')

    await waitFor(() =>
      expect(bodies['POST /api/coin']).toMatchObject({
        question: 'And in October?',
        earlier: [{ question, answer: 'You spent $214.60 on Eating out in November.' }],
      }),
    )
  })

  it('WHEN he has asked seven questions THEN only the last six go with the eighth', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    for (const n of [1, 2, 3, 4, 5, 6, 7]) {
      coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, text: `Answer ${n}.` } }] }
      await ask(`Question ${n}?`)
      await within(coin()).findByText(`Answer ${n}.`)
    }

    await ask('Question 8?')

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'Question 8?' }))
    expect(earlierSent().map((turn) => turn.question)).toEqual([
      'Question 2?', 'Question 3?', 'Question 4?', 'Question 5?', 'Question 6?', 'Question 7?',
    ])
  })

  it('WHEN an earlier answer is longer than the API takes THEN its first 2,000 characters go with the next question', async () => {
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, text: 'x'.repeat(2500) } }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('x'.repeat(2500))

    await ask('And in October?')

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'And in October?' }))
    expect(earlierSent()).toEqual([{ question, answer: 'x'.repeat(2000), unmatched: [] }])
  })

  it('WHEN every amount in the answer was matched THEN there is no warning under it', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    await within(coin()).findByText('How I got this: Categories, November 2026')
    expect(within(coin()).queryByText(/couldn't match/)).not.toBeInTheDocument()
  })

  it.each([
    [['$1,040.00'], "I couldn't match $1,040.00 to your pages. Check it before relying on it."],
    [['$1,040.00', '$53.65'], "I couldn't match $1,040.00 and $53.65 to your pages. Check them before relying on them."],
  ])('WHEN the answer holds %o that nothing gave it THEN the answer stays and a warning names them', async (unmatched, warning) => {
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, text: 'That makes too much.', unmatched } }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(await within(coin()).findByText(warning)).toBeInTheDocument()
    expect(within(coin()).getByText('That makes too much.')).toBeInTheDocument()
  })

  it('WHEN an answer was warned about and he asks again THEN the amounts it was warned about go with it', async () => {
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, text: 'That makes $1,040.00.', unmatched: ['$1,040.00'] } }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('That makes $1,040.00.')

    await ask('Are you sure?')

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'Are you sure?' }))
    expect(earlierSent()).toEqual([{ question, answer: 'That makes $1,040.00.', unmatched: ['$1,040.00'] }])
  })

  it('WHEN an answer was cut off THEN it does not go with the next question', async () => {
    coinAnswer = { status: 200, lines: [{ type: 'text', text: 'You spent ' }, { type: 'error', message: 'cut_off' }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByRole('alert')
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: answered }] }

    await ask('Try again?')

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'Try again?', earlier: [] }))
  })

  it('WHEN he presses New and asks THEN nothing from before goes with the question', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask(question)
    await within(coin()).findByText('You spent $214.60 on Eating out in November.')
    await userEvent.click(within(coin()).getByRole('button', { name: 'New conversation' }))

    await ask('And in October?')

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'And in October?', earlier: [] }))
  })

  it('WHEN he presses New THEN the conversation is cleared and the questions to start from come back', async () => {
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    expect(within(coin()).queryByRole('button', { name: 'New conversation' })).not.toBeInTheDocument()
    await ask(question)
    await within(coin()).findByText('You spent $214.60 on Eating out in November.')

    await userEvent.click(within(coin()).getByRole('button', { name: 'New conversation' }))

    expect(within(coin()).queryByText('You spent $214.60 on Eating out in November.')).not.toBeInTheDocument()
    expect(within(coin()).getByRole('button', { name: 'What did I spend the most on this month?' })).toBeInTheDocument()
    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveFocus()
  })

  it('WHEN the answer has a bold total and a short list THEN they show as bold and a list, without the marks', async () => {
    const text = '**$4,895.48** came in this month.\n- Paycheck: **$4,859.95**\n- Other income: $35.53'
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, text, used: [{ page: 'Categories', month: '2026-12' }] } }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask('How much came in this month?')

    const list = await within(coin()).findByRole('list')
    expect(within(list).getAllByRole('listitem').map((item) => item.textContent)).toEqual(['Paycheck: $4,859.95', 'Other income: $35.53'])
    expect(within(coin()).getByText('$4,895.48').tagName).toBe('STRONG')
    expect(within(coin()).getByText('$4,859.95').tagName).toBe('STRONG')
    expect(coin().textContent).not.toContain('**')
  })

  it('WHEN Coin is not answering THEN it says so, his question leaves the conversation and goes back in the box', async () => {
    coinAnswer = { status: 503, lines: [] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(await within(coin()).findByRole('alert')).toHaveTextContent("Coin isn't answering right now. Try again in a minute.")
    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue(question)
    expect(within(coin()).queryByText(question, { ignore: 'textarea' })).not.toBeInTheDocument()
    expect(within(coin()).getByRole('button', { name: 'What did I spend the most on this month?' })).toBeInTheDocument()
  })

  it("WHEN he has used up the day's questions THEN it says Coin is back tomorrow, and his question goes back in the box", async () => {
    coinAnswer = { status: 429, lines: [], detail: "That's today's 50 questions. Coin is back tomorrow." }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(await within(coin()).findByRole('alert')).toHaveTextContent("That's today's 50 questions. Coin is back tomorrow.")
    expect(within(coin()).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue(question)
  })

  it('WHEN the answer is cut off halfway THEN what came stays and it says it was cut off', async () => {
    coinAnswer = { status: 200, lines: [{ type: 'text', text: 'You spent ' }, { type: 'error', message: 'cut_off' }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask(question)

    expect(await within(coin()).findByRole('alert')).toHaveTextContent('The answer was cut off. Ask again?')
    expect(within(coin()).getByText('You spent')).toBeInTheDocument()
  })

  it('WHEN Coin just talks back THEN only its words show: no sources, no footnote, no example questions', async () => {
    coinAnswer = {
      status: 200,
      lines: [{ type: 'done', answer: { ...answered, text: 'Good to know, that explains it.', used: [], outcome: 'chat', note: null } }],
    }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask('That was for my sister')

    expect(await within(coin()).findByText('Good to know, that explains it.')).toBeInTheDocument()
    expect(within(coin()).queryByText(/How I got this|not financial advice/)).not.toBeInTheDocument()
    expect(within(coin()).queryByRole('button', { name: 'What did I spend the most on this month?' })).not.toBeInTheDocument()
  })

  it('WHEN the answer opened two categories on one page THEN the page is named once', async () => {
    const used = [
      { page: 'Categories', month: '2026-12' },
      { page: 'Transactions', month: '2026-12' },
      { page: 'Transactions', month: '2026-12' },
    ]
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: { ...answered, used } }] }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))

    await ask('Where am I bleeding money the most?')

    expect(await within(coin()).findByText('How I got this: Categories, December 2026; Transactions, December 2026')).toBeInTheDocument()
  })

  it('WHEN Coin could not work it out THEN it offers questions it can, and clicking one asks it', async () => {
    coinAnswer = {
      status: 200,
      lines: [{ type: 'done', answer: { ...answered, text: "I couldn't work that out. Try rewording it.", used: [], outcome: 'unclear', note: null, examples } }],
    }
    fakeApi()
    openAt('/transactions')
    await userEvent.click(await screen.findByRole('button', { name: 'Ask Coin' }))
    await ask('Eating out thing')
    await within(coin()).findByText("I couldn't work that out. Try rewording it.")
    expect(within(coin()).queryByText(/How I got this/)).not.toBeInTheDocument()
    coinAnswer = { status: 200, lines: [{ type: 'done', answer: answered }] }

    await userEvent.click(within(coin()).getByRole('button', { name: 'What did I spend the most on this month?' }))

    await waitFor(() => expect(bodies['POST /api/coin']).toMatchObject({ question: 'What did I spend the most on this month?' }))
  })
})

describe('Same payer?', () => {
  const ACH = 'NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678 INDN:SAM ADDO CO ID:XXXXX1234 PPD'
  const northHarbor = { payer_key: 'NORTH HARBOR HEA', names: ['NORTH HARBOR HEA', ACH] }
  const cedarlab = { payer_key: 'CEDARLAB', names: ['CEDARLAB', 'Cedarlab Inc'] }

  function bar() {
    return screen.findByRole('region', { name: 'Same payer?' })
  }

  it('WHEN two names look like one payer THEN a bar on any page asks with both names, and Yes saves it and the bar goes', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor], answers: [] }
    fakeApi()
    openAt('/recurring')

    const asking = await bar()
    expect(asking).toHaveTextContent('These might be the same payer: NORTH HARBOR HEA and NORTH HARBOR HEA DES:PAYROLL')
    await userEvent.click(within(asking).getByRole('button', { name: 'Yes, same payer' }))

    await waitFor(() => expect(bodies['PUT /api/payers/NORTH%20HARBOR%20HEA']).toEqual({ same: true }))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Same payer?' })).not.toBeInTheDocument())
  })

  it('WHEN he says No THEN it is saved and the next payer is asked about', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor, cedarlab], answers: [] }
    fakeApi()
    openAt('/')

    await userEvent.click(within(await bar()).getByRole('button', { name: 'No, different payers' }))

    await waitFor(() => expect(bodies['PUT /api/payers/NORTH%20HARBOR%20HEA']).toEqual({ same: false }))
    await waitFor(async () => expect(await bar()).toHaveTextContent('CEDARLAB and Cedarlab Inc'))
  })

  it('WHEN he answers and the save is still on its way THEN the bar moves to the next payer at once', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor, cedarlab], answers: [] }
    let release = () => {}
    answerGate = new Promise((resolve) => (release = resolve))
    fakeApi()
    openAt('/')

    await userEvent.click(within(await bar()).getByRole('button', { name: 'No, different payers' }))

    await waitFor(async () => expect(await bar()).toHaveTextContent('CEDARLAB and Cedarlab Inc'))
    release()
  })

  it('WHEN his answer fails to save THEN the payer is asked about again', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor], answers: [] }
    failingAnswer = northHarbor.payer_key
    fakeApi()
    openAt('/')

    await userEvent.click(within(await bar()).getByRole('button', { name: 'Yes, same payer' }))

    await waitFor(() => expect(calls).toContain('PUT /api/payers/NORTH%20HARBOR%20HEA'))
    expect(await bar()).toHaveTextContent('These might be the same payer: NORTH HARBOR HEA')
  })

  it('WHEN he answers two payers quickly and the first fails to save THEN only the first is asked again', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor, cedarlab], answers: [] }
    failingAnswer = northHarbor.payer_key
    let release = () => {}
    answerGate = new Promise((resolve) => (release = resolve))
    fakeApi()
    openAt('/')

    await userEvent.click(within(await bar()).getByRole('button', { name: 'Yes, same payer' }))
    await waitFor(async () => expect(await bar()).toHaveTextContent('CEDARLAB and Cedarlab Inc'))
    await userEvent.click(within(await bar()).getByRole('button', { name: 'Yes, same payer' }))
    release()

    await waitFor(() => expect(bodies['PUT /api/payers/CEDARLAB']).toEqual({ same: true }))
    await waitFor(async () => expect(await bar()).toHaveTextContent('These might be the same payer: NORTH HARBOR HEA'))
    expect(screen.getByRole('region', { name: 'Same payer?' })).not.toHaveTextContent('CEDARLAB')
  })

  it('WHEN he closes the bar THEN nothing is saved and it stays closed as he moves between pages', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor], answers: [] }
    fakeApi()
    openAt('/')

    await userEvent.click(within(await bar()).getByRole('button', { name: 'Not now' }))
    await userEvent.click(within(sidebar()).getByRole('link', { name: 'Transactions' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Transactions' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Same payer?' })).not.toBeInTheDocument()
    expect(Object.keys(bodies).some((call) => call.startsWith('PUT /api/payers'))).toBe(false)
  })

  it('WHEN no names look alike THEN there is no bar', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    fakeApi()
    openAt('/')

    await waitFor(() => expect(calls).toContain('GET /api/payers'))
    expect(screen.queryByRole('region', { name: 'Same payer?' })).not.toBeInTheDocument()
  })

  it('WHEN he says Yes on Transactions THEN the rows load again, so the payer’s name shows at once', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [northHarbor], answers: [] }
    fakeApi()
    openAt('/transactions')
    await screen.findByRole('table', { name: 'Transactions' })
    const loads = () => calls.filter((call) => call.startsWith('GET /api/transactions?')).length
    const before = loads()

    await userEvent.click(within(await bar()).getByRole('button', { name: 'Yes, same payer' }))

    await waitFor(() => expect(loads()).toBeGreaterThan(before))
  })

  it('WHEN Payers opens from Transactions THEN it lists who is waiting and what he said, and Undo asks again', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [cedarlab], answers: [{ ...northHarbor, same: true }] }
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Payers' }))
    const sheet = await screen.findByRole('dialog', { name: 'Payers' })
    expect(within(sheet).getByRole('list', { name: 'Waiting for you' })).toHaveTextContent('CEDARLAB and Cedarlab Inc')
    const answered = within(sheet).getByRole('list', { name: 'Your answers' })
    expect(answered).toHaveTextContent('NORTH HARBOR HEA')
    expect(answered).toHaveTextContent('Same payer')
    await userEvent.click(within(answered).getByRole('button', { name: 'Undo NORTH HARBOR HEA' }))

    await waitFor(() => expect(calls).toContain('DELETE /api/payers/NORTH%20HARBOR%20HEA'))
    await waitFor(() => expect(within(sheet).queryByRole('list', { name: 'Your answers' })).not.toBeInTheDocument())
    expect(within(sheet).getByRole('list', { name: 'Waiting for you' })).toHaveTextContent('NORTH HARBOR HEA')
  })

  it('WHEN he presses Undo and the save is still on its way THEN the payer is waiting for him again at once', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [], answers: [{ ...northHarbor, same: false }] }
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Payers' }))
    const sheet = await screen.findByRole('dialog', { name: 'Payers' })
    let release = () => {}
    answerGate = new Promise((resolve) => (release = resolve))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Undo NORTH HARBOR HEA' }))

    await waitFor(() => expect(within(sheet).getByRole('list', { name: 'Waiting for you' })).toHaveTextContent('NORTH HARBOR HEA'))
    expect(within(sheet).queryByRole('list', { name: 'Your answers' })).not.toBeInTheDocument()
    release()
  })

  it('WHEN Payers opens before his payers have loaded THEN it shows they are loading', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    let release = () => {}
    payersGate = new Promise((resolve) => (release = resolve))
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Payers' }))

    expect(within(await screen.findByRole('dialog', { name: 'Payers' })).getByLabelText('Loading payers')).toBeInTheDocument()
    release()
  })

  it('WHEN his payers can’t load THEN the sheet says so', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payersFail = true
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Payers' }))

    expect(await within(await screen.findByRole('dialog', { name: 'Payers' })).findByText("Couldn't load your payers. Press Refresh to try again.")).toBeInTheDocument()
  })

  it('WHEN he answers from the sheet THEN it is saved like the bar’s answer', async () => {
    ledger = { bank_links: [platypus], accounts: [checking] }
    payers = { suggestions: [cedarlab], answers: [] }
    fakeApi()
    openAt('/transactions')

    await userEvent.click(await screen.findByRole('button', { name: 'Payers' }))
    const waiting = within(await screen.findByRole('dialog', { name: 'Payers' })).getByRole('list', { name: 'Waiting for you' })
    await userEvent.click(within(waiting).getByRole('button', { name: 'Yes, same payer' }))

    await waitFor(() => expect(bodies['PUT /api/payers/CEDARLAB']).toEqual({ same: true }))
  })
})
