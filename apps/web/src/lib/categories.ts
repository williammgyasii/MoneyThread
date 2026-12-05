import {
  ArrowDownLeft,
  ArrowUpRight,
  Banknote,
  Building2,
  Car,
  Circle,
  Clapperboard,
  HandCoins,
  Hammer,
  House,
  Landmark,
  Plane,
  Receipt,
  ShoppingBag,
  Sparkles,
  Stethoscope,
  Utensils,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import { asWords } from './words'

export type CategoryLook = { label: string; color: string; Icon: LucideIcon }

// Plaid's primary categories (personal_finance_category v1). Each keeps its colour on every page.
const LOOKS: Record<string, CategoryLook> = {
  INCOME: { label: 'Income', color: '#1f8f63', Icon: Banknote },
  TRANSFER_IN: { label: 'Transfer in', color: '#0e9f8e', Icon: ArrowDownLeft },
  TRANSFER_OUT: { label: 'Transfer out', color: '#64748b', Icon: ArrowUpRight },
  LOAN_PAYMENTS: { label: 'Loan payments', color: '#4f46e5', Icon: Landmark },
  LOAN_DISBURSEMENTS: { label: 'Loan money in', color: '#818cf8', Icon: HandCoins },
  BANK_FEES: { label: 'Bank fees', color: '#c8443a', Icon: Receipt },
  ENTERTAINMENT: { label: 'Entertainment', color: '#d946ef', Icon: Clapperboard },
  FOOD_AND_DRINK: { label: 'Food and drink', color: '#ea7a1a', Icon: Utensils },
  GENERAL_MERCHANDISE: { label: 'Shopping', color: '#3b6cf6', Icon: ShoppingBag },
  HOME_IMPROVEMENT: { label: 'Home improvement', color: '#a16207', Icon: Hammer },
  MEDICAL: { label: 'Medical', color: '#e11d48', Icon: Stethoscope },
  PERSONAL_CARE: { label: 'Personal care', color: '#c026d3', Icon: Sparkles },
  GENERAL_SERVICES: { label: 'Services', color: '#0891b2', Icon: Wrench },
  GOVERNMENT_AND_NON_PROFIT: { label: 'Government and charity', color: '#78716c', Icon: Building2 },
  TRANSPORTATION: { label: 'Transport', color: '#7c6cf0', Icon: Car },
  TRAVEL: { label: 'Travel', color: '#0284c7', Icon: Plane },
  RENT_AND_UTILITIES: { label: 'Rent and utilities', color: '#ca8a04', Icon: House },
  OTHER: { label: 'Other', color: '#a8a29e', Icon: Circle },
}

/** How a Plaid category looks: its words, colour and icon. One Plaid hasn't sent before reads as words, in grey. */
export function categoryLook(category: string | null): CategoryLook | null {
  if (!category) return null
  return LOOKS[category] ?? { ...LOOKS.OTHER, label: asWords(category) }
}

/** The detailed category under its primary: TRANSPORTATION_TAXIS_AND_RIDE_SHARES → Taxis and ride shares. */
export function detailedLabel(category: string | null, detailed: string | null): string | null {
  if (!detailed) return null
  const rest = category && detailed.startsWith(`${category}_`) ? detailed.slice(category.length + 1) : detailed
  return asWords(rest)
}
