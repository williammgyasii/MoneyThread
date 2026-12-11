import { describe, expect, it } from 'vitest'
import { categoryLook } from './categories'
import { formatAgo, formatDate, greeting, monthTag, recentMonths } from './dates'
import { formatChange, formatCompact } from './money'

describe('greeting', () => {
  it.each([
    [5, 'Good morning'],
    [11, 'Good morning'],
    [12, 'Good afternoon'],
    [16, 'Good afternoon'],
    [17, 'Good evening'],
    [23, 'Good evening'],
    [0, 'Good evening'],
    [4, 'Good evening'],
  ])('WHEN it is %i o’clock THEN it says %s', (hour, words) => {
    expect(greeting(hour)).toBe(words)
  })
})

describe('a day’s spending, short enough for a calendar cell', () => {
  it.each([
    ['-6.40', '$6'],
    ['-80.00', '$80'],
    ['-999.49', '$999'],
    ['-999.50', '$1k'],
    ['-1240.00', '$1.2k'],
    ['-12500.00', '$13k'],
  ])('WHEN %s was spent THEN the cell says %s', (amount, short) => {
    expect(formatCompact(amount)).toBe(short)
  })
})

describe('a change over a range', () => {
  it.each([
    ['160.65', '2.3', '+$160.65 (2.3%)'],
    ['-339.35', '-4.5', '-$339.35 (-4.5%)'],
    ['7160.65', null, '+$7,160.65'],
    ['0.00', null, '$0.00'],
  ])('WHEN it moved %s (%s%) THEN it reads %s', (change, percent, words) => {
    expect(formatChange(change, percent)).toBe(words)
  })
})

describe('a transaction’s date', () => {
  it.each([
    ['2026-11-30', 'Nov 30, 2026'],
    ['2025-01-02', 'Jan 2, 2025'],
  ])('WHEN it is %s THEN it reads %s, year and all', (day, words) => {
    expect(formatDate(day)).toBe(words)
  })
})

describe('how a category looks', () => {
  it('WHEN Plaid says FOOD_AND_DRINK THEN it is Food and drink, in its own colour and icon', () => {
    const look = categoryLook('FOOD_AND_DRINK')

    expect(look?.label).toBe('Food and drink')
    expect(look?.color).toMatch(/^#[0-9a-f]{6}$/)
    expect(look?.Icon).toBeTruthy()
  })

  it('WHEN two categories differ THEN so do their colours', () => {
    expect(categoryLook('FOOD_AND_DRINK')?.color).not.toBe(categoryLook('TRANSPORTATION')?.color)
  })

  it('WHEN Plaid sends a category we have not seen THEN it reads as words, in the quiet grey', () => {
    const look = categoryLook('SPACE_TRAVEL')

    expect(look?.label).toBe('Space travel')
    expect(look?.color).toBe(categoryLook('OTHER')?.color)
  })

  it('WHEN a row has no category THEN there is nothing to show', () => {
    expect(categoryLook(null)).toBeNull()
  })
})

describe('how long ago', () => {
  const now = new Date('2026-12-05T18:00:00Z')

  it.each([
    ['2026-12-05T17:59:30Z', 'just now'],
    ['2026-12-05T17:15:00Z', '45 min ago'],
    ['2026-12-05T15:00:00Z', '3 h ago'],
    ['2026-12-04T19:00:00Z', '23 h ago'],
    ['2026-12-03T18:00:00Z', '2 days ago'],
    ['2026-12-04T17:00:00Z', '1 day ago'],
  ])('WHEN it was %s THEN it reads %s', (moment, words) => {
    expect(formatAgo(moment, now)).toBe(words)
  })

  it('WHEN the clock is a little behind the server THEN it still reads just now', () => {
    expect(formatAgo('2026-12-05T18:00:20Z', now)).toBe('just now')
  })
})

describe('recentMonths', () => {
  it('WHEN it is Dec 5 THEN the last six months are December back to July, newest first', () => {
    expect(recentMonths('2026-12-05')).toEqual(['2026-12', '2026-11', '2026-10', '2026-09', '2026-08', '2026-07'])
  })

  it('WHEN it is February THEN the months run back into last year', () => {
    expect(recentMonths('2027-02-01', 3)).toEqual(['2027-02', '2027-01', '2026-12'])
  })
})

describe('monthTag', () => {
  it.each([
    ['2026-11', '2026-12-05', 'Nov'],
    ['2025-12', '2026-12-05', 'Dec 2025'],
    ['2026-12', '2027-01-10', 'Dec 2026'],
  ])('WHEN the month is %s and today is %s THEN the tag reads %s', (month, today, words) => {
    expect(monthTag(month, today)).toBe(words)
  })
})
