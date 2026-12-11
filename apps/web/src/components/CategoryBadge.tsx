import { createElement } from 'react'
import { Badge } from '@/components/ui/badge'
import { categoryIcon } from '@/lib/categories'

type Props = { name: string; color: string; icon: string }

/** A category as a badge: its icon in its colour, on a faint wash of the same colour, and its name. */
export function CategoryBadge({ name, color, icon }: Props) {
  return (
    <Badge
      variant="outline"
      className="max-w-full rounded-md border-transparent text-ink"
      style={{ backgroundColor: `${color}1f`, boxShadow: `inset 0 0 0 1px ${color}33` }}
      title={name}
    >
      {createElement(categoryIcon(icon), { 'aria-hidden': true, style: { color } })}
      <span className="truncate">{name}</span>
    </Badge>
  )
}
