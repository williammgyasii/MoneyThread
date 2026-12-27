import { describe, expect, it } from 'vitest'
import { payerNames } from './names'

describe('payerNames', () => {
  it('WHEN a payer has two names THEN both are said', () => {
    expect(payerNames(['NORTH HARBOR HEA', 'NORTH HARBOR HEA DES:PAYROLL'])).toBe('NORTH HARBOR HEA and NORTH HARBOR HEA DES:PAYROLL')
  })

  it('WHEN each deposit spelled it its own way THEN two names are said and the rest counted', () => {
    expect(payerNames(['NORTH HARBOR HEA', 'NORTH HARBOR HEA DES:1', 'NORTH HARBOR HEA DES:2', 'NORTH HARBOR HEA DES:3'])).toBe(
      'NORTH HARBOR HEA, NORTH HARBOR HEA DES:1 and 2 more',
    )
  })

  it('WHEN there are three THEN the third is counted, not said', () => {
    expect(payerNames(['A', 'B', 'C'])).toBe('A, B and 1 more')
  })
})
