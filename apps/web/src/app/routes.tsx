import { Navigate, type RouteObject } from 'react-router'
import { AppShell } from '@/app/layout/AppShell'
import { HomeLayout } from '@/app/layout/HomeLayout'
import { AccountsPage } from '@/features/accounts/AccountsPage'
import { BudgetPage } from '@/features/budgets/BudgetPage'
import { CategoriesPage } from '@/features/categories/CategoriesPage'
import { BillsPage } from '@/features/planning/BillsPage'
import { DashboardPage } from '@/features/home/DashboardPage'
import { NetWorthPage } from '@/features/home/NetWorthPage'
import { RecurringPage } from '@/features/planning/RecurringPage'
import { TransactionsPage } from '@/features/transactions/TransactionsPage'

// Anything else, /oauth-return included, lands on Home; LinkBankButton reads the OAuth return first.
export const routes: RouteObject[] = [
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        element: <HomeLayout />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'net-worth', element: <NetWorthPage /> },
        ],
      },
      { path: 'accounts', element: <AccountsPage /> },
      { path: 'transactions', element: <TransactionsPage /> },
      { path: 'categories', element: <CategoriesPage /> },
      { path: 'budget', element: <BudgetPage /> },
      { path: 'recurring', element: <RecurringPage /> },
      { path: 'bills', element: <BillsPage /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]
