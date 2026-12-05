import { Search } from 'lucide-react'
import { useEffect, useEffectEvent, useState } from 'react'
import { Input } from '@/components/ui/input'

const PAUSE_MS = 300

/** Asks for a search once typing pauses, so the server isn't asked once per key. */
export function TransactionSearch({ q, onSearch }: { q: string; onSearch: (q: string) => void }) {
  const [typed, setTyped] = useState(q)
  const [shown, setShown] = useState(q)
  // Back and forward change the address under the box; the box follows it.
  if (q !== shown) {
    setShown(q)
    setTyped(q)
  }

  const search = useEffectEvent(onSearch)
  useEffect(() => {
    const wanted = typed.trim()
    if (wanted === q) return
    const timer = setTimeout(() => search(wanted), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [typed, q])

  return (
    <label className="relative block w-full max-w-sm">
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-muted" />
      <Input
        type="search"
        aria-label="Search transactions"
        placeholder="Search transactions"
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
        className="pl-9"
      />
    </label>
  )
}
