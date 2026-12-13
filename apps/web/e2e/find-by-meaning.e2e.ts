import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Runs on the local stack's own data. The one write (a note) is put back as it was in afterAll.

type Row = { id: string; name: string; merchant_name: string | null; note: string | null; category: { name: string } | null }

const NOTE = "birthday meal at Kofi's"
// Means what the note means, but its letters aren't in it. Not "dinner with Ama": the note names Kofi, and the
// judge rightly turns a dinner with someone else down.
const NOTE_SEARCH = 'birthday dinner'
// New vectors take a few seconds to be searchable in Vectorize.
const INDEXED_WITHIN_MS = 60_000

function similar(page: Page) {
  return page.getByRole('table', { name: 'Similar' })
}

function table(page: Page) {
  return page.getByRole('table', { name: 'Transactions' })
}

async function search(page: Page, words: string) {
  await page.goto(`/transactions?q=${encodeURIComponent(words)}`)
}

async function similarIds(request: APIRequestContext, words: string) {
  const answer = await request.get(`/api/transactions/similar?q=${encodeURIComponent(words)}`)
  expect(answer.status()).toBe(200)
  return ((await answer.json()) as { rows: Row[] }).rows.map((row) => row.id)
}

test.beforeEach(({ browserName: _browser }, info) => {
  test.skip(info.project.name !== 'desktop', 'Similar reads the same on a phone; desktop is enough to prove it')
})

test('WHEN you search "rides" THEN a Similar group shows an Uber row the letters missed', async ({ page }) => {
  await search(page, 'rides')

  await expect(page.getByRole('heading', { name: 'Similar' })).toBeVisible({ timeout: 30_000 })
  await expect(similar(page).locator('tbody tr').filter({ hasText: /uber/i }).first()).toBeVisible()
})

test('WHEN you search "uber" THEN Uber is in the table and not again under Similar', async ({ page }) => {
  const asked = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/transactions/similar')
  await search(page, 'uber')
  await asked

  await expect(table(page).locator('tbody tr').filter({ hasText: /uber/i }).first()).toBeVisible()
  await expect(page.getByText('Looking for similar…')).toHaveCount(0)
  await expect(similar(page).locator('tbody tr').filter({ hasText: /uber/i })).toHaveCount(0)
})

test('WHEN Similar’s request fails THEN the letter matches still show and no error appears', async ({ page }) => {
  await page.route('**/api/transactions/similar?*', (route) => route.fulfill({ status: 500, body: '{"detail":"boom"}' }))
  await search(page, 'uber')

  await expect(table(page).locator('tbody tr').first()).toBeVisible()
  await expect(page.getByText('Looking for similar…')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Similar' })).toHaveCount(0)
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test.describe('a note changes what a row means', () => {
  let row: Row

  test.beforeAll(async ({ request }) => {
    const page = (await (await request.get('/api/transactions?page_size=100')).json()) as { transactions: Row[] }
    const before = new Set(await similarIds(request, NOTE_SEARCH))
    // A row with no note that the search doesn't find yet, away from food, so finding it later is the note's doing.
    row = page.transactions.find(
      (candidate) =>
        candidate.note === null &&
        !before.has(candidate.id) &&
        !/food|restaurant|dining|coffee|grocer|drink/i.test(candidate.category?.name ?? ''),
    )!
    expect(row, 'a row to put the note on').toBeDefined()
  })

  test.afterAll(async ({ request }) => {
    if (!row) return
    expect((await request.put(`/api/transactions/${row.id}/note`, { data: { note: '' } })).status()).toBe(200)
    const back = (await (await request.get(`/api/transactions/${row.id}`)).json()) as Row
    expect(back.note).toBeNull()
  })

  test(`WHEN the note "${NOTE}" is saved on a row THEN "${NOTE_SEARCH}" finds it under Similar`, async ({ page, request }) => {
    expect((await request.put(`/api/transactions/${row.id}/note`, { data: { note: NOTE } })).status()).toBe(200)

    await expect(async () => expect(await similarIds(request, NOTE_SEARCH)).toContain(row.id)).toPass({
      timeout: INDEXED_WITHIN_MS,
      intervals: [3_000],
    })

    await search(page, NOTE_SEARCH)
    await expect(similar(page).getByText(NOTE)).toBeVisible({ timeout: 30_000 })
  })
})
