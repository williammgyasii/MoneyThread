import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test'

// Runs on the local stack's own data (prod-copy). Groups 1–3 and 7 write nothing; groups 4–6 change rows, add a
// category and a rule, on the wide screen only, and put everything back in afterAll.

const isPath = (path: string) => (url: URL) => url.pathname === path
const HOUR = 60 * 60 * 1000

test.describe('Group 1: the table says when', () => {
  test('WHEN a row was first stored under 24 hours ago THEN it is tagged New, and one stored a day ago is not', async ({ page }, info) => {
    // Nothing on this copy arrived in the last day, so the answer is changed: the newest row arrived 2 hours ago,
    // the next one 25 hours ago, the rest before MoneyThread kept the time.
    await page.route(isPath('/api/transactions'), async (route) => {
      const response = await route.fetch()
      const body = await response.json()
      const arrived = [new Date(Date.now() - 2 * HOUR).toISOString(), new Date(Date.now() - 25 * HOUR).toISOString()]
      body.transactions = body.transactions.map((row: object, i: number) => ({ ...row, first_seen_at: arrived[i] ?? null }))
      await route.fulfill({ response, json: body })
    })

    await page.goto('/transactions')

    const rows = page.getByRole('table', { name: 'Transactions' }).locator('tbody tr')
    // Beside the name on a wide screen; under it on a phone.
    await expect(rows.first().getByText(/^New/).filter({ visible: true })).toHaveCount(1)
    await expect(rows.getByText(/^New/).filter({ visible: true })).toHaveCount(1)
    await page.screenshot({ path: `e2e/results/own-categories-new-${info.project.name}.png` })
  })

  test('WHEN Transactions opens THEN no visit is read or recorded', async ({ page }) => {
    const visits: string[] = []
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === '/api/transactions/seen') visits.push(request.method())
    })

    await page.goto('/transactions')
    await expect(page.getByRole('table', { name: 'Transactions' }).locator('tbody tr').first()).toBeVisible()

    expect(visits).toEqual([])
  })

  test('WHEN the bank gave a time THEN it shows under the date, and rows from banks that give none show just the date', async ({ page, request }, info) => {
    const all = (await (await request.get('/api/transactions', { params: { page_size: 200 } })).json()) as { transactions: { shown_name: string; time: string | null }[] }
    const withTime = all.transactions.find((row) => row.time !== null)
    test.skip(!withTime, 'no bank gave a time in the newest 200 rows')
    const answer = page.waitForResponse((response) => isPath('/api/transactions')(new URL(response.url())))
    await page.goto(`/transactions?q=${encodeURIComponent(withTime!.shown_name)}`)
    const body = (await (await answer).json()) as { transactions: { id: string; time: string | null }[] }
    const timed = body.transactions.filter((row) => row.time !== null).length

    expect(timed).toBeGreaterThan(0)
    const dateCells = page.getByRole('table', { name: 'Transactions' }).locator('tbody td')
    await expect(dateCells.filter({ hasText: /\d{1,2}:\d{2}\s?[AP]M/ })).toHaveCount(timed)
    await page.screenshot({ path: `e2e/results/own-categories-time-${info.project.name}.png` })
  })
})

test.describe('Group 2: the table shows what he chooses', () => {
  const table = (page: import('@playwright/test').Page) => page.getByRole('table', { name: 'Transactions' })

  test('WHEN Account is turned off THEN its column goes, and it stays gone after a reload', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'the Columns button is for wide screens')
    await page.goto('/transactions')
    await expect(table(page).getByRole('columnheader', { name: 'Account' })).toBeVisible()

    await page.getByRole('button', { name: 'Columns' }).click()
    await page.getByRole('checkbox', { name: 'Account' }).click()
    await page.keyboard.press('Escape')
    await expect(table(page).getByRole('columnheader', { name: 'Account' })).toHaveCount(0)

    await page.reload()
    await expect(table(page).getByRole('columnheader', { name: 'Amount' })).toBeVisible()
    await expect(table(page).getByRole('columnheader', { name: 'Account' })).toHaveCount(0)
  })

  test('WHEN Paid on is turned on THEN the column shows the day each row was paid', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'the Columns button is for wide screens')
    await page.goto('/transactions')
    await expect(table(page).getByRole('columnheader', { name: 'Paid on' })).toHaveCount(0)

    await page.getByRole('button', { name: 'Columns' }).click()
    await page.getByRole('checkbox', { name: 'Paid on' }).click()
    await page.keyboard.press('Escape')

    await expect(table(page).getByRole('columnheader', { name: 'Paid on' })).toBeVisible()
    await page.screenshot({ path: `e2e/results/own-categories-columns-${info.project.name}.png` })
  })

  test('WHEN on a phone THEN there is no Columns button and the date, description and amount stay', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'phone only')
    await page.goto('/transactions')
    const visibleHeaders = table(page).getByRole('columnheader').filter({ visible: true })

    await expect(visibleHeaders).toHaveText(['More', 'Date', 'Description', 'Amount'])
    await expect(page.getByRole('button', { name: 'Columns' })).toBeHidden()
  })
})

