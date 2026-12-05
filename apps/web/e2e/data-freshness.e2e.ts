import { expect, test } from '@playwright/test'

// Runs on the local stack's own data. Opening Transactions records a visit, as any visit does; nothing else is written.

type Ledger = { bank_links: { id: string; plaid_checked_at: string | null }[] }

const isPath = (path: string) => (url: URL) => url.pathname === path

test('WHEN Transactions opens THEN it reads the last visit first, then records this one', async ({ page }) => {
  const order: string[] = []
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === '/api/transactions/seen') order.push(request.method())
  })
  const recorded = page.waitForResponse((response) => response.request().method() === 'POST' && isPath('/api/transactions/seen')(new URL(response.url())))

  await page.goto('/transactions')

  expect((await recorded).status()).toBe(204)
  expect(order.slice(0, 2)).toEqual(['GET', 'POST'])
})

test('WHEN a row arrived after the last visit THEN it is tagged New and older rows are not', async ({ page }, info) => {
  // Nothing on this copy was first seen after a visit yet, so the answer is changed: the last visit is a day ago and
  // the newest row was first seen just now.
  const lastVisit = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString()
  await page.route(isPath('/api/transactions/seen'), (route) =>
    route.request().method() === 'GET' ? route.fulfill({ json: { seen_at: lastVisit } }) : route.fulfill({ status: 204 }),
  )
  await page.route(isPath('/api/transactions'), async (route) => {
    const response = await route.fetch()
    const body = await response.json()
    body.transactions = body.transactions.map((row: { first_seen_at: string | null }, i: number) => ({
      ...row,
      first_seen_at: i === 0 ? new Date().toISOString() : null,
    }))
    await route.fulfill({ response, json: body })
  })

  await page.goto('/transactions')

  const rows = page.getByRole('table', { name: 'Transactions' }).locator('tbody tr')
  // Beside the name on a wide screen; under it on a phone.
  const tags = rows.getByText(/^New/).filter({ visible: true })
  await expect(rows.first().getByText(/^New/).filter({ visible: true })).toHaveCount(1)
  await expect(tags).toHaveCount(1)
  await page.screenshot({ path: `e2e/results/freshness-new-${info.project.name}.png` })
})

test('WHEN a row opens THEN the sheet says when MoneyThread first saw it and when Plaid last reached its bank', async ({ page }, info) => {
  await page.goto('/transactions')
  await page.getByRole('table', { name: 'Transactions' }).locator('tbody tr').first().click()

  const sheet = page.getByRole('dialog')
  const seen = sheet.locator('div', { has: page.locator('dt', { hasText: 'Seen by MoneyThread' }) }).last().locator('dd')
  await expect(seen).toHaveText(/^(Not recorded|\w{3} \d{1,2}, \d{4}, \d{1,2}:\d{2}\s?[AP]M)$/)
  await expect(sheet.locator('dt', { hasText: 'Plaid checked' })).toBeVisible()
  await sheet.locator('dt', { hasText: 'Plaid checked' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: `e2e/results/freshness-sheet-${info.project.name}.png` })
})

test('WHEN Accounts opens THEN each bank Plaid has reached says how long ago', async ({ page }, info) => {
  const ledgerResponse = page.waitForResponse((response) => isPath('/api/ledger')(new URL(response.url())))
  await page.goto('/accounts')
  const ledger = (await (await ledgerResponse).json()) as Ledger
  const reached = ledger.bank_links.filter((bank) => bank.plaid_checked_at !== null).length

  expect(reached).toBeGreaterThan(0)
  await expect(page.getByText(/^Plaid checked (just now|\d+ min ago|\d+ h ago|\d+ days? ago)$/)).toHaveCount(reached)
  await page.screenshot({ path: `e2e/results/freshness-accounts-${info.project.name}.png` })
})
