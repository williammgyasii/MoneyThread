import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Runs on the local stack's own data (prod-copy). Tests that set a budget run on the wide screen only and put every
// category's budget back as it was in afterAll.

type Line = { category: { id: string; name: string; type: string }; amount?: string; actual: string; suggested?: string | null }
type Sheet = { month: string; budgeted: Line[]; not_budgeted: Line[] }

const usd = (amount: string) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(Number(amount))

async function sheetOf(request: APIRequestContext): Promise<Sheet> {
  return (await (await request.get('/api/budget')).json()) as Sheet
}

async function putBudget(request: APIRequestContext, categoryId: string, amount: string | null) {
  expect((await request.put(`/api/categories/${categoryId}/budget`, { data: { amount } })).status()).toBe(200)
}

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

// The categories with no budget fold away once any other has one.
async function openBudget(page: Page) {
  await page.goto('/budget')
  await unfold(page)
}

async function unfold(page: Page) {
  const fold = page.getByRole('button', { name: /without a budget/ })
  await expect(fold).toBeVisible({ timeout: 15_000 })
  if ((await fold.getAttribute('aria-expanded')) === 'false') await fold.click()
}

// Puts `category`'s budget back as `before` had it, and checks every budgeted category matches `before` again.
async function restore(request: APIRequestContext, before: Sheet, category: Line['category']) {
  const was = new Map(before.budgeted.map((line) => [line.category.id, line.amount!]))
  await putBudget(request, category.id, was.get(category.id) ?? null)
  const after = await sheetOf(request)
  expect(after.budgeted.map((line) => [line.category.id, line.amount])).toEqual(before.budgeted.map((line) => [line.category.id, line.amount]))
}

const biggestExpense = (sheet: Sheet) => sheet.not_budgeted.find((line) => line.category.type === 'expense' && Number(line.actual) > 0)!

test.describe('Group 1: he sets a budget and sees it against the month', () => {
  test.describe.configure({ mode: 'serial' })
  let before: Sheet
  let chosen: Line

  test.beforeAll(async ({ request }) => {
    before = await sheetOf(request)
    // It has spending to show against the amount.
    chosen = biggestExpense(before)
  })

  test.afterAll(async ({ request }, info) => {
    if (info.project.name !== 'phone') await restore(request, before, chosen.category)
  })

  test('WHEN he opens Budget THEN this month lists his categories with no budget and what went through each', async ({ page }, info) => {
    await page.goto(info.project.name === 'phone' ? '/budget' : '/')
    if (info.project.name !== 'phone') await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Budget' }).click()

    await expect(page.getByRole('heading', { level: 1, name: 'Budget' })).toBeVisible()
    await unfold(page)
    const row = region(page, 'Not budgeted').getByRole('listitem', { name: chosen.category.name, exact: true })
    await expect(row).toContainText(usd(chosen.actual))
    await page.screenshot({ path: `e2e/results/budgets-page-${info.project.name}.png`, fullPage: true })
  })

  test('WHEN he sets 300 on his biggest expense THEN it moves into Expenses as spent of $300.00, and stays after a reload', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await openBudget(page)
    await page.getByRole('button', { name: `Set budget for ${chosen.category.name}`, exact: true }).click()
    await page.getByRole('textbox', { name: `Budget for ${chosen.category.name}`, exact: true }).fill('300')
    await page.getByRole('button', { name: 'Save' }).click()

    const line = region(page, 'Expenses').getByRole('listitem', { name: chosen.category.name, exact: true })
    await expect(line).toContainText(`${usd(chosen.actual)} of $300.00`)
    await expect(region(page, 'This month')).toContainText('Spent')
    await page.reload()
    await expect(line).toContainText(`of $300.00`)
    await page.screenshot({ path: `e2e/results/budgets-set-${info.project.name}.png`, fullPage: true })
  })

  test('WHEN he changes it to 275.5 and then clears it THEN it reads $275.50, and cleared it is back in Not budgeted', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/budget')
    await page.getByRole('button', { name: `Change budget for ${chosen.category.name}`, exact: true }).click()
    await page.getByRole('textbox', { name: `Budget for ${chosen.category.name}`, exact: true }).fill('275.5')
    await page.getByRole('button', { name: 'Save' }).click()
    const line = region(page, 'Expenses').getByRole('listitem', { name: chosen.category.name, exact: true })
    await expect(line).toContainText('of $275.50')

    await page.getByRole('button', { name: `Change budget for ${chosen.category.name}`, exact: true }).click()
    await page.getByRole('button', { name: 'Clear budget' }).click()
    await unfold(page)
    await expect(region(page, 'Not budgeted').getByRole('listitem', { name: chosen.category.name, exact: true })).toBeVisible()
  })

  test('WHEN he types 0 THEN it says what an amount looks like and nothing is saved', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'the same box as on the wide screen')
    const puts: string[] = []
    page.on('request', (request) => {
      if (request.method() === 'PUT') puts.push(request.url())
    })
    await openBudget(page)
    await page.getByRole('button', { name: `Set budget for ${chosen.category.name}`, exact: true }).click()
    await page.getByRole('textbox', { name: `Budget for ${chosen.category.name}`, exact: true }).fill('0')
    await page.getByRole('button', { name: 'Save' }).click()

    await expect(page.getByRole('alert')).toHaveText('Type an amount above $0, like 300 or 300.50.')
    expect(puts).toEqual([])
  })
})

