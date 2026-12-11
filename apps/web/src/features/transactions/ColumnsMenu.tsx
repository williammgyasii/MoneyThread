import { Columns3 } from 'lucide-react'
import { Checkbox } from '@/components/ui/checkbox'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { flatMenu, menuButton, menuOption } from '@/lib/ui'
import { cn } from '@/lib/utils'
import { COLUMN_LABELS, type ColumnChoice, type HideableColumn } from './columnChoice'

type Props = { choice: ColumnChoice; onShow: (column: HideableColumn, shown: boolean) => void }

/** Which of the table's columns show. Phones keep their three, so the button is for wider screens. */
export function ColumnsMenu({ choice, onShow }: Props) {
  return (
    <Popover>
      <PopoverTrigger className={cn(menuButton, 'hidden md:inline-flex')}>
        <Columns3 aria-hidden className="size-3.5 text-ink-muted" />
        Columns
      </PopoverTrigger>
      <PopoverContent align="end" className={`${flatMenu} w-52 gap-0.5`}>
        {(Object.keys(COLUMN_LABELS) as HideableColumn[]).map((column) => (
          <label key={column} className={menuOption}>
            <Checkbox checked={choice[column]} onCheckedChange={(checked) => onShow(column, checked === true)} />
            <span className="flex-1">{COLUMN_LABELS[column]}</span>
          </label>
        ))}
      </PopoverContent>
    </Popover>
  )
}
