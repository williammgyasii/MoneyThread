import { baseApi } from '@/lib/baseApi'
import {
  calendarSchema,
  cashFlowSchema,
  dashboardSchema,
  netWorthHistorySchema,
  spendingSchema,
  type Calendar,
  type CashFlow,
  type Dashboard,
  type NetWorthHistory,
  type NetWorthRange,
  type Spending,
} from './schemas'

// Home's tiles; `today` and `month` are the reader's own, not the server's.
export const homeApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getDashboard: build.query<Dashboard, void>({
      query: () => '/dashboard',
      responseSchema: dashboardSchema,
      providesTags: ['Dashboard'],
    }),
    getCashFlow: build.query<CashFlow, string>({
      query: (today) => ({ url: '/cash-flow', params: { today } }),
      responseSchema: cashFlowSchema,
      providesTags: ['Insights'],
    }),
    getSpending: build.query<Spending, string>({
      query: (today) => ({ url: '/spending', params: { today } }),
      responseSchema: spendingSchema,
      providesTags: ['Insights'],
    }),
    getCalendar: build.query<Calendar, { month: string; today: string }>({
      query: ({ month, today }) => ({ url: '/calendar', params: { month, today } }),
      responseSchema: calendarSchema,
      providesTags: ['Insights'],
    }),
    getNetWorthHistory: build.query<NetWorthHistory, { range: NetWorthRange; today: string }>({
      query: ({ range, today }) => ({ url: '/net-worth/history', params: { range, today } }),
      responseSchema: netWorthHistorySchema,
      providesTags: ['Insights'],
    }),
  }),
})

export const {
  useGetDashboardQuery,
  useGetCashFlowQuery,
  useGetSpendingQuery,
  useGetCalendarQuery,
  useGetNetWorthHistoryQuery,
} = homeApi
