import { useEffect, useRef, type FormEvent, type KeyboardEvent } from 'react'
import { ArrowUpIcon, SquarePenIcon, XIcon } from 'lucide-react'
import { muted } from '@/lib/ui'
import { blocks, type Part } from './answerText'
import { pageWords } from './stream'
import type { Coin, Turn } from './useCoin'

export const COIN_PANEL_ID = 'coin'

const STARTERS = ['What did I spend the most on this month?', 'How much came in this month?']

const chip =
  'rounded-full bg-surface px-3 py-1.5 text-left text-sm text-ink ring-1 ring-line transition-colors duration-200 hover:bg-raised disabled:opacity-60'
const headerButton =
  'grid size-8 place-items-center rounded-lg text-ink-muted transition-colors hover:bg-raised hover:text-ink disabled:opacity-40'

/**
 * Coin over the page: a drawer on the right on a desktop, so the page keeps its width; the whole screen on a phone.
 * The conversation is held by the shell, so closing the panel or moving between pages keeps what was said.
 */
export function CoinPanel({ coin, onClose }: { coin: Coin; onClose: () => void }) {
  const { draft, setDraft, turns, asking, problem, ask, startOver } = coin
  const box = useRef<HTMLTextAreaElement>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    box.current?.focus()
  }, [])
  const last = turns.at(-1)
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' })
  }, [last?.text, last?.looking, turns.length])

  function send(event: FormEvent) {
    event.preventDefault()
    void ask(draft)
  }

  function newConversation() {
    startOver()
    box.current?.focus()
  }

  // Enter sends; Shift+Enter starts a new line.
  function sendOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) send(event)
  }

  return (
    <aside
      id={COIN_PANEL_ID}
      aria-label="Coin"
      className="fixed inset-0 z-30 flex flex-col bg-canvas pt-[env(safe-area-inset-top)] motion-safe:animate-rise md:left-auto md:w-[380px] md:border-l md:border-line md:pt-0 md:shadow-[-12px_0_32px_-16px_rgb(0_0_0/0.18)]"
    >
      <header className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-2">
          <span aria-hidden className="grid size-7 place-items-center rounded-full bg-ink text-[13px] font-semibold text-surface">
            C
          </span>
          <span className="font-semibold tracking-tight">Coin</span>
        </div>
        <div className="flex items-center gap-1">
          {turns.length > 0 && (
            <button type="button" aria-label="New conversation" title="New conversation" disabled={asking} onClick={newConversation} className={headerButton}>
              <SquarePenIcon className="size-4" />
            </button>
          )}
          <button type="button" aria-label="Close Coin" onClick={onClose} className={headerButton}>
            <XIcon className="size-4" />
          </button>
        </div>
      </header>

      <div className="flex-1 space-y-6 overflow-y-auto px-4 pb-4 pt-2">
        {turns.length === 0 && (
          <div className="pt-6">
            <p className="text-lg font-semibold tracking-tight">Ask about your money.</p>
            <p className={`${muted} mt-1`}>Coin answers from your own pages, and says which ones.</p>
            <div className="mt-5 flex flex-col items-start gap-2">
              {STARTERS.map((starter) => (
                <button key={starter} type="button" className={chip} disabled={asking} onClick={() => void ask(starter)}>
                  {starter}
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((turn, at) => (
          <TurnView key={at} turn={turn} asking={asking} onAsk={(question) => void ask(question)} />
        ))}
        <div ref={end} />
      </div>

      {problem && (
        <p role="alert" className="mx-4 mb-2 rounded-lg bg-loss/10 px-3 py-2 text-sm text-loss">
          {problem}
        </p>
      )}

      <form onSubmit={send} className="px-3 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] pt-1">
        <div className="flex items-end gap-2 rounded-2xl bg-surface px-3.5 py-2.5 ring-1 ring-line transition-shadow focus-within:ring-ink/30">
          <textarea
            ref={box}
            aria-label="Ask Coin"
            rows={1}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={sendOnEnter}
            maxLength={500}
            placeholder="Ask about your money…"
            className="max-h-32 min-h-6 flex-1 resize-none bg-transparent text-[0.9375rem] leading-6 outline-none [field-sizing:content] placeholder:text-ink-muted"
          />
          <button
            type="submit"
            aria-label="Send"
            disabled={asking || !draft.trim()}
            className="grid size-7 shrink-0 place-items-center rounded-full bg-ink text-surface transition-opacity disabled:opacity-30"
          >
            <ArrowUpIcon className="size-4" />
          </button>
        </div>
      </form>
    </aside>
  )
}

function TurnView({ turn, asking, onAsk }: { turn: Turn; asking: boolean; onAsk: (question: string) => void }) {
  const { question, looking, text, answer, cutOff } = turn
  const waiting = !looking && !text && !answer && !cutOff

  return (
    <div className="space-y-3">
      <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-raised px-3.5 py-2 text-[0.9375rem]">{question}</p>
      <div className="space-y-2">
        {waiting && <Thinking />}
        {looking && <p className={`${muted} motion-safe:animate-pulse`}>{`Looking at ${pageWords(looking)}…`}</p>}
        {text && <AnswerText text={text} />}
        {answer && answer.unmatched.length > 0 && <p className="text-sm text-warn">{unmatchedWarning(answer.unmatched)}</p>}
        {answer && answer.outcome === 'answered' && answer.used.length > 0 && (
          <p className="text-xs text-ink-muted">
            {`How I got this: ${[...new Set(answer.used.map(pageWords))].join('; ')}${answer.from_page.length > 0 ? ' (the month on your page)' : ''}`}
          </p>
        )}
        {answer?.note && <p className="text-xs text-ink-muted/80">{answer.note}</p>}
        {answer && answer.examples.length > 0 && (
          <div className="flex flex-col items-start gap-2 pt-1">
            {answer.examples.map((example) => (
              <button key={example} type="button" className={chip} disabled={asking} onClick={() => onAsk(example)}>
                {example}
              </button>
            ))}
          </div>
        )}
        {cutOff && (
          <p role="alert" className="text-sm text-loss">
            The answer was cut off. Ask again?
          </p>
        )}
      </div>
    </div>
  )
}

function unmatchedWarning(amounts: string[]): string {
  const them = amounts.length > 1 ? 'them' : 'it'
  return `I couldn't match ${new Intl.ListFormat('en-US').format(amounts)} to your pages. Check ${them} before relying on ${them}.`
}

// Three dots taking turns, in place of an answer, from the moment he sends until Coin reads a page or writes.
function Thinking() {
  return (
    <div role="status" aria-label="Coin is thinking" className="flex h-6 items-center gap-1">
      {[0, 150, 300].map((delay) => (
        <span key={delay} style={{ animationDelay: `${delay}ms` }} className="size-1.5 rounded-full bg-ink-muted motion-safe:animate-bounce" />
      ))}
    </div>
  )
}

function AnswerText({ text }: { text: string }) {
  return (
    <div className="space-y-2 text-[0.9375rem] leading-relaxed">
      {blocks(text).map((block, at) =>
        block.kind === 'paragraph' ? (
          <p key={at}>
            <Words parts={block.parts} />
          </p>
        ) : (
          <ul key={at} className="space-y-1 pl-1">
            {block.items.map((item, line) => (
              <li key={line} className="flex gap-2 before:mt-[0.6em] before:size-1 before:shrink-0 before:rounded-full before:bg-ink-muted">
                <span>
                  <Words parts={item} />
                </span>
              </li>
            ))}
          </ul>
        ),
      )}
    </div>
  )
}

function Words({ parts }: { parts: Part[] }) {
  return parts.map((part, at) => (part.bold ? <strong key={at} className="font-semibold">{part.text}</strong> : part.text))
}
