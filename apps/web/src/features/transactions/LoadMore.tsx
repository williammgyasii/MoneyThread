import { useEffect, useEffectEvent, useRef } from 'react'
import { quietButton } from '@/lib/ui'

// Start loading a little before the end shows, so scrolling rarely waits.
const AHEAD = '400px'

type Props = { hasMore: boolean; loading: boolean; failed: boolean; onMore: () => void }

/** The end of the list: loads the next page when it scrolls into view, or when Show more is pressed. */
export function LoadMore({ hasMore, loading, failed, onMore }: Props) {
  const end = useRef<HTMLDivElement>(null)
  const more = useEffectEvent(onMore)
  const watching = hasMore && !loading && !failed

  useEffect(() => {
    const node = end.current
    if (!node || !watching) return
    const observer = new IntersectionObserver((entries) => entries.some((entry) => entry.isIntersecting) && more(), {
      rootMargin: AHEAD,
    })
    observer.observe(node)
    return () => observer.disconnect()
  }, [watching])

  if (!hasMore) return null
  return (
    <div ref={end} className="flex items-center justify-center gap-3 pt-3">
      {failed && <span className="text-sm text-ink-muted">Couldn't load more.</span>}
      <button type="button" className={quietButton} onClick={onMore} disabled={loading}>
        {loading ? 'Loading…' : failed ? 'Try again' : 'Show more'}
      </button>
    </div>
  )
}
