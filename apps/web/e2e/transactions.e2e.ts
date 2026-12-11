import { expect, test, type Page, type Response } from '@playwright/test'

// Runs on the local stack's own data and only reads it, so there is nothing to clean up.

type Page50 = { transactions: { id: string }[]; total: number; next_cursor: string | null }

function isTransactionsPage(response: Response, match: string) {
  const url = new URL(response.url())
  return url.pathname === '/api/transactions' && url.search.includes(match)
}

function table(page: Page) {
  return page.getByRole('table', { name: 'Transactions' })
}

function rows(page: Page) {
  return table(page).locator('tbody tr')
}

// The description, not the row's middle: the middle can be the Category cell, which opens the picker instead.
async function openFirstRow(page: Page) {
  await rows(page).first().locator('td').nth(1).click()
}

function header(page: Page, name: string) {
  return table(page).getByRole('columnheader', { name: new RegExp(`^${name}`) })
}

// After a sort or a search the old rows stay, dimmed, until the new ones arrive.
async function settled(page: Page) {
  await expect(page.getByRole('region', { name: 'Transaction list' })).toHaveAttribute('aria-busy', 'false')
}

// A column's cells, found by its header's name so a new column doesn't move them. Every header counts, hidden
// ones too: a phone hides columns but their cells keep their place.
async function cells(page: Page, name: string) {
  const headers = await table(page).locator('thead th').allTextContents()
  const index = headers.findIndex((text) => text.startsWith(name))
  return rows(page).locator(`td:nth-child(${index + 1})`)
}

async function amounts(page: Page) {
  const texts = await (await cells(page, 'Amount')).allTextContents()
  return texts.map((text) => Number(text.replace(/[^0-9.-]/g, '')))
}

async function firstDescription(page: Page) {
  return (await (await cells(page, 'Description')).first().locator('[title]').first().getAttribute('title'))!
}

test('WHEN Transactions opens THEN it shows the first 50, newest first, out of how many there are', async ({ page }) => {
  const first = page.waitForResponse((response) => isTransactionsPage(response, 'sort=date&dir=desc&page_size=50'))
  await page.goto('/transactions')
  const body = (await (await first).json()) as Page50

  await expect(rows(page)).toHaveCount(50)
  await expect(page.getByText(`50 of ${body.total.toLocaleString()} transactions`)).toBeVisible()
  await expect(header(page, 'Date')).toHaveAttribute('aria-sort', 'descending')
  expect(page.url()).toMatch(/\/transactions$/)
})

test('WHEN you click Amount THEN the biggest come first and the address keeps it; again, the smallest', async ({ page }) => {
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const biggest = page.waitForResponse((response) => isTransactionsPage(response, 'sort=amount&dir=desc'))
  await header(page, 'Amount').getByRole('button').click()
  await biggest
  await expect(page).toHaveURL(/\?sort=amount&dir=desc$/)
  await expect(header(page, 'Amount')).toHaveAttribute('aria-sort', 'descending')
  await settled(page)
  const biggestFirst = await amounts(page)
  expect(biggestFirst).toEqual([...biggestFirst].sort((a, b) => b - a))

  const smallest = page.waitForResponse((response) => isTransactionsPage(response, 'sort=amount&dir=asc'))
  await header(page, 'Amount').getByRole('button').click()
  await smallest
  await expect(page).toHaveURL(/\?sort=amount&dir=asc$/)
  await settled(page)
  const smallestFirst = await amounts(page)
  expect(smallestFirst).toEqual([...smallestFirst].sort((a, b) => a - b))
})

test('WHEN you search THEN fewer show, the address keeps it, and a reload shows the same view', async ({ page }) => {
  const first = page.waitForResponse((response) => isTransactionsPage(response, 'page_size=50'))
  await page.goto('/transactions')
  const everything = (await (await first).json()) as Page50
  await expect(rows(page)).toHaveCount(50)
  const term = (await firstDescription(page))
    .split(/\s+/)
    .find((word) => /^[A-Za-z]{3,}$/.test(word))!
    .toLowerCase()

  const searched = page.waitForResponse((response) => isTransactionsPage(response, `q=${term}`))
  await page.getByRole('searchbox', { name: 'Search transactions' }).fill(term)
  const matching = (await (await searched).json()) as Page50

  await expect(page).toHaveURL(new RegExp(`\\?q=${term}$`))
  expect(matching.total).toBeGreaterThan(0)
  expect(matching.total).toBeLessThan(everything.total)
  await settled(page)
  await expect(rows(page)).toHaveCount(Math.min(50, matching.total))

  await page.reload()
  await expect(page.getByRole('searchbox', { name: 'Search transactions' })).toHaveValue(term)
  await expect(rows(page)).toHaveCount(Math.min(50, matching.total))
})

