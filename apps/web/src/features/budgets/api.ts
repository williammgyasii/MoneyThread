import { baseApi } from '@/lib/baseApi'
import { budgetSchema, type Budget } from './schemas'

// `amount` as 300.00; null clears it.
export type BudgetChange = { categoryId: string; amount: string | null }

export const budgetsApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    // Filing a row or editing a category changes what's in a month, so it follows both.
    getBudget: build.query<Budget, { month: string; today: string }>({
      query: ({ month, today }) => `/budget?${new URLSearchParams({ month, today })}`,
      responseSchema: budgetSchema,
      providesTags: ['Budget', 'Categories', 'Transactions'],
    }),
    setBudget: build.mutation<{ amount: string | null }, BudgetChange>({
      query: ({ categoryId, amount }) => ({ url: `/categories/${categoryId}/budget`, method: 'PUT', body: { amount } }),
      invalidatesTags: ['Budget'],
    }),
  }),
})

export const { useGetBudgetQuery, useSetBudgetMutation } = budgetsApi
