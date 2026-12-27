import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react'

// Each area adds its endpoints with baseApi.injectEndpoints, so they share one cache and one middleware.
export const baseApi = createApi({
  reducerPath: 'api',
  baseQuery: fetchBaseQuery({ baseUrl: new URL('/api', window.location.origin).href }),
  tagTypes: ['Ledger', 'Transactions', 'Categories', 'Rules', 'Liabilities', 'Recurring', 'Dashboard', 'Insights', 'Budget', 'Payers'],
  // A save refreshes what it changed at once; the default waits for every other request, and similar rows are slow.
  invalidationBehavior: 'immediately',
  endpoints: () => ({}),
})
