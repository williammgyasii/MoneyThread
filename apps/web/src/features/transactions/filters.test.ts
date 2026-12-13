import { describe, expect, it } from 'vitest'
import { filterEntries, NO_FILTERS, readFilters, type TransactionFilters } from './filters'

const every: TransactionFilters = {
  accounts: ['a-1', 'a-2'],
  categories: ['FOOD_AND_DRINK'],
  direction: 'out',
  pending: false,
  months: ['2026-12', '2026-11'],
  week: null,
  hideTransfers: true,
  stream: 'rs-1',
  deleted: true,
}

describe('filters in the address and the ask', () => {
  it('WHEN no filter is set THEN nothing is written', () => {
    expect(filterEntries(NO_FILTERS)).toEqual([])
  })

  it('WHEN every filter is set THEN each is written the way the API takes it', () => {
    expect(new URLSearchParams(filterEntries(every)).toString()).toBe(
      'account=a-1&account=a-2&category=FOOD_AND_DRINK&direction=out&pending=false&month=2026-12&month=2026-11&transfers=hide&stream=rs-1&deleted=true',
    )
  })

  it('WHEN the address is read back THEN it gives the same filters', () => {
    expect(readFilters(new URLSearchParams(filterEntries(every)))).toEqual(every)
  })

  it('WHEN the address holds values the API would refuse THEN they are left out', () => {
    const params = new URLSearchParams('direction=sideways&pending=maybe&month=yesterday&month=2026-13&transfers=twice&deleted=yes')

    expect(readFilters(params)).toEqual(NO_FILTERS)
  })

  it('WHEN one month is tagged and a week of it is picked THEN the week is written after the month and read back', () => {
    const december = { ...NO_FILTERS, months: ['2026-12'], week: '2026-12-07' }

    expect(new URLSearchParams(filterEntries(december)).toString()).toBe('month=2026-12&week=2026-12-07')
    expect(readFilters(new URLSearchParams('month=2026-12&week=2026-12-07'))).toEqual(december)
  })

  it.each([
    ['no month is tagged', 'week=2026-12-07'],
    ['two months are tagged', 'month=2026-12&month=2026-11&week=2026-12-07'],
    ['the week is of another month', 'month=2026-11&week=2026-12-07'],
    ['the day starts no week', 'month=2026-12&week=2026-12-08'],
  ])('WHEN %s THEN the week is left out', (_, address) => {
    expect(readFilters(new URLSearchParams(address)).week).toBeNull()
  })
})
