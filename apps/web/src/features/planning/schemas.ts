import { z } from 'zod'
import { money } from '@/lib/wire'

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
  // The merchant, else the bank's text: what every page calls the stream.
  shown_name: z.string(),
  frequency: z.string(),
  average_amount: money,
  monthly_amount: money.nullable(),
  iso_currency_code: z.string().nullable(),
  last_date: z.iso.date(),
  predicted_next_date: z.iso.date().nullable(),
  category: z.string().nullable(),
  // Plaid has only just spotted it and he hasn't said whether it's recurring.
  ask: z.boolean(),
  // He said it isn't recurring because he stopped it.
  cancelled: z.boolean(),
  // His category its rows are filed in.
  category_id: z.string().nullable(),
  // He marked it himself, as against Plaid spotting it.
  yours: z.boolean(),
  // What it's for, in his words.
  purpose: z.string().nullable(),
})

export const recurringSchema = z.object({
  streams: z.array(recurringStreamSchema),
  // The ones he said aren't recurring, so he can bring one back.
  hidden: z.array(recurringStreamSchema),
  monthly_in: money,
  monthly_out: money,
})

export type Liability = z.infer<typeof liabilitySchema>
export type Liabilities = z.infer<typeof liabilitiesSchema>
export type RecurringStream = z.infer<typeof recurringStreamSchema>
export type Recurring = z.infer<typeof recurringSchema>
