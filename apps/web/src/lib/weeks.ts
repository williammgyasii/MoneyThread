import { daysIn, formatMonthShort } from './dates'

// A week inside one month, as ISO dates: Monday to Sunday, clipped at the month's edges (the API splits them alike).
export type Week = { start: string; end: string }

function isMonday(isoDate: string): boolean {
  return new Date(`${isoDate}T00:00:00Z`).getUTCDay() === 1
}

/** 2026-12 → Dec 1–6, Dec 7–13 … Dec 28–31. */
export function weeksOf(month: string): Week[] {
  const weeks: Week[] = []
  for (const day of daysIn(month)) {
    if (weeks.length === 0 || isMonday(day)) weeks.push({ start: day, end: day })
    else weeks[weeks.length - 1].end = day
  }
  return weeks
}

/** Dec 7–13; a one-day week is just Nov 1. */
export function weekLabel({ start, end }: Week): string {
  const first = `${formatMonthShort(start.slice(0, 7))} ${Number(start.slice(8))}`
  return start === end ? first : `${first}–${Number(end.slice(8))}`
}
