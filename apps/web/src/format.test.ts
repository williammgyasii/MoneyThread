import { describe, expect, it } from 'vitest'
import { greeting } from './dates'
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
