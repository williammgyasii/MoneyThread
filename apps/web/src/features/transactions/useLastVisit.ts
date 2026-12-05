import { useEffect } from 'react'
import { useGetLastVisitQuery, useRecordVisitMutation } from './api'

/** The reader's previous visit, then this one recorded. Tags compare against the time read first, so recording the
 * visit (twice, under strict mode) hides nothing until the next visit. Waits until `ready` (the list has arrived):
 * the local Worker answers one request at a time, and the list is what the reader waits for. Null on a first visit;
 * undefined until read. */
export function useLastVisit(ready: boolean): string | null | undefined {
  const { data, isSuccess } = useGetLastVisitQuery(undefined, { skip: !ready, refetchOnMountOrArgChange: true })
  const [recordVisit] = useRecordVisitMutation()

  useEffect(() => {
    if (isSuccess) void recordVisit()
  }, [isSuccess, recordVisit])

  return data?.seen_at
}