test.describe('Group 3: categories exist, filed by type', () => {
  test('WHEN Transactions opens THEN Google One sits in Bills and subscriptions from the starter list', async ({ page }, info) => {
    await page.goto('/transactions?q=Google%20One')

    const row = page.getByRole('table', { name: 'Transactions' }).locator('tbody tr').first()
    await expect(row).toContainText('Google One')
    await expect(row.getByText('Bills and subscriptions').filter({ visible: true })).toHaveCount(1)
    await page.screenshot({ path: `e2e/results/own-categories-filed-${info.project.name}.png` })
  })

  test('WHEN the Category filter picks Expenses → Bills and subscriptions THEN only its rows are asked for and shown', async ({ page }, info) => {
    await page.goto('/transactions')
    await page.getByRole('button', { name: 'Category', exact: true }).click()

    const expenses = page.getByRole('group', { name: 'Expenses' })
    await expect(page.getByRole('group', { name: 'Transfers' })).toBeVisible()
    const asked = page.waitForResponse((response) => isPath('/api/transactions')(new URL(response.url())) && /category=/.test(response.url()))
    await expenses.getByRole('menuitemcheckbox', { name: /Bills and subscriptions/ }).click()
    const body = (await (await asked).json()) as { transactions: { category: { name: string } | null }[] }
    await page.keyboard.press('Escape')

    expect(body.transactions.length).toBeGreaterThan(0)
    expect(new Set(body.transactions.map((row) => row.category?.name))).toEqual(new Set(['Bills and subscriptions']))
    await expect(page.getByRole('list', { name: 'Active filters' }).getByText('Bills and subscriptions')).toBeVisible()
    await page.screenshot({ path: `e2e/results/own-categories-filter-${info.project.name}.png` })
  })

  test('WHEN moves between his accounts are hidden THEN no row in a Transfer category is left', async ({ page }) => {
    const asked = page.waitForResponse((response) => isPath('/api/transactions')(new URL(response.url())) && /transfers=hide/.test(response.url()))
    await page.goto('/transactions?transfers=hide')
    const body = (await (await asked).json()) as { transactions: { category: { type: string } | null }[] }

    expect(body.transactions.length).toBeGreaterThan(0)
    expect(body.transactions.filter((row) => row.category?.type === 'transfer')).toEqual([])
  })
})

async function openRules(page: Page) {
  await page.getByRole('button', { name: 'Rules', exact: true }).click()
  const sheet = page.getByRole('dialog', { name: 'Rules' })
  await expect(sheet).toBeVisible()
  return sheet
}

const googleOne = (page: Page) => page.getByRole('table', { name: 'Transactions' }).locator('tbody tr').filter({ hasText: 'Google One' }).first()

