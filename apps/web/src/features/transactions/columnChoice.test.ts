import { describe, expect, it } from 'vitest'
import { readColumnChoice, DEFAULT_COLUMNS } from './columnChoice'

describe('readColumnChoice', () => {
  it('WHEN nothing was saved THEN the defaults: every column but Paid on', () => {
    expect(readColumnChoice(null)).toEqual(DEFAULT_COLUMNS)
    expect(DEFAULT_COLUMNS).toEqual({ category: true, account: true, paid_on: false, balance_after: true })
  })

  it('WHEN a choice was saved THEN it wins over the defaults, column by column', () => {
    expect(readColumnChoice('{"account":false,"paid_on":true}')).toEqual({ ...DEFAULT_COLUMNS, account: false, paid_on: true })
  })

  it('WHEN what was saved is not JSON, or names columns that can\'t be hidden, THEN those parts are ignored', () => {
    expect(readColumnChoice('not json')).toEqual(DEFAULT_COLUMNS)
    expect(readColumnChoice('{"amount":false,"name":false,"account":"no"}')).toEqual(DEFAULT_COLUMNS)
  })
})
