import { baseApi } from '@/lib/baseApi'
import { accountHistoriesSchema, ledgerSchema, type Ledger } from './schemas'
import type { z } from 'zod'

export const accountsApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getLedger: build.query<Ledger, void>({
      query: () => '/ledger',
      responseSchema: ledgerSchema,
      providesTags: ['Ledger'],
    }),
    getAccountHistories: build.query<z.infer<typeof accountHistoriesSchema>, { since: string; today: string }>({
      query: ({ since, today }) => ({ url: '/accounts/history', params: { since, today } }),
      responseSchema: accountHistoriesSchema,
      providesTags: ['Ledger'],
    }),
  }),
})

export const { useGetLedgerQuery, useGetAccountHistoriesQuery } = accountsApi
