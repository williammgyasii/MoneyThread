import { expect, test } from '@playwright/test'

test('WHEN you click through the sidebar THEN each page opens without reloading the app', async ({ page }) => {
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: 'Main' })
  await expect(nav).toBeVisible()
  await page.evaluate(() => Object.assign(window, { stillTheSameApp: true }))

  for (const [name, path] of [
    ['Accounts', '/accounts'],
    ['Transactions', '/transactions'],
    ['Recurring', '/recurring'],
    ['Bills', '/bills'],
    ['Home', '/'],
  ]) {
    await nav.getByRole('link', { name }).click()
    await expect(page).toHaveURL(path)
    const heading = name === 'Home' ? /^Good (morning|afternoon|evening)$/ : name
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
  }
  expect(await page.evaluate(() => 'stillTheSameApp' in window)).toBe(true)
})

test('WHEN on a phone THEN the pages are tabs along the bottom, with no collapse button', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'phone layout')
  await page.goto('/')

  const nav = page.getByRole('navigation', { name: 'Main' })
  const box = await nav.boundingBox()
  const height = page.viewportSize()!.height
  expect(box!.y + box!.height).toBeGreaterThan(height - 2)
  expect(box!.height).toBeLessThan(height / 4)
  await expect(nav.getByRole('link', { name: 'Transactions' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Collapse sidebar' })).toBeHidden()
})

test('WHEN on a desktop you collapse the sidebar THEN it narrows to icons and widens again', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'desktop layout')
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: 'Main' })
  const label = nav.getByText('Transactions', { exact: true })
  await expect(label).toBeVisible()
  const wide = (await nav.boundingBox())!.width

  await page.getByRole('button', { name: 'Collapse sidebar' }).click()
  await expect(label).toBeHidden()
  await expect.poll(async () => (await nav.boundingBox())!.width).toBeLessThan(wide / 2)
  await page.screenshot({ path: info.outputPath('collapsed.png') })

  await page.getByRole('button', { name: 'Expand sidebar' }).click()
  await expect(label).toBeVisible()
  await expect.poll(async () => (await nav.boundingBox())!.width).toBe(wide)
})
