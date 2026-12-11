import { baseApi } from '@/lib/baseApi'
import {
  categoriesSchema,
  categorySummarySchema,
  categoryTotalsSchema,
  rulesSchema,
  type Categories,
  type CategorySummary,
  type CategoryTotals,
  type CategoryType,
  type Rule,
  type RuleDraft,
} from './schemas'

export type NewCategory = { type: CategoryType; name: string }
export type CategoryChange = { id: string; name?: string; type?: CategoryType; position?: number; archived?: boolean }

export type RuleChange = Partial<RuleDraft> & { id: string; position?: number }
type Moved = { moved: number }

export const categoriesApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    getCategories: build.query<Categories, void>({
      query: () => '/categories',
      responseSchema: categoriesSchema,
      providesTags: ['Categories'],
    }),
    // `months` as 2026-12; none adds up every month. Filing a row changes the totals, so it follows Transactions.
    getCategoryTotals: build.query<CategoryTotals, string[]>({
      query: (months) => {
        const params = new URLSearchParams(months.map((month) => ['month', month]))
        return months.length > 0 ? `/categories/totals?${params}` : '/categories/totals'
      },
      responseSchema: categoryTotalsSchema,
      providesTags: ['Categories', 'Transactions'],
    }),
    // `today` is the reader's: with every month counted, the bars end in their this month.
    getCategorySummary: build.query<CategorySummary, { id: string; months: string[]; today: string }>({
      query: ({ id, months, today }) => {
        const params = new URLSearchParams([...months.map((month): [string, string] => ['month', month]), ['today', today]])
        return `/categories/${id}/summary?${params}`
      },
      responseSchema: categorySummarySchema,
      providesTags: ['Categories', 'Transactions'],
    }),
    addCategory: build.mutation<{ id: string }, NewCategory>({
      query: (body) => ({ url: '/categories', method: 'POST', body }),
      invalidatesTags: ['Categories'],
    }),
    // Rows carry their category's name and colour, so a change shows on Transactions too.
    changeCategory: build.mutation<{ id: string }, CategoryChange>({
      query: ({ id, ...body }) => ({ url: `/categories/${id}`, method: 'PATCH', body }),
      invalidatesTags: ['Categories', 'Transactions'],
    }),
    removeCategory: build.mutation<void, string>({
      query: (id) => ({ url: `/categories/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Categories'],
    }),
    getRules: build.query<Rule[], void>({
      query: () => '/category-rules',
      rawResponseSchema: rulesSchema,
      transformResponse: (answer: { rules: Rule[] }) => answer.rules,
      providesTags: ['Rules'],
    }),
    // `id`: the rule this would replace; none for a new one. Writes nothing.
    previewRule: build.mutation<{ moves: number }, RuleDraft & { id?: string }>({
      query: (body) => ({ url: '/category-rules/preview', method: 'POST', body }),
    }),
    addRule: build.mutation<Moved, RuleDraft>({
      query: (body) => ({ url: '/category-rules', method: 'POST', body }),
      invalidatesTags: ['Rules', 'Transactions'],
    }),
    changeRule: build.mutation<Moved, RuleChange>({
      query: ({ id, ...body }) => ({ url: `/category-rules/${id}`, method: 'PATCH', body }),
      invalidatesTags: ['Rules', 'Transactions'],
    }),
    removeRule: build.mutation<Moved, string>({
      query: (id) => ({ url: `/category-rules/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Rules', 'Transactions'],
    }),
  }),
})

export const {
  useGetCategoriesQuery,
  useGetCategoryTotalsQuery,
  useGetCategorySummaryQuery,
  useAddCategoryMutation,
  useChangeCategoryMutation,
  useRemoveCategoryMutation,
  useGetRulesQuery,
  usePreviewRuleMutation,
  useAddRuleMutation,
  useChangeRuleMutation,
  useRemoveRuleMutation,
} = categoriesApi
