import { z } from 'zod'
import { money, month } from '@/lib/wire'

export const dashboardSchema = z.object({
  net_worth: money,
  cash: money,
  investments: money,
  credit_owed: money,
  loans_owed: money,
  as_of: z.iso.datetime({ offset: true }).nullable(),
})

export const cashFlowSchema = z.object({
  months: z.array(z.object({ month, money_in: money, money_out: money })),
})

export const spendingSchema = z.object({
  month,
  total: money,
  // His expense categories, biggest first; `id` null holds the rest, past the top five.
  categories: z.array(z.object({ id: z.string().nullable(), amount: money })),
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
          // The category a recurring payment's rows are filed in; null for a bill.
          category_id: z.string().nullable(),
          // The recurring stream it comes from; null for a bill.
          stream_id: z.string().nullable(),
          // Came in, due today or later, or its day passed with nothing from the bank yet; null for a bill.
          state: z.enum(['paid', 'upcoming', 'late']).nullable(),
          // The row that paid it, when it is paid.
          transaction_id: z.string().nullable(),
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

export type Dashboard = z.infer<typeof dashboardSchema>
export type CashFlow = z.infer<typeof cashFlowSchema>
export type Spending = z.infer<typeof spendingSchema>
export type Calendar = z.infer<typeof calendarSchema>
export type NetWorthRange = (typeof netWorthRanges)[number]
export type NetWorthHistory = z.infer<typeof netWorthHistorySchema>
export type CalendarItem = Calendar['days'][number]['items'][number]
