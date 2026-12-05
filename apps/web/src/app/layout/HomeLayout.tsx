import { useState } from 'react'
import { NavLink, Outlet } from 'react-router'
import { greeting } from '@/lib/dates'
import { useShell } from './useShell'

const VIEWS = [
  { to: '/', label: 'Overview' },
  { to: '/net-worth', label: 'Net worth' },
]

/** Home's frame: a greeting for the time of day, and the views of your money under it. */
export function HomeLayout() {
  const shell = useShell()
  const [hello] = useState(() => greeting(new Date().getHours()))

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight md:text-[1.75rem]">{hello}</h1>
      <nav aria-label="Views" className="mb-3 mt-3 flex gap-1.5">
        {VIEWS.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            end
            className={({ isActive }) =>
              `rounded-lg px-3 py-1 text-sm font-medium transition-colors duration-200 ${
                isActive ? 'bg-ink/[0.08] text-ink' : 'bg-ink/[0.03] text-ink-muted hover:text-ink'
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
      <Outlet context={shell} />
    </>
  )
}
