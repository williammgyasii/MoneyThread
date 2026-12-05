/** SPACE_TRAVEL → Space travel; in store → In store. */
export function asWords(code: string): string {
  const words = code.toLowerCase().replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}
