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
  }),
})

export const { useGetLiabilitiesQuery, useGetRecurringQuery, useAnswerRecurringMutation } = planningApi
