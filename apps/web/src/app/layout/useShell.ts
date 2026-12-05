import { useOutletContext } from 'react-router'
import type { Ledger } from '@/features/accounts/schemas'
import type { BankLink } from '@/features/banks/schemas'

export type ShellContext = {
  ledger: Ledger
  // Null on a copy of prod, where unlinking would remove the real bank.
  onUnlink: ((bankLink: BankLink) => void) | null
}

/** What every page gets from the shell: the loaded ledger (with at least one bank) and the unlink action. */
export function useShell(): ShellContext {
  return useOutletContext<ShellContext>()
}