test('WHEN you scroll to the end THEN the next 50 load after the first, with no repeats', async ({ page }) => {
  const first = page.waitForResponse((response) => isTransactionsPage(response, 'page_size=50') && !response.url().includes('cursor='))
  await page.goto('/transactions')
  const firstPage = (await (await first).json()) as Page50
  await expect(rows(page)).toHaveCount(50)

  const second = page.waitForResponse((response) => isTransactionsPage(response, 'cursor='))
  await rows(page).last().scrollIntoViewIfNeeded()
  await page.mouse.wheel(0, 2000)
  const secondPage = (await (await second).json()) as Page50

  await expect(rows(page)).toHaveCount(100)
  const firstIds = new Set(firstPage.transactions.map((transaction) => transaction.id))
  expect(secondPage.transactions.filter((transaction) => firstIds.has(transaction.id))).toEqual([])
  await expect(page.getByText(`100 of ${firstPage.total.toLocaleString()} transactions`)).toBeVisible()
})

test('WHEN Home opens THEN Recent asks for just five and lists them', async ({ page }) => {
  const recent = page.waitForResponse((response) => new URL(response.url()).search === '?page_size=5')
  await page.goto('/')
  await recent

  await expect(page.getByRole('region', { name: 'Recent transactions' }).getByRole('listitem')).toHaveCount(5)
})

test('WHEN on a phone THEN the table fits the screen, the account gives way and the amount stays', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'phone layout')
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  await expect(header(page, 'Account')).toBeHidden()
  await expect(header(page, 'Amount')).toBeVisible()
  const overflow = await table(page).evaluate((node) => node.parentElement!.scrollWidth - node.parentElement!.clientWidth)
  expect(overflow).toBeLessThanOrEqual(0)
})

test('WHEN Transactions opens THEN every date carries its year, and the bank\'s time follows it when there is one', async ({ page }) => {
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const dates = await (await cells(page, 'Date')).allTextContents()
  const dateThenTime = /^[A-Z][a-z]{2} \d{1,2}, \d{4}(([A-Z][a-z]{2} \d{1,2}, )?\d{1,2}:\d{2}\s?[AP]M)?$/
  expect(dates.filter((date) => !dateThenTime.test(date))).toEqual([])
})

test('WHEN rows are pending THEN each says so in amber and has no balance yet; settled ones have one', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'the balance column gives way on a phone')
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const pending = rows(page).filter({ has: page.getByText('Pending', { exact: true }) })
  expect(await pending.count()).toBeGreaterThan(0)
  await expect(pending.first().getByText('Pending', { exact: true })).toHaveClass(/text-warn/)
  const balances = await (await cells(page, 'Balance')).allTextContents()
  const pendingIndexes = await rows(page).evaluateAll((all) => all.flatMap((row, i) => (row.textContent?.includes('Pending') ? [i] : [])))
  expect(pendingIndexes.every((i) => balances[i] === '—')).toBe(true)
  expect(balances.filter((text) => text.startsWith('$') || text.startsWith('-$')).length).toBeGreaterThan(0)
})

test('WHEN rows have categories THEN each shows as a badge with its icon in its colour and plain words', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'the category moves under the description on a phone')
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const categoryCells = await cells(page, 'Category')
  const labels = (await categoryCells.allTextContents()).filter(Boolean)
  expect(labels.length).toBeGreaterThan(0)
  expect(labels.every((label) => !label.includes('_'))).toBe(true)
  const badge = categoryCells.locator('[data-slot="badge"]').first()
  const [icon, ink] = await badge.evaluate((node) => [getComputedStyle(node.querySelector('svg')!).color, getComputedStyle(node).color])
  expect(icon).not.toBe(ink)
})

test('WHEN merchants and banks have logos THEN the pictures load', async ({ page }, info) => {
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const loaded = (selector: string) =>
    table(page)
      .locator(selector)
      .evaluateAll((images) => (images as HTMLImageElement[]).filter((image) => image.complete && image.naturalWidth > 0).length)
  await expect.poll(() => loaded('img[src*="plaid-merchant-logos"]')).toBeGreaterThan(0)
  if (info.project.name === 'desktop') await expect.poll(() => loaded('img[src*="/api/bank-links/"]')).toBeGreaterThan(0)
  const onScreen = table(page).locator('tbody tr:nth-child(-n+10) img')
  await expect
    .poll(() =>
      onScreen.evaluateAll((images) =>
        (images as HTMLImageElement[]).filter((image) => image.offsetParent !== null).every((image) => image.complete),
      ),
    )
    .toBe(true)
  await page.screenshot({ path: `e2e/results/transactions-${info.project.name}.png` })
})

function money(text: string) {
  return Number(text.replace(/[^0-9.-]/g, ''))
}

