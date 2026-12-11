import { useState } from 'react'

// The columns a reader can hide; date, description and amount always show.
export const DEFAULT_COLUMNS = { category: true, account: true, paid_on: false, balance_after: true }
export type ColumnChoice = typeof DEFAULT_COLUMNS
export type HideableColumn = keyof ColumnChoice

export const COLUMN_LABELS: Record<HideableColumn, string> = {
  category: 'Category',
  account: 'Account',
  paid_on: 'Paid on',
  balance_after: 'Balance',
}

const KEY = 'moneythread.transactionColumns'

/** The saved choice over the defaults; anything unreadable, or a column that can't be hidden, is ignored. */
export function readColumnChoice(stored: string | null): ColumnChoice {
  let saved: unknown
  try {
    saved = stored === null ? {} : JSON.parse(stored)
  } catch {
    return DEFAULT_COLUMNS
  }
  const choice = { ...DEFAULT_COLUMNS }
  if (typeof saved !== 'object' || saved === null) return choice
  for (const column of Object.keys(DEFAULT_COLUMNS) as HideableColumn[]) {
    const shown = (saved as Record<string, unknown>)[column]
    if (typeof shown === 'boolean') choice[column] = shown
  }
  return choice
}

/** The reader's column choice, kept in this browser. */
export function useColumnChoice(): [ColumnChoice, (column: HideableColumn, shown: boolean) => void] {
  const [choice, setChoice] = useState(() => readColumnChoice(localStorage.getItem(KEY)))
  function show(column: HideableColumn, shown: boolean) {
    const next = { ...choice, [column]: shown }
    localStorage.setItem(KEY, JSON.stringify(next))
    setChoice(next)
  }
  return [choice, show]
}
