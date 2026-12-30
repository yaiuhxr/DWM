import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Bell,
  Calendar,
  Database,
  Download,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  Sun,
  User as UserIcon,
} from 'lucide-react'
import * as DropdownMenu from '@radix-ui/react-dropdown-menu'
import * as Popover from '@radix-ui/react-popover'
import { apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { useTheme } from '@/context/ThemeContext'
import { useFilters } from '@/context/FilterContext'
import { Badge, Button, Input, Progress } from '@/components/ui/primitives'
import { Dialog, DialogContent } from '@/components/ui/overlays'
import type { BackgroundJob, Dataset } from '@/types'

export function Topbar({
  onOpenMobileMenu,
  activeDataset,
}: {
  onOpenMobileMenu: () => void
  activeDataset?: Dataset | null
}) {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { resolvedTheme, toggleTheme } = useTheme()
  const { filters, setFilter } = useFilters()

  const [searchOpen, setSearchOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [dateOpen, setDateOpen] = useState(false)

  const { data: searchResults } = useQuery({
    queryKey: ['global-search', activeDataset?.id, searchQuery],
    queryFn: () =>
      apiFetch<{
        brands: string[]
        products: { product_id: string; product_name: string; brand_name: string }[]
        customers: { customer_id: string; city: string; state: string }[]
      }>('/analytics/search', { params: { q: searchQuery } }),
    enabled: searchOpen && !!activeDataset && searchQuery.trim().length >= 2,
  })

  const { data: jobsData } = useQuery({
    queryKey: ['background-jobs'],
    queryFn: () => apiFetch<{ items: BackgroundJob[] }>('/jobs', { params: { limit: 8 } }),
    refetchInterval: (q) => {
      const items = q.state.data?.items || []
      return items.some((j) => j.status === 'running' || j.status === 'queued') ? 2500 : 18000
    },
  })

  const jobs = jobsData?.items || []
  const runningJobs = jobs.filter((j) => j.status === 'running' || j.status === 'queued').length

  return (
    <>
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/95 backdrop-blur-sm px-4 lg:px-6">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            onClick={onOpenMobileMenu}
            className="lg:hidden rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>

          {/* Search trigger */}
          <button
            onClick={() => setSearchOpen(true)}
            className="flex h-8 items-center gap-2 rounded-md border border-input bg-background px-2.5 text-xs text-muted-foreground hover:text-foreground hover:border-slate-300 dark:hover:border-slate-600 transition-colors w-[180px] sm:w-[240px]"
          >
            <Search className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">Search brands, SKUs, customers...</span>
          </button>

          {/* Active dataset pill */}
          {activeDataset && (
            <button
              onClick={() => navigate('/datasets')}
              className="hidden md:flex items-center gap-1.5 rounded-md border border-border bg-secondary/70 px-2.5 py-1 text-xs font-medium text-foreground hover:bg-accent max-w-[260px]"
              title={activeDataset.name}
            >
              <Database className="h-3.5 w-3.5 text-primary shrink-0" />
              <span className="truncate">{activeDataset.name}</span>
              {activeDataset.is_synthetic && (
                <Badge variant="amber" className="text-[10px] py-0 px-1.5">Demo</Badge>
              )}
            </button>
          )}
        </div>

        <div className="flex items-center gap-1.5 sm:gap-2">
          {/* Date-range selector */}
          <Popover.Root open={dateOpen} onOpenChange={setDateOpen}>
            <Popover.Trigger asChild>
              <Button variant="outline" size="sm" className="h-8 text-xs hidden sm:inline-flex">
                <Calendar className="h-3.5 w-3.5" />
                {filters.startDate || filters.endDate
                  ? `${filters.startDate || 'Start'} → ${filters.endDate || 'End'}`
                  : 'All Dates'}
              </Button>
            </Popover.Trigger>
            <Popover.Portal>
              <Popover.Content
                align="end"
                sideOffset={6}
                className="z-50 w-72 rounded-lg border border-border bg-popover p-4 shadow-elevated space-y-3"
              >
                <div className="text-xs font-semibold text-foreground">Reporting Date Range</div>
                <div className="space-y-2">
                  <div>
                    <label className="text-[11px] text-muted-foreground">Start Date</label>
                    <Input
                      type="date"
                      className="h-8 text-xs mt-1"
                      value={filters.startDate}
                      onChange={(e) => setFilter('startDate', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-muted-foreground">End Date</label>
                    <Input
                      type="date"
                      className="h-8 text-xs mt-1"
                      value={filters.endDate}
                      onChange={(e) => setFilter('endDate', e.target.value)}
                    />
                  </div>
                </div>
                <div className="flex justify-between pt-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setFilter('startDate', '')
                      setFilter('endDate', '')
                      setDateOpen(false)
                    }}
                  >
                    Reset
                  </Button>
                  <Button size="sm" onClick={() => setDateOpen(false)}>Apply</Button>
                </div>
              </Popover.Content>
            </Popover.Portal>
          </Popover.Root>

          {/* Export quick button */}
          <Button variant="outline" size="sm" className="h-8 text-xs hidden xl:inline-flex" onClick={() => navigate('/reports')}>
            <Download className="h-3.5 w-3.5" /> Export
          </Button>

          {/* Theme Toggle */}
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            title={`Switch to ${resolvedTheme === 'dark' ? 'light' : 'dark'} mode`}
          >
            {resolvedTheme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>

          {/* Notifications / Background jobs */}
          <Popover.Root>
            <Popover.Trigger asChild>
              <Button variant="ghost" size="icon" className="relative" aria-label="Notifications and background jobs">
                <Bell className="h-4 w-4" />
                {runningJobs > 0 && (
                  <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary ring-2 ring-card" />
                )}
              </Button>
            </Popover.Trigger>
            <Popover.Portal>
              <Popover.Content
                align="end"
                sideOffset={6}
                className="z-50 w-80 rounded-lg border border-border bg-popover p-3 shadow-elevated"
              >
                <div className="flex items-center justify-between px-1 pb-2 border-b border-border">
                  <span className="text-xs font-semibold">Activity &amp; Jobs</span>
                  <span className="text-[11px] text-muted-foreground">{runningJobs} active</span>
                </div>
                <div className="mt-2 max-h-72 overflow-y-auto space-y-2">
                  {jobs.length === 0 ? (
                    <p className="py-6 text-center text-xs text-muted-foreground">No recent tasks yet.</p>
                  ) : (
                    jobs.map((j) => (
                      <div key={j.id} className="rounded-md border border-border bg-background/70 p-2.5">
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-xs font-medium text-foreground line-clamp-1">{j.title}</span>
                          <Badge
                            variant={
                              j.status === 'completed'
                                ? 'emerald'
                                : j.status === 'failed'
                                  ? 'rose'
                                  : 'blue'
                            }
                            className="text-[10px] py-0"
                          >
                            {j.status}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-muted-foreground truncate">
                          {j.error_message || j.stage_message || j.job_type}
                        </p>
                        {(j.status === 'running' || j.status === 'queued') && (
                          <Progress value={j.progress} className="mt-1.5 h-1.5" />
                        )}
                      </div>
                    ))
                  )}
                </div>
              </Popover.Content>
            </Popover.Portal>
          </Popover.Root>

          {/* Profile dropdown */}
          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <button
                className="flex h-8 items-center gap-2 rounded-md border border-border bg-card px-2 text-xs font-medium hover:bg-accent transition-colors"
                aria-label="User menu"
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary/15 text-primary text-[10px] font-bold">
                  {(user?.full_name || 'U')[0].toUpperCase()}
                </span>
                <span className="hidden sm:inline max-w-[110px] truncate">{user?.full_name}</span>
              </button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                align="end"
                sideOffset={6}
                className="z-50 w-52 rounded-lg border border-border bg-popover p-1.5 shadow-elevated text-xs"
              >
                <div className="px-2.5 py-2 border-b border-border mb-1">
                  <div className="font-semibold text-foreground truncate">{user?.full_name}</div>
                  <div className="text-[11px] text-muted-foreground truncate">{user?.email}</div>
                  <Badge variant="slate" className="mt-1.5 text-[10px] capitalize">{user?.role}</Badge>
                </div>
                <DropdownMenu.Item
                  onSelect={() => navigate('/settings')}
                  className="flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-foreground hover:bg-accent outline-none"
                >
                  <Settings className="h-3.5 w-3.5" /> Settings
                </DropdownMenu.Item>
                <DropdownMenu.Item
                  onSelect={() => navigate('/reports')}
                  className="flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-foreground hover:bg-accent outline-none"
                >
                  <UserIcon className="h-3.5 w-3.5" /> Report Studio
                </DropdownMenu.Item>
                <DropdownMenu.Separator className="my-1 h-px bg-border" />
                <DropdownMenu.Item
                  onSelect={async () => {
                    await logout()
                    navigate('/auth')
                  }}
                  className="flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 outline-none"
                >
                  <LogOut className="h-3.5 w-3.5" /> Sign Out
                </DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </div>
      </header>

      {/* Global Search Dialog */}
      <Dialog open={searchOpen} onOpenChange={setSearchOpen}>
        <DialogContent title="Global Search" description="Find brands, T-shirt SKUs, or customer profiles in the active dataset.">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Type e.g. Nike, Oversized, CUST-00012, Mumbai..."
              className="pl-9"
            />
          </div>
          <div className="mt-4 space-y-3 max-h-80 overflow-y-auto">
            {searchQuery.trim().length < 2 && (
              <p className="text-xs text-muted-foreground py-4 text-center">Type at least 2 characters to search.</p>
            )}
            {searchResults && (
              <>
                {searchResults.brands.length > 0 && (
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground mb-1">Brands</div>
                    <div className="flex flex-wrap gap-1.5">
                      {searchResults.brands.map((b) => (
                        <button
                          key={b}
                          onClick={() => {
                            setFilter('brand', b)
                            setSearchOpen(false)
                            navigate('/brands')
                          }}
                          className="rounded-md border border-border bg-secondary px-2.5 py-1 text-xs font-medium hover:bg-accent"
                        >
                          {b}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {searchResults.products.length > 0 && (
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground mb-1">Products</div>
                    <div className="space-y-1">
                      {searchResults.products.map((p) => (
                        <button
                          key={p.product_id}
                          onClick={() => {
                            setSearchOpen(false)
                            navigate(`/products?q=${encodeURIComponent(p.product_id)}`)
                          }}
                          className="flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs hover:bg-accent"
                        >
                          <span className="font-medium text-foreground truncate">{p.product_name}</span>
                          <span className="text-[11px] text-muted-foreground ml-2 shrink-0">{p.product_id}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {searchResults.customers.length > 0 && (
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground mb-1">Customers</div>
                    <div className="space-y-1">
                      {searchResults.customers.map((c) => (
                        <button
                          key={c.customer_id}
                          onClick={() => {
                            setSearchOpen(false)
                            navigate(`/customers?id=${encodeURIComponent(c.customer_id)}`)
                          }}
                          className="flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs hover:bg-accent"
                        >
                          <span className="font-medium text-foreground">{c.customer_id}</span>
                          <span className="text-[11px] text-muted-foreground">{c.city}, {c.state}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {!searchResults.brands.length && !searchResults.products.length && !searchResults.customers.length && (
                  <p className="text-xs text-muted-foreground py-4 text-center">No matches found for &ldquo;{searchQuery}&rdquo;.</p>
                )}
              </>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
