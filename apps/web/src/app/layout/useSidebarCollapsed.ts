import { useState } from 'react'

const SIDEBAR_KEY = 'moneythread.sidebar'

/** Whether the sidebar shows icons only; remembered on this device across reloads. */
export function useSidebarCollapsed(): [boolean, () => void] {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(SIDEBAR_KEY) === 'collapsed')

  function toggle() {
    const next = !collapsed
    localStorage.setItem(SIDEBAR_KEY, next ? 'collapsed' : 'expanded')
    setCollapsed(next)
  }

  return [collapsed, toggle]
}
