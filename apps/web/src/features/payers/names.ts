// Each deposit can spell the payer its own way (ids and dates in the bank's text), so past two the rest are counted.
const SAID = 2

/** "NORTH HARBOR HEA and NORTH HARBOR HEA DES:…"; more than two read "A, B and 2 more". */
export function payerNames(names: string[]): string {
  if (names.length <= SAID) return names.join(' and ')
  return `${names.slice(0, SAID).join(', ')} and ${names.length - SAID} more`
}
