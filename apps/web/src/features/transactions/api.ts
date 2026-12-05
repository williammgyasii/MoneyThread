import { baseApi } from '@/lib/baseApi'
import { filterEntries } from './filters'
import {
  lastVisitSchema,
  transactionDetailSchema,
  transactionFacetsSchema,
  transactionsPageSchema,
  type LastVisit,
  type TransactionDetail,
  type TransactionFacets,
  type TransactionsPage,
  type TransactionsView,
} from './schemas'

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
    getTransactionFacets: build.query<TransactionFacets, void>({
      query: () => '/transactions/facets',
      responseSchema: transactionFacetsSchema,
      providesTags: ['Transactions'],
    }),
    getTransaction: build.query<TransactionDetail, string>({
      query: (id) => `/transactions/${id}`,
      responseSchema: transactionDetailSchema,
      providesTags: ['Transactions'],
    }),
    // No tag: a sync's refetch must not swap in the visit this page just recorded.
    getLastVisit: build.query<LastVisit, void>({
      query: () => '/transactions/seen',
      responseSchema: lastVisitSchema,
    }),
    recordVisit: build.mutation<void, void>({
      query: () => ({ url: '/transactions/seen', method: 'POST' }),
    }),
  }),
})

export const {
  useGetTransactionsInfiniteQuery,
  useGetRecentTransactionsQuery,
  useGetTransactionFacetsQuery,
  useGetTransactionQuery,
  useGetLastVisitQuery,
  useRecordVisitMutation,
} = transactionsApi
