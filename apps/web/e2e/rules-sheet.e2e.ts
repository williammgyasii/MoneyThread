import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Two rules as long as a bank's description, matching no row, so saving them moves nothing; afterAll deletes them.
const LONG = [
  'mt-e2e Zelle payment to Kwame Mensah-Asante for December rent and the water bill Conf# 7f3a9c2e81d44b06',
  'mt-e2e-ORIG-CO-NAME-GUSTO-PAYROLL-CO-ENTRY-DESCR-NET-PAY-SEC-PPD-TRACE-NO-021000021234567',
]

type Rules = { rules: { id: string; value: string }[] }

async function removeLong(request: APIRequestContext) {
  const { rules } = (await (await request.get('/api/category-rules')).json()) as Rules
  for (const rule of rules.filter((r) => LONG.includes(r.value))) expect((await request.delete(`/api/category-rules/${rule.id}`)).ok()).toBe(true)
}

async function openRules(page: Page) {
  await page.goto('/transactions')
  await page.getByRole('button', { name: 'Rules', exact: true }).click()
  const sheet = page.getByRole('dialog', { name: 'Rules' })
  await expect(sheet).toBeVisible()
  // The sheet slides in; measure once it has stopped.
  await page.waitForTimeout(600)
  return sheet
}

test.describe('The Rules sheet holds long rules', () => {
  test.describe.configure({ mode: 'serial' })

  test.beforeAll(async ({ request }) => {
    await removeLong(request)
    const { types } = (await (await request.get('/api/categories')).json()) as { types: { categories: { id: string; name: string }[] }[] }
    const other = types.flatMap((kind) => kind.categories).find((category) => category.name === 'Other')!
    for (const value of LONG) {
      const saved = await request.post('/api/category-rules', { data: { field: 'description', match: 'contains', value, category_id: other.id } })
      expect(saved.ok()).toBe(true)
    }
  })

  test.afterAll(async ({ request }) => {
    await removeLong(request)
    const { rules } = (await (await request.get('/api/category-rules')).json()) as Rules
    expect(rules.filter((r) => LONG.includes(r.value))).toEqual([])
  })

  test('WHEN the Rules sheet opens with a rule as long as a bank description THEN nothing in it reaches past its right edge', async ({ page }, info) => {
    const sheet = await openRules(page)
    const fit = await sheet.evaluate((dialog) => ({
      shown: Math.min(window.innerWidth, Math.round(dialog.getBoundingClientRect().right)),
      scrolls: dialog.scrollWidth - dialog.clientWidth,
    }))

    expect(fit.scrolls).toBe(0)
    await expect(sheet.locator('[data-rule-category] [title]')).toHaveCount(await sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem').count())
    await expect(sheet.getByText('a category that’s gone')).toHaveCount(0)
    for (const value of LONG) {
      const rule = sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem').filter({ hasText: value.slice(0, 24) })
      for (const name of ['Edit rule', 'Delete rule']) {
        const box = (await rule.getByRole('button', { name }).boundingBox())!
        expect(box.x + box.width).toBeLessThanOrEqual(fit.shown)
      }
    }
    await page.screenshot({ path: `e2e/results/rules-sheet-${info.project.name}.png`, scale: 'css' })
  })

  test('WHEN a long rule is cut short in the list THEN hovering it shows the whole rule', async ({ page }) => {
    const sheet = await openRules(page)
    const summary = sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem').filter({ hasText: LONG[1].slice(0, 24) }).locator('[data-rule-summary]')

    await expect(summary).toHaveAttribute('title', `Description contains “${LONG[1]}” → Other`)
  })

  test('WHEN the Rules list opens THEN each rule shows its place in the order and its category as a badge of its own', async ({ page }) => {
    const sheet = await openRules(page)
    const rules = sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem')
    const count = await rules.count()

    for (let place = 0; place < count; place++) await expect(rules.nth(place).locator('[data-rule-place]')).toHaveText(String(place + 1))
    const long = rules.filter({ hasText: LONG[0].slice(0, 24) })
    await expect(long.locator('[data-rule-category]')).toHaveText('Other')
  })

  test('WHEN the Rules sheet opens on a phone THEN it takes the whole width, so each category name shows in full', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the narrow screen')
    const sheet = await openRules(page)
    const box = (await sheet.boundingBox())!

    expect(Math.round(box.x)).toBe(0)
    const badge = sheet.getByRole('list', { name: 'Rules' }).getByRole('listitem').filter({ hasText: LONG[0].slice(0, 24) }).locator('[data-rule-category] [title]')
    expect(await badge.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true)
  })
})