async function pickOnGoogleOne(page: Page, from: string | RegExp, search: string, option: string) {
  await page.goto('/transactions?q=Google%20One')
  const saved = page.waitForResponse((response) => response.request().method() === 'PATCH' && /\/api\/transactions\//.test(response.url()))
  await googleOne(page).getByRole('button', { name: typeof from === 'string' ? `Category: ${from}` : from }).click()
  await page.getByRole('combobox', { name: 'Find a category' }).fill(search)
  await page.getByRole('listbox', { name: 'Categories' }).getByRole('option', { name: option, exact: true }).click()
  const response = await saved
  expect(response.ok()).toBe(true)
  return new URL(response.url()).pathname
}

type Listed = { types: { type: string; categories: { id: string; name: string }[] }[] }

async function listed(request: APIRequestContext) {
  return ((await (await request.get('/api/categories')).json()) as Listed).types.flatMap((kind) => kind.categories)
}

async function openEditor(page: Page) {
  await page.getByRole('button', { name: 'Edit categories', exact: true }).click()
  return page.getByRole('dialog', { name: 'Edit categories' })
}

async function handBack(request: APIRequestContext, rowPath: string | null) {
  if (rowPath) expect((await request.patch(rowPath, { data: { category_id: null } })).ok()).toBe(true)
}

test.describe('Group 4: he picks a category on a row', () => {
  test.describe.configure({ mode: 'serial' })
  let rowPath: string | null = null

  test.afterAll(async ({ request }) => handBack(request, rowPath))

  test('WHEN Google One is filed in Entertainment by hand THEN it stays there after a Refresh and a reload', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    rowPath = await pickOnGoogleOne(page, 'Bills and subscriptions', 'Enter', 'Entertainment')
    await expect(googleOne(page).getByRole('button', { name: 'Category: Entertainment' })).toBeVisible()

    const synced = page.waitForResponse((response) => isPath('/api/bank-links/sync')(new URL(response.url())), { timeout: 60_000 })
    await page.getByRole('button', { name: 'Refresh' }).click()
    expect((await synced).ok()).toBe(true)
    await page.reload()

    await expect(googleOne(page).getByRole('button', { name: 'Category: Entertainment' })).toBeVisible()
    await page.screenshot({ path: `e2e/results/own-categories-picked-${info.project.name}.png` })
  })

  test('WHEN he lets his rules decide THEN Google One goes back to Bills and subscriptions', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/transactions?q=Google%20One')
    await googleOne(page).getByRole('button', { name: 'Category: Entertainment' }).click()
    await page.getByRole('button', { name: 'Let my rules decide' }).click()

    await expect(googleOne(page).getByRole('button', { name: 'Category: Bills and subscriptions' })).toBeVisible()
    rowPath = null
  })
})

test.describe('Group 5: he shapes his list', () => {
  test.describe.configure({ mode: 'serial' })
  let rowPath: string | null = null

  test.afterAll(async ({ request }) => {
    await handBack(request, rowPath)
    for (const category of (await listed(request)).filter((c) => c.name === 'Second job')) {
      expect((await request.delete(`/api/categories/${category.id}`)).status()).toBe(204)
    }
  })

  test('WHEN he adds Second job under Income and files Google One there THEN the row shows it', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/')
    await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Categories' }).click()
    const editor = await openEditor(page)
    await editor.getByRole('textbox', { name: 'New category in Income' }).fill('Second job')
    await page.keyboard.press('Enter')
    await expect(editor.getByRole('region', { name: 'Income' }).getByRole('textbox', { name: 'Rename Second job' })).toBeVisible()
    await page.screenshot({ path: `e2e/results/own-categories-page-${info.project.name}.png`, fullPage: true })

    rowPath = await pickOnGoogleOne(page, 'Bills and subscriptions', 'Second', 'Second job')
    await expect(googleOne(page).getByRole('button', { name: 'Category: Second job' })).toBeVisible()
  })

  test('WHEN Second job is archived THEN Google One keeps it, and the picker no longer offers it', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/categories')
    const editor = await openEditor(page)
    await editor.getByRole('button', { name: 'Archive Second job' }).click()
    await expect(editor.getByRole('textbox', { name: 'Rename Second job' })).toHaveCount(0)

    await page.goto('/transactions?q=Google%20One')
    await googleOne(page).getByRole('button', { name: 'Category: Second job' }).click()
    await page.getByRole('combobox', { name: 'Find a category' }).fill('Second')
    await expect(page.getByRole('listbox', { name: 'Categories' })).toContainText('No category matches')
  })

  test('WHEN he archives Other THEN it stays, with the reason (group 14)', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'the same editor as on the wide screen')
    await page.goto('/categories')
    const editor = await openEditor(page)
    await editor.getByRole('button', { name: 'Archive Other', exact: true }).click()

    await expect(editor.getByRole('alert')).toHaveText('Other catches rows nothing else fits, so it can’t be archived.')
    await expect(editor.getByRole('textbox', { name: 'Rename Other', exact: true })).toBeVisible()
  })

  test('WHEN Edit categories… is clicked in the picker THEN the Categories panel opens over the table', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'shares the data the tests above made')
    await page.goto('/transactions?q=Google%20One')
    await googleOne(page).getByRole('button', { name: /^Category:/ }).click()
    await page.getByRole('button', { name: 'Edit categories…' }).click()

    const panel = page.getByRole('dialog', { name: 'Edit categories' })
    await expect(panel.getByRole('region', { name: 'Expenses' })).toBeVisible()
    await expect(page.getByRole('dialog', { name: 'Google One' })).toHaveCount(0)
    await panel.evaluate((element) => Promise.all(element.getAnimations({ subtree: true }).map((animation) => animation.finished)))
    await page.screenshot({ path: `e2e/results/own-categories-panel-${info.project.name}.png` })
  })
})

