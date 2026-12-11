// How every chart looks: Recharts takes these as plain values, not classes.
export const INK = '#18181b'
export const MUTED = '#71717a'

export const tooltipStyle = {
  background: '#ffffff',
  border: '1px solid #ebebee',
  borderRadius: 12,
  boxShadow: '0 4px 16px rgb(24 24 27 / 0.06)',
  color: INK,
  fontSize: 12,
}

export const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
