import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { CategoriesEditor } from './CategoriesEditor'

/** His categories in a side panel, opened from the Categories page or from a row he is filing. */
export function CategoriesPanel({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="overflow-y-auto bg-canvas data-[side=right]:w-full data-[side=right]:sm:max-w-xl">
        <SheetHeader>
          <SheetTitle className="text-lg font-semibold">Edit categories</SheetTitle>
        </SheetHeader>
        <div className="px-4 pb-6">
          <CategoriesEditor />
        </div>
      </SheetContent>
    </Sheet>
  )
}