type Row = { id: string; name: string; category: { name: string } | null; category_set_by: string | null }

async function taptapRows(request: APIRequestContext) {
  return ((await (await request.get('/api/transactions?q=taptap&page_size=200')).json()) as { transactions: Row[] }).transactions
}

test.describe('Group 6: rules file rows for him (the root acceptance)', () => {
  test.describe.configure({ mode: 'serial' })
  let categoryId: string | null = null
  let pickedPath: string | null = null

  test.beforeAll(async ({ request }, info) => {
    if (info.project.name === 'phone') return
    categoryId = ((await (await request.post('/api/categories', { data: { type: 'expense', name: 'Family support' } })).json()) as { id: string }).id
  })

  test.afterAll(async ({ request }, info) => {
    if (info.project.name === 'phone') return
    const rules = ((await (await request.get('/api/category-rules')).json()) as { rules: { id: string; category_id: string }[] }).rules
    for (const rule of rules.filter((r) => r.category_id === categoryId)) expect((await request.delete(`/api/category-rules/${rule.id}`)).ok()).toBe(true)
    await handBack(request, pickedPath)
    if (categoryId) expect((await request.delete(`/api/categories/${categoryId}`)).status()).toBe(204)
    const left = await taptapRows(request)
    expect(new Set(left.map((row) => `${row.category?.name}/${row.category_set_by}`))).toEqual(new Set(['Family and gifts/plaid']))
    expect((await listed(request)).filter((category) => category.name === 'Family support')).toEqual([])
  })

  test('WHEN he files one TapTap Send row in Family support and says always THEN every TapTap Send row moves, and a Refresh keeps them', async ({ page, request }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    const before = await taptapRows(request)
    expect(new Set(before.map((row) => row.name.replace(/\d{4,}.*$|\d{2}\/\d{2} |\d{4} /g, '').trim().toLowerCase())).size).toBeGreaterThanOrEqual(2)

    await page.goto('/transactions?q=taptap')
    const table = page.getByRole('table', { name: 'Transactions' })
    await expect(table.locator('tbody tr')).toHaveCount(before.length)
    const saved = page.waitForResponse((response) => response.request().method() === 'PATCH' && /\/api\/transactions\//.test(response.url()))
    await table.locator('tbody tr').first().getByRole('button', { name: /^Category:/ }).click()
    await page.getByRole('combobox', { name: 'Find a category' }).fill('Family')
    await page.getByRole('listbox', { name: 'Categories' }).getByRole('option', { name: 'Family support', exact: true }).click()
    pickedPath = new URL((await saved).url()).pathname

    await page.getByRole('button', { name: 'Always file rows like this in Family support' }).click()
    const form = page.getByRole('form', { name: 'New rule' })
    // It suggests the merchant when the bank names one; his rule reads the description, which every spelling holds.
    await form.getByRole('combobox', { name: 'Look at' }).selectOption('description')
    await form.getByRole('combobox', { name: 'How' }).selectOption('contains')
    await form.getByRole('textbox', { name: 'Text to match' }).fill('taptap')
    await expect(form.getByRole('status')).toHaveText(`Moves ${before.length - 1} rows`)
    await page.screenshot({ path: `e2e/results/own-categories-rule-${info.project.name}.png` })
    await form.getByRole('button', { name: 'Save rule' }).click()
    await expect(page.getByText(`Rule saved. It moved ${before.length - 1} rows.`)).toBeVisible()

    await expect(table.getByRole('button', { name: 'Category: Family support' })).toHaveCount(before.length)
    const synced = page.waitForResponse((response) => isPath('/api/bank-links/sync')(new URL(response.url())), { timeout: 60_000 })
    await page.getByRole('button', { name: 'Refresh' }).click()
    expect((await synced).ok()).toBe(true)
    await page.reload()
    await expect(table.getByRole('button', { name: 'Category: Family support' })).toHaveCount(before.length)
    const after = await taptapRows(request)
    expect(after.filter((row) => row.category_set_by === 'rule')).toHaveLength(before.length - 1)
    await page.screenshot({ path: `e2e/results/own-categories-acceptance-${info.project.name}.png` })
  })

  test('WHEN the Rules list opens THEN the TapTap rule reads as a sentence and is not in a clash', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'reads the rule the test above made')
    await page.goto('/transactions')
    const rule = (await openRules(page))
      .getByRole('list', { name: 'Rules' })
      .getByRole('listitem')
      .filter({ has: page.locator('[title="Description contains “taptap” → Family support"]') })

    await expect(rule).toHaveCount(1)
    await expect(rule.getByText(/Clashes with/)).toHaveCount(0)
  })
})

