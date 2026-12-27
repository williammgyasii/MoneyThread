import { plainButton } from '@/lib/ui'
import { useAnswerPayerMutation } from './api'

/** Yes and No for one payer; either is kept, and he is never asked about it again. */
export function AnswerButtons({ payerKey }: { payerKey: string }) {
  const [answerPayer, { isLoading }] = useAnswerPayerMutation()
  return (
    <>
      <button type="button" className={`${plainButton} text-ink`} disabled={isLoading} onClick={() => answerPayer({ payerKey, same: true })}>
        Yes, same payer
      </button>
      <button type="button" className={`${plainButton} text-ink`} disabled={isLoading} onClick={() => answerPayer({ payerKey, same: false })}>
        No, different payers
      </button>
    </>
  )
}
