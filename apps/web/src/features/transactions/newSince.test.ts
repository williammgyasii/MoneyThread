import { describe, expect, it } from 'vitest'
import { isNewSince } from './newSince'

const lastVisit = '2026-12-05T14:00:00+00:00'

describe('isNewSince', () => {
  it('WHEN a row was first seen after the last visit THEN it is new', () => {
    expect(isNewSince({ first_seen_at: '2026-12-05T14:00:01+00:00' }, lastVisit)).toBe(true)
  })

  it('WHEN a row was first seen at or before the last visit THEN it is not new', () => {
    expect(isNewSince({ first_seen_at: lastVisit }, lastVisit)).toBe(false)
    expect(isNewSince({ first_seen_at: '2026-12-04T09:00:00+00:00' }, lastVisit)).toBe(false)
  })

  it('WHEN the reader has never visited THEN nothing is new', () => {
    expect(isNewSince({ first_seen_at: '2026-12-05T14:00:01+00:00' }, null)).toBe(false)
  })

  it('WHEN the row was stored before first seen was kept THEN it is not new', () => {
    expect(isNewSince({ first_seen_at: null }, lastVisit)).toBe(false)
  })

  it('WHEN the times are in different offsets THEN it compares the moments', () => {
    expect(isNewSince({ first_seen_at: '2026-12-05T09:30:00-05:00' }, lastVisit)).toBe(true)
  })
})
