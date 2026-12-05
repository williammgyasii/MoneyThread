import { useState } from 'react'
import { useGetDashboardQuery } from '../api/dashboardApi'
import { CalendarCard } from '../components/dashboard/CalendarCard'
import { CashFlowCard } from '../components/dashboard/CashFlowCard'
import { NetWorthCard } from '../components/dashboard/NetWorthCard'
import { RecentTransactionsCard } from '../components/dashboard/RecentTransactionsCard'
import { SpendingCard } from '../components/dashboard/SpendingCard'
import { ThisMonthCard } from '../components/dashboard/ThisMonthCard'
import { localDay } from '../dates'
import { useShell } from '../layout/useShell'

// Home's Overview, under the greeting. A bento grid: one column on a phone, two on a tablet, twelve on a wide
// screen where the tiles take their spans and the calendar and recent transactions run two rows tall.
export function DashboardPage() {
  const { ledger } = useShell()
  const [today] = useState(localDay)
  const { data: dashboard, isError } = useGetDashboardQuery()

  return (
    <>
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-12">
        <NetWorthCard dashboard={dashboard} isError={isError} today={today} className="md:col-span-2 lg:col-span-8" />
        <CalendarCard today={today} className="lg:col-span-4 lg:row-span-2 [animation-delay:60ms]" />
        <CashFlowCard today={today} className="lg:col-span-8 [animation-delay:120ms]" />
        <SpendingCard today={today} className="lg:col-span-4 [animation-delay:180ms]" />
        <RecentTransactionsCard
          transactions={ledger.transactions}
          className="md:col-span-2 lg:col-span-8 lg:row-span-2 [animation-delay:240ms]"
        />
        <ThisMonthCard className="lg:col-span-4 [animation-delay:300ms]" />
      </div>
    </>
  )
}
