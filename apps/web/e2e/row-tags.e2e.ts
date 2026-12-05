import { expect, test, type Page } from '@playwright/test'

const LONG_NAME = 'AUTOMATIC PAYMENT - THANK YOU FOR YOUR PAYMENT TO THE CARD ENDING 3333'

const stream = {
  id: 'rs-long',
  account_name: 'Plaid Credit Card',
  direction: 'outflow',
  description: LONG_NAME,
  merchant_name: null,
  frequency: 'MONTHLY',
  average_amount: '-2078.50',
  monthly_amount: '-2078.50',
  iso_currency_code: 'USD',
  last_date: '2026-11-19',
  predicted_next_date: '2026-12-19',
  category: 'TRANSFER_OUT',
  is_transfer: true,
}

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
  await page.route('**/api/recurring', (route) =>
    route.fulfill({ json: { streams: [stream], monthly_in: '0.00', monthly_out: '0.00' } }),
  )
  await page.route('**/api/liabilities', (route) => route.fulfill({ json: { liabilities: [bill] } }))
}

async function expectTagClearOfAmount(page: Page, region: string, tag: string, amount: string) {
  const row = page.getByRole('region', { name: region }).getByRole('listitem').first()
  const tagBox = (await row.getByText(tag, { exact: true }).boundingBox())!
  const amountBox = (await row.getByText(amount).boundingBox())!
  expect(tagBox.x + tagBox.width).toBeLessThanOrEqual(amountBox.x)
}

test('WHEN a transfer has a long name THEN its Transfer tag still shows in full, before the amount', async ({ page }) => {
  await answerWith(page)
  await page.goto('/recurring')

  await expectTagClearOfAmount(page, 'Recurring', 'Transfer', '-$2,078.50')
})

test('WHEN an overdue bill has a long name THEN its Overdue tag still shows in full, before the amount', async ({ page }) => {
  await answerWith(page)
  await page.goto('/bills')

  await expectTagClearOfAmount(page, 'Bills', 'Overdue', '$640.50')
})
