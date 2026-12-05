import type { z } from 'zod'
import { baseApi } from '@/lib/baseApi'
import {
  linkedBankSchema,
  linkTokenSchema,
  meSchema,
  syncSummarySchema,
  type LinkBankRequest,
  type Me,
  type SyncSummary,
} from './schemas'

// Linking, refreshing and unlinking change everything a bank feeds: its ledger, bills and recurring money.
const BANK_DATA = ['Ledger', 'Transactions', 'Liabilities', 'Recurring', 'Dashboard', 'Insights'] as const

export const banksApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getMe: build.query<Me, void>({
      query: () => '/me',
      responseSchema: meSchema,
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
  useCreateLinkTokenMutation,
  useGetMeQuery,
  useLinkBankMutation,
  useSyncBanksMutation,
  useUnlinkBankMutation,
} = banksApi
