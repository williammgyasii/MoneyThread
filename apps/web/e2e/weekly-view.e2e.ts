import { expect, test, type Page } from '@playwright/test'

// Runs on prod-copy's real rows, so it reads its expectations from the API rather than fixed amounts. Reads only.
const MONTH = '2026-12'
const DECEMBER_WEEKS = ['Dec 1–6', 'Dec 7–13', 'Dec 14–20', 'Dec 21–27', 'Dec 28–31']

type Weeks = { weeks: { start: string; end: string; money_in: string; money_out: string; count: number }[] }
type Rows = { transactions: { date: string }[] }

const headers = (page: Page) => page.getByRole('table', { name: 'Transactions' }).locator('tr[data-week]')
const dollars = (amount: string) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', signDisplay: 'exceptZero' }).format(Number(amount))

test.describe('Week by week', () => {
  test('WHEN December is tagged THEN its five weeks are offered, Monday to Sunday', async ({ page }) => {
    await page.goto(`/transactions?month=${MONTH}`)

    await expect(page.getByRole('group', { name: 'Weeks' }).getByRole('button')).toHaveText(DECEMBER_WEEKS)
  })

  test('WHEN the rows run by date THEN each week with rows has a header adding up every row of that week', async ({ page, request }) => {
    const { weeks } = (await (await request.get(`/api/transactions/weeks?month=${MONTH}`)).json()) as Weeks
    await page.goto(`/transactions?month=${MONTH}`)

    const withRows = weeks.filter((week) => week.count > 0)
    await expect(headers(page).first()).toBeVisible()
    // Newest first, so the latest week leads; weeks whose rows haven't loaded yet have no header yet.
    const shown = await headers(page).count()
    expect(shown).toBeGreaterThan(0)
    for (const [index, week] of withRows.toReversed().slice(0, shown).entries()) {
      const header = headers(page).nth(index)
      await expect(header).toHaveAttribute('data-week', week.start)
      if (Number(week.money_in) !== 0) await expect(header).toContainText(`In ${dollars(week.money_in)}`)
      if (Number(week.money_out) !== 0) await expect(header).toContainText(`Out ${dollars(week.money_out)}`)
    }
  })

  test('WHEN he picks Dec 1–6 THEN only that week’s rows come back, and picking it again brings the month back', async ({ page }) => {
    await page.goto(`/transactions?month=${MONTH}`)
    const asked = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/transactions' && new URL(response.url()).searchParams.get('week') === '2026-12-01')

    await page.getByRole('group', { name: 'Weeks' }).getByRole('button', { name: 'Dec 1–6' }).click()

    const { transactions } = (await (await asked).json()) as Rows
    expect(transactions.length).toBeGreaterThan(0)
    expect(transactions.every((row) => row.date >= '2026-12-01' && row.date <= '2026-12-06')).toBe(true)
    await expect(headers(page)).toHaveCount(1)

    await page.getByRole('button', { name: 'Dec 1–6' }).click()
    await expect(page).not.toHaveURL(/week=/)
  })

  test('WHEN the rows are sorted by amount THEN the week headers go', async ({ page }) => {
    await page.goto(`/transactions?month=${MONTH}&sort=amount&dir=desc`)

    await expect(page.getByRole('table', { name: 'Transactions' })).toBeVisible()
    await expect(headers(page)).toHaveCount(0)
  })

  test('WHEN a category is opened with December tagged THEN its sheet has a bar per week', async ({ page }) => {
    await page.goto(`/categories?month=${MONTH}`)

    await page.getByRole('region', { name: 'Expenses' }).getByRole('button').first().click()

    const byWeek = page.getByRole('dialog').getByRole('figure', { name: 'By week' })
    await expect(byWeek.getByRole('listitem')).toHaveCount(5)
    await expect(byWeek.getByRole('listitem').first()).toContainText('Dec 1–6: $')
  })
})
