import { Fragment, type ComponentType } from 'react'
import { Link, useLocation } from 'react-router'
import { LinkBankButton } from '@/features/banks/LinkBankButton'
import { COIN_PANEL_ID } from '@/features/coin/CoinPanel'
import { AccountsIcon, BillsIcon, BudgetIcon, CategoriesIcon, CoinIcon, CollapseIcon, HomeIcon, PlusIcon, RecurringIcon, RefreshIcon, TransactionsIcon } from './icons'
import { useSidebarCollapsed } from './useSidebarCollapsed'

// `desktopOnly`: left out of the phone's tabs, which have room for five; the picker's "Edit categories…" still reaches it.
type Page = { to: string; label: string; Icon: ComponentType; also?: string[]; desktopOnly?: boolean }

// Groups as on the desktop column; a phone shows the same pages as tabs without the group names.
const GROUPS: { name: string | null; pages: Page[] }[] = [
  {
    name: null,
    pages: [{ to: '/', label: 'Home', Icon: HomeIcon, also: ['/net-worth'] }],
  },
  {
    name: 'Money',
    pages: [
      { to: '/accounts', label: 'Accounts', Icon: AccountsIcon },
      { to: '/transactions', label: 'Transactions', Icon: TransactionsIcon },
      { to: '/categories', label: 'Categories', Icon: CategoriesIcon, desktopOnly: true },
    ],
  },
  {
    name: 'Planning',
    pages: [
      { to: '/budget', label: 'Budget', Icon: BudgetIcon, desktopOnly: true },
      { to: '/recurring', label: 'Recurring', Icon: RecurringIcon },
      { to: '/bills', label: 'Bills', Icon: BillsIcon },
    ],
  },
]

const NAV_ID = 'main-nav'

export type BankActions = {
  linked: boolean
  canLink: boolean
  refreshing: boolean
  onRefresh: () => void
  onLinkError: (message: string) => void
}

// Coin's button, when Coin is on: whether its panel is open, and what opens or closes it.
export type CoinToggle = { open: boolean; onToggle: () => void }

const actionButton =
  'flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors duration-200 disabled:opacity-60 md:gap-3 md:px-2.5 md:py-2'

/**
 * Desktop: a column on the left, in groups, that narrows to icons. Phone: tabs along the bottom, always labelled.
 * Home stays the current page on its Net worth view.
 * Labels fade with `visibility` as well as opacity so a collapsed label is gone, not just see-through.
 * Refresh and Link a bank live here too: at the foot of the column on a desktop, beside the logo on a phone.
 * They render once, since Link a bank finishes an OAuth return when it mounts.
 * Ask Coin sits under the logo on a desktop and beside Refresh on a phone.
 */
