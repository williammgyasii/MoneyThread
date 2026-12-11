import { badge } from './ui'

export type DueState = 'paid' | 'upcoming' | 'late'

/** How a recurring payment on a calendar day is told apart: came in, still to come, or its day passed with nothing yet. */
export const DUE_STATE: Record<DueState, { word: string; tag: string }> = {
  paid: { word: 'Paid', tag: `${badge} bg-gain/15 text-gain` },
  upcoming: { word: 'Upcoming', tag: `${badge} bg-brand/10 text-brand` },
  late: { word: 'Not in yet', tag: `${badge} bg-warn/15 text-warn` },
}
