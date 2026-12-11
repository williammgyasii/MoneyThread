import { describe, expect, it } from 'vitest'
import { isNew } from './isNew'

const now = new Date('2026-12-05T15:00:00Z')

describe('isNew', () => {
  it('WHEN MoneyThread first stored the row under 24 hours ago THEN it is new', () => {
    expect(isNew({ first_seen_at: '2026-12-04T15:00:01Z' }, now)).toBe(true)
  })

  it('WHEN it was stored 24 hours ago or more THEN it is not new', () => {
    expect(isNew({ first_seen_at: '2026-12-04T15:00:00Z' }, now)).toBe(false)
    expect(isNew({ first_seen_at: '2026-12-01T09:00:00Z' }, now)).toBe(false)
  })

  it('WHEN the row was stored before first seen was kept THEN it is not new', () => {
    expect(isNew({ first_seen_at: null }, now)).toBe(false)
  })

  it('WHEN the server clock is a little ahead of the reader THEN the row is still new', () => {
    expect(isNew({ first_seen_at: '2026-12-05T15:00:30Z' }, now)).toBe(true)
  })

  it('WHEN the times are in different offsets THEN it compares the moments', () => {
    expect(isNew({ first_seen_at: '2026-12-04T10:30:00-05:00' }, now)).toBe(true)
  })
})
