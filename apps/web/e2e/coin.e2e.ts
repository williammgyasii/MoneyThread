import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Runs on the local stack's own data, against the real model; nothing is written. The model's wording changes from
// run to run, so each test checks the number (the same one the page shows), not the sentence.

type Totals = { types: { type: string; categories: { id: string; total: string }[] }[] }
type Categories = { types: { type: string; categories: { id: string; name: string }[] }[] }

const CATEGORY = 'Eating out'
const MONTH = '2026-11'
const QUESTION = `How much did I spend on ${CATEGORY} in November?`
// A model answer takes a few seconds; a slow one up to the API's own 20 s per piece.
const ANSWERED_WITHIN_MS = 45_000

function coin(page: Page) {
  return page.getByRole('complementary', { name: 'Coin' })
}

async function openCoin(page: Page) {
  await page.getByRole('button', { name: 'Ask Coin' }).click()
  await expect(coin(page).getByRole('textbox', { name: 'Ask Coin' })).toBeFocused()
}

async function ask(page: Page, question: string) {
  await coin(page).getByRole('textbox', { name: 'Ask Coin' }).fill(question)
  await coin(page).getByRole('textbox', { name: 'Ask Coin' }).press('Enter')
}

/** What the Categories page shows for the category that month, as an answer writes it: -31.24 → $31.24. */
async function categoriesNumber(request: APIRequestContext, name: string, month: string): Promise<string> {
  const categories = (await (await request.get('/api/categories')).json()) as Categories
  const id = categories.types.flatMap((kind) => kind.categories).find((category) => category.name === name)?.id
  expect(id, `a category named ${name}`).toBeDefined()
  const totals = (await (await request.get(`/api/categories/totals?month=${month}`)).json()) as Totals
  const total = totals.types.flatMap((kind) => kind.categories).find((category) => category.id === id)?.total ?? '0.00'
  return `$${Math.abs(Number(total)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

test(`WHEN he asks "${QUESTION}" THEN the answer holds the Categories page's number and names the page`, async ({ page, request }, info) => {
  const number = await categoriesNumber(request, CATEGORY, MONTH)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/transactions')
  await openCoin(page)

  await ask(page, QUESTION)

  await expect(coin(page).getByText('How I got this: Categories, November 2026')).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  // The total is in the answer's first line and again in its list.
  await expect(coin(page).getByText(number, { exact: false }).first()).toBeVisible()
  await expect(coin(page).getByText('From your own pages; not financial advice.')).toBeVisible()
  // Assertions can't see the look; the picture is for review.
  await page.screenshot({ path: `e2e/results/coin-${info.project.name}.png` })
})

test('WHEN December is tagged on Transactions and the question names no month THEN the answer is December\'s, from the page', async ({ page, request }) => {
  const number = await categoriesNumber(request, CATEGORY, '2026-12')
  await page.goto('/transactions?month=2026-12')
  await openCoin(page)

  await ask(page, `How much did I spend on ${CATEGORY}?`)

  await expect(coin(page).getByText('How I got this: Categories, December 2026 (the month on your page)')).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  // The total is in the answer's first line and again in its list.
  await expect(coin(page).getByText(number, { exact: false }).first()).toBeVisible()
})

test('WHEN he asks about December and then "And in November?" THEN the follow-up holds November\'s number', async ({ page, request }) => {
  const november = await categoriesNumber(request, CATEGORY, MONTH)
  await page.goto('/transactions')
  await openCoin(page)
  await ask(page, `How much did I spend on ${CATEGORY} in December?`)
  await expect(coin(page).getByText('How I got this: Categories, December 2026', { exact: true })).toBeVisible({ timeout: ANSWERED_WITHIN_MS })

  await ask(page, 'And in November?')

  await expect(coin(page).getByText('How I got this: Categories, November 2026', { exact: true })).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  await expect(coin(page).getByText(november, { exact: false }).first()).toBeVisible()
})

test('WHEN December is tagged and the question names November THEN the answer is November\'s', async ({ page, request }) => {
  const number = await categoriesNumber(request, CATEGORY, MONTH)
  await page.goto('/transactions?month=2026-12')
  await openCoin(page)

  await ask(page, QUESTION)

  await expect(coin(page).getByText('How I got this: Categories, November 2026', { exact: true })).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  // The total is in the answer's first line and again in its list.
  await expect(coin(page).getByText(number, { exact: false }).first()).toBeVisible()
})

test('WHEN he goes from Transactions to Budget THEN Coin stays open with its answer', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'On a phone Coin covers the page; moving under it is a desktop thing')
  await page.goto('/transactions')
  await openCoin(page)
  await ask(page, QUESTION)
  await expect(coin(page).getByText(/How I got this/)).toBeVisible({ timeout: ANSWERED_WITHIN_MS })

  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Budget' }).click()

  await expect(page.getByRole('heading', { level: 1, name: 'Budget' })).toBeVisible()
  await expect(coin(page).getByText(/How I got this/)).toBeVisible()
})

