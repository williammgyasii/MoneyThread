import { describe, expect, it } from 'vitest'
import { datePreset, filterEntries, NO_FILTERS, readFilters, type TransactionFilters } from './filters'

const every: TransactionFilters = {
  accounts: ['a-1', 'a-2'],
  categories: ['FOOD_AND_DRINK'],
  direction: 'out',
  pending: false,
  from: '2026-11-01',
  to: '2026-11-30',
  hideTransfers: true,
}

describe('filters in the address and the ask', () => {
  it('WHEN no filter is set THEN nothing is written', () => {
    expect(filterEntries(NO_FILTERS)).toEqual([])
  })

  it('WHEN every filter is set THEN each is written the way the API takes it', () => {
    expect(new URLSearchParams(filterEntries(every)).toString()).toBe(
      'account=a-1&account=a-2&category=FOOD_AND_DRINK&direction=out&pending=false&from=2026-11-01&to=2026-11-30&transfers=hide',
    )
  })

  it('WHEN the address is read back THEN it gives the same filters', () => {
    expect(readFilters(new URLSearchParams(filterEntries(every)))).toEqual(every)
  })

  it('WHEN the address holds values the API would refuse THEN they are left out', () => {
    const params = new URLSearchParams('direction=sideways&pending=maybe&from=yesterday&to=2026-13-40&transfers=twice')

    expect(readFilters(params)).toEqual(NO_FILTERS)
  })
})

describe('date presets', () => {
  const today = '2026-12-04'

  it.each([
    ['this-month', { from: '2026-12-01', to: '2026-12-04' }],
    ['last-month', { from: '2026-11-01', to: '2026-11-30' }],
    ['last-30-days', { from: '2026-11-05', to: '2026-12-04' }],
    ['this-year', { from: '2026-01-01', to: '2026-12-04' }],
  ] as const)('WHEN %s is picked on Dec 4 THEN it runs %o', (preset, range) => {
    expect(datePreset(preset, today)).toEqual(range)
  })

  it('WHEN last month is picked in January THEN it is December of the year before', () => {
    expect(datePreset('last-month', '2027-01-15')).toEqual({ from: '2026-12-01', to: '2026-12-31' })
  })
})
