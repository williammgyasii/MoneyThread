import { formatBalance } from '@/lib/money'
import type { Change } from './changes'

/** A move in money, green when it leaves him better off; the arrow says whether what's held or owed went up. */
export function ChangeBadge({ change, className = '' }: { change: Change | null; className?: string }) {
  if (!change) return <span aria-hidden className={className} />
  return (
    <span className={`rounded-full px-1.5 py-0.5 text-xs tabular-nums ${change.good ? 'bg-gain/10 text-gain' : 'bg-loss/10 text-loss'} ${className}`}>
      {change.owedOrHeld === 'up' ? '↑' : '↓'} {formatBalance(String(change.amount), 'USD')}
    </span>
  )
}
