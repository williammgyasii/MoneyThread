import { expect, test } from '@playwright/test'

type Refreshed = { not_synced: { institution_name: string; needs_login: boolean }[] }

// Runs on prod-copy: Refresh reaches the real banks, and bank links are locked, so Reconnect is never offered here.
test.describe('Refresh says which bank it could not reach', () => {
  test('WHEN he presses Refresh THEN it answers, and each bank wanting a sign-in is named on the page', async ({ page }) => {
    await page.goto('/')
    const synced = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/bank-links/sync', { timeout: 90_000 })
    await page.getByRole('button', { name: 'Refresh' }).first().click()
    const response = await synced

    expect(response.status()).toBe(200)
    const { not_synced } = (await response.json()) as Refreshed
    const needing = not_synced.filter((bank) => bank.needs_login)
    const reconnect = page.getByRole('region', { name: 'Banks to reconnect' })
    if (needing.length === 0) {
      await expect(reconnect).toHaveCount(0)
      return
    }
    for (const bank of needing) await expect(reconnect).toContainText(`${bank.institution_name} needs you to sign in again`)
    await expect(page.getByRole('status')).toContainText('sign in again')
    await expect(reconnect.getByRole('button')).toHaveCount(0)
  })
})
