// A calendar day ("2026-11-30") has no time zone: read it as UTC so it never shifts a day.
const dayFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const dateFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })
const dateTimeFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })
const momentFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const clockFormat = new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' })

/** 2026-11-30 → Nov 30. */
export function formatDay(isoDate: string): string {
  return dayFormat.format(new Date(`${isoDate}T00:00:00Z`))
}

/** 2026-11-30 → Nov 30, 2026. */
export function formatDate(isoDate: string): string {
  return dateFormat.format(new Date(`${isoDate}T00:00:00Z`))
}

/** 2026-12-03T06:04:00Z → Dec 3, 1:04 AM, in the reader's own time zone. */
export function formatMoment(isoDateTime: string): string {
  return momentFormat.format(new Date(isoDateTime))
}

/** 2026-12-05T14:12:00Z → 9:12 AM, in the reader's own time zone. */
export function formatClock(isoDateTime: string): string {
  return clockFormat.format(new Date(isoDateTime))
}

/** 2026-11-30T18:04:00Z → Nov 30, 2026, 1:04 PM, in the reader's own time zone. */
export function formatDateTime(isoDateTime: string): string {
  return dateTimeFormat.format(new Date(isoDateTime))
}

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

/** How long ago a moment was: just now, 45 min ago, 3 h ago, 2 days ago. A moment a little ahead (the server's clock
 * against the reader's) is just now. */
export function formatAgo(isoDateTime: string, now: Date = new Date()): string {
  const elapsed = now.getTime() - Date.parse(isoDateTime)
  if (elapsed < MINUTE) return 'just now'
  if (elapsed < HOUR) return `${Math.floor(elapsed / MINUTE)} min ago`
  if (elapsed < DAY) return `${Math.floor(elapsed / HOUR)} h ago`
  const days = Math.floor(elapsed / DAY)
  return `${days} ${days === 1 ? 'day' : 'days'} ago`
}

/** The reader's own calendar day, as the API takes it: 2026-12-03. */
export function localDay(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

const monthShortFormat = new Intl.DateTimeFormat('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' })
const monthLongFormat = new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const monthNameFormat = new Intl.DateTimeFormat('en-US', { month: 'long', timeZone: 'UTC' })
const monthLetterFormat = new Intl.DateTimeFormat('en-US', { month: 'short', timeZone: 'UTC' })

function firstOf(month: string): Date {
  return new Date(`${month}-01T00:00:00Z`)
}

/** 2026-11 → Nov 2026. */
export function formatMonth(month: string): string {
  return monthShortFormat.format(firstOf(month))
}

/** 2026-11 → Nov, for a chart's axis. */
export function formatMonthShort(month: string): string {
  return monthLetterFormat.format(firstOf(month))
}

/** 2026-12 → December 2026. */
export function formatMonthTitle(month: string): string {
  return monthLongFormat.format(firstOf(month))
}

/** 2026-12 → December. */
export function formatMonthName(month: string): string {
  return monthNameFormat.format(firstOf(month))
}

/** 2026-12 plus 1 → 2027-01. */
export function addMonths(month: string, count: number): string {
  const day = firstOf(month)
  day.setUTCMonth(day.getUTCMonth() + count)
  return day.toISOString().slice(0, 7)
}

/** The `count` months up to `today`'s, newest first: 2026-12-05 → 2026-12, 2026-11 … 2026-07. */
export function recentMonths(today: string, count = 6): string[] {
  const month = today.slice(0, 7)
  return Array.from({ length: count }, (_, index) => addMonths(month, -index))
}

/** A month's tag: Nov in this year, Dec 2025 in another. */
export function monthTag(month: string, today: string): string {
  return month.slice(0, 4) === today.slice(0, 4) ? formatMonthShort(month) : formatMonth(month)
}

/** What Home says at the top: 5 to 11 is morning, noon to 4 afternoon, and the rest evening. */
export function greeting(hour: number): string {
  if (hour >= 5 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 17) return 'Good afternoon'
  return 'Good evening'
}

// He started keeping his money here in November 2026: budgets and account changes reach back no further.
export const FIRST_MONTH = '2026-11'

/** Every day of a month, as ISO dates. */
export function daysIn(month: string): string[] {
  const [year, monthNumber] = month.split('-').map(Number)
  const count = new Date(Date.UTC(year, monthNumber, 0)).getUTCDate()
  return Array.from({ length: count }, (_, i) => `${month}-${String(i + 1).padStart(2, '0')}`)
}

/** Empty cells before the 1st in a week that starts on Sunday. */
export function blanksBefore(month: string): number {
  return new Date(`${month}-01T00:00:00Z`).getUTCDay()
}

/** Empty cells after the last day, to finish its week. */
export function blanksAfter(month: string): number {
  return (7 - ((blanksBefore(month) + daysIn(month).length) % 7)) % 7
}
