import { NavLink } from 'react-router-dom'
import {
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Database,
  FileBarChart2,
  LayoutDashboard,
  Lightbulb,
  Package,
  Settings,
  Sparkles,
  Store,
  Users,
  X,
} from 'lucide-react'
import { cn } from '@/lib/cn'

export const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/sales', label: 'Sales Analytics', icon: BarChart3 },
  { to: '/customers', label: 'Customer Intelligence', icon: Users },
  { to: '/segmentation', label: 'AI Segmentation', icon: Sparkles },
  { to: '/brands', label: 'Brand Analytics', icon: Store },
  { to: '/products', label: 'Product Analytics', icon: Package },
  { to: '/insights', label: 'Business Insights', icon: Lightbulb },
  { to: '/datasets', label: 'Dataset Management', icon: Database },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: {
  collapsed: boolean
  onToggleCollapse: () => void
  mobileOpen: boolean
  onCloseMobile: () => void
}) {
  const navContent = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-card border-r border-border">
      {/* Brand Header */}
      <div className={cn('flex h-14 items-center border-b border-border px-3.5', collapsed && !isMobile ? 'justify-center' : 'justify-between')}>
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 dark:bg-slate-800 shadow-subtle">
            <svg width="18" height="18" viewBox="0 0 32 32" fill="none">
              <path d="M5 23L11.5 14L17 18.5L26.5 7.5" stroke="#60A5FA" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="11.5" cy="14" r="2.6" fill="#34D399" />
              <circle cx="17" cy="18.5" r="2.6" fill="#60A5FA" />
              <circle cx="26.5" cy="7.5" r="2.6" fill="#34D399" />
            </svg>
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-tight text-foreground leading-tight">RetailIQ</div>
              <div className="text-[10px] font-medium text-muted-foreground leading-tight truncate">Commerce Intelligence</div>
            </div>
          )}
        </div>
        {isMobile && (
          <button onClick={onCloseMobile} className="rounded-md p-1 text-muted-foreground hover:bg-accent" aria-label="Close navigation">
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Links */}
      <nav className="flex-1 overflow-y-auto px-2 py-3 space-y-0.5" aria-label="Primary navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={isMobile ? onCloseMobile : undefined}
            title={collapsed && !isMobile ? label : undefined}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors',
                collapsed && !isMobile && 'justify-center px-2',
                isActive
                  ? 'bg-primary/10 text-primary dark:bg-primary/15'
                  : 'text-muted-foreground hover:bg-accent hover:text-foreground',
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Collapse Toggle */}
      {!isMobile && (
        <div className="border-t border-border p-2">
          <button
            onClick={onToggleCollapse}
            className="flex w-full items-center justify-center gap-2 rounded-md py-1.5 text-xs font-medium text-muted-foreground hover:bg-accent hover:text-foreground transition-colors"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <><ChevronLeft className="h-4 w-4" /><span>Collapse</span></>}
          </button>
        </div>
      )}
    </div>
  )

  return (
    <>
      {/* Desktop */}
      <aside className={cn('hidden lg:block shrink-0 transition-all duration-200', collapsed ? 'w-[60px]' : 'w-[228px]')}>
        <div className="sticky top-0 h-screen">{navContent(false)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-[1px]" onClick={onCloseMobile} />
          <div className="fixed inset-y-0 left-0 w-[250px] shadow-elevated">{navContent(true)}</div>
        </div>
      )}
    </>
  )
}
