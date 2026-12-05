import { expect, test } from '@playwright/test'
import { answerHomeWithFixtures } from './homeFixtures'

test('WHEN Home opens THEN it is drawn in Inter and its picture is saved for review', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await answerHomeWithFixtures(page)
  await page.goto('/')

  const greeting = page.getByRole('heading', { level: 1 })
  await expect(greeting).toHaveText(/^Good (morning|afternoon|evening)$/)
  await expect(page.getByRole('region', { name: 'Net worth' }).locator('.recharts-area-area').first()).toBeVisible()

  const fontOf = (locator = greeting) => locator.evaluate((el) => getComputedStyle(el).fontFamily)
  expect(await fontOf()).toContain('Inter')
  expect(await fontOf(page.getByRole('region', { name: 'Net worth' }).getByText('$7,160.65'))).toContain('Inter')

  await page.screenshot({ path: `e2e/results/look-${info.project.name}.png`, fullPage: true })
})
