import { categoryLook } from '@/lib/categories'
import type { Transaction } from './schemas'

type Filed = Pick<Transaction, 'category' | 'plaid_category'>

/** His category's name; Plaid's words for a row not filed yet. */
export function categoryName({ category, plaid_category }: Filed): string | null {
  return category?.name ?? categoryLook(plaid_category)?.label ?? null
}

/** His category's colour, for a merchant's letter when it has no logo; Plaid's while not filed yet. */
export function categoryColor({ category, plaid_category }: Filed): string | null {
  return category?.color ?? categoryLook(plaid_category)?.color ?? null
}
