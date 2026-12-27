import { expect, test, type Page } from '@playwright/test'

const bill = {
  account_id: 'a-long',
  account_name: 'Plaid Business Credit Card With A Very Long Name Indeed',
  mask: '9999',
  institution_name: 'First Platypus Bank',
  kind: 'credit',
  minimum_payment: '35.00',
  next_payment_due_date: '2026-12-04',
  last_statement_balance: '640.50',
  interest_rate_percent: '29.99',
  is_overdue: true,
  iso_currency_code: 'USD',
}

async function answerWith(page: Page) {
  await page.route('**/api/liabilities', (route) => route.fulfill({ json: { liabilities: [bill] } }))
}

async function expectTagClearOfAmount(page: Page, region: string, tag: string, amount: string) {
  const row = page.getByRole('region', { name: region }).getByRole('listitem').first()
  const tagBox = (await row.getByText(tag, { exact: true }).boundingBox())!
  const amountBox = (await row.getByText(amount).boundingBox())!
  expect(tagBox.x + tagBox.width).toBeLessThanOrEqual(amountBox.x)
}

test('WHEN an overdue bill has a long name THEN its Overdue tag still shows in full, before the amount', async ({ page }) => {
  await answerWith(page)
  await page.goto('/bills')

  await expectTagClearOfAmount(page, 'Bills', 'Overdue', '$640.50')
})
