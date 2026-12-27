import { baseApi } from '@/lib/baseApi'
import { liabilitiesSchema, recurringSchema, type Liabilities, type Recurring } from './schemas'

export const planningApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getLiabilities: build.query<Liabilities, void>({
      query: () => '/liabilities',
      responseSchema: liabilitiesSchema,
      providesTags: ['Liabilities'],
    }),
    getRecurring: build.query<Recurring, void>({
      query: () => '/recurring',
      responseSchema: recurringSchema,
      providesTags: ['Recurring'],
    }),
    // Yes stops the question; no takes the stream off Recurring and the calendars, cancelled saying he stopped it.
    answerRecurring: build.mutation<void, { id: string; recurring: boolean; cancelled?: boolean }>({
      query: ({ id, ...answer }) => ({ url: `/recurring/${id}/answer`, method: 'PUT', body: answer }),
      invalidatesTags: ['Recurring', 'Insights'],
    }),
    // He says a transaction repeats; the same name again changes how often and what it's for.
    markRecurring: build.mutation<void, { transaction_id: string; frequency: string; purpose: string }>({
      query: (mark) => ({ url: '/recurring', method: 'POST', body: mark }),
      invalidatesTags: ['Recurring', 'Insights'],
    }),
    // Forgets a mark he made by mistake; what Plaid spotted can only be answered.
    unmarkRecurring: build.mutation<void, string>({
      query: (id) => ({ url: `/recurring/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Recurring', 'Insights'],
    }),
  }),
})

export const {
  useGetLiabilitiesQuery,
  useGetRecurringQuery,
  useAnswerRecurringMutation,
  useMarkRecurringMutation,
  useUnmarkRecurringMutation,
} = planningApi
