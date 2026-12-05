import { Badge } from '@/components/ui/badge'
import { categoryLook } from '@/lib/categories'

/** A Plaid category as a badge: its icon in its colour, on a faint wash of the same colour, and its name. */
export function CategoryBadge({ category }: { category: string | null }) {
  const look = categoryLook(category)
  if (!look) return null
  const { Icon, color, label } = look
  return (
    <Badge
      variant="outline"
      className="max-w-full rounded-md border-transparent text-ink"
      style={{ backgroundColor: `${color}1f`, boxShadow: `inset 0 0 0 1px ${color}33` }}
    >
      <Icon aria-hidden style={{ color }} />
      <span className="truncate">{label}</span>
    </Badge>
  )
}
