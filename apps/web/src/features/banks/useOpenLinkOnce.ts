import { useEffect, useRef } from 'react'

/** Opens Plaid Link once per token. The token stays set until the work after Link is done, and the page
 * redraws meanwhile; opening on every redraw would bring Link back up after he has finished in it. */
export function useOpenLinkOnce(token: string | null, ready: boolean, open: () => void) {
  const openedFor = useRef<string | null>(null)

  useEffect(() => {
    if (!token || !ready || openedFor.current === token) return
    openedFor.current = token
    open()
  }, [token, ready, open])
}
