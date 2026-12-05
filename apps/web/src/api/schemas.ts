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
  // When the balance was asked of the bank live; null when it is the one cached at the last sync.
  balance_as_of: z.iso.datetime({ offset: true }).nullable(),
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

// Who is signed in; bank links are locked when this API runs on a copy of prod.
export const meSchema = z.object({
  email: z.string(),
  bank_links_locked: z.boolean(),
})
export type Me = z.infer<typeof meSchema>

export const ledgerSchema = z.object({
  bank_links: z.array(bankLinkSchema),
  accounts: z.array(accountSchema),
  transactions: z.array(transactionSchema),
})

// Amounts due and paid on a bill are positive, as the bank states them.
export const liabilitySchema = z.object({
  account_id: z.string(),
  account_name: z.string(),
  mask: z.string().nullable(),
  institution_name: z.string(),
  kind: z.enum(['credit', 'student', 'mortgage']),
  minimum_payment: money.nullable(),
  next_payment_due_date: z.iso.date().nullable(),
  last_statement_balance: money.nullable(),
  interest_rate_percent: z.string().regex(/^\d+(\.\d+)?$/).nullable(),
  is_overdue: z.boolean().nullable(),
  iso_currency_code: z.string().nullable(),
})

export const liabilitiesSchema = z.object({ liabilities: z.array(liabilitySchema) })

export const recurringStreamSchema = z.object({
  id: z.string(),
  account_name: z.string(),
  direction: z.enum(['inflow', 'outflow']),
  description: z.string(),
  merchant_name: z.string().nullable(),
  frequency: z.string(),
  average_amount: money,
  monthly_amount: money.nullable(),
  iso_currency_code: z.string().nullable(),
  last_date: z.iso.date(),
  predicted_next_date: z.iso.date().nullable(),
  category: z.string().nullable(),
  is_transfer: z.boolean(),
})

export const recurringSchema = z.object({
  streams: z.array(recurringStreamSchema),
  monthly_in: money,
  monthly_out: money,
})

export const dashboardSchema = z.object({
  net_worth: money,
  cash: money,
  investments: money,
  credit_owed: money,
  loans_owed: money,
  as_of: z.iso.datetime({ offset: true }).nullable(),
})

const month = z.string().regex(/^\d{4}-(0[1-9]|1[0-2])$/)

export const cashFlowSchema = z.object({
  months: z.array(z.object({ month, money_in: money, money_out: money })),
})

export const spendingSchema = z.object({
  month,
  total: money,
  categories: z.array(z.object({ category: z.string(), amount: money })),
})

export const calendarSchema = z.object({
  month,
  days: z.array(
    z.object({
      date: z.iso.date(),
      // Money out that day so far; null for a day to come or with nothing spent.
      spent: money.nullable(),
      items: z.array(
        z.object({
          kind: z.enum(['recurring', 'bill']),
          name: z.string(),
          // A bill the bank gave no minimum for.
          amount: money.nullable(),
          is_transfer: z.boolean(),
        }),
      ),
    }),
  ),
})

export const netWorthRanges = ['1W', '1M', '3M', 'YTD', 'ALL'] as const

export const netWorthHistorySchema = z.object({
  range: z.enum(netWorthRanges),
  points: z.array(z.object({ date: z.iso.date(), net_worth: money, estimated: z.boolean() })),
  change: money,
  // Of the first day's net worth; null when that was zero.
  change_percent: z.string().regex(/^-?\d+\.\d$/).nullable(),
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
export type Liability = z.infer<typeof liabilitySchema>
export type Liabilities = z.infer<typeof liabilitiesSchema>
export type RecurringStream = z.infer<typeof recurringStreamSchema>
export type Recurring = z.infer<typeof recurringSchema>
export type Dashboard = z.infer<typeof dashboardSchema>
export type CashFlow = z.infer<typeof cashFlowSchema>
export type Spending = z.infer<typeof spendingSchema>
export type Calendar = z.infer<typeof calendarSchema>
export type NetWorthRange = (typeof netWorthRanges)[number]
export type NetWorthHistory = z.infer<typeof netWorthHistorySchema>
export type CalendarItem = Calendar['days'][number]['items'][number]

export type LinkBankRequest = {
  public_token: string
  institution_id: string | null
  institution_name: string
}