const SHORT_LIST = {
  Income: ['Paycheck', 'Other income'],
  Expenses: [
    'Rent', 'Utilities', 'Groceries', 'Eating out', 'Transport', 'Shopping', 'Bills and subscriptions', 'Health',
    'Entertainment', 'Travel', 'Family and gifts', 'Church', 'Tithe', 'Fees', 'Debt payments', 'Other',
  ],
  Transfers: ['Between my accounts', 'Credit card payments'],
}

test.describe('Fit: the category sheets on a phone', () => {
  // What the phone shows, against where the open sheet ends: a sheet sliding in from past the edge can widen the page.
  const fits = (sheet: Locator) =>
    sheet.evaluate((dialog) => ({
      shown: Math.round(window.visualViewport!.width),
      page: document.documentElement.clientWidth,
      right: Math.round(dialog.getBoundingClientRect().right),
    }))

  test('WHEN Edit categories opens on a phone THEN it ends at the screen edge and every row fits inside it', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the narrow screen')
    await page.goto('/categories')
    const editor = await openEditor(page)
    await expect(editor.getByRole('region', { name: 'Expenses' })).toBeVisible()
    await page.waitForTimeout(600)

    const fit = await fits(editor)
    expect(fit.page).toBe(fit.shown)
    expect(fit.right).toBe(fit.shown)
    const archive = await editor.getByRole('button', { name: 'Archive Groceries' }).boundingBox()
    expect(archive!.x + archive!.width).toBeLessThanOrEqual(fit.shown)
    await page.screenshot({ path: `e2e/results/own-categories-editor-fit-${info.project.name}.png`, scale: 'css' })
  })

  test('WHEN a category’s sheet opens on a phone THEN it ends at the screen edge', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the narrow screen')
    await page.goto('/categories')
    await page.getByRole('region', { name: 'Expenses' }).getByRole('button').first().click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.waitForTimeout(600)

    const fit = await fits(page.getByRole('dialog'))
    expect(fit.page).toBe(fit.shown)
    expect(fit.right).toBe(fit.shown)
  })
})

