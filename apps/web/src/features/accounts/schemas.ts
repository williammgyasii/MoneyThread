import { z } from 'zod'
import { bankLinkSchema } from '@/features/banks/schemas'
import { money } from '@/lib/wire'

export const accountSchema = z.object({
  id: z.string(),
  bank_link_id: z.string(),
  institution_name: z.string(),
  name: z.string(),
  mask: z.string().nullable(),
  type: z.string(),
  subtype: z.string().nullable(),
  current_balance: money.nullable(),
  available_balance: money.nullable(),
  iso_currency_code: z.string().nullable(),
  // When the balance was asked of the bank live; null when it is the one cached at the last sync.
  balance_as_of: z.iso.datetime({ offset: true }).nullable(),
})

export const ledgerSchema = z.object({
  bank_links: z.array(bankLinkSchema),
  accounts: z.array(accountSchema),
})

const accountHistorySchema = z.object({
  id: z.string(),
  // Oldest first, ending today; an estimated day was worked out from transactions, not kept.
  points: z.array(z.object({ date: z.string(), balance: money, estimated: z.boolean() })),
})

export const accountHistoriesSchema = z.object({ accounts: z.array(accountHistorySchema) })

export type Account = z.infer<typeof accountSchema>
export type AccountHistory = z.infer<typeof accountHistorySchema>
export type Ledger = z.infer<typeof ledgerSchema>
