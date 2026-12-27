import { describe, expect, it } from 'vitest'
import { pageWords, readEvents } from './stream'

function streamOf(...chunks: string[]): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(bytes.encode(chunk))
      controller.close()
    },
  })
}

async function all(stream: ReadableStream<Uint8Array>) {
  const events = []
  for await (const event of readEvents(stream)) events.push(event)
  return events
}

describe('reading Coin’s stream', () => {
  it('WHEN lines arrive whole THEN each is one event, in order', async () => {
    const events = await all(
      streamOf('data: {"type": "step", "page": "Categories", "month": "2026-11"}\n\n', 'data: {"type": "text", "text": "You spent "}\n\n'),
    )

    expect(events).toEqual([
      { type: 'step', page: 'Categories', month: '2026-11' },
      { type: 'text', text: 'You spent ' },
    ])
  })

  it('WHEN a line is split across pieces, even inside a letter THEN it is read once it is whole', async () => {
    const line = new TextEncoder().encode('data: {"type": "text", "text": "Café"}\n\n')
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(line.slice(0, 36))
        controller.enqueue(line.slice(36))
        controller.close()
      },
    })

    expect(await all(stream)).toEqual([{ type: 'text', text: 'Café' }])
  })

  it('WHEN a line is not an event THEN it is skipped', async () => {
    const events = await all(streamOf(': keep-alive\n\n', 'data: {"type": "nonsense"}\n\n', 'data: {"type": "error", "message": "cut_off"}\n\n'))

    expect(events).toEqual([{ type: 'error', message: 'cut_off' }])
  })
})

describe('naming a page an answer read', () => {
  it.each([
    [{ page: 'Categories', month: '2026-11' }, 'Categories, November 2026'],
    [{ page: 'Recurring', month: null }, 'Recurring'],
    [{ page: 'Budget', month: '2026-12' }, 'Budget, December 2026'],
    [{ page: 'Search', month: null }, 'Search'],
    [{ page: 'Transactions', month: '2026-12' }, 'Transactions, December 2026'],
  ])('WHEN it read %o THEN it says %s', (use, words) => {
    expect(pageWords(use)).toBe(words)
  })
})
