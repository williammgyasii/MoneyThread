import { describe, expect, it } from 'vitest'
import { rowTime } from './rowTime'

// The test run reads times in New York (vite.config.ts).
describe('rowTime', () => {
  it('WHEN the bank gave a time on the row\'s own day THEN it is just the time', () => {
    expect(rowTime({ date: '2026-12-05', time: '2026-12-05T14:12:00+00:00' })).toBe('9:12 AM')
  })

  it('WHEN the bank gave no time THEN there is none', () => {
    expect(rowTime({ date: '2026-12-05', time: null })).toBeNull()
  })

  it('WHEN the time falls on another day than the row\'s date THEN the day is said too', () => {
    expect(rowTime({ date: '2026-12-05', time: '2026-12-05T02:30:00+00:00' })).toBe('Dec 4, 9:30 PM')
  })
})