test('WHEN Coin is not answering THEN it says so and his question goes back in the box', async ({ page }) => {
  await page.route('**/api/coin', (route) => route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"Coin isn\'t answering right now"}' }))
  await page.goto('/transactions')
  await openCoin(page)

  await ask(page, QUESTION)

  await expect(coin(page).getByRole('alert')).toHaveText("Coin isn't answering right now. Try again in a minute.")
  await expect(coin(page).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue(QUESTION)
  await expect(coin(page).getByRole('button', { name: 'What did I spend the most on this month?' })).toBeVisible()
})

test("WHEN the day's questions are used up THEN it says Coin is back tomorrow and his question goes back in the box", async ({ page }) => {
  await page.route('**/api/coin', (route) => route.fulfill({ status: 429, contentType: 'application/json', body: '{"detail":"That\'s today\'s 50 questions. Coin is back tomorrow."}' }))
  await page.goto('/transactions')
  await openCoin(page)

  await ask(page, QUESTION)

  await expect(coin(page).getByRole('alert')).toHaveText("That's today's 50 questions. Coin is back tomorrow.")
  await expect(coin(page).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue(QUESTION)
})

test('WHEN he presses Enter THEN his question shows at once and Coin shows it is thinking, then the answer comes', async ({ page }) => {
  await page.goto('/transactions')
  await openCoin(page)

  await ask(page, QUESTION)

  await expect(coin(page).getByText(QUESTION)).toBeVisible({ timeout: 1_000 })
  await expect(coin(page).getByRole('status', { name: 'Coin is thinking' })).toBeVisible({ timeout: 1_000 })
  await expect(coin(page).getByRole('textbox', { name: 'Ask Coin' })).toHaveValue('')
  await expect(coin(page).getByText(/How I got this/)).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  await expect(coin(page).getByRole('status', { name: 'Coin is thinking' })).toHaveCount(0)
})

test('WHEN he asks how much he spent last month THEN the bold total is the Categories page\'s, with a list of where it went', async ({ page, request }, info) => {
  const totals = (await (await request.get(`/api/categories/totals?month=${MONTH}`)).json()) as { types: { type: string; total: string }[] }
  const spent = Math.abs(Number(totals.types.find((kind) => kind.type === 'expense')?.total))
  const number = `$${spent.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
  await page.goto('/transactions')
  await openCoin(page)

  // Today is in December on the local stack, so last month is MONTH.
  await ask(page, 'How much did I spend last month?')

  await expect(coin(page).locator('strong', { hasText: number }).first()).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  await expect(coin(page).getByRole('list').first().getByRole('listitem').first()).toBeVisible()
  await expect(coin(page)).not.toContainText('**')
  await page.screenshot({ path: `e2e/results/coin-breakdown-${info.project.name}.png` })
})

test('WHEN he closes Coin and opens it again THEN the conversation is there, and New clears it', async ({ page }) => {
  await page.goto('/transactions')
  await openCoin(page)
  await ask(page, QUESTION)
  await expect(coin(page).getByText(/How I got this/)).toBeVisible({ timeout: ANSWERED_WITHIN_MS })

  await coin(page).getByRole('button', { name: 'Close Coin' }).click()
  await openCoin(page)

  await expect(coin(page).getByText(QUESTION)).toBeVisible()
  await expect(coin(page).getByText(/How I got this/)).toBeVisible()
  await coin(page).getByRole('button', { name: 'New conversation' }).click()
  await expect(coin(page).getByText(QUESTION)).toHaveCount(0)
  await expect(coin(page).getByRole('button', { name: 'What did I spend the most on this month?' })).toBeVisible()
})

function dollars(amount: string): string {
  return `$${Math.abs(Number(amount)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

test('WHEN he asks what is left in his budget on the Budget page THEN the answer holds the Budget page\'s number', async ({ page, request }) => {
  const budget = (await (await request.get('/api/budget')).json()) as { totals: { expense: { left: string } } }
  const left = dollars(budget.totals.expense.left)
  await page.goto('/budget')
  await openCoin(page)

  await ask(page, 'How much is left in my budget this month?')

  await expect(coin(page).getByText(/How I got this: Budget, /)).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  await expect(coin(page).getByText(left, { exact: false }).first()).toBeVisible()
})

test('WHEN he asks "how much are these?" on Transactions searched for uber in December THEN the answer is the page\'s rows\' money out', async ({ page, request }) => {
  const rows = (await (await request.get('/api/transactions?month=2026-12&q=uber&page_size=200')).json()) as { transactions: { amount: string }[] }
  const out = rows.transactions.map((row) => Number(row.amount)).filter((amount) => amount < 0).reduce((sum, amount) => sum + amount, 0)
  test.skip(out === 0, 'No uber rows in December on this stack')
  await page.goto('/transactions?month=2026-12&q=uber')
  await openCoin(page)

  await ask(page, 'How much are these?')

  await expect(coin(page).getByText(/How I got this: Transactions/)).toBeVisible({ timeout: ANSWERED_WITHIN_MS })
  await expect(coin(page).getByText(dollars(out.toFixed(2)), { exact: false }).first()).toBeVisible()
})

test('WHEN he closes Coin THEN the page is all there is again', async ({ page }) => {
  await page.goto('/transactions')
  await openCoin(page)

  await coin(page).getByRole('button', { name: 'Close Coin' }).click()

  await expect(coin(page)).toHaveCount(0)
  await expect(page.getByRole('heading', { level: 1, name: 'Transactions' })).toBeVisible()
})
