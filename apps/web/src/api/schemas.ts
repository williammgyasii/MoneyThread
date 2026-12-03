import { z } from 'zod'

// Money travels as a string of exact cents ("-5.40"); a JSON number can't hold cents exactly.
const money = z.string().regex(/^-?\d+\.\d{2}$/)

export const bankLinkSchema = z.object({
  id: z.string(),
  institution_name: z.string(),
  last_synced_at: z.iso.datetime({ offset: true }).nullable(),
})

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
})

export const transactionSchema = z.object({
  id: z.string(),
  account_id: z.string(),
  account_name: z.string(),
  date: z.iso.date(),
  name: z.string(),
  merchant_name: z.string().nullable(),
  amount: money,
  iso_currency_code: z.string().nullable(),
  category: z.string().nullable(),
  pending: z.boolean(),
})

export const ledgerSchema = z.object({
  bank_links: z.array(bankLinkSchema),
  accounts: z.array(accountSchema),
  transactions: z.array(transactionSchema),
})

export const syncSummarySchema = z.object({
  accounts: z.number().int(),
  upserted: z.number().int(),
  removed: z.number().int(),
})

export const linkTokenSchema = z.object({ link_token: z.string().min(1) })

export const linkedBankSchema = z.object({ bank_link: bankLinkSchema, sync: syncSummarySchema })

export type BankLink = z.infer<typeof bankLinkSchema>
export type Account = z.infer<typeof accountSchema>
export type Transaction = z.infer<typeof transactionSchema>
export type Ledger = z.infer<typeof ledgerSchema>
export type SyncSummary = z.infer<typeof syncSummarySchema>

export type LinkBankRequest = {
  public_token: string
  institution_id: string | null
  institution_name: string
}
