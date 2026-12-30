import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Info, Lightbulb, RefreshCw, Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { apiFetch, ApiError } from '@/lib/api'
import type { InsightItem } from '@/types'
import { ErrorState, NoDatasetState } from '@/components/shared/States'
import { Badge, Button, Card, Skeleton } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

export function BusinessInsightsPage() {
  const qc = useQueryClient()
  const [severityFilter, setSeverityFilter] = useState('all')
  const [refreshing, setRefreshing] = useState(false)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['insights'],
    queryFn: () => apiFetch<{ insights: InsightItem[]; summary: any; model_version: number | null }>('/insights'),
    retry: false,
  })

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Business Insights" subtitle="Automated statistical findings and evidence-backed recommendations" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  const handleRefresh = async () => {
    setRefreshing(true)
    try {
      await apiFetch('/insights', { params: { refresh: true } })
      await qc.invalidateQueries({ queryKey: ['insights'] })
      toast.success('Insights recomputed from latest dataset snapshot.')
    } catch {
      toast.error('Failed to refresh insights.')
    } finally {
      setRefreshing(false)
    }
  }

  const allInsights = data?.insights || []
  const filtered = severityFilter === 'all' ? allInsights : allInsights.filter((i) => i.severity === severityFilter)

  const severityMeta: Record<string, { icon: any; badge: any; border: string; label: string }> = {
    positive: { icon: CheckCircle2, badge: 'emerald', border: 'border-l-emerald-500', label: 'Strength' },
    warning: { icon: AlertTriangle, badge: 'rose', border: 'border-l-rose-500', label: 'Alert' },
    opportunity: { icon: Sparkles, badge: 'blue', border: 'border-l-blue-500', label: 'Opportunity' },
    info: { icon: Info, badge: 'slate', border: 'border-l-slate-400', label: 'Observation' },
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <PageHeader
          title="Intelligent Business Insights"
          subtitle="Statistical calculations and rule-based recommendations backed by numerical evidence (correlations ≠ causation)"
        />
        <Button variant="outline" size="sm" onClick={handleRefresh} disabled={refreshing}>
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} /> Recompute Insights
        </Button>
      </div>

      {/* Filter Pills */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: 'all', label: `All (${allInsights.length})` },
          { key: 'warning', label: `Alerts (${data?.summary?.alerts || 0})` },
          { key: 'opportunity', label: `Opportunities (${data?.summary?.opportunities || 0})` },
          { key: 'positive', label: `Strengths (${data?.summary?.positive || 0})` },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setSeverityFilter(t.key)}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
              severityFilter === t.key
                ? 'border-primary bg-primary/10 text-primary'
                : 'border-border bg-card text-muted-foreground hover:bg-accent'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-48 w-full rounded-lg" />)}
        </div>
      ) : filtered.length === 0 ? (
        <Card className="p-8 text-center text-xs text-muted-foreground">No insights in this category.</Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {filtered.map((ins) => {
            const meta = severityMeta[ins.severity] || severityMeta.info
            const Icon = meta.icon
            return (
              <Card key={ins.id} className={`p-5 border-l-4 ${meta.border} flex flex-col justify-between space-y-3`}>
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant={meta.badge}>{meta.label}</Badge>
                      <span className="text-[11px] font-medium text-muted-foreground">{ins.category}</span>
                    </div>
                    <Icon className="h-4 w-4 text-muted-foreground shrink-0" />
                  </div>
                  <h3 className="text-sm font-semibold text-foreground leading-snug">{ins.title}</h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">{ins.description}</p>

                  {/* Numerical Evidence */}
                  <div className="flex flex-wrap gap-2 pt-1">
                    {ins.evidence.map((ev) => (
                      <div key={ev.label} className="rounded-md border border-border bg-secondary/60 px-2.5 py-1 text-[11px]">
                        <span className="text-muted-foreground">{ev.label}: </span>
                        <span className="font-semibold text-foreground tabular-nums">{ev.value}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="space-y-2 pt-2 border-t border-border/70">
                  <div className="flex items-start gap-2 text-xs text-foreground">
                    <Lightbulb className="h-3.5 w-3.5 text-primary shrink-0 mt-0.5" />
                    <span><strong>Action:</strong> {ins.recommendation}</span>
                  </div>
                  <p className="text-[10.5px] italic text-muted-foreground">{ins.epistemic_note}</p>
                </div>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
