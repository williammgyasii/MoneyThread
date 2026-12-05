// Recharts is heavy, so the dashboard loads this module on its own, after the page has shown.
import { Area, AreaChart, Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { NetWorthHistory } from '@/features/home/schemas'
import { prefersReducedMotion } from '@/lib/motion'

export type MonthBar = { label: string; moneyIn: number; moneyOut: number }
export type Slice = { name: string; value: number; color: string }

const INK = '#18181b'
const MUTED = '#71717a'
const GAIN = '#1f8f63'
const ACCENT = '#3b6cf6'

const tooltipStyle = {
  background: '#ffffff',
  border: '1px solid #ebebee',
  borderRadius: 12,
  boxShadow: '0 4px 16px rgb(24 24 27 / 0.06)',
  color: INK,
  fontSize: 12,
}

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

export function CashFlowChart({ months }: { months: MonthBar[] }) {
  const animate = !prefersReducedMotion()
  return (
    <ResponsiveContainer width="100%" height={150}>
      <BarChart data={months} barGap={4} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
        <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: MUTED, fontSize: 11 }} />
        <Tooltip cursor={{ fill: 'rgb(24 24 27 / 0.04)' }} contentStyle={tooltipStyle} formatter={(value) => dollars.format(Number(value))} />
        <Bar dataKey="moneyIn" name="In" fill={GAIN} radius={[5, 5, 0, 0]} maxBarSize={12} isAnimationActive={animate} />
        <Bar dataKey="moneyOut" name="Out" fill={INK} radius={[5, 5, 0, 0]} maxBarSize={12} isAnimationActive={animate} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function SpendingDonut({ slices }: { slices: Slice[] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie
          data={slices}
          dataKey="value"
          nameKey="name"
          innerRadius="74%"
          outerRadius="100%"
          paddingAngle={slices.length > 1 ? 2 : 0}
          cornerRadius={4}
          stroke="none"
          isAnimationActive={!prefersReducedMotion()}
        >
          {slices.map((slice) => (
            <Cell key={slice.name} fill={slice.color} />
          ))}
        </Pie>
        <Tooltip contentStyle={tooltipStyle} formatter={(value) => dollars.format(Number(value))} />
      </PieChart>
    </ResponsiveContainer>
  )
}

type WorthDay = { date: string; real: number | null; estimated: number | null }

// Two series on one line: the rebuilt days and the kept ones. The day where they meet is in both, so the dashed
// stretch runs into the solid one without a gap.
function splitEstimated(points: NetWorthHistory['points']): WorthDay[] {
  const lastEstimated = points.findLastIndex((point) => point.estimated)
  return points.map((point, i) => ({
    date: point.date,
    real: i >= lastEstimated ? Number(point.net_worth) : null,
    estimated: i <= lastEstimated + 1 && lastEstimated >= 0 ? Number(point.net_worth) : null,
  }))
}

const shortDay = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const dayLabel = (date: string) => shortDay.format(new Date(`${date}T00:00:00Z`))

export function NetWorthChart({ points, height }: { points: NetWorthHistory['points']; height: number }) {
  const animate = !prefersReducedMotion()
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={splitEstimated(points)} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
        <defs>
          <linearGradient id="worth-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={ACCENT} stopOpacity={0.14} />
            <stop offset="100%" stopColor={ACCENT} stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis dataKey="date" hide />
        <YAxis hide domain={['dataMin', 'dataMax']} />
        <Tooltip
          contentStyle={tooltipStyle}
          labelFormatter={(date) => dayLabel(String(date))}
          formatter={(value, name) => [dollars.format(Number(value)), name === 'estimated' ? 'Estimated' : 'Net worth']}
        />
        <Area
          type="monotone"
          dataKey="estimated"
          stroke={MUTED}
          strokeWidth={1.5}
          strokeDasharray="4 4"
          fill="none"
          connectNulls={false}
          isAnimationActive={animate}
        />
        <Area
          type="monotone"
          dataKey="real"
          stroke={ACCENT}
          strokeWidth={2}
          fill="url(#worth-fill)"
          connectNulls={false}
          isAnimationActive={animate}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
