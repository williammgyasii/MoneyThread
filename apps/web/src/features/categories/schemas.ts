import { z } from 'zod'

export const CATEGORY_TYPES = ['income', 'expense', 'transfer'] as const

// The reader's category a row is filed in, with its type.
export const filedCategorySchema = z.object({
  id: z.string(),
  name: z.string(),
  type: z.enum(CATEGORY_TYPES),
  color: z.string(),
  // A key for the icon (`car`, `utensils`), drawn by `categoryIcon`.
  icon: z.string(),
})

const categorySchema = z.object({ id: z.string(), name: z.string(), color: z.string(), icon: z.string(), archived: z.boolean() })

// Income, expense, then transfer, each with its categories in the reader's order; archived ones too.
export const categoriesSchema = z.object({
  types: z.array(z.object({ type: z.enum(CATEGORY_TYPES), categories: z.array(categorySchema) })),
})

// Settled rows added up per category, signed (money out is negative), the biggest first; a category with no rows
// in the months is left out.
export const categoryTotalsSchema = z.object({
  types: z.array(
    z.object({
      type: z.enum(CATEGORY_TYPES),
      total: z.string(),
      categories: z.array(z.object({ id: z.string(), total: z.string(), count: z.number() })),
    }),
  ),
})

export const categorySummarySchema = z.object({
  total: z.string(),
  count: z.number(),
  average: z.string(),
  months: z.array(z.object({ month: z.string(), total: z.string(), count: z.number() })),
  merchants: z.array(z.object({ name: z.string(), total: z.string(), count: z.number() })),
  change: z.object({ month: z.string(), amount: z.string(), previous_month: z.string(), previous_amount: z.string() }),
  // A bar per week when exactly one month is asked about; empty otherwise.
  weeks: z.array(z.object({ start: z.string(), end: z.string(), total: z.string(), count: z.number() })),
})

export const RULE_FIELDS = ['description', 'merchant'] as const
export const RULE_MATCHES = ['contains', 'is'] as const

const ruleSchema = z.object({
  id: z.string(),
  field: z.enum(RULE_FIELDS),
  match: z.enum(RULE_MATCHES),
  value: z.string(),
  category_id: z.string(),
  // The other rules that match the same rows; the first in the list wins them.
  clashes_with: z.array(z.string()),
})

// In his order: the first rule that matches a row files it.
export const rulesSchema = z.object({ rules: z.array(ruleSchema) })

export type CategoryType = (typeof CATEGORY_TYPES)[number]
export type Rule = z.infer<typeof ruleSchema>
export type RuleDraft = Pick<Rule, 'field' | 'match' | 'value' | 'category_id'>
export type FiledCategory = z.infer<typeof filedCategorySchema>
export type Category = z.infer<typeof categorySchema>
export type Categories = z.infer<typeof categoriesSchema>
export type CategoryTotals = z.infer<typeof categoryTotalsSchema>
export type CategorySummary = z.infer<typeof categorySummarySchema>

export const TYPE_LABELS: Record<CategoryType, string> = { income: 'Income', expense: 'Expenses', transfer: 'Transfers' }

/** The totals with each of his live categories that has no rows in the months added last in its type, at $0. */
export function withEmptyCategories(totals: CategoryTotals, categories: Categories | undefined): CategoryTotals['types'] {
  return CATEGORY_TYPES.map((type) => {
    const filed = totals.types.find((t) => t.type === type) ?? { type, total: '0.00', categories: [] }
    const seen = new Set(filed.categories.map(({ id }) => id))
    const live = categories?.types.find((t) => t.type === type)?.categories.filter((c) => !c.archived && !seen.has(c.id)) ?? []
    return { ...filed, categories: [...filed.categories, ...live.map(({ id }) => ({ id, total: '0.00', count: 0 }))] }
  })
}

/** Every category with its type, by id, so a row or a filter can show one it only knows by id. */
export function categoriesById(categories: Categories | undefined): Map<string, FiledCategory> {
  const found = new Map<string, FiledCategory>()
  for (const { type, categories: listed } of categories?.types ?? []) {
    for (const { id, name, color, icon } of listed) found.set(id, { id, name, type, color, icon })
  }
  return found
}
