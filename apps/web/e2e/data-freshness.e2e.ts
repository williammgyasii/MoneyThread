import { expect, test } from '@playwright/test'

// Runs on the local stack's own data, and writes nothing. The New tag moved to own-categories.e2e.ts.

type Ledger = { bank_links: { id: string; plaid_checked_at: string | null }[] }

const isPath = (path: string) => (url: URL) => url.pathname === path

test('WHEN a row opens THEN the sheet says when MoneyThread first saw it and when Plaid last reached its bank', async ({ page }, info) => {
  await page.goto('/transactions')
  // The description, not the row's middle, which can be the Category cell and opens the picker instead.
  await page.getByRole('table', { name: 'Transactions' }).locator('tbody tr').first().locator('td').nth(1).click()

  const sheet = page.getByRole('dialog')
  const seen = sheet.locator('div', { has: page.locator('dt', { hasText: 'Seen by MoneyThread' }) }).last().locator('dd')
  await expect(seen).toHaveText(/^(Not recorded|\w{3} \d{1,2}, \d{4}, \d{1,2}:\d{2}\s?[AP]M)$/)
  await expect(sheet.locator('dt', { hasText: 'Plaid checked' })).toBeVisible()
  await sheet.locator('dt', { hasText: 'Plaid checked' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: `e2e/results/freshness-sheet-${info.project.name}.png` })
})

test('WHEN an account opens THEN it says how long ago Plaid reached its bank', async ({ page }, info) => {
  const ledgerResponse = page.waitForResponse((response) => isPath('/api/ledger')(new URL(response.url())))
  await page.goto('/accounts')
  const ledger = (await (await ledgerResponse).json()) as Ledger

  expect(ledger.bank_links.some((bank) => bank.plaid_checked_at !== null)).toBe(true)
  await page.getByRole('region', { name: 'Cash', exact: true }).getByRole('button').first().click()
  await expect(page.getByRole('dialog').getByText(/Plaid checked (just now|\d+ min ago|\d+ h ago|\d+ days? ago)/)).toBeVisible()
  await page.screenshot({ path: `e2e/results/freshness-accounts-${info.project.name}.png` })
})
