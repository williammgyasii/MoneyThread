/** True when the reader asked for less motion, or the browser can't say (then nothing moves). */
export function prefersReducedMotion(): boolean {
  return typeof window.matchMedia !== 'function' || window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
