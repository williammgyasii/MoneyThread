import { describe, expect, it } from 'vitest'
import { weekLabel, weeksOf } from './weeks'

describe('weeks', () => {
  it('WHEN December 2026 is split THEN its weeks run Monday to Sunday, clipped at its edges', () => {
    expect(weeksOf('2026-12')).toEqual([
      { start: '2026-12-01', end: '2026-12-06' },
      { start: '2026-12-07', end: '2026-12-13' },
      { start: '2026-12-14', end: '2026-12-20' },
      { start: '2026-12-21', end: '2026-12-27' },
      { start: '2026-12-28', end: '2026-12-31' },
    ])
  })

  it('WHEN a month starts on a Sunday THEN its first week is that one day', () => {
    expect(weeksOf('2026-11').slice(0, 2)).toEqual([
      { start: '2026-11-01', end: '2026-11-01' },
      { start: '2026-11-02', end: '2026-11-08' },
    ])
  })

  it('WHEN a week is labelled THEN it reads as its month and days, or one day alone', () => {
    expect(weekLabel({ start: '2026-12-07', end: '2026-12-13' })).toBe('Dec 7–13')
    expect(weekLabel({ start: '2026-11-01', end: '2026-11-01' })).toBe('Nov 1')
  })
})
