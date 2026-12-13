import type { Rule, RuleDraft } from './schemas'

const FIELD_WORDS: Record<Rule['field'], string> = { description: 'Description', merchant: 'Merchant' }

/** A rule as a sentence: Description contains “taptap” → Family support. */
export function ruleSummary(rule: RuleDraft, categoryName: string | undefined) {
  return `${ruleTest(rule)} “${rule.value}” → ${categoryName ?? 'a category that’s gone'}`
}

/** What a rule looks at and how: Description contains. */
export function ruleTest(rule: RuleDraft) {
  return `${FIELD_WORDS[rule.field]} ${rule.match}`
}

/** The rule a pick suggests: the merchant's whole name when the bank gave one, else the description. */
export function ruleFromRow(row: { name: string; merchant_name: string | null }, categoryId: string): RuleDraft {
  return row.merchant_name
    ? { field: 'merchant', match: 'is', value: row.merchant_name, category_id: categoryId }
    : { field: 'description', match: 'contains', value: row.name, category_id: categoryId }
}

export function rowCount(count: number) {
  return `${count} ${count === 1 ? 'row' : 'rows'}`
}
