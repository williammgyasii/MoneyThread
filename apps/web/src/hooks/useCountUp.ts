import { useEffect, useRef, useState } from 'react'
import { prefersReducedMotion } from '../motion'

const DURATION_MS = 700

/** Climbs from where it was to `target`, easing out; lands on `target` at once for anyone who asked for less motion. */
export function useCountUp(target: number): number {
  const still = prefersReducedMotion()
  const [shown, setShown] = useState(0)
  const shownRef = useRef(0)

  useEffect(() => {
    if (still) return
    const from = shownRef.current
    const start = performance.now()
    let frame = requestAnimationFrame(function step(now) {
      const progress = Math.min((now - start) / DURATION_MS, 1)
      const eased = 1 - (1 - progress) ** 3
      shownRef.current = progress === 1 ? target : from + (target - from) * eased
      setShown(shownRef.current)
      if (progress < 1) frame = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(frame)
  }, [target, still])

  return still ? target : shown
}
