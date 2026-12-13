import type { FiledCategory } from '@/features/categories/schemas'
import { baseApi } from '@/lib/baseApi'
import { filterEntries, type TransactionFilters } from './filters'
import {
  transactionSchema,
  transactionDetailSchema,
  transactionFacetsSchema,
  transactionsPageSchema,
  transactionWeeksSchema,
  similarTransactionsSchema,
  type SimilarTransactions,
  type Transaction,
  type TransactionDetail,
  type TransactionFacets,
  type TransactionsPage,
  type TransactionsView,
  type TransactionWeeks,
} from './schemas'

// `category` is his pick, shown at once; null hands the row back to his rules and Plaid.
export type CategoryPick = { id: string; category: FiledCategory | null }

const PAGE_SIZE = 50
const RECENT = 5
// The server answers nothing for shorter searches too; asking would only cost a round trip.
const SHORTEST_SIMILAR_SEARCH = 3

export function asksForSimilar(q: string): boolean {
  return q.trim().length >= SHORTEST_SIMILAR_SEARCH
}

// Built by hand: a filter can repeat (account=a-1&account=a-2), which a params object can't say.
function viewParams({ sort, dir, q, filters }: TransactionsView): URLSearchParams {
  const params = new URLSearchParams({ sort, dir })
  if (q) params.set('q', q)
  for (const [key, value] of filterEntries(filters)) params.append(key, value)
  return params
}

export const transactionsApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    // One cache entry per view; each page asks for the one after it with the cursor the last page gave.
    getTransactions: build.infiniteQuery<TransactionsPage, TransactionsView, string | null>({
      infiniteQueryOptions: {
        initialPageParam: null,
        getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
      },
      query: ({ queryArg, pageParam }) => {
        const params = viewParams(queryArg)
        params.set('page_size', String(PAGE_SIZE))
        if (pageParam) params.set('cursor', pageParam)
        return `/transactions?${params}`
      },
      responseSchema: transactionsPageSchema,
      providesTags: ['Transactions'],
    }),
    getSimilarTransactions: build.query<SimilarTransactions, TransactionsView>({
      query: (view) => `/transactions/similar?${viewParams(view)}`,
      responseSchema: similarTransactionsSchema,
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
    // The picked week stays out: every week of the month is added up, so each header has its own.
    getTransactionWeeks: build.query<TransactionWeeks, TransactionFilters>({
      query: (filters) => `/transactions/weeks?${new URLSearchParams(filterEntries({ ...filters, week: null }))}`,
      responseSchema: transactionWeeksSchema,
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

const notesApi = transactionsApi.injectEndpoints({
  endpoints: (build) => ({
    // Empty takes the note off.
    saveNote: build.mutation<Transaction, { id: string; note: string }>({
      query: ({ id, note }) => ({ url: `/transactions/${id}/note`, method: 'PUT', body: { note } }),
      responseSchema: transactionSchema,
      // Every cached page shows the note at once, and goes back if the save fails.
      async onQueryStarted({ id, note }, { dispatch, getState, queryFulfilled }) {
        const patches = transactionsApi.util.selectCachedArgsForQuery(getState(), 'getTransactions').map((view) =>
          dispatch(
            transactionsApi.util.updateQueryData('getTransactions', view, (draft) => {
              for (const row of draft.pages.flatMap((page) => page.transactions)) {
                if (row.id === id) row.note = note.trim() || null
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
export const { useSaveNoteMutation } = notesApi

const deletingApi = transactionsApi.injectEndpoints({
  endpoints: (build) => ({
    // false restores it.
    setDeleted: build.mutation<Transaction, { id: string; deleted: boolean }>({
      query: ({ id, deleted }) => ({ url: `/transactions/${id}/deleted`, method: 'PUT', body: { deleted } }),
      responseSchema: transactionSchema,
      // The row leaves the list it was in at once (deleting from the list, restoring from Deleted), and comes back
      // if the save fails.
      async onQueryStarted({ id }, { dispatch, getState, queryFulfilled }) {
        const patches = transactionsApi.util.selectCachedArgsForQuery(getState(), 'getTransactions').map((view) =>
          dispatch(
            transactionsApi.util.updateQueryData('getTransactions', view, (draft) => {
              for (const page of draft.pages) {
                const before = page.transactions.length
                page.transactions = page.transactions.filter((row) => row.id !== id)
                page.total -= before - page.transactions.length
              }
            }),
          ),
        )
        await queryFulfilled.catch(() => patches.forEach((patch) => patch.undo()))
      },
      // Every total on every page counts it or stops counting it.
      invalidatesTags: (saved) => (saved ? ['Transactions', 'Insights', 'Dashboard', 'Rules'] : []),
    }),
  }),
})

export const { useSetDeletedMutation } = deletingApi

export const {
  useGetTransactionsInfiniteQuery,
  useGetRecentTransactionsQuery,
  useGetTransactionFacetsQuery,
  useGetTransactionWeeksQuery,
  useGetTransactionQuery,
  useGetSimilarTransactionsQuery,
} = transactionsApi

/** Rows that mean what the search means, for the same filters as the table; only once a search is long enough. */
export function useSimilarTransactions(view: TransactionsView) {
  return useGetSimilarTransactionsQuery(view, { skip: !asksForSimilar(view.q) })
}
