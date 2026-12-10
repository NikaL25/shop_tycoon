import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider } from './components/auth/AuthProvider'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { ToastProvider } from './components/common/ToastProvider'
import { AppLayout } from './components/layout/AppLayout'
import { AutomationPage } from './pages/AutomationPage'
import { DashboardPage } from './pages/DashboardPage'
import { DemandPage } from './pages/DemandPage'
import { FinancePage } from './pages/FinancePage'
import { InventoryPage } from './pages/InventoryPage'
import { LoginPage } from './pages/LoginPage'
import { OperationsPage } from './pages/OperationsPage'
import { ProgressionPage } from './pages/ProgressionPage'
import { PurchasesPage } from './pages/PurchasesPage'
import { RegisterPage } from './pages/RegisterPage'
import { SalesPage } from './pages/SalesPage'
import { StoreWorldPage } from './pages/StoreWorldPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <AuthProvider>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route element={<ProtectedRoute />}>
                <Route element={<AppLayout />}>
                  <Route index element={<Navigate to="/dashboard" replace />} />
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/stores" element={<StoreWorldPage />} />
                  <Route path="/stores/:storeId" element={<StoreWorldPage />} />
                  <Route path="/inventory" element={<InventoryPage />} />
                  <Route path="/purchases" element={<PurchasesPage />} />
                  <Route path="/sales" element={<SalesPage />} />
                  <Route path="/finance" element={<FinancePage />} />
                  <Route path="/operations" element={<OperationsPage />} />
                  <Route path="/automation" element={<AutomationPage />} />
                  <Route path="/demand" element={<DemandPage />} />
                  <Route path="/growth" element={<ProgressionPage />} />
                </Route>
              </Route>

              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </AuthProvider>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  )
}
