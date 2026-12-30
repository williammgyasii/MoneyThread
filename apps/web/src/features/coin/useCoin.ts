import { useState } from 'react'
import { useLocation } from 'react-router'
import { localDay } from '@/lib/dates'
import { refusalSchema, type Answer, type ToolUse } from './schemas'
import { readEvents } from './stream'

export type Turn = {
  question: string
  // The page Coin is reading right now; null once it writes.
  looking: ToolUse | null
  text: string
  answer: Answer | null
  cutOff: boolean
}

export const NOT_ANSWERING = "Coin isn't answering right now. Try again in a minute."

/** The page he's on, as its path and the parameters its address carries, each name with all its values. */
function pageOf(pathname: string, search: string): { path: string; params: Record<string, string[]> } {
  const params: Record<string, string[]> = {}
  for (const [name, value] of new URLSearchParams(search)) params[name] = [...(params[name] ?? []), value]
  return { path: pathname, params }
}

// The API takes at most this many earlier turns, each answer at most this long; a longer one would refuse the question.
const EARLIER_TURNS = 6
const EARLIER_ANSWER_LENGTH = 2000

/** The last answered turns, oldest first; one cut off or still coming has no answer to go back with. */
function earlierOf(turns: Turn[]): { question: string; answer: string; unmatched: string[] }[] {
  return turns
    .filter((turn) => turn.answer !== null)
    .slice(-EARLIER_TURNS)
    .map((turn) => ({ question: turn.question, answer: turn.answer!.text.slice(0, EARLIER_ANSWER_LENGTH), unmatched: turn.answer!.unmatched }))
}

export type Coin = ReturnType<typeof useCoin>

/** One conversation with Coin: what he's typing, each question and its answer as it streams. Held by the shell, so
 * it lasts while the panel is closed and while he moves between pages, until he reloads or starts a new one.
 * Each question goes with the page he's on, so it can leave out what the page shows. */
export function useCoin() {
  const { pathname, search } = useLocation()
  const [draft, setDraft] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [asking, setAsking] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  const update = (change: Partial<Turn>) => setTurns((all) => [...all.slice(0, -1), { ...all.at(-1)!, ...change }])

  async function ask(question: string) {
    const words = question.trim()
    if (!words || asking) return
    const earlier = earlierOf(turns)
    setProblem(null)
    setAsking(true)
    // His question goes up at once; the API answers only once the model has picked what to read, seconds later.
    setDraft('')
    setTurns((all) => [...all, { question: words, looking: null, text: '', answer: null, cutOff: false }])
    try {
      const response = await fetch(
        new Request(new URL('/api/coin', window.location.origin), {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ question: words, today: localDay(), page: pageOf(pathname, search), earlier }),
        }),
      )
      if (!response.ok || !response.body) {
        // The day's questions are used up: the API says how many that is.
        notAnswered(words, response.status === 429 ? refusalSchema.parse(await response.json()).detail : NOT_ANSWERING)
        return
      }
      await listen(response.body)
    } catch {
      notAnswered(words)
    } finally {
      setAsking(false)
    }
  }

  // Nothing was said yet, so the question comes back down to the box to send again.
  function notAnswered(question: string, why = NOT_ANSWERING) {
    setTurns((all) => all.slice(0, -1))
    setDraft(question)
    setProblem(why)
  }

  function startOver() {
    setTurns([])
    setProblem(null)
  }

  async function listen(body: ReadableStream<Uint8Array>) {
    let text = ''
    try {
      for await (const event of readEvents(body)) {
        if (event.type === 'step') {
          // Words written before a tool runs ("Let me look") give way to the answer after it.
          text = ''
          update({ looking: { page: event.page, month: event.month }, text })
        } else if (event.type === 'text') {
          text += event.text
          update({ looking: null, text })
        } else if (event.type === 'done') {
          update({ looking: null, text: event.answer.text, answer: event.answer })
          return
        } else {
          break
        }
      }
    } catch {
      // The connection dropped halfway: what came stays, marked cut off.
    }
    update({ looking: null, cutOff: true })
  }

  return { draft, setDraft, turns, asking, problem, ask, startOver }
}
