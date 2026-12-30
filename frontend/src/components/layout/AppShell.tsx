import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'framer-motion'
import { Info } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import type { Dataset } from '@/types'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const { user } = useAuth()

  const { data: datasets = [] } = useQuery({
    queryKey: ['datasets'],
    queryFn: () => apiFetch<Dataset[]>('/datasets'),
    staleTime: 20_000,
  })

  const activeDataset =
    datasets.find((d) => d.id === user?.active_dataset_id) ||
    datasets.find((d) => d.status === 'ready') ||
    null

  return (
    <div className="flex min-h-screen bg-background">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex flex-1 flex-col min-w-0">
        <Topbar onOpenMobileMenu={() => setMobileOpen(true)} activeDataset={activeDataset} />

        {activeDataset?.is_synthetic && (
          <div className="flex items-center gap-2 border-b border-amber-200/80 bg-amber-50/70 px-4 lg:px-6 py-1.5 text-[11px] text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
            <Info className="h-3.5 w-3.5 shrink-0" />
            <span>
              <strong>Synthetic Demonstration Data:</strong> Displaying generated T-shirt sales records for analytics and K-Means evaluation. Figures do not represent actual sales from any named brand.
            </span>
          </div>
        )}

        <main className="flex-1 px-4 py-5 lg:px-6 lg:py-6 max-w-[1600px] w-full mx-auto">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: 'easeOut' }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  )
}
