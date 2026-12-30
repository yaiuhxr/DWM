import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { ThemeProvider, useTheme } from '@/context/ThemeContext'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { FilterProvider } from '@/context/FilterContext'
import { AppShell } from '@/components/layout/AppShell'
import { AuthPage } from '@/pages/AuthPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { SalesAnalyticsPage } from '@/pages/SalesAnalyticsPage'
import { CustomerIntelligencePage } from '@/pages/CustomerIntelligencePage'
import { AiSegmentationPage } from '@/pages/AiSegmentationPage'
import { BrandAnalyticsPage } from '@/pages/BrandAnalyticsPage'
import { ProductAnalyticsPage } from '@/pages/ProductAnalyticsPage'
import { BusinessInsightsPage } from '@/pages/BusinessInsightsPage'
import { DatasetManagementPage } from '@/pages/DatasetManagementPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { SettingsPage } from '@/pages/SettingsPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 25_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
})

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 rounded-full border-2 border-primary border-t-transparent animate-spin" />
          <span className="text-xs text-muted-foreground font-medium">Loading RetailIQ...</span>
        </div>
      </div>
    )
  }
  return isAuthenticated ? <>{children}</> : <Navigate to="/auth" replace />
}

function ThemedToaster() {
  const { resolvedTheme } = useTheme()
  return <Toaster position="bottom-right" richColors theme={resolvedTheme} closeButton />
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <FilterProvider>
            <BrowserRouter>
              <Routes>
                <Route path="/auth" element={<AuthPage />} />
                <Route
                  element={
                    <ProtectedRoute>
                      <AppShell />
                    </ProtectedRoute>
                  }
                >
                  <Route path="/" element={<OverviewPage />} />
                  <Route path="/sales" element={<SalesAnalyticsPage />} />
                  <Route path="/customers" element={<CustomerIntelligencePage />} />
                  <Route path="/segmentation" element={<AiSegmentationPage />} />
                  <Route path="/brands" element={<BrandAnalyticsPage />} />
                  <Route path="/products" element={<ProductAnalyticsPage />} />
                  <Route path="/insights" element={<BusinessInsightsPage />} />
                  <Route path="/datasets" element={<DatasetManagementPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                </Route>
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
            <ThemedToaster />
          </FilterProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
