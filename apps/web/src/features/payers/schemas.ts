import { z } from 'zod'

// A payer whose money in shows under two or more names, by the name it was cleaned to.
const suggestionSchema = z.object({
  payer_key: z.string(),
  names: z.array(z.string()),
})

export const payersSchema = z.object({
  suggestions: z.array(suggestionSchema),
  // Yes: his rows show as the payer; No: they keep their names.
  answers: z.array(suggestionSchema.extend({ same: z.boolean() })),
})

export type Suggestion = z.infer<typeof suggestionSchema>
export type Payers = z.infer<typeof payersSchema>
