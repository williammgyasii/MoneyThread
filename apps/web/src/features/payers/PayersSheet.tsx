import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { muted, panelTitle, plainButton, row, rowMain, rows, rowSub, rowTitle } from '@/lib/ui'
import { AnswerButtons } from './AnswerButtons'
import { useForgetPayerMutation, useGetPayersQuery } from './api'
import { payerNames } from './names'

const LOADING_ROWS = 3

/** Every payer he was or will be asked about, opened from Transactions; an answer can be undone here. */
export function PayersSheet({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { data, isLoading, isError } = useGetPayersQuery()
  const [forgetPayer] = useForgetPayerMutation()
  const suggestions = data?.suggestions ?? []
  const answers = data?.answers ?? []

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="overflow-y-auto bg-canvas data-[side=right]:w-full data-[side=right]:sm:max-w-xl">
        <SheetHeader>
          <SheetTitle className="text-lg font-semibold">Payers</SheetTitle>
        </SheetHeader>
        <div className="grid grid-cols-1 gap-6 px-4 pb-6">
          {isLoading && (
            <div className="space-y-3 py-2" aria-label="Loading payers">
              {Array.from({ length: LOADING_ROWS }, (_, i) => (
                <Skeleton key={i} className="h-6 w-full" />
              ))}
            </div>
          )}
          {isError && !data && <p className={muted}>Couldn't load your payers. Press Refresh to try again.</p>}
          {data && suggestions.length === 0 && answers.length === 0 && (
            <p className={muted}>No two names look like the same payer yet.</p>
          )}
          {suggestions.length > 0 && (
            <section>
              <h2 className={panelTitle}>Waiting for you</h2>
              <ul aria-label="Waiting for you" className={rows}>
                {suggestions.map((suggestion) => (
                  <li key={suggestion.payer_key} className="grid gap-2 py-3 text-sm">
                    <p className="break-words">The same payer? {payerNames(suggestion.names)}</p>
                    <div className="flex flex-wrap gap-2">
                      <AnswerButtons payerKey={suggestion.payer_key} />
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {answers.length > 0 && (
            <section>
              <h2 className={panelTitle}>Your answers</h2>
              <ul aria-label="Your answers" className={rows}>
                {answers.map((answer) => (
                  <li key={answer.payer_key} className={row}>
                    <span className={rowMain}>
                      <span className={rowTitle} title={answer.payer_key}>
                        {answer.payer_key}
                      </span>
                      <span className={rowSub} title={payerNames(answer.names)}>
                        {answer.same ? 'Same payer' : 'Different payers'} · {payerNames(answer.names)}
                      </span>
                    </span>
                    <button
                      type="button"
                      aria-label={`Undo ${answer.payer_key}`}
                      className={`${plainButton} text-ink`}
                      onClick={() => forgetPayer(answer.payer_key)}
                    >
                      Undo
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
