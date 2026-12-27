import { formatMonthTitle } from '@/lib/dates'
import { coinEventSchema, type CoinEvent, type ToolUse } from './schemas'

/** The events of POST /api/coin as they arrive: one `data:` line each (Server-Sent Events). A line that isn't an
 * event Coin knows is skipped, so a newer API can add one without breaking an older page. */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<CoinEvent> {
  const reader = body.getReader()
  // `stream: true` holds back a letter cut in half until its other half comes.
  const decoder = new TextDecoder()
  let rest = ''
  for (;;) {
    const { done, value } = await reader.read()
    rest += done ? decoder.decode() : decoder.decode(value, { stream: true })
    const lines = rest.split('\n')
    rest = done ? '' : lines.pop()!
    for (const line of lines) {
      const event = line.startsWith('data: ') ? coinEventSchema.safeParse(JSON.parse(line.slice(6))) : null
      if (event?.success) yield event.data
    }
    if (done) return
  }
}

/** Categories, November 2026: where he can check what an answer read. */
export function pageWords(use: ToolUse): string {
  return use.month ? `${use.page}, ${formatMonthTitle(use.month)}` : use.page
}
