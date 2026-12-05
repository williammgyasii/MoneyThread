import { useState } from 'react'
import { useGetDashboardQuery } from './api'
import { CalendarCard } from '@/features/home/components/CalendarCard'
import { CashFlowCard } from '@/features/home/components/CashFlowCard'
import { NetWorthCard } from '@/features/home/components/NetWorthCard'
import { RecentTransactionsCard } from '@/features/home/components/RecentTransactionsCard'
import { SpendingCard } from '@/features/home/components/SpendingCard'
import { ThisMonthCard } from '@/features/home/components/ThisMonthCard'
import { localDay } from '@/lib/dates'

// Home's Overview, under the greeting. A bento grid: one column on a phone, two on a tablet, twelve on a wide
// screen where the tiles take their spans and the calendar and recent transactions run two rows tall.
export function DashboardPage() {
  const [today] = useState(localDay)
  const { data: dashboard, isError } = useGetDashboardQuery()

  return (
    <>
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-12">
        <NetWorthCard dashboard={dashboard} isError={isError} today={today} className="md:col-span-2 lg:col-span-8" />
        <CalendarCard today={today} className="lg:col-span-4 lg:row-span-2 [animation-delay:60ms]" />
        <CashFlowCard today={today} className="lg:col-span-8 [animation-delay:120ms]" />
        <SpendingCard today={today} className="lg:col-span-4 [animation-delay:180ms]" />
        <RecentTransactionsCard className="md:col-span-2 lg:col-span-8 lg:row-span-2 [animation-delay:240ms]" />
        <ThisMonthCard className="lg:col-span-4 [animation-delay:300ms]" />
      </div>
    </>
  )
}
