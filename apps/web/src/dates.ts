// A calendar day ("2026-11-30") has no time zone: read it as UTC so it never shifts a day.
const dayFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const momentFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

/** 2026-11-30 → Nov 30. */
export function formatDay(isoDate: string): string {
  return dayFormat.format(new Date(`${isoDate}T00:00:00Z`))
}

/** 2026-12-03T06:04:00Z → Dec 3, 1:04 AM, in the reader's own time zone. */
export function formatMoment(isoDateTime: string): string {
  return momentFormat.format(new Date(isoDateTime))
}