export function Sidebar({ bank, coin }: { bank: BankActions | null; coin: CoinToggle | null }) {
  const [collapsed, toggle] = useSidebarCollapsed()
  const { pathname } = useLocation()
  const labelHidden = collapsed ? 'md:invisible md:opacity-0' : 'md:visible md:opacity-100'

  return (
    <aside
      className={`flex items-center justify-between gap-3 px-4 pb-2 pt-[calc(env(safe-area-inset-top)+0.75rem)] md:sticky md:top-0 md:flex md:h-dvh md:items-stretch md:justify-start md:shrink-0 md:flex-col md:overflow-hidden md:border-r md:border-line md:bg-canvas md:px-3 md:py-5 md:transition-[width] md:duration-300 md:ease-glide motion-reduce:transition-none ${collapsed ? 'md:w-[4.5rem]' : 'md:w-60'}`}
    >
      <div className="flex items-center gap-3 md:mb-6 md:px-2.5">
        <img src="/logo.svg" alt="" className="size-6 shrink-0" />
        <span
          className={`whitespace-nowrap font-semibold tracking-tight transition-[opacity,visibility] duration-200 ${labelHidden}`}
        >
          MoneyThread
        </span>
      </div>

      {coin && (
        <button
          type="button"
          aria-label="Ask Coin"
          title={collapsed ? 'Ask Coin' : undefined}
          aria-expanded={coin.open}
          aria-controls={COIN_PANEL_ID}
          onClick={coin.onToggle}
          className={`${actionButton} ml-auto bg-surface ring-1 ring-line md:mb-4 md:ml-0 ${coin.open ? 'md:bg-raised' : 'md:hover:bg-raised/60'}`}
        >
          <span className="hidden md:block">
            <CoinIcon />
          </span>
          <span className={`whitespace-nowrap transition-[opacity,visibility] duration-200 ${labelHidden}`}>Ask Coin</span>
        </button>
      )}
      {bank && (
        <div className="flex gap-2 md:order-2 md:mb-1 md:flex-col md:gap-0.5">
          {bank.linked && (
            <button
              type="button"
              aria-label="Refresh"
              title="Refresh"
              className={`${actionButton} bg-surface ring-1 ring-line md:bg-transparent md:text-ink-muted md:ring-0 md:hover:bg-raised/60 md:hover:text-ink`}
              onClick={bank.onRefresh}
              disabled={bank.refreshing}
            >
              <span className="hidden md:block">
                <RefreshIcon />
              </span>
              <span className={`whitespace-nowrap transition-[opacity,visibility] duration-200 ${labelHidden}`}>
                {bank.refreshing ? 'Refreshing…' : 'Refresh'}
              </span>
            </button>
          )}
          {bank.canLink && (
            <LinkBankButton
              onError={bank.onLinkError}
              className={`${actionButton} bg-ink text-surface hover:bg-ink/85`}
              icon={
                <span className="hidden md:block">
                  <PlusIcon />
                </span>
              }
              labelClassName={`whitespace-nowrap transition-[opacity,visibility] duration-200 ${labelHidden}`}
            />
          )}
        </div>
      )}

      <nav
        id={NAV_ID}
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-20 flex border-t border-line bg-surface/90 px-2 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg md:static md:flex-1 md:flex-col md:gap-0.5 md:border-0 md:bg-transparent md:p-0 md:backdrop-blur-none"
      >
        {GROUPS.map(({ name, pages }) => (
          <Fragment key={name ?? 'home'}>
            {name && (
              <span
                aria-hidden
                className={`hidden px-2.5 pb-1 pt-5 font-mono text-[10px] uppercase tracking-[0.14em] text-ink-muted transition-[opacity,visibility] duration-200 md:block ${labelHidden}`}
              >
                {name}
              </span>
            )}
            {pages.map(({ to, label, Icon, also = [], desktopOnly }) => {
              const current = pathname === to || also.includes(pathname)
              return (
                <Link
                  key={to}
                  to={to}
                  aria-label={label}
                  aria-current={current ? 'page' : undefined}
                  title={collapsed ? label : undefined}
                  className={`${desktopOnly ? 'hidden md:flex' : 'flex'} flex-1 flex-col items-center gap-1 rounded-lg px-2.5 py-2 text-[0.7rem] transition-colors duration-200 md:flex-none md:flex-row md:gap-3 md:py-2 md:text-sm ${
                    current ? 'text-ink md:bg-raised' : 'text-ink-muted hover:text-ink md:hover:bg-raised/60'
                  }`}
                >
                  <Icon />
                  <span className={`whitespace-nowrap transition-[opacity,visibility] duration-200 ${labelHidden}`}>
                    {label}
                  </span>
                </Link>
              )
            })}
          </Fragment>
        ))}
      </nav>

      <button
        type="button"
        onClick={toggle}
        aria-expanded={!collapsed}
        aria-controls={NAV_ID}
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        className="hidden items-center gap-3 rounded-lg px-2.5 py-2 text-sm text-ink-muted transition-colors hover:bg-raised/60 hover:text-ink md:order-3 md:flex"
      >
        <CollapseIcon collapsed={collapsed} />
        <span className={`whitespace-nowrap transition-[opacity,visibility] duration-200 ${labelHidden}`}>
          Collapse
        </span>
      </button>
    </aside>
  )
}
