import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { RulesList } from './RulesList'

/** His rules in a side panel, opened from Transactions, where the rows they file are. */
export function RulesPanel({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="overflow-y-auto bg-canvas data-[side=right]:w-full data-[side=right]:sm:max-w-xl">
        <SheetHeader>
          <SheetTitle className="text-lg font-semibold">Rules</SheetTitle>
        </SheetHeader>
        <div className="px-4 pb-6">
          <RulesList />
        </div>
      </SheetContent>
    </Sheet>
  )
}
