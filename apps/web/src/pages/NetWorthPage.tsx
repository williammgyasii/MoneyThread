import { useState } from 'react'
import { useGetDashboardQuery } from '../api/dashboardApi'
import { NetWorthCard } from '../components/dashboard/NetWorthCard'
import { localDay } from '../dates'

/** Home's Net worth view: the same number as the Overview, with room for its chart. */
export function NetWorthPage() {
  const [today] = useState(localDay)
  const { data: dashboard, isError } = useGetDashboardQuery()

  return <NetWorthCard dashboard={dashboard} isError={isError} today={today} label="Net worth over time" chartHeight={320} />
}
