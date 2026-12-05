import { baseApi } from './baseApi'
import {
  ledgerSchema,
  linkedBankSchema,
  linkTokenSchema,
  meSchema,
  syncSummarySchema,
  type Ledger,
  type LinkBankRequest,
  type Me,
  type SyncSummary,
} from './schemas'
import type { z } from 'zod'

// Linking, refreshing and unlinking change everything a bank feeds: its ledger, bills and recurring money.
const BANK_DATA = ['Ledger', 'Liabilities', 'Recurring', 'Dashboard', 'Insights'] as const

export const ledgerApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getMe: build.query<Me, void>({
      query: () => '/me',
      responseSchema: meSchema,
    }),
    getLedger: build.query<Ledger, void>({
      query: () => ({ url: '/ledger', params: { limit: 200 } }),
      responseSchema: ledgerSchema,
      providesTags: ['Ledger'],
    }),
    createLinkToken: build.mutation<z.infer<typeof linkTokenSchema>, void>({
      query: () => ({ url: '/link-token', method: 'POST' }),
      responseSchema: linkTokenSchema,
    }),
    linkBank: build.mutation<z.infer<typeof linkedBankSchema>, LinkBankRequest>({
      query: (body) => ({ url: '/bank-links', method: 'POST', body }),
      responseSchema: linkedBankSchema,
      invalidatesTags: [...BANK_DATA],
    }),
    syncBanks: build.mutation<SyncSummary, void>({
      query: () => ({ url: '/bank-links/sync', method: 'POST' }),
      responseSchema: syncSummarySchema,
      invalidatesTags: [...BANK_DATA],
    }),
    unlinkBank: build.mutation<void, string>({
      query: (bankLinkId) => ({ url: `/bank-links/${bankLinkId}`, method: 'DELETE' }),
      invalidatesTags: [...BANK_DATA],
    }),
  }),
})

export const {
  useGetLedgerQuery,
  useCreateLinkTokenMutation,
  useGetMeQuery,
  useLinkBankMutation,
  useSyncBanksMutation,
  useUnlinkBankMutation,
} = ledgerApi
