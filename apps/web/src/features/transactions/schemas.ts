import { z } from 'zod'
import { filedCategorySchema } from '@/features/categories/schemas'
import { money } from '@/lib/wire'
import type { TransactionFilters } from './filters'

const bankSchema = z.object({
  id: z.string(),
  name: z.string(),
  logo_url: z.string().nullable(),
  primary_color: z.string().nullable(),
})

export const transactionSchema = z.object({
  id: z.string(),
  date: z.iso.date(),
  authorized_date: z.iso.date().nullable(),
  name: z.string(),
  merchant_name: z.string().nullable(),
  // The merchant, else the bank's text: what every page calls the row.
  shown_name: z.string(),
  amount: money,
  iso_currency_code: z.string().nullable(),
  // His category; null until the row is first filed (just after a sync).
  category: filedCategorySchema.nullable(),
  // Who filed it: he did ('you'), one of his rules, or Plaid's code mapped to his list.
  category_set_by: z.enum(['you', 'rule', 'plaid']).nullable(),
  // Every rule that matches, when more than one does: the first filed it.
  rule_clash: z.array(z.string()),
  // His own words about the row.
  note: z.string().nullable(),
  // He deleted it: hidden from the list and left out of every total; balances still count it.
  deleted: z.boolean(),
  // Plaid's own category words, kept beside his.
  plaid_category: z.string().nullable(),
  plaid_category_detailed: z.string().nullable(),
  pending: z.boolean(),
  // The merchant's logo, on Plaid's CDN.
  logo_url: z.url().nullable(),
  payment_channel: z.string().nullable(),
  // The account's balance just after this row; null while pending, or on an account whose balance moves on its own.
  balance_after: money.nullable(),
  account: z.object({ id: z.string(), name: z.string(), mask: z.string().nullable() }),
  bank: bankSchema,
  // When MoneyThread first stored the row; null for rows stored before it kept this.
  first_seen_at: z.iso.datetime({ offset: true }).nullable(),
  // When the bank says it happened (paid, else posted); null when the bank gives no time, as most don't.
  time: z.iso.datetime({ offset: true }).nullable(),
  // The other side of a move between the reader's own accounts, when one is found.
  counterpart: z
    .object({ id: z.string(), account: z.object({ id: z.string(), name: z.string(), mask: z.string().nullable() }) })
    .nullable(),
})

// One row and everything else Plaid told us about it.
export const transactionDetailSchema = transactionSchema.extend({
  account: transactionSchema.shape.account.extend({ type: z.string(), subtype: z.string().nullable() }),
  balance_before: money.nullable(),
  datetime: z.iso.datetime({ offset: true }).nullable(),
  authorized_datetime: z.iso.datetime({ offset: true }).nullable(),
  website: z.string().nullable(),
  // How sure Plaid is of the category: VERY_HIGH, HIGH, MEDIUM, LOW or UNKNOWN.
  category_confidence: z.string().nullable(),
  // The bank's own words, before Plaid cleaned them up.
  original_description: z.string().nullable(),
  location: z.record(z.string(), z.unknown()).nullable(),
  payment_meta: z.record(z.string(), z.unknown()).nullable(),
  counterparties: z.array(z.record(z.string(), z.unknown())).nullable(),
  // When Plaid last changed the row, or first sent it.
  changed_at: z.iso.datetime({ offset: true }),
})

export const transactionsPageSchema = z.object({
  transactions: z.array(transactionSchema),
  total: z.number().int().nonnegative(),
  // Asks for the page after this one under the same sort; null on the last page.
  next_cursor: z.string().nullable(),
})

// Rows close in meaning to the search that its letters missed, best first.
export const similarTransactionsSchema = z.object({ rows: z.array(transactionSchema) })

// What the filters can pick from: every account, and each of his categories a row is in, most used first.
export const transactionFacetsSchema = z.object({
  accounts: z.array(z.object({ id: z.string(), name: z.string(), mask: z.string().nullable(), bank: bankSchema })),
  categories: z.array(z.object({ id: z.string(), count: z.number().int().nonnegative() })),
})

export const TRANSACTION_SORTS = ['date', 'amount', 'name'] as const

export type Transaction = z.infer<typeof transactionSchema>
export type TransactionDetail = z.infer<typeof transactionDetailSchema>
export type TransactionsPage = z.infer<typeof transactionsPageSchema>
export type SimilarTransactions = z.infer<typeof similarTransactionsSchema>
export type TransactionSort = (typeof TRANSACTION_SORTS)[number]
export type TransactionFacets = z.infer<typeof transactionFacetsSchema>

// The one tagged month's weeks, each with the money in and out of every row under the filters, not only those loaded.
export const transactionWeeksSchema = z.object({
  weeks: z.array(z.object({ start: z.string(), end: z.string(), money_in: z.string(), money_out: z.string(), count: z.number().int() })),
})

export type TransactionWeeks = z.infer<typeof transactionWeeksSchema>
export type WeekTotal = TransactionWeeks['weeks'][number]
export type TransactionsView = { sort: TransactionSort; dir: 'asc' | 'desc'; q: string; filters: TransactionFilters }
