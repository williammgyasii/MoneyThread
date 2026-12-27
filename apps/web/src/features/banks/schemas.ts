import { z } from 'zod'

export const bankLinkSchema = z.object({
  id: z.string(),
  institution_name: z.string(),
  last_synced_at: z.iso.datetime({ offset: true }).nullable(),
  logo_url: z.string().nullable(),
  // The bank's brand colour, as hex; its initial stands on it when there is no logo.
  primary_color: z.string().nullable(),
  // When Plaid last reached the bank for transactions, new data or not; null until Plaid says.
  plaid_checked_at: z.iso.datetime({ offset: true }).nullable(),
  // The bank wants him to sign in again before Plaid can read it.
  needs_login: z.boolean(),
})

// Who is signed in; bank links are locked when this API runs on a copy of prod; `coin` is whether Coin is switched on.
export const meSchema = z.object({
  email: z.string(),
  bank_links_locked: z.boolean(),
  coin: z.boolean(),
})

export const syncSummarySchema = z.object({
  accounts: z.number().int(),
  upserted: z.number().int(),
  removed: z.number().int(),
})

// Refresh goes bank by bank; the ones Plaid refused are named, and the rest are still up to date.
export const refreshedSchema = syncSummarySchema.extend({
  not_synced: z.array(z.object({ bank_link_id: z.string(), institution_name: z.string(), needs_login: z.boolean() })),
})

export const linkTokenSchema = z.object({ link_token: z.string().min(1) })

export const linkedBankSchema = z.object({ bank_link: bankLinkSchema, sync: syncSummarySchema })

export type BankLink = z.infer<typeof bankLinkSchema>
export type Me = z.infer<typeof meSchema>
export type SyncSummary = z.infer<typeof syncSummarySchema>
export type Refreshed = z.infer<typeof refreshedSchema>

export type LinkBankRequest = {
  public_token: string
  institution_id: string | null
  institution_name: string
}
