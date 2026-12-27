import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { FilteredRows } from '@/features/transactions/FilteredRows'
import type { RecurringStream } from './schemas'
import { frequencyLabel } from './streams'

/** The payments Plaid counted in one recurring stream, or every one with the name he marked, pending ones too, each with the account it went through. */
export function StreamPaymentsSheet({ stream, onClose }: { stream: RecurringStream | null; onClose: () => void }) {
  return (
    <Sheet open={stream !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="gap-0 overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-lg">
        {stream && (
          <>
            <SheetHeader className="gap-1 border-b border-line p-6">
              <SheetTitle className="truncate text-lg font-semibold">{stream.shown_name}</SheetTitle>
              <SheetDescription>{frequencyLabel(stream.frequency)} · {stream.yours ? 'every payment with this name' : 'the payments Plaid counted'}</SheetDescription>
            </SheetHeader>
            <div className="p-6">
              <FilteredRows label={`Payments for ${stream.shown_name}`} filters={{ stream: stream.id, pending: null }} empty="No payments kept for it yet." />
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}
