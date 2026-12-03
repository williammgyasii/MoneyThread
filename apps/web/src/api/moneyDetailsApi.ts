import { baseApi } from './baseApi'
import { liabilitiesSchema, recurringSchema, type Liabilities, type Recurring } from './schemas'

export const moneyDetailsApi = baseApi.injectEndpoints({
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
  }),
})

export const { useGetLiabilitiesQuery, useGetRecurringQuery } = moneyDetailsApi
