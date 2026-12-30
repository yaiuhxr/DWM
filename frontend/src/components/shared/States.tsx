import React from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertCircle, Database, FilterX, type LucideIcon, RefreshCw, Upload } from 'lucide-react'
import { Button, Card, SelectNative, Skeleton } from '@/components/ui/primitives'
import { useFilters } from '@/context/FilterContext'
import type { FilterOptions } from '@/types'
import { cn } from '@/lib/cn'

export function ChartCard({
  title,
  subtitle,
  actions,
  loading = false,
  className,
  children,
}: {
  title: string
  subtitle?: string
  actions?: React.ReactNode
  loading?: boolean
  className?: string
  children: React.ReactNode
}) {
  return (
    <Card className={cn('p-4 sm:p-5 flex flex-col', className)}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-foreground tracking-tight truncate">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>}
        </div>
        {actions && <div className="flex items-center gap-1.5 shrink-0">{actions}</div>}
      </div>
      <div className="flex-1 min-h-[220px]">
        {loading ? (
          <div className="space-y-2.5 pt-2">
            <Skeleton className="h-[220px] w-full" />
          </div>
        ) : (
          children
        )}
      </div>
    </Card>
  )
}

export function EmptyState({
  icon: Icon = Database,
  title,
  description,
  actionLabel,
  onAction,
}: {
  icon?: LucideIcon
  title: string
  description: string
  actionLabel?: string
  onAction?: () => void
}) {
  return (
    <Card className="flex flex-col items-center justify-center p-10 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-secondary text-muted-foreground">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-muted-foreground leading-relaxed">{description}</p>
      {actionLabel && onAction && (
        <Button className="mt-4" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </Card>
  )
}

export function NoDatasetState() {
  const navigate = useNavigate()
  return (
    <EmptyState
      icon={Upload}
      title="No Active Dataset Selected"
      description="Upload a CSV/XLSX T-shirt sales dataset or load the realistic synthetic demonstration dataset (18,000+ records) to unlock analytics, K-Means segmentation, and PDF reports."
      actionLabel="Go to Dataset Management"
      onAction={() => navigate('/datasets')}
    />
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card className="flex flex-col items-center justify-center p-8 text-center border-rose-200 dark:border-rose-900/50">
      <AlertCircle className="h-8 w-8 text-rose-500 mb-2" />
      <h3 className="text-sm font-semibold text-foreground">Unable to load data</h3>
      <p className="mt-1 max-w-md text-xs text-muted-foreground">{message}</p>
      {onRetry && (
        <Button variant="outline" size="sm" className="mt-4" onClick={onRetry}>
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </Button>
      )}
    </Card>
  )
}

export function FilterBar({ options, showSegment = true }: { options?: FilterOptions; showSegment?: boolean }) {
  const { filters, setFilter, resetFilters, activeFilterCount } = useFilters()

  if (!options) return null
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-card p-2.5 shadow-subtle">
      <SelectNative
        aria-label="Filter by brand"
        className="h-8 text-xs min-w-[130px]"
        value={filters.brand}
        onChange={(e) => setFilter('brand', e.target.value)}
      >
        <option value="">All Brands</option>
        {options.brands.map((b) => (
          <option key={b} value={b}>{b}</option>
        ))}
      </SelectNative>

      <SelectNative
        aria-label="Filter by state"
        className="h-8 text-xs min-w-[135px]"
        value={filters.state}
        onChange={(e) => setFilter('state', e.target.value)}
      >
        <option value="">All Regions / States</option>
        {options.states.map((s) => (
          <option key={s} value={s}>{s}</option>
        ))}
      </SelectNative>

      <SelectNative
        aria-label="Filter by category"
        className="h-8 text-xs min-w-[130px]"
        value={filters.category}
        onChange={(e) => setFilter('category', e.target.value)}
      >
        <option value="">All Categories</option>
        {options.categories.map((c) => (
          <option key={c} value={c}>{c}</option>
        ))}
      </SelectNative>

      {showSegment && options.segments.length > 0 && (
        <SelectNative
          aria-label="Filter by customer segment"
          className="h-8 text-xs min-w-[155px]"
          value={filters.segment}
          onChange={(e) => setFilter('segment', e.target.value)}
        >
          <option value="">All K-Means Segments</option>
          {options.segments.map((sg) => (
            <option key={sg} value={sg}>{sg}</option>
          ))}
        </SelectNative>
      )}

      {activeFilterCount > 0 && (
        <Button variant="ghost" size="sm" onClick={resetFilters} className="h-8 text-xs text-muted-foreground">
          <FilterX className="h-3.5 w-3.5" /> Clear ({activeFilterCount})
        </Button>
      )}
    </div>
  )
}
