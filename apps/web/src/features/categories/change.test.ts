import { describe, expect, it } from 'vitest'
import { describeChange } from './change'

const change = (amount: string, previous: string) => ({ month: '2026-12', amount, previous_month: '2026-11', previous_amount: previous })
const TODAY = '2026-12-05'

describe('describeChange', () => {
  it('WHEN he spent more than the month before THEN it says up, by how much', () => {
    expect(describeChange(change('-30.00', '-10.00'), 'expense', TODAY)).toBe('Up $20.00 on Nov')
  })

  it('WHEN he spent less THEN it says down', () => {
    expect(describeChange(change('-10.00', '-30.00'), 'expense', TODAY)).toBe('Down $20.00 on Nov')
  })

  it('WHEN it is the same THEN it says so', () => {
    expect(describeChange(change('-10.00', '-10.00'), 'expense', TODAY)).toBe('Same as Nov')
  })

  it('WHEN the month before had nothing THEN it says nothing then, not a percentage', () => {
    expect(describeChange(change('-10.00', '0.00'), 'expense', TODAY)).toBe('Nothing in Nov')
  })

  it('WHEN more money came in THEN income is up', () => {
    expect(describeChange(change('2600.00', '2500.00'), 'income', TODAY)).toBe('Up $100.00 on Nov')
  })

  it('WHEN the month before is in another year THEN it is named with its year', () => {
    expect(describeChange({ ...change('-30.00', '-10.00'), month: '2026-01', previous_month: '2025-12' }, 'expense', TODAY)).toBe(
      'Up $20.00 on Dec 2025',
    )
  })
})
