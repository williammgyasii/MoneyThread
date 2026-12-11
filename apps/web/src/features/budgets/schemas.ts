import { z } from 'zod'
import { filedCategorySchema } from '@/features/categories/schemas'

const money = z.string().regex(/^-?\d+\.\d{2}$/)

// `actual` is what came in for income and what went out for an expense, both positive; `left` goes below zero once
// it's over.
// An expense is on track, ahead of the month's pace, or over; income is short until it's all in. An ended month is
// never ahead.
const STANDINGS = ['on_track', 'ahead', 'over', 'reached', 'short'] as const

const budgetLineSchema = z.object({ category: filedCategorySchema, amount: money, actual: money, left: money, standing: z.enum(STANDINGS) })
// `suggested`: whole dollars for Set budget to start from; null in a past month or with nothing to go on.
const unbudgetedSchema = z.object({ category: filedCategorySchema, actual: money, suggested: money.nullable() })
const typeTotalsSchema = z.object({ budgeted: money, actual: money, left: money })

// Income first, then expenses, each in the reader's order; the rest biggest first. Totals add up the budgeted only.
export const budgetSchema = z.object({
  month: z.string().regex(/^\d{4}-\d{2}$/),
  budgeted: z.array(budgetLineSchema),
  not_budgeted: z.array(unbudgetedSchema),
  totals: z.object({ expense: typeTotalsSchema, income: typeTotalsSchema }),
})

export type Budget = z.infer<typeof budgetSchema>
export type BudgetLine = z.infer<typeof budgetLineSchema>
export type Unbudgeted = z.infer<typeof unbudgetedSchema>
export type TypeTotals = z.infer<typeof typeTotalsSchema>
