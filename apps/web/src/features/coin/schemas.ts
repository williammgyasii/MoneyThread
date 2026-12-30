import { z } from 'zod'
import { month } from '@/lib/wire'

// A page an answer read, so he can check it there; month is null for a page with no month (Recurring).
const toolUseSchema = z.object({ page: z.string(), month: month.nullable() })

// `answered` comes from a page's numbers; `chat` is a reply that read none; `unclear` comes with questions Coin can answer.
export const answerSchema = z.object({
  text: z.string(),
  used: z.array(toolUseSchema),
  outcome: z.enum(['answered', 'chat', 'unclear']),
  from_page: z.array(z.string()),
  note: z.string().nullable(),
  examples: z.array(z.string()),
  // Dollar amounts in the text that nothing Coin read gave it.
  unmatched: z.array(z.string()),
})

// One line of the stream: where Coin is looking, a piece of the answer, the whole answer, or the stream breaking.
export const coinEventSchema = z.discriminatedUnion('type', [
  z.object({ type: z.literal('step'), ...toolUseSchema.shape }),
  z.object({ type: z.literal('text'), text: z.string() }),
  z.object({ type: z.literal('done'), answer: answerSchema }),
  z.object({ type: z.literal('error'), message: z.string() }),
])

// Why the API wouldn't take a question, in words for him.
export const refusalSchema = z.object({ detail: z.string() })

export type Answer = z.infer<typeof answerSchema>
export type ToolUse = z.infer<typeof toolUseSchema>
export type CoinEvent = z.infer<typeof coinEventSchema>
