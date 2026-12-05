import { expect, test, type Locator } from '@playwright/test'
import { answerHomeWithFixtures as answerWithFixtures } from './homeFixtures'

async function box(locator: Locator) {
  await expect(locator).toBeVisible()
  return (await locator.boundingBox())!
}

const tiles = ['Net worth', 'Calendar', 'Cash flow', 'Spending', 'Recent transactions', 'This month']

test('WHEN the Dashboard opens THEN the cash flow bars and the spending ring are drawn', async ({ page }) => {
  await answerWithFixtures(page)
  await page.goto('/')

  const cashFlowTile = page.getByRole('region', { name: 'Cash flow' })
  await expect(cashFlowTile.locator('.recharts-bar-rectangle path')).toHaveCount(12)
  const ring = page.getByRole('region', { name: 'Spending' })
  await expect(ring.locator('.recharts-pie-sector')).toHaveCount(6)
  await expect(ring.getByText('$640.20')).toBeVisible()
  for (const amount of ['$250.10', '$24.61']) {
    const amountBox = await box(ring.getByText(amount))
    const ringBox = await box(ring)
    expect(amountBox.x + amountBox.width).toBeLessThanOrEqual(ringBox.x + ringBox.width)
  }
  await expect(page.getByRole('region', { name: 'Net worth' }).getByText('+$160.65 (2.3%)')).toBeVisible()
})

test('WHEN you tap a day on the Calendar THEN what is due shows, and the arrows change month', async ({ page }) => {
  await answerWithFixtures(page)
  await page.goto('/')

  const tile = page.getByRole('region', { name: 'Calendar' })
  await tile.getByRole('button', { name: /^12 .*1 due/ }).click()
  await expect(tile.getByRole('list', { name: /^Due / })).toContainText('Payroll')
  await expect(tile.getByRole('list', { name: /^Due / })).toContainText('+$2,500.00')

  const title = await tile.getByRole('heading').textContent()
  await tile.getByRole('button', { name: 'Next month' }).click()
  await expect(tile.getByRole('heading')).not.toHaveText(title!)
  await tile.getByRole('button', { name: 'Previous month' }).click()
  await expect(tile.getByRole('heading')).toHaveText(title!)
})

test('WHEN on a wide screen THEN the tiles sit in a bento grid', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'desktop layout')
  await page.setViewportSize({ width: 1440, height: 1000 })
  await answerWithFixtures(page)
  await page.goto('/')

  const [netWorth, calendarTile, cashFlowTile, spendingTile, recent, month] = await Promise.all(
    tiles.map((name) => box(page.getByRole('region', { name }))),
  )
  expect(Math.abs(netWorth.y - calendarTile.y)).toBeLessThan(2)
  expect(netWorth.width).toBeGreaterThan(calendarTile.width * 1.8)
  expect(cashFlowTile.y).toBeGreaterThan(netWorth.y + netWorth.height - 1)
  expect(calendarTile.y + calendarTile.height).toBeGreaterThan(cashFlowTile.y + cashFlowTile.height / 2)
  expect(Math.abs(spendingTile.y - recent.y)).toBeLessThan(2)
  expect(month.x).toBeCloseTo(spendingTile.x, 0)
  expect(month.y).toBeGreaterThan(spendingTile.y + spendingTile.height - 1)

  await expect(page.getByRole('region', { name: 'Cash flow' }).locator('.recharts-bar-rectangle path')).toHaveCount(12)
  await page.waitForTimeout(1_800)
  await page.screenshot({ path: info.outputPath('bento-desktop.png'), fullPage: true })
})

test('WHEN on a phone THEN the tiles stack one above the next, full width', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'phone layout')
  await answerWithFixtures(page)
  await page.goto('/')

  const boxes = await Promise.all(tiles.map((name) => box(page.getByRole('region', { name }))))
  const width = page.viewportSize()!.width
  for (const [i, tileBox] of boxes.entries()) {
    expect(tileBox.width).toBeGreaterThan(width * 0.85)
    if (i > 0) expect(tileBox.y).toBeGreaterThan(boxes[i - 1].y + boxes[i - 1].height - 1)
  }

  await page.waitForTimeout(1_800)
  await page.screenshot({ path: info.outputPath('bento-phone.png'), fullPage: true })
})

test('WHEN motion is turned down THEN the tiles do not rise in and net worth shows its exact amount at once', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await answerWithFixtures(page)
  await page.goto('/')

  const netWorth = page.getByRole('region', { name: 'Net worth' })
  await expect(netWorth.getByText('$7,160.65')).toBeVisible({ timeout: 2_000 })
  for (const name of tiles) {
    expect(await page.getByRole('region', { name }).evaluate((el) => getComputedStyle(el).animationName)).toBe('none')
  }
})

test('WHEN motion is allowed THEN the tiles rise in and net worth counts up to its exact amount', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await answerWithFixtures(page)
  await page.goto('/')

  const netWorth = page.getByRole('region', { name: 'Net worth' })
  expect(await netWorth.evaluate((el) => getComputedStyle(el).animationName)).toBe('rise')
  await expect(netWorth.getByText('$7,160.65')).toBeVisible()
})
