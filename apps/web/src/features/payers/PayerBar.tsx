import { useState } from 'react'
import { notice, quietButton } from '@/lib/ui'
import { AnswerButtons } from './AnswerButtons'
import { useGetPayersQuery } from './api'
import { payerNames } from './names'

/** At the top of every page: the first payer whose money in shows under two names, until he answers or closes it.
 * Closed, it stays away until he next opens the app. */
export function PayerBar() {
  const { data } = useGetPayersQuery()
  const [closed, setClosed] = useState(false)
  const [first] = data?.suggestions ?? []
  if (closed || first === undefined) return null

  const sentence = `These might be the same payer: ${payerNames(first.names)}.`
  return (
    <section aria-label="Same payer?" className={`${notice} mb-4 flex flex-wrap items-center gap-3`}>
      <p className="line-clamp-2 min-w-0 flex-1 break-words" title={sentence}>
        {sentence}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <AnswerButtons key={first.payer_key} payerKey={first.payer_key} />
        <button type="button" className={quietButton} onClick={() => setClosed(true)}>
          Not now
        </button>
      </div>
    </section>
  )
}
