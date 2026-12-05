import { readFileSync } from 'node:fs'
import { expect, request, test, type APIRequestContext } from '@playwright/test'

const API = 'http://localhost:8787'
const FIRST_PLATYPUS = 'ins_109508'

function plaidCredentials(): { client_id: string; secret: string } {
  const env = Object.fromEntries(
    readFileSync(new URL('../../api/.env', import.meta.url), 'utf8')
      .split('\n')
      .filter((line) => line.includes('='))
      .map((line) => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]),
  )
  return { client_id: env.PLAID_CLIENT_ID, secret: env.PLAID_SECRET }
}

let api: APIRequestContext
const createdBankLinks: string[] = []

test.beforeAll(async () => {
  api = await request.newContext({ baseURL: API })
  const plaid = await request.newContext()
  const created = await plaid.post('https://sandbox.plaid.com/sandbox/public_token/create', {
    data: { ...plaidCredentials(), institution_id: FIRST_PLATYPUS, initial_products: ['transactions', 'liabilities'] },
  })
  expect(created.ok()).toBeTruthy()
  const linked = await api.post('/api/bank-links', {
    data: {
      public_token: (await created.json()).public_token,
      institution_id: FIRST_PLATYPUS,
      institution_name: 'First Platypus Bank',
    },
  })
  expect(linked.status()).toBe(201)
  createdBankLinks.push((await linked.json()).bank_link.id)
  await api.post('/api/bank-links/sync')
})

test.afterAll(async () => {
  for (const id of createdBankLinks) {
    const removed = await api.delete(`/api/bank-links/${id}`)
    expect([204, 404]).toContain(removed.status())
  }
  const left = (await (await api.get('/api/ledger')).json()) as { bank_links: { id: string }[] }
  expect(left.bank_links.filter((bankLink) => createdBankLinks.includes(bankLink.id))).toEqual([])
})

test('WHEN a bank is linked THEN its accounts and transactions show, money out negative', async ({ page }, info) => {
  await page.goto('/accounts')

  const accounts = page.getByRole('region', { name: 'Accounts' })
  await expect(accounts.getByRole('heading', { name: 'First Platypus Bank' }).first()).toBeVisible()
  await expect(accounts.getByText('Plaid Checking ••0000').first()).toBeVisible()
  await expect(accounts.getByText(/^-\$[\d,]+\.\d\d$/).first()).toBeVisible()

  await page.goto('/transactions')
  const transactions = page.getByRole('region', { name: 'Transactions' }).getByRole('listitem')
  await expect(transactions.first()).toBeVisible()
  expect(await transactions.count()).toBeGreaterThan(10)
  await expect(transactions.filter({ hasText: /\+\$/ }).first()).toBeVisible()
  await expect(transactions.filter({ hasText: /-\$/ }).first()).toBeVisible()

  await page.screenshot({ path: info.outputPath('ledger.png'), fullPage: true })
})

test('WHEN balances were asked of the bank live THEN each account says as of when', async ({ page }) => {
  await page.goto('/accounts')

  const accounts = page.getByRole('region', { name: 'Accounts' })
  await expect(accounts.getByText(/as of [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M/).first()).toBeVisible()
})

test('WHEN the bank has cards and loans THEN Bills shows each with when it is due, the minimum and the rate', async ({ page }, info) => {
  await page.goto('/bills')

  const bills = page.getByRole('region', { name: 'Bills' }).getByRole('listitem')
  await expect(bills.first()).toBeVisible()
  await expect(bills.filter({ hasText: 'Credit card' }).filter({ hasText: /Due [A-Z][a-z]{2} \d{1,2}/ }).filter({ hasText: /min \$[\d,]+\.\d\d/ }).filter({ hasText: /% APR/ }).first()).toBeVisible()
  await expect(bills.filter({ hasText: 'Student loan' }).filter({ hasText: /% interest/ }).first()).toBeVisible()
  await expect(bills.filter({ hasText: 'Mortgage' }).first()).toBeVisible()

  await page.getByRole('region', { name: 'Bills' }).screenshot({ path: info.outputPath('bills.png') })
})

test('WHEN money comes and goes on a schedule THEN Recurring shows it with the monthly totals', async ({ page }, info) => {
  await page.goto('/recurring')

  const recurring = page.getByRole('region', { name: 'Recurring' })
  await expect(recurring.getByText(/^In \+?\$[\d,]+\.\d\d a month$/)).toBeVisible()
  await expect(recurring.getByText(/^Out -?\$[\d,]+\.\d\d a month$/)).toBeVisible()
  const streams = recurring.getByRole('listitem')
  await expect(streams.first()).toBeVisible()
  await expect(streams.filter({ hasText: /Weekly|Every 2 weeks|Twice a month|Monthly|Yearly|Irregular/ }).first()).toBeVisible()

  await recurring.screenshot({ path: info.outputPath('recurring.png') })
})

test('WHEN the Dashboard opens THEN net worth, cash flow, spending, the calendar and the newest transactions show', async ({ page }, info) => {
  await page.goto('/')

  const netWorth = page.getByRole('region', { name: 'Net worth' })
  await expect(netWorth.getByText(/^-?\$[\d,]+\.\d\d$/).first()).toBeVisible()
  await expect(netWorth.getByText(/^as of /)).toBeVisible()
  for (const label of ['Cash', 'Investments', 'Credit cards', 'Loans']) {
    await expect(netWorth.getByRole('link', { name: new RegExp(`^${label}`) })).toBeVisible()
  }
  await expect(page.getByRole('region', { name: 'This month' }).getByText(/\$[\d,]+\.\d\d/).first()).toBeVisible()
  await expect(page.getByRole('region', { name: 'Cash flow' }).getByRole('list', { name: 'Money in and out by month' }).getByRole('listitem')).toHaveCount(6)
  await expect(page.getByRole('region', { name: 'Cash flow' }).locator('.recharts-bar-rectangle path').first()).toBeVisible()
  await expect(page.getByRole('region', { name: 'Spending' })).toBeVisible()
  expect(await page.getByRole('region', { name: 'Calendar' }).getByRole('button', { name: /^\d+ / }).count()).toBeGreaterThanOrEqual(28)
  await expect(page.getByRole('region', { name: 'Recent transactions' }).getByRole('listitem')).toHaveCount(5)

  await page.screenshot({ path: info.outputPath('dashboard.png'), fullPage: true })
})

test('WHEN Link a bank is pressed THEN Plaid Link opens', async ({ page }) => {
  await page.goto('/')

  await page.getByRole('button', { name: 'Link a bank' }).click()

  await expect(page.locator('iframe[id^="plaid-link-iframe"]')).toBeVisible({ timeout: 30_000 })
})
