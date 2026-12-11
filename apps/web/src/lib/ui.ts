// Class lists shared by every panel and list, so the pages look like one app.

export const pageTitle = 'mb-5 text-2xl font-semibold tracking-tight'
// A headline amount: heavier than its label, digits of equal width, set a touch tighter since tabular digits run wide.
export const figure = 'font-semibold tabular-nums tracking-[-0.02em]'
// A white card with a hairline edge; no shadow, so the page stays quiet.
export const panel = 'rounded-xl bg-surface p-4 ring-1 ring-line'
// A dashboard tile rises in once, unless motion is turned down.
export const tile = `${panel} min-w-0 motion-safe:animate-rise`
// Small capitals, spaced out: how a card names itself (NET WORTH, CASH FLOW).
export const eyebrow = 'font-mono text-[11px] uppercase tracking-[0.12em] text-ink-muted'
export const panelTitle = `${eyebrow} mb-3`
export const muted = 'text-sm text-ink-muted'

export const rows = 'divide-y divide-line'
export const row = 'flex items-center gap-3 py-2 text-sm'
export const rowMain = 'flex min-w-0 flex-1 flex-col'
export const rowTitle = 'truncate'
// A name with a tag after it: the name gives way, the tag never does.
export const rowTitleWithTag = 'flex min-w-0 items-center'
export const rowSub = 'truncate text-xs text-ink-muted'

export const money = 'whitespace-nowrap tabular-nums'
export const moneyIn = `${money} text-money-in`

export const badge = 'ml-2 shrink-0 rounded-md px-1.5 py-0.5 text-xs font-medium'
export const overdueBadge = `${badge} bg-loss/15 text-loss`
export const transferBadge = `${badge} bg-raised text-ink-muted`
export const billBadge = `${badge} bg-warn/15 text-warn`
export const incomeBadge = `${badge} bg-gain/15 text-gain`
export const expenseBadge = `${badge} bg-loss/10 text-loss`
// Not yet settled: the amount can still change, and it isn't in the balance.
export const pendingBadge = `${badge} bg-warn/15 text-warn`
export const newBadge = `${badge} bg-brand/15 text-brand`
// More than one of his rules matches: the first won, and the overlap wants fixing.
export const clashBadge = `${badge} bg-warn/15 text-warn`

const button =
  'rounded-xl px-3.5 py-2 text-sm font-medium transition-colors duration-200 disabled:cursor-default disabled:opacity-60'
export const plainButton = `${button} bg-surface ring-1 ring-line hover:bg-raised`
export const primaryButton = `${button} bg-ink text-surface hover:bg-ink/85`
export const quietButton = 'rounded-lg px-2 py-1 text-xs text-ink-muted transition-colors hover:bg-raised hover:text-ink'
// A small pill in a row of choices (1W 1M 3M); the chosen one is filled.
export const pill = 'mx-auto rounded-md px-3 py-1 font-mono text-[11px] tracking-wider text-ink-muted transition-colors duration-200 hover:text-ink aria-pressed:bg-raised aria-pressed:text-ink'

// A menu that opens from a button: flat and rounded, on the page's own surface with a hairline edge, so it reads as
// part of the page rather than floating over it.
export const flatMenu = 'rounded-2xl bg-surface p-1.5 text-ink shadow-none ring-1 ring-line'
export const menuButton =
  'inline-flex items-center gap-1.5 rounded-lg bg-surface px-2.5 py-1.5 text-sm ring-1 ring-line transition-colors hover:bg-raised aria-expanded:bg-raised'
export const menuOption = 'flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 text-sm hover:bg-raised'

export const notice = 'rounded-xl bg-warn/10 px-4 py-3 text-sm text-warn ring-1 ring-warn/25'
