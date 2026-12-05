import { Navigate, type RouteObject } from 'react-router'
import { AppShell } from './layout/AppShell'
import { HomeLayout } from './layout/HomeLayout'
import { AccountsPage } from './pages/AccountsPage'
import { BillsPage } from './pages/BillsPage'
import { DashboardPage } from './pages/DashboardPage'
import { NetWorthPage } from './pages/NetWorthPage'
import { RecurringPage } from './pages/RecurringPage'
import { TransactionsPage } from './pages/TransactionsPage'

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
      { path: 'recurring', element: <RecurringPage /> },
      { path: 'bills', element: <BillsPage /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]
