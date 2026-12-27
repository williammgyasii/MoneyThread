import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Runs on prod-copy with one of his own names: the newest payment out that isn't recurring yet. The tests that save run
// on the wide screen only, and the mark they make is removed in afterAll, so the run leaves his list as it found it.
type Row = { id: string; shown_name: string; amount: string; date: string; pending: boolean }
type Stream = { id: string; shown_name: string; direction: string; yours: boolean; purpose: string | null; predicted_next_date: string | null }
type Recurring = { streams: Stream[]; hidden: Stream[] }

const PURPOSE = 'Playwright: for my sister'

let before: Recurring
let chosen: Row

const recurringOf = async (request: APIRequestContext) => (await (await request.get('/api/recurring')).json()) as Recurring
const idsOf = (recurring: Recurring) => [...recurring.streams, ...recurring.hidden].map((stream) => stream.id).sort()

async function removeTheMark(request: APIRequestContext) {
  const { streams, hidden } = await recurringOf(request)
  for (const mark of [...streams, ...hidden].filter((stream) => stream.yours && stream.purpose === PURPOSE)) {
    expect((await request.delete(`/api/recurring/${mark.id}`)).status()).toBe(204)
  }
}

async function openMenu(page: Page) {
  await page.goto(`/transactions?q=${encodeURIComponent(chosen.shown_name)}`)
  const more = page.getByRole('table', { name: 'Transactions' }).getByRole('button', { name: `More for ${chosen.shown_name}`, exact: true }).first()
  await more.click()
}

test.describe('Make a transaction recurring', () => {
  test.describe.configure({ mode: 'serial' })

  test.beforeAll(async ({ request }) => {
    await removeTheMark(request)
    before = await recurringOf(request)
    const known = new Set([...before.streams, ...before.hidden].map((stream) => stream.shown_name))
    const { transactions } = (await (await request.get('/api/transactions', { params: { page_size: 200 } })).json()) as { transactions: Row[] }
    const times = (row: Row) => transactions.filter((other) => other.shown_name === row.shown_name).length
    chosen = transactions.find((row) => Number(row.amount) < 0 && !row.pending && !known.has(row.shown_name) && times(row) === 1)!
  })

  test.afterAll(async ({ request }) => {
    await removeTheMark(request)
    expect(idsOf(await recurringOf(request))).toEqual(idsOf(before))
  })

  test('WHEN he opens ⋯ on a payment that isn’t recurring THEN Make recurring opens on Monthly, inside the screen', async ({ page }, info) => {
    await openMenu(page)
    await page.getByRole('menuitem', { name: 'Make recurring' }).click()

    const howOften = page.getByRole('combobox', { name: 'How often' })
    await expect(howOften).toHaveValue('MONTHLY')
    const box = (await page.getByRole('button', { name: 'Make recurring' }).boundingBox())!
    expect(box.x + box.width).toBeLessThanOrEqual(page.viewportSize()!.width)
    await page.screenshot({ path: `e2e/results/make-recurring-form-${info.project.name}.png` })
  })

  test('WHEN he saves it THEN it says when the next is due, and Recurring shows it with what it’s for', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await openMenu(page)
    await page.getByRole('menuitem', { name: 'Make recurring' }).click()
    await page.getByRole('textbox', { name: 'What’s it for?' }).fill(PURPOSE)
    await page.getByRole('button', { name: 'Make recurring' }).click()
    await expect(page.getByRole('status').filter({ hasText: 'is on Recurring. Next one:' })).toBeVisible({ timeout: 15_000 })
    await page.screenshot({ path: 'e2e/results/make-recurring-saved.png' })

    await page.goto('/recurring')
    const calendar = page.getByRole('region', { name: 'Recurring calendar' })
    const today = new Date()
    const paidThisMonth = chosen.date.slice(0, 7) === `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
    test.skip(!paidThisMonth, 'the newest such payment is from an earlier month')
    await calendar.getByRole('button', { name: new RegExp(`^${Number(chosen.date.slice(8))} .*due`) }).click()
    const line = page.getByRole('list', { name: 'Due' }).getByRole('listitem').filter({ hasText: PURPOSE })
    await expect(line).toContainText(chosen.shown_name)
    await expect(line).toContainText('Monthly')
    await expect(line).toContainText('Paid')
    await page.screenshot({ path: 'e2e/results/make-recurring-day.png', fullPage: true })

    await page.getByRole('button', { name: 'Next month' }).click()
    await expect(calendar.getByText(chosen.shown_name).first()).toBeVisible({ timeout: 15_000 })
  })

  test('WHEN he opens ⋯ on it again THEN Edit recurring keeps his words, and Stop recurring moves it to Hidden', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await openMenu(page)
    await page.getByRole('menuitem', { name: 'Edit recurring' }).click()
    await expect(page.getByRole('textbox', { name: 'What’s it for?' })).toHaveValue(PURPOSE)
    await page.keyboard.press('Escape')

    await openMenu(page)
    const stopped = page.waitForResponse((response) => response.request().method() === 'PUT' && response.url().endsWith('/answer'))
    await page.getByRole('menuitem', { name: 'Stop recurring' }).click()
    expect((await stopped).status()).toBe(204)

    await page.goto('/recurring')
    await page.getByRole('button', { name: /^Hidden/ }).click()
    await expect(page.getByRole('list', { name: 'Not recurring' })).toContainText(chosen.shown_name)
  })

  test('WHEN he removes it from Hidden THEN ⋯ offers Make recurring again', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/recurring')
    await page.getByRole('button', { name: /^Hidden/ }).click()
    const removed = page.waitForResponse((response) => response.request().method() === 'DELETE')
    await page.getByRole('button', { name: `Remove ${chosen.shown_name}`, exact: true }).click()
    expect((await removed).status()).toBe(204)

    await openMenu(page)
    await expect(page.getByRole('menuitem', { name: 'Make recurring' })).toBeVisible()
    await expect(page.getByRole('menuitem', { name: 'Stop recurring' })).toHaveCount(0)
  })
})