test.describe('Group 7: a short list, two layers', () => {
  test('WHEN the category picker opens THEN it offers the short list under Income, Expenses and Transfers, nothing more', async ({ page }, info) => {
    await page.goto('/transactions?q=Google%20One')
    // A phone has no Category column; the row's sheet has the picker.
    const phone = info.project.name === 'phone'
    if (phone) await googleOne(page).getByRole('button', { name: 'Google One', exact: true }).click()
    await (phone ? page.getByRole('dialog') : googleOne(page)).getByRole('button', { name: /^Category:/ }).click()
    const list = page.getByRole('listbox', { name: 'Categories' })

    for (const [type, names] of Object.entries(SHORT_LIST)) {
      await expect(list.getByRole('group', { name: type }).getByRole('option')).toHaveText(names)
    }
    await expect(list.getByRole('option')).toHaveCount(20)
    await page.screenshot({ path: `e2e/results/own-categories-short-list-${info.project.name}.png` })
  })

  test('WHEN TapTap Send rows are listed THEN every one is in Family and gifts, filed from Plaid', async ({ request }) => {
    const rows = await taptapRows(request)

    expect(rows.length).toBeGreaterThan(0)
    expect(new Set(rows.map((row) => `${row.category?.name}/${row.category_set_by}`))).toEqual(new Set(['Family and gifts/plaid']))
  })
})

type Totals = { types: { type: string; total: string; categories: { id: string; total: string; count: number }[] }[] }
type Money = { transactions: { amount: string; date: string; pending: boolean }[]; total: number }

function lastMonths(count: number) {
  const now = new Date()
  return Array.from({ length: count }, (_, index) => {
    const month = new Date(now.getFullYear(), now.getMonth() - index, 1)
    return `${month.getFullYear()}-${String(month.getMonth() + 1).padStart(2, '0')}`
  })
}

const cents = (amount: string) => Math.round(Number(amount) * 100)
const spent = (amount: string) => `$${(-Number(amount)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

const startsWith = (name: string) => new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`)
// A category on the Categories page is a button that opens its sheet, a dialog named for it.
const opener = (page: Page, type: string, name: string) =>
  page.getByRole('region', { name: type, exact: true }).getByRole('button', { name: startsWith(name) })
const opened = (page: Page, name: string) => page.getByRole('dialog', { name, exact: true })

test.describe('Group 8: what he spent, by category and month', () => {
  test('WHEN this month and last are tagged and an expense’s See all is clicked THEN Transactions shows just its settled rows in those months, adding up to it', async ({ page, request }, info) => {
    const [thisMonth, lastMonth] = lastMonths(2)
    const totals = (await (await request.get(`/api/categories/totals?month=${thisMonth}&month=${lastMonth}`)).json()) as Totals
    const expenses = totals.types.find((kind) => kind.type === 'expense')!
    const named = new Map((await listed(request)).map((category) => [category.id, category.name]))
    const chosen = expenses.categories.find((category) => named.get(category.id) === 'Transport') ?? expenses.categories[0]
    const name = named.get(chosen.id)!

    await page.goto('/categories')
    const tags = page.getByRole('group', { name: 'Months' })
    await expect(tags.getByRole('button', { pressed: true })).toHaveCount(1)
    await tags.getByRole('button').nth(2).click()
    await expect(tags.getByRole('button', { pressed: true })).toHaveCount(2)

    const category = opener(page, 'Expenses', name)
    await expect(category).toContainText(String(chosen.count))
    await expect(category).toContainText(spent(chosen.total))
    await expect(page.getByRole('heading', { level: 2, name: 'Expenses' }).locator('..')).toContainText(spent(expenses.total))
    await page.screenshot({ path: `e2e/results/own-categories-spending-${info.project.name}.png`, fullPage: true })

    await category.click()
    await opened(page, name).getByRole('link', { name: 'See all in Transactions' }).click()
    await expect(page).toHaveURL(new RegExp(`/transactions\\?category=${chosen.id}&pending=false&month=${thisMonth}&month=${lastMonth}$`))
    await expect(page.getByRole('table', { name: 'Transactions' }).locator('tbody tr')).toHaveCount(chosen.count)

    const rows = (await (await request.get(`/api/transactions?category=${chosen.id}&pending=false&month=${thisMonth}&month=${lastMonth}&page_size=200`)).json()) as Money
    expect(rows.transactions.every((r) => !r.pending && [thisMonth, lastMonth].includes(r.date.slice(0, 7)))).toBe(true)
    expect(rows.transactions.reduce((sum, r) => sum + cents(r.amount), 0)).toBe(cents(chosen.total))
  })

  test('WHEN Edit categories is clicked THEN the editor opens beside the totals', async ({ page }) => {
    await page.goto('/categories')
    const editor = await openEditor(page)
    await expect(editor.getByRole('region', { name: 'Expenses' }).getByRole('textbox', { name: 'Rename Transport' })).toBeVisible()
  })
})

