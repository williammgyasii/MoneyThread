import type { FiledCategory } from '@/features/categories/schemas'
import { baseApi } from '@/lib/baseApi'
import { filterEntries } from './filters'
import {
  transactionSchema,
  transactionDetailSchema,
  transactionFacetsSchema,
  transactionsPageSchema,
  type Transaction,
  type TransactionDetail,
  type TransactionFacets,
  type TransactionsPage,
  type TransactionsView,
} from './schemas'

// `category` is his pick, shown at once; null hands the row back to his rules and Plaid.
export type CategoryPick = { id: string; category: FiledCategory | null }

const PAGE_SIZE = 50
const RECENT = 5

export const transactionsApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    // One cache entry per view; each page asks for the one after it with the cursor the last page gave.
    getTransactions: build.infiniteQuery<TransactionsPage, TransactionsView, string | null>({
      infiniteQueryOptions: {
        initialPageParam: null,
        getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
      },
      query: ({ queryArg: { sort, dir, q, filters }, pageParam }) => {
        // Built by hand: a filter can repeat (account=a-1&account=a-2), which a params object can't say.
        const params = new URLSearchParams({ sort, dir })
        if (q) params.set('q', q)
        for (const [key, value] of filterEntries(filters)) params.append(key, value)
        params.set('page_size', String(PAGE_SIZE))
        if (pageParam) params.set('cursor', pageParam)
        return `/transactions?${params}`
      },
      responseSchema: transactionsPageSchema,
      providesTags: ['Transactions'],
    }),
    getRecentTransactions: build.query<TransactionsPage, void>({
      query: () => ({ url: '/transactions', params: { page_size: RECENT } }),
      responseSchema: transactionsPageSchema,
      providesTags: ['Transactions'],
    }),
    // `months` as 2026-12: the counts are only theirs; none counts every month.
    getTransactionFacets: build.query<TransactionFacets, string[]>({
      query: (months) => {
        const params = new URLSearchParams(months.map((month) => ['month', month]))
        return months.length > 0 ? `/transactions/facets?${params}` : '/transactions/facets'
      },
      responseSchema: transactionFacetsSchema,
      providesTags: ['Transactions'],
    }),
    getTransaction: build.query<TransactionDetail, string>({
      query: (id) => `/transactions/${id}`,
      responseSchema: transactionDetailSchema,
      providesTags: ['Transactions'],
    }),
  }),
})

const pickingApi = transactionsApi.injectEndpoints({
  endpoints: (build) => ({
    pickCategory: build.mutation<Transaction, CategoryPick>({
      query: ({ id, category }) => ({ url: `/transactions/${id}`, method: 'PATCH', body: { category_id: category?.id ?? null } }),
      responseSchema: transactionSchema,
      // Every cached page shows the pick at once, and goes back if the save fails.
      async onQueryStarted({ id, category }, { dispatch, getState, queryFulfilled }) {
        if (category === null) return
        const patches = transactionsApi.util.selectCachedArgsForQuery(getState(), 'getTransactions').map((view) =>
          dispatch(
            transactionsApi.util.updateQueryData('getTransactions', view, (draft) => {
              for (const row of draft.pages.flatMap((page) => page.transactions)) {
                if (row.id === id) Object.assign(row, { category, category_set_by: 'you', rule_clash: [] })
              }
            }),
          ),
        )
        await queryFulfilled.catch(() => patches.forEach((patch) => patch.undo()))
      },
      invalidatesTags: (saved) => (saved ? ['Transactions'] : []),
    }),
  }),
})

export const { usePickCategoryMutation } = pickingApi

export const {
  useGetTransactionsInfiniteQuery,
  useGetRecentTransactionsQuery,
  useGetTransactionFacetsQuery,
  useGetTransactionQuery,
} = transactionsApi
