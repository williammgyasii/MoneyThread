import { baseApi } from '@/lib/baseApi'
import { payersSchema, type Payers } from './schemas'

// An answer renames rows and streams wherever they show, so the lists and Home load again.
const NAMED = ['Payers', 'Transactions', 'Recurring', 'Insights'] as const

export const payersApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getPayers: build.query<Payers, void>({
      query: () => '/payers',
      responseSchema: payersSchema,
      providesTags: ['Payers'],
    }),
    answerPayer: build.mutation<void, { payerKey: string; same: boolean }>({
      query: ({ payerKey, same }) => ({ url: `/payers/${encodeURIComponent(payerKey)}`, method: 'PUT', body: { same } }),
      // The bar moves to the next payer at once. A failed save asks again: the undo skips data a later answer
      // already changed, and the tags below reload the list on failure too.
      async onQueryStarted({ payerKey }, { dispatch, queryFulfilled }) {
        const patch = dispatch(
          payersApi.util.updateQueryData('getPayers', undefined, (draft) => {
            draft.suggestions = draft.suggestions.filter((suggestion) => suggestion.payer_key !== payerKey)
          }),
        )
        await queryFulfilled.catch(() => patch.undo({ ifUnchanged: true }))
      },
      invalidatesTags: [...NAMED],
    }),
    forgetPayer: build.mutation<void, string>({
      query: (payerKey) => ({ url: `/payers/${encodeURIComponent(payerKey)}`, method: 'DELETE' }),
      // Undo puts the payer back in the waiting list at once, the same way an answer leaves it.
      async onQueryStarted(payerKey, { dispatch, queryFulfilled }) {
        const patch = dispatch(
          payersApi.util.updateQueryData('getPayers', undefined, (draft) => {
            const undone = draft.answers.find((answer) => answer.payer_key === payerKey)
            if (undone === undefined) return
            draft.answers = draft.answers.filter((answer) => answer.payer_key !== payerKey)
            draft.suggestions.push({ payer_key: undone.payer_key, names: undone.names })
          }),
        )
        await queryFulfilled.catch(() => patch.undo({ ifUnchanged: true }))
      },
      invalidatesTags: [...NAMED],
    }),
  }),
})

export const { useGetPayersQuery, useAnswerPayerMutation, useForgetPayerMutation } = payersApi