test.describe('Group 9: Transactions filters by month, from menus', () => {
  test('WHEN last month is tagged on Transactions THEN only its rows show, a reload keeps it, and Clear all brings every month back', async ({ page, request }) => {
    const [, lastMonth] = lastMonths(2)
    const answer = (await (await request.get(`/api/transactions?month=${lastMonth}&page_size=200`)).json()) as Money
    expect(answer.transactions.every((r) => r.date.startsWith(lastMonth))).toBe(true)
    // A tagged month has a header line per week, which isn't a transaction.
    const rows = page.getByRole('table', { name: 'Transactions' }).locator('tbody tr:not([data-week])')

    await page.goto('/transactions')
    await page.getByRole('group', { name: 'Months' }).getByRole('button').nth(2).click()
    await expect(page).toHaveURL(new RegExp(`month=${lastMonth}`))
    await expect(rows).toHaveCount(Math.min(answer.total, 50))
    await page.reload()
    await expect(page.getByRole('group', { name: 'Months' }).getByRole('button').nth(2)).toHaveAttribute('aria-pressed', 'true')
    await expect(rows).toHaveCount(Math.min(answer.total, 50))

    await page.getByRole('button', { name: 'Clear all' }).click()
    await expect(page.getByRole('group', { name: 'Months' }).getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'true')
    await expect(page).not.toHaveURL(/month=/)
  })

  test('WHEN the Account, Category and Type menus open THEN each is a menu of choices that can be ticked', async ({ page }, info) => {
    await page.goto('/transactions')
    await page.getByRole('button', { name: 'Category', exact: true }).click()
    const menu = page.getByRole('menu')
    await expect(menu.getByRole('group', { name: 'Expenses' })).toBeVisible()
    await menu.getByRole('menuitemcheckbox', { name: /Transport/ }).click()
    await expect(page).toHaveURL(/category=/)
    await expect(menu.getByRole('menuitemcheckbox', { name: /Transport/ })).toBeChecked()
    await page.screenshot({ path: `e2e/results/own-categories-menus-${info.project.name}.png` })
    await page.keyboard.press('Escape')
    await expect(page.getByRole('menu')).toHaveCount(0)

    await page.getByRole('button', { name: 'Account', exact: true }).click()
    await expect(page.getByRole('menu')).toHaveCount(1)
    await expect(page.getByRole('menu').getByRole('menuitemcheckbox').first()).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('menu')).toHaveCount(0)
    await page.getByRole('button', { name: 'Type', exact: true }).click()
    await expect(page.getByRole('menu').getByRole('menuitemradio', { name: 'Pending' })).toBeVisible()
    await expect(page.getByRole('menu').getByRole('menuitemcheckbox', { name: 'Hide moves between my accounts' })).toBeVisible()
  })
})

test.describe('Group 10: Home counts his categories', () => {
  test('WHEN Home and Categories show this month THEN Spending and Expenses are the same amount, under the same names', async ({ page, request }, info) => {
    const [thisMonth] = lastMonths(1)
    const totals = (await (await request.get(`/api/categories/totals?month=${thisMonth}`)).json()) as Totals
    const expenses = totals.types.find((kind) => kind.type === 'expense')!
    const named = new Map((await listed(request)).map((category) => [category.id, category.name]))

    await page.goto('/')
    const card = page.getByRole('region', { name: 'Spending' })
    await expect(card.getByText(spent(expenses.total), { exact: true })).toBeVisible()
    const shown = card.getByRole('list', { name: 'Spending by category' }).getByRole('listitem')
    const top = expenses.categories.slice(0, 5)
    for (const [index, category] of [...top].sort((a, b) => Number(a.total) - Number(b.total)).entries()) {
      await expect(shown.nth(index)).toHaveText(`${named.get(category.id)}${spent(category.total)}`)
    }
    await page.screenshot({ path: `e2e/results/own-categories-home-${info.project.name}.png` })

    await card.getByRole('link', { name: 'By category' }).click()
    await expect(page.getByRole('heading', { level: 2, name: 'Expenses' }).locator('..')).toContainText(spent(expenses.total))
  })
})

