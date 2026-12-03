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
    data: { ...plaidCredentials(), institution_id: FIRST_PLATYPUS, initial_products: ['transactions'] },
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
  await page.goto('/')

  const accounts = page.getByRole('region', { name: 'Accounts' })
  await expect(accounts.getByRole('heading', { name: 'First Platypus Bank' }).first()).toBeVisible()
  await expect(accounts.getByText('Plaid Checking ••0000').first()).toBeVisible()
  await expect(accounts.getByText(/^-\$[\d,]+\.\d\d$/).first()).toBeVisible()

  const transactions = page.getByRole('region', { name: 'Transactions' }).getByRole('listitem')
  await expect(transactions.first()).toBeVisible()
  expect(await transactions.count()).toBeGreaterThan(10)
  await expect(transactions.filter({ hasText: /\+\$/ }).first()).toBeVisible()
  await expect(transactions.filter({ hasText: /-\$/ }).first()).toBeVisible()

  await page.screenshot({ path: info.outputPath('ledger.png'), fullPage: true })
})

test('WHEN Link a bank is pressed THEN Plaid Link opens', async ({ page }) => {
  await page.goto('/')

  await page.getByRole('button', { name: 'Link a bank' }).click()

  await expect(page.locator('iframe[id^="plaid-link-iframe"]')).toBeVisible({ timeout: 30_000 })
})
