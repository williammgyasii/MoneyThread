import { baseApi } from '@/lib/baseApi'
import { ledgerSchema, type Ledger } from './schemas'

export const accountsApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getLedger: build.query<Ledger, void>({
      query: () => '/ledger',
      responseSchema: ledgerSchema,
      providesTags: ['Ledger'],
    }),
  }),
})

export const { useGetLedgerQuery } = accountsApi