test.describe('Group 11: a category opens its own sheet', () => {
  test('WHEN Transport is clicked THEN its sheet shows the same amount, a table of its settled rows adding up to it, and a reload keeps it open', async ({ page, request }, info) => {
    const [thisMonth] = lastMonths(1)
    const totals = (await (await request.get(`/api/categories/totals?month=${thisMonth}`)).json()) as Totals
    const expenses = totals.types.find((kind) => kind.type === 'expense')!
    const named = new Map((await listed(request)).map((category) => [category.id, category.name]))
    const small = expenses.categories.filter((category) => category.count <= 50)
    const chosen = small.find((category) => named.get(category.id) === 'Transport') ?? small[0]
    const name = named.get(chosen.id)!

    await page.goto('/categories')
    await opener(page, 'Expenses', name).click()
    const sheet = opened(page, name)
    await expect(sheet).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`open=${chosen.id}`))
    await expect(sheet.getByRole('list', { name: 'Figures' }).getByRole('listitem').first()).toHaveText(`Spent${spent(chosen.total)}`)
    await expect(sheet.getByRole('list', { name: 'Figures' }).getByRole('listitem').nth(1)).toHaveText(`Rows${chosen.count}`)
    // This month alone is tagged, so the bars are its weeks.
    const barHeights = () =>
      sheet.getByRole('figure', { name: 'By week' }).locator('rect').evaluateAll((bars) => bars.map((bar) => Number(bar.getAttribute('height') ?? 0)))
    await expect.poll(async () => Math.max(0, ...(await barHeights()))).toBeGreaterThan(60)

    const rows = sheet.getByRole('table', { name: `Transactions in ${name}` }).locator('tbody tr')
    await expect(rows).toHaveCount(chosen.count)
    // Amount is the column before Open.
    const amounts = await rows.locator('td:nth-last-child(2)').allTextContents()
    expect(amounts.reduce((sum, shownAmount) => sum + cents(shownAmount.replace(/[$,]/g, '')), 0)).toBe(cents(chosen.total))
    await page.screenshot({ path: `e2e/results/own-categories-sheet-${info.project.name}.png` })

    await page.reload()
    await expect(opened(page, name)).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page).not.toHaveURL(/open=/)
  })
})

test.describe('Group 13: rules live on Transactions', () => {
  // Matches no row, so saving it moves nothing; the test deletes it again.
  const NOWHERE = 'mt-e2e-no-row-has-this'

  test.afterAll(async ({ request }) => {
    const { rules } = (await (await request.get('/api/category-rules')).json()) as { rules: { id: string; value: string }[] }
    for (const rule of rules.filter((r) => r.value === NOWHERE)) await request.delete(`/api/category-rules/${rule.id}`)
  })

  test('WHEN Rules is clicked on Transactions and a rule is added THEN the list shows it, and Edit categories has no rules', async ({ page }, info) => {
    test.skip(info.project.name === 'phone', 'changes data; runs once, on the wide screen')
    await page.goto('/transactions')
    const sheet = await openRules(page)
    await sheet.getByRole('button', { name: 'Add a rule' }).click()
    const form = sheet.getByRole('form', { name: 'New rule' })
    await form.getByRole('textbox', { name: 'Text to match' }).fill(NOWHERE)
    await form.getByRole('combobox', { name: 'File in' }).selectOption({ label: 'Other' })
    await form.getByRole('button', { name: 'Save rule' }).click()
    await expect(sheet.getByRole('list', { name: 'Rules' }).getByTitle(`Description contains “${NOWHERE}” → Other`)).toBeVisible()
    await page.screenshot({ path: `e2e/results/own-categories-rules-${info.project.name}.png` })

    const rule = sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem').filter({ hasText: NOWHERE })
    await rule.getByRole('button', { name: 'Delete rule' }).click()
    await expect(sheet.getByText('Rule deleted. 0 rows went back.')).toBeVisible()

    await page.keyboard.press('Escape')
    await page.goto('/categories')
    const editor = await openEditor(page)
    await expect(editor.getByRole('region', { name: 'Expenses' })).toBeVisible()
    await expect(editor.getByRole('list', { name: 'Rules' })).toHaveCount(0)
  })
})
