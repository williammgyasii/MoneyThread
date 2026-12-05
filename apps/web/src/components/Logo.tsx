import { useState } from 'react'
import { cn } from '@/lib/utils'

type Props = {
  src: string | null
  // Its first letter stands in when there is no picture, or the picture won't load.
  name: string
  // The initial's colour: filled for a bank's brand, a soft tint for a merchant's category.
  color: string | null
  tone: 'solid' | 'soft'
  className?: string
}

const NEUTRAL = '#a8a29e'

/** A round logo for a bank or a merchant, beside a name that already says who it is. */
export function Logo({ src, name, color, tone, className }: Props) {
  const [failed, setFailed] = useState<string | null>(null)
  const shape = cn('size-7 shrink-0 rounded-full', className)

  if (src && failed !== src) {
    return <img src={src} alt="" loading="lazy" onError={() => setFailed(src)} className={cn(shape, 'bg-surface object-cover ring-1 ring-line')} />
  }
  const hue = color ?? NEUTRAL
  const look = tone === 'solid' ? { backgroundColor: hue, color: 'white' } : { backgroundColor: `${hue}26`, color: hue }
  return (
    <span aria-hidden style={look} className={cn(shape, 'inline-flex items-center justify-center text-xs font-semibold')}>
      {name.trim().charAt(0).toUpperCase()}
    </span>
  )
}
