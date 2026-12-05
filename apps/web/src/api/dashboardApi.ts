import { baseApi } from './baseApi'
import { dashboardSchema, type Dashboard } from './schemas'

export const dashboardApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getDashboard: build.query<Dashboard, void>({
      query: () => '/dashboard',
      responseSchema: dashboardSchema,
      providesTags: ['Dashboard'],
    }),
  }),
})

export const { useGetDashboardQuery } = dashboardApi