test('WHEN you pick Money out THEN only money out shows, a chip names it, and removing the chip brings everything back', async ({ page }) => {
  const first = page.waitForResponse((response) => isTransactionsPage(response, 'page_size=50'))
  await page.goto('/transactions')
  const everything = (await (await first).json()) as Page50
  await expect(rows(page)).toHaveCount(50)

  const out = page.waitForResponse((response) => isTransactionsPage(response, 'direction=out'))
  await page.getByRole('button', { name: 'Type' }).click()
  await page.getByRole('menu').getByRole('menuitemradio', { name: 'Money out' }).click()
  const outPage = (await (await out).json()) as Page50
  await page.keyboard.press('Escape')

  await expect(page).toHaveURL(/direction=out/)
  await settled(page)
  expect(outPage.total).toBeLessThan(everything.total)
  expect((await amounts(page)).filter((amount) => amount >= 0)).toEqual([])
  const chips = page.getByRole('list', { name: 'Active filters' })
  await expect(chips.getByText('Money out')).toBeVisible()

  await chips.getByRole('button', { name: 'Remove Money out' }).click()
  await expect(page).toHaveURL(/\/transactions$/)
  await expect(page.getByText(`50 of ${everything.total.toLocaleString()} transactions`)).toBeVisible()
})

test('WHEN you pick an account THEN every row is from it', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'the account column gives way on a phone')
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)

  const filtered = page.waitForResponse((response) => isTransactionsPage(response, 'account='))
  await page.getByRole('button', { name: 'Account', exact: true }).click()
  await page.getByRole('menu').getByRole('menuitemcheckbox').first().click()
  await filtered
  await page.keyboard.press('Escape')

  await expect(page).toHaveURL(/account=/)
  await settled(page)
  const accountsShown = new Set(await (await cells(page, 'Account')).allTextContents())
  expect(accountsShown.size).toBe(1)
})

test('WHEN you click a row THEN its sheet opens with the address naming it, and Escape closes it', async ({ page }, info) => {
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)
  const name = await firstDescription(page)

  const detail = page.waitForResponse((response) => /\/api\/transactions\/[0-9a-f-]{36}$/.test(new URL(response.url()).pathname))
  await openFirstRow(page)
  expect((await detail).status()).toBe(200)

  const sheet = page.getByRole('dialog', { name })
  await expect(sheet).toBeVisible()
  await expect(page).toHaveURL(/\?t=[0-9a-f-]{36}$/)
  await expect(sheet.getByText(/^(Pending|Settled)$/)).toBeVisible()
  await expect(sheet.getByText('Account', { exact: true }).first()).toBeVisible()
  await page.waitForTimeout(300)
  await page.screenshot({ path: `e2e/results/transaction-sheet-${info.project.name}.png` })

  await page.keyboard.press('Escape')
  await expect(sheet).toBeHidden()
  await expect(page).toHaveURL(/\/transactions$/)
})

test('WHEN a settled row opens THEN its balance before, less what it took, is its balance after', async ({ page }) => {
  await page.goto('/transactions?pending=false')
  await expect(rows(page)).toHaveCount(50)

  await openFirstRow(page)
  const balance = page.getByRole('dialog').getByRole('group', { name: 'Balance' })
  await expect(balance).toBeVisible()
  const [before, after] = (await balance.locator('dd').allTextContents()).map(money)
  const amount = money((await page.getByRole('dialog').locator('header, [data-slot="sheet-header"]').first().textContent())!.match(/[+-]\$[\d,]+\.\d{2}/)![0])
  expect(Math.round((before + amount) * 100)).toBe(Math.round(after * 100))
})

test('WHEN you go Back from an open sheet THEN it closes and the list stays', async ({ page }) => {
  await page.goto('/transactions')
  await expect(rows(page)).toHaveCount(50)
  await openFirstRow(page)
  await expect(page.getByRole('dialog')).toBeVisible()

  await page.goBack()

  await expect(page.getByRole('dialog')).toBeHidden()
  await expect(page).toHaveURL(/\/transactions$/)
  await expect(rows(page)).toHaveCount(50)
})

test('WHEN money moved between your own accounts THEN the row says where, and its sheet opens the other side', async ({ page, request }) => {
  const listed = (await (await request.get('/api/categories')).json()) as { types: { categories: { id: string; name: string }[] }[] }
  const own = listed.types.flatMap((kind) => kind.categories).find((c) => c.name === 'Between my accounts')!
  await page.goto(`/transactions?category=${own.id}`)
  await expect(rows(page).first()).toBeVisible()

  const moved = rows(page).filter({ hasText: /To .+/ }).first()
  await expect(moved).toBeVisible()
  const label = (await moved.getByText(/^To /).first().textContent())!
  await moved.getByText(/^To /).first().click()
  const sheet = page.getByRole('dialog')
  await expect(sheet.getByRole('group', { name: 'Transfer' })).toHaveText(new RegExp(label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')))
  const firstUrl = page.url()

  await sheet.getByRole('button', { name: 'Open the other side' }).click()

  await expect(page).not.toHaveURL(firstUrl)
  await expect(page.getByRole('dialog').getByRole('group', { name: 'Transfer' })).toContainText(/^From /)
  await expect(page.getByRole('dialog').locator('[data-slot="sheet-header"]').getByText(/^\+\$/)).toBeVisible()
})
