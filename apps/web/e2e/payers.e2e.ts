import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// The payer asked about is the first one the data offers, waiting or already answered. His answers are kept in
// beforeAll and put back in afterAll, so the run leaves them as it found them.
type Answer = { payer_key: string; names: string[]; same: boolean }
type Payers = { suggestions: { payer_key: string; names: string[] }[]; answers: Answer[] }
type Row = { shown_name: string; name: string; amount: number; bank: unknown }

let found: Answer[] = []
let key = ''

async function payers(request: APIRequestContext) {
  return (await (await request.get('/api/payers')).json()) as Payers
}

async function rowsFor(request: APIRequestContext, search: string) {
  const answer = await request.get('/api/transactions', { params: { q: search, page_size: 200 } })
  return ((await answer.json()) as { transactions: Row[] }).transactions.filter((row) => row.amount > 0)
}

// The bar goes as soon as he answers; the save is still on its way, and a reload would cancel it.
async function answer(page: Page, button: 'Yes, same payer' | 'No, different payers') {
  const saved = page.waitForResponse((response) => response.request().method() === 'PUT' && new URL(response.url()).pathname.startsWith('/api/payers/'))
  await page.getByRole('region', { name: 'Same payer?' }).getByRole('button', { name: button }).click()
  await expect(page.getByRole('region', { name: 'Same payer?' })).toHaveCount(0)
  expect((await saved).status()).toBe(204)
}

async function reloadWithPayers(page: Page) {
  const loaded = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/payers', { timeout: 15_000 })
  await page.reload()
  await loaded
}

async function openPayers(page: Page) {
  await page.goto('/transactions')
  await page.getByRole('button', { name: 'Payers', exact: true }).click()
  const sheet = page.getByRole('dialog', { name: 'Payers' })
  await expect(sheet).toBeVisible()
  // After a reload the local Worker answers the page's requests one at a time.
  await expect(sheet.getByLabel('Loading payers')).toHaveCount(0, { timeout: 15_000 })
  return sheet
}

test.describe('Same payer?', () => {
  test.describe.configure({ mode: 'serial' })

  test.beforeAll(async ({ request }) => {
    const now = await payers(request)
    found = now.answers
    key = now.suggestions[0]?.payer_key ?? found[0]?.payer_key ?? ''
    test.skip(key === '', 'no payer in this data shows under two names')
    if (found.some((answer) => answer.payer_key === key)) {
      expect((await request.delete(`/api/payers/${encodeURIComponent(key)}`)).status()).toBe(204)
    }
  })

  test.afterAll(async ({ request }) => {
    if (key === '') return
    await request.delete(`/api/payers/${encodeURIComponent(key)}`)
    for (const answer of found) {
      const put = await request.put(`/api/payers/${encodeURIComponent(answer.payer_key)}`, { data: { same: answer.same } })
      expect(put.status()).toBe(204)
    }
    const after = (await payers(request)).answers.map(({ payer_key, same }) => ({ payer_key, same }))
    expect(after).toEqual(found.map(({ payer_key, same }) => ({ payer_key, same })))
  })

  test('WHEN a payer shows under two names THEN the bar on every page asks, and Not now closes it until the app opens again', async ({ page }) => {
    for (const path of ['/', '/transactions', '/recurring']) {
      await page.goto(path)
      await expect(page.getByRole('region', { name: 'Same payer?' })).toContainText(`These might be the same payer: ${key}`)
    }
    await page.getByRole('button', { name: 'Not now' }).click()
    await expect(page.getByRole('region', { name: 'Same payer?' })).toHaveCount(0)

    await reloadWithPayers(page)
    await expect(page.getByRole('region', { name: 'Same payer?' })).toBeVisible()
  })

  test('WHEN he says No THEN the bar stops asking, the names stay apart, and the sheet keeps his answer', async ({ page, request }) => {
    await page.goto('/')
    await answer(page, 'No, different payers')

    await reloadWithPayers(page)
    await expect(page.getByRole('region', { name: 'Same payer?' })).toHaveCount(0)
    expect(new Set((await rowsFor(request, key)).map((row) => row.shown_name)).size).toBeGreaterThan(1)
    const answers = (await openPayers(page)).getByRole('list', { name: 'Your answers' })
    await expect(answers).toContainText('Different payers')
  })

  test('WHEN the sheet lists a payer whose bank names are long THEN nothing in it reaches past its edge', async ({ page }, info) => {
    const sheet = await openPayers(page)
    await page.waitForTimeout(600)

    expect(await sheet.evaluate((dialog) => dialog.scrollWidth - dialog.clientWidth)).toBe(0)
    const undo = (await sheet.getByRole('button', { name: `Undo ${key}` }).boundingBox())!
    expect(undo.x + undo.width).toBeLessThanOrEqual(Math.min(page.viewportSize()!.width, (await sheet.boundingBox())!.x + (await sheet.boundingBox())!.width))
    await expect(sheet.getByRole('list', { name: 'Your answers' }).getByText(key, { exact: true })).toBeInViewport()
    await page.screenshot({ path: `e2e/results/payers-sheet-${info.project.name}.png`, scale: 'css' })
  })

  test('WHEN he presses Undo THEN the payer is waiting for him again', async ({ page }) => {
    const sheet = await openPayers(page)
    const forgotten = page.waitForResponse((response) => response.request().method() === 'DELETE' && new URL(response.url()).pathname.startsWith('/api/payers/'))
    await sheet.getByRole('button', { name: `Undo ${key}` }).click()

    await expect(sheet.getByRole('list', { name: 'Waiting for you' })).toContainText(key)
    expect((await forgotten).status()).toBe(204)
    await expect(sheet.getByRole('button', { name: `Undo ${key}` })).toHaveCount(0)
    await page.keyboard.press('Escape')
    await expect(page.getByRole('region', { name: 'Same payer?' })).toBeVisible()
  })

  test('WHEN he says Yes THEN every spelling shows as one name, on Transactions, in search and on Recurring', async ({ page, request }) => {
    await page.goto('/transactions')
    await answer(page, 'Yes, same payer')

    const rows = await rowsFor(request, key)
    expect(rows.length).toBeGreaterThan(1)
    expect(new Set(rows.map((row) => row.shown_name))).toEqual(new Set([key]))
    expect(new Set(rows.map((row) => row.name)).size).toBeGreaterThan(1)

    await page.getByRole('searchbox', { name: 'Search transactions' }).or(page.getByLabel('Search transactions')).first().fill(key)
    await expect(page.getByText(key, { exact: true }).first()).toBeVisible()
    await expect(page.getByText(`${key} DES:`)).toHaveCount(0)

    await page.goto('/recurring')
    await expect(page.getByText(`${key} DES:`)).toHaveCount(0)
  })
})