test.describe('Group 2: each row says where it stands', () => {
  test.describe.configure({ mode: 'serial' })
  let before: Sheet
  let chosen: Line

  test.beforeAll(async ({ request }) => {
    before = await sheetOf(request)
    chosen = biggestExpense(before)
  })

  test.afterAll(async ({ request }, info) => {
    if (info.project.name !== 'phone') await restore(request, before, chosen.category)
  })

  test('WHEN his biggest expense gets a budget of half what it has spent THEN its bar is red and it reads over', async ({ page, request }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    const half = Math.floor(Number(chosen.actual) / 2).toFixed(2)
    await putBudget(request, chosen.category.id, half)
    await page.goto('/budget')

    const line = region(page, 'Expenses').getByRole('listitem', { name: chosen.category.name, exact: true })
    await expect(line.getByRole('meter')).toHaveAttribute('data-standing', 'over')
    await expect(line).toContainText(`${usd((Number(chosen.actual) - Number(half)).toFixed(2))} over`)
    await expect(line.getByRole('meter').locator('div')).toHaveCSS('background-color', 'rgb(200, 68, 58)')
    await page.screenshot({ path: `e2e/results/budgets-over-${info.project.name}.png` })
  })

  test('WHEN the budget is far above what it has spent THEN its bar is green', async ({ page, request }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await putBudget(request, chosen.category.id, '100000.00')
    await page.goto('/budget')

    const line = region(page, 'Expenses').getByRole('listitem', { name: chosen.category.name, exact: true })
    await expect(line.getByRole('meter')).toHaveAttribute('data-standing', 'on_track')
    await expect(line.getByRole('meter').locator('div')).toHaveCSS('background-color', 'rgb(31, 143, 99)')
  })
})

test.describe('Group 3: a new budget is prefilled', () => {
  test('WHEN he opens Set budget on his biggest expense THEN the box holds the larger month, in whole dollars', async ({ page, request }, info) => {
    test.skip(info.project.name === 'phone', 'the same box as on the wide screen')
    const chosen = biggestExpense(await sheetOf(request))

    expect(Number(chosen.suggested)).toBeGreaterThanOrEqual(Math.ceil(Number(chosen.actual)))
    await openBudget(page)
    await page.getByRole('button', { name: `Set budget for ${chosen.category.name}`, exact: true }).click()

    await expect(page.getByRole('textbox', { name: `Budget for ${chosen.category.name}`, exact: true })).toHaveValue(String(Number(chosen.suggested)))
    await page.keyboard.press('Escape')
    await page.screenshot({ path: `e2e/results/budgets-prefill-${info.project.name}.png` })
  })
})

test.describe('Group 4: he steps between months', () => {
  test.describe.configure({ mode: 'serial' })
  let before: Sheet
  let chosen: Line

  test.beforeAll(async ({ request }) => {
    before = await sheetOf(request)
    chosen = biggestExpense(before)
  })

  test.afterAll(async ({ request }, info) => {
    if (info.project.name !== 'phone') await restore(request, before, chosen.category)
  })

  test('WHEN he steps back to last month THEN the address keeps it, a reload stays there, and its bars are green or red', async ({ page, request }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await putBudget(request, chosen.category.id, '300.00')
    const lastMonth = new Date(Number(before.month.slice(0, 4)), Number(before.month.slice(5, 7)) - 2, 1)
    const monthParam = `${lastMonth.getFullYear()}-${String(lastMonth.getMonth() + 1).padStart(2, '0')}`
    const title = lastMonth.toLocaleString('en-US', { month: 'long', year: 'numeric' })

    await page.goto('/budget')
    const months = page.getByRole('radiogroup', { name: 'Month' }).getByRole('radio')
    await expect(months.first()).toBeChecked()
    await months.nth(1).click()
    await expect(page).toHaveURL(new RegExp(`/budget\\?month=${monthParam}$`))
    await expect(region(page, title)).toBeVisible()
    await page.reload()

    await expect(region(page, title)).toBeVisible()
    const meter = region(page, 'Expenses').getByRole('listitem', { name: chosen.category.name, exact: true }).getByRole('meter')
    await expect(meter).toHaveAttribute('data-standing', /^(on_track|over)$/)
    await expect(page.getByRole('meter').and(page.locator('[data-standing="ahead"]'))).toHaveCount(0)
    await page.screenshot({ path: `e2e/results/budgets-last-month-${info.project.name}.png`, fullPage: true })
  })

  test('WHEN a month after this one is asked for THEN the API refuses it', async ({ request }) => {
    const [year, month] = before.month.split('-').map(Number)
    const next = month === 12 ? `${year + 1}-01` : `${year}-${String(month + 1).padStart(2, '0')}`

    expect((await request.get(`/api/budget?month=${next}`)).status()).toBe(422)
  })
})
