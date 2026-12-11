// Recharts is heavy, so the sheet loads this module on its own, after it has opened.
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis } from 'recharts'
import { dollars, MUTED, tooltipStyle } from '@/lib/chartStyle'
import { prefersReducedMotion } from '@/lib/motion'

export type CategoryBar = { label: string; amount: number; tagged: boolean }

/** A bar per month; the months he tagged are in the category's colour, the rest faded. */
export function CategoryMonthsChart({ bars, color }: { bars: CategoryBar[]; color: string }) {
  return (
    <ResponsiveContainer width="100%" height={140}>
      <BarChart data={bars} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
        <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: MUTED, fontSize: 11 }} />
        <Tooltip cursor={{ fill: 'rgb(24 24 27 / 0.04)' }} contentStyle={tooltipStyle} formatter={(value) => dollars.format(Number(value))} />
        <Bar
          dataKey="amount"
          name="Amount"
          radius={[5, 5, 0, 0]}
          maxBarSize={22}
          isAnimationActive={!prefersReducedMotion()}
          shape={(props: { x?: number; y?: number; width?: number; height?: number; payload?: CategoryBar }) => (
            <rect
              x={props.x}
              y={props.y}
              width={props.width}
              height={props.height}
              rx={5}
              fill={color}
              opacity={props.payload?.tagged ? 1 : 0.3}
            />
          )}
        />
      </BarChart>
    </ResponsiveContainer>
  )
}
