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

export type Liability = z.infer<typeof liabilitySchema>
export type Liabilities = z.infer<typeof liabilitiesSchema>
export type RecurringStream = z.infer<typeof recurringStreamSchema>
export type Recurring = z.infer<typeof recurringSchema>
