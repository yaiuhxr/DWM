import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowUpDown, ChevronLeft, ChevronRight, MapPin, Search, X } from 'lucide-react'
import { apiFetch, ApiError } from '@/lib/api'
import { formatDate, formatINR, formatINRCompact, formatNumber } from '@/lib/format'
import type { FilterOptions } from '@/types'
import { ErrorState, NoDatasetState } from '@/components/shared/States'
import { Badge, Button, Card, Input, SelectNative, Skeleton } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

export function CustomerIntelligencePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [segment, setSegment] = useState('')
  const [brand, setBrand] = useState('')
  const [stateFilter, setStateFilter] = useState('')
  const [minSpend, setMinSpend] = useState('')
  const [sortBy, setSortBy] = useState('monetary')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('id'))

  useEffect(() => {
    const id = searchParams.get('id')
    if (id) setSelectedId(id)
  }, [searchParams])

  const { data: filterOpts } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['customers', search, segment, brand, stateFilter, minSpend, sortBy, sortDir, page],
    queryFn: () =>
      apiFetch<any>('/customers', {
        params: {
          search: search || undefined,
          segment: segment || undefined,
          brand: brand || undefined,
          state: stateFilter || undefined,
          min_spend: minSpend || undefined,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 18,
        },
      }),
    retry: false,
  })

  const { data: profile, isLoading: profileLoading } = useQuery({
    queryKey: ['customer-profile', selectedId],
    queryFn: () => apiFetch<any>(`/customers/${encodeURIComponent(selectedId!)}`),
    enabled: !!selectedId,
  })

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Customer Intelligence" subtitle="Customer RFM profiles, purchase history, and K-Means segment assignments" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  const toggleSort = (col: string) => {
    if (sortBy === col) setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))
    else {
      setSortBy(col)
      setSortDir('desc')
    }
    setPage(1)
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customer Intelligence"
        subtitle="Pseudonymized customer profiles, RFM scores, preferred brands, and individual purchase timelines"
      />

      {/* Search & Filters */}
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-card p-3 shadow-subtle">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
          <Input
            className="h-8 pl-8 text-xs"
            placeholder="Search customer ID, city, state, brand..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
          />
        </div>
        <SelectNative className="h-8 text-xs" value={segment} onChange={(e) => { setSegment(e.target.value); setPage(1) }}>
          <option value="">All Segments</option>
          {(filterOpts?.segments || []).map((s) => <option key={s} value={s}>{s}</option>)}
        </SelectNative>
        <SelectNative className="h-8 text-xs" value={brand} onChange={(e) => { setBrand(e.target.value); setPage(1) }}>
          <option value="">All Preferred Brands</option>
          {(filterOpts?.brands || []).map((b) => <option key={b} value={b}>{b}</option>)}
        </SelectNative>
        <SelectNative className="h-8 text-xs" value={stateFilter} onChange={(e) => { setStateFilter(e.target.value); setPage(1) }}>
          <option value="">All States</option>
          {(filterOpts?.states || []).map((st) => <option key={st} value={st}>{st}</option>)}
        </SelectNative>
        <Input
          type="number"
          min={0}
          className="h-8 w-32 text-xs"
          placeholder="Min spend ₹"
          value={minSpend}
          onChange={(e) => { setMinSpend(e.target.value); setPage(1) }}
        />
      </div>

      {/* Table */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-border text-xs">
          <span className="font-semibold text-foreground">{formatNumber(data?.total || 0)} Customers</span>
          {data?.has_ml_model && <Badge variant="emerald">Active K-Means Model v{data.model_version}</Badge>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">Customer ID</th>
                <th className="px-3 py-2.5 font-medium">Location</th>
                <th className="px-3 py-2.5 font-medium">Segment</th>
                <th className="px-3 py-2.5 font-medium text-center">RFM</th>
                <th className="px-3 py-2.5 font-medium text-right">
                  <button onClick={() => toggleSort('recency_days')} className="inline-flex items-center gap-1 hover:text-foreground">Recency <ArrowUpDown className="h-3 w-3" /></button>
                </th>
                <th className="px-3 py-2.5 font-medium text-right">
                  <button onClick={() => toggleSort('frequency')} className="inline-flex items-center gap-1 hover:text-foreground">Orders <ArrowUpDown className="h-3 w-3" /></button>
                </th>
                <th className="px-3 py-2.5 font-medium text-right">
                  <button onClick={() => toggleSort('monetary')} className="inline-flex items-center gap-1 hover:text-foreground">Total Spend <ArrowUpDown className="h-3 w-3" /></button>
                </th>
                <th className="px-3 py-2.5 font-medium text-right">
                  <button onClick={() => toggleSort('avg_order_value')} className="inline-flex items-center gap-1 hover:text-foreground">AOV <ArrowUpDown className="h-3 w-3" /></button>
                </th>
                <th className="px-3 py-2.5 font-medium">Preferred</th>
                <th className="px-4 py-2.5 font-medium text-right">Last Order</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                Array.from({ length: 8 }).map((_, i) => (
                  <tr key={i}><td colSpan={10} className="px-4 py-2.5"><Skeleton className="h-5 w-full" /></td></tr>
                ))
              ) : (data?.items || []).length === 0 ? (
                <tr><td colSpan={10} className="px-4 py-10 text-center text-muted-foreground">No customers match the current filters.</td></tr>
              ) : (
                (data?.items || []).map((c: any) => (
                  <tr
                    key={c.customer_id}
                    onClick={() => {
                      setSelectedId(c.customer_id)
                      setSearchParams({ id: c.customer_id })
                    }}
                    className="cursor-pointer hover:bg-accent/60 transition-colors"
                  >
                    <td className="px-4 py-2.5 font-mono font-medium text-primary">{c.customer_id}</td>
                    <td className="px-3 py-2.5 text-muted-foreground whitespace-nowrap">{c.city}, {c.state}</td>
                    <td className="px-3 py-2.5">
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap">
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: c.segment_color }} />
                        {c.segment_name}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-center font-mono text-[11px] font-semibold">{c.rfm_score}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{c.recency_days !== null ? `${Math.round(c.recency_days)}d` : '—'}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{c.frequency}</td>
                    <td className="px-3 py-2.5 text-right font-semibold tabular-nums">{formatINR(c.monetary)}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(c.avg_order_value)}</td>
                    <td className="px-3 py-2.5 text-[11px] text-muted-foreground">{c.preferred_brand} · {c.preferred_category}</td>
                    <td className="px-4 py-2.5 text-right text-muted-foreground whitespace-nowrap">{formatDate(c.last_purchase_date)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between px-5 py-3 border-t border-border text-xs text-muted-foreground">
          <span>Page {data?.page || 1} of {data?.total_pages || 1}</span>
          <div className="flex gap-1.5">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </Button>
            <Button variant="outline" size="sm" disabled={page >= (data?.total_pages || 1)} onClick={() => setPage((p) => p + 1)}>
              Next <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </Card>

      {/* Slide-over Customer Profile Drawer */}
      {selectedId && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div
            className="fixed inset-0 bg-slate-950/45 backdrop-blur-[2px]"
            onClick={() => {
              setSelectedId(null)
              setSearchParams({})
            }}
          />
          <div className="relative z-10 w-full max-w-xl bg-card border-l border-border shadow-elevated h-full overflow-y-auto p-6 space-y-5">
            <div className="flex items-start justify-between border-b border-border pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-semibold font-mono text-foreground">{selectedId}</h2>
                  {profile?.segment && (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-0.5 text-[11px] font-medium">
                      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: profile.segment.color }} />
                      {profile.segment.segment_name}
                    </span>
                  )}
                </div>
                {profile && (
                  <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                    <MapPin className="h-3.5 w-3.5" /> {profile.city}, {profile.state}
                    {profile.customer_age ? ` · Age ${profile.customer_age}` : ''}
                  </p>
                )}
              </div>
              <button
                onClick={() => {
                  setSelectedId(null)
                  setSearchParams({})
                }}
                className="rounded-md p-1.5 text-muted-foreground hover:bg-accent"
                aria-label="Close customer profile"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {profileLoading || !profile ? (
              <div className="space-y-3">
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-48 w-full" />
              </div>
            ) : (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  <div className="rounded-md border border-border bg-secondary/40 p-3">
                    <div className="text-[10px] uppercase text-muted-foreground">Total Spend</div>
                    <div className="mt-1 text-sm font-semibold tabular-nums">{formatINR(profile.total_spend)}</div>
                  </div>
                  <div className="rounded-md border border-border bg-secondary/40 p-3">
                    <div className="text-[10px] uppercase text-muted-foreground">Orders</div>
                    <div className="mt-1 text-sm font-semibold tabular-nums">{profile.order_count}</div>
                  </div>
                  <div className="rounded-md border border-border bg-secondary/40 p-3">
                    <div className="text-[10px] uppercase text-muted-foreground">Avg Order</div>
                    <div className="mt-1 text-sm font-semibold tabular-nums">{formatINR(profile.avg_order_value)}</div>
                  </div>
                  <div className="rounded-md border border-border bg-secondary/40 p-3">
                    <div className="text-[10px] uppercase text-muted-foreground">RFM Score</div>
                    <div className="mt-1 text-sm font-semibold font-mono">{profile.segment.rfm_score}</div>
                  </div>
                </div>

                {/* RFM Detail Strip */}
                <div className="rounded-md border border-border p-3 text-xs grid grid-cols-3 gap-2">
                  <div><span className="text-muted-foreground">Recency:</span> <strong>{profile.segment.recency_days ?? '—'} d</strong> (R:{profile.segment.r_score ?? '—'})</div>
                  <div><span className="text-muted-foreground">Frequency:</span> <strong>{profile.segment.frequency}</strong> (F:{profile.segment.f_score ?? '—'})</div>
                  <div><span className="text-muted-foreground">Centroid Dist:</span> <strong>{profile.segment.distance_to_centroid ?? '—'}</strong></div>
                </div>

                {/* Purchase Trend */}
                <div>
                  <h4 className="text-xs font-semibold mb-2">Individual Monthly Spending Trend</h4>
                  <ResponsiveContainer width="100%" height={175}>
                    <AreaChart data={profile.monthly_trend || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                      <XAxis dataKey="period" tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                      <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={54} />
                      <Tooltip formatter={(val: number) => [formatINR(val), 'Spend']} />
                      <Area type="monotone" dataKey="spend" stroke="#2563EB" fill="rgba(37,99,235,0.14)" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>

                {/* Preferences */}
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <h4 className="text-xs font-semibold mb-1.5">Preferred Brands</h4>
                    <div className="space-y-1">
                      {(profile.preferred_brands || []).slice(0, 4).map((b: any) => (
                        <div key={b.brand_name} className="flex justify-between text-xs">
                          <span>{b.brand_name}</span>
                          <span className="text-muted-foreground tabular-nums">{formatINR(b.spend)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="text-xs font-semibold mb-1.5">Preferred Categories</h4>
                    <div className="space-y-1">
                      {(profile.preferred_categories || []).slice(0, 4).map((c: any) => (
                        <div key={c.category} className="flex justify-between text-xs">
                          <span>{c.category}</span>
                          <span className="text-muted-foreground tabular-nums">{formatINR(c.spend)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Order History */}
                <div>
                  <h4 className="text-xs font-semibold mb-2">Purchase History ({profile.orders.length} recent items)</h4>
                  <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                    {profile.orders.map((o: any, i: number) => (
                      <div key={`${o.order_id}-${o.product_id}-${i}`} className="rounded-md border border-border p-2.5 text-xs flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="font-medium text-foreground truncate">{o.product_name}</div>
                          <div className="text-[11px] text-muted-foreground">
                            {o.order_id} · {formatDate(o.order_date)} · {o.size} · {o.colour} · {o.ecommerce_platform}
                          </div>
                        </div>
                        <div className="text-right shrink-0 tabular-nums">
                          <div className="font-semibold">{formatINR(o.net_revenue)}</div>
                          <Badge variant={o.order_status === 'Completed' ? 'emerald' : o.order_status === 'Cancelled' ? 'rose' : 'amber'} className="text-[10px]">
                            {o.order_status}
                          </Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
