import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowUpDown, ChevronLeft, ChevronRight, Search, Star } from 'lucide-react'
import { apiFetch, ApiError } from '@/lib/api'
import { useFilters } from '@/context/FilterContext'
import { formatINR, formatINRAxis, formatINRCompact, formatNumber, formatPct } from '@/lib/format'
import type { FilterOptions } from '@/types'
import { ChartCard, ErrorState, FilterBar, NoDatasetState } from '@/components/shared/States'
import { Badge, Button, Card, Input } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

export function ProductAnalyticsPage() {
  const { queryParams } = useFilters()
  const [searchParams] = useSearchParams()
  const [search, setSearch] = useState(searchParams.get('q') || '')
  const [sortBy, setSortBy] = useState('revenue')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(1)

  useEffect(() => {
    const q = searchParams.get('q')
    if (q) setSearch(q)
  }, [searchParams])

  const { data: filterOpts } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['product-analytics', queryParams, search, sortBy, sortDir, page],
    queryFn: () =>
      apiFetch<any>('/analytics/products', {
        params: { ...queryParams, search, sort_by: sortBy, sort_dir: sortDir, page, page_size: 15 },
      }),
    retry: false,
  })

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Product Analytics" subtitle="T-shirt SKU profitability, style demand, size & colour heatmaps" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  const handleSort = (col: string) => {
    if (sortBy === col) setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))
    else {
      setSortBy(col)
      setSortDir('desc')
    }
    setPage(1)
  }

  const hm = data?.heatmap
  const maxHmVal = hm?.values ? Math.max(1, ...hm.values.flat()) : 1

  return (
    <div className="space-y-5">
      <PageHeader title="Product Analytics" subtitle="Category performance across Oversized, Regular Fit, Slim Fit, Polo, Graphic, Printed & Plain T-shirts" />
      <FilterBar options={filterOpts} />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard title="Category Revenue vs Profit Margin" subtitle="Compares top-line scale against margin quality" loading={isLoading}>
          <ResponsiveContainer width="100%" height={275}>
            <ComposedChart data={data?.categories || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis yAxisId="l" tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={60} />
              <YAxis yAxisId="r" orientation="right" tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={42} />
              <Tooltip formatter={(val: number, name: string) => [name === 'Margin %' ? formatPct(val) : formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar yAxisId="l" dataKey="revenue" name="Revenue" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Line yAxisId="r" type="monotone" dataKey="margin_pct" name="Margin %" stroke="#059669" strokeWidth={2.2} dot={{ r: 3.5 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Size & Category Demand Heatmap" subtitle="Net units sold by T-shirt style and size" loading={isLoading}>
          {hm?.rows?.length > 0 ? (
            <div className="overflow-x-auto pt-1">
              <table className="w-full text-[11px] border-separate border-spacing-1">
                <thead>
                  <tr>
                    <th className="text-left font-medium text-muted-foreground px-2 py-1">Category</th>
                    {hm.cols.map((col: string) => (
                      <th key={col} className="text-center font-medium text-muted-foreground px-2 py-1">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {hm.rows.map((row: string, rIdx: number) => (
                    <tr key={row}>
                      <td className="font-medium text-foreground px-2 py-1.5 whitespace-nowrap">{row}</td>
                      {hm.cols.map((col: string, cIdx: number) => {
                        const val = hm.values[rIdx][cIdx] as number
                        const intensity = val / maxHmVal
                        return (
                          <td
                            key={col}
                            className="rounded text-center py-2 px-1 tabular-nums font-medium transition-transform"
                            style={{
                              backgroundColor: `rgba(37, 99, 235, ${0.08 + intensity * 0.78})`,
                              color: intensity > 0.5 ? '#FFFFFF' : 'inherit',
                            }}
                            title={`${row} / ${col}: ${formatNumber(val)} units`}
                          >
                            {formatNumber(val)}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-xs text-muted-foreground">No heatmap data available.</div>
          )}
        </ChartCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard title="Best-Selling Sizes" subtitle="Unit volume & return exposure by size" loading={isLoading}>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data?.sizes || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="size" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={44} />
              <Tooltip formatter={(val: number, name: string) => [name === 'Return %' ? formatPct(val) : formatNumber(val), name]} />
              <Bar dataKey="units" name="Net Units" fill="#2563EB" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Popular Colours" subtitle="Top T-shirt colours by net units sold" loading={isLoading}>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={(data?.colours || []).slice(0, 10)}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="colour" angle={-20} textAnchor="end" interval={0} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={44} />
              <Tooltip formatter={(val: number) => [formatNumber(val), 'Net Units']} />
              <Bar dataKey="units" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* Product Performance Table */}
      <Card className="overflow-hidden">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 px-5 py-4 border-b border-border">
          <div>
            <h3 className="text-sm font-semibold">Product-Level Performance ({formatNumber(data?.total || 0)} SKUs)</h3>
            <p className="text-xs text-muted-foreground">Click column headers to sort</p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
            <Input
              className="h-8 pl-8 text-xs"
              placeholder="Search SKU, brand, category..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
            />
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">SKU</th>
                <th className="px-3 py-2.5 font-medium">Product</th>
                <th className="px-3 py-2.5 font-medium">Brand</th>
                <th className="px-3 py-2.5 font-medium">Category</th>
                {[
                  { key: 'units', label: 'Units' },
                  { key: 'revenue', label: 'Revenue' },
                  { key: 'profit', label: 'Profit' },
                  { key: 'margin_pct', label: 'Margin' },
                  { key: 'avg_discount_pct', label: 'Disc %' },
                  { key: 'return_rate_pct', label: 'Return %' },
                  { key: 'avg_rating', label: 'Rating' },
                ].map((c) => (
                  <th key={c.key} className="px-3 py-2.5 font-medium text-right">
                    <button onClick={() => handleSort(c.key)} className="inline-flex items-center gap-1 hover:text-foreground">
                      {c.label} <ArrowUpDown className="h-3 w-3 opacity-60" />
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(data?.items || []).map((p: any) => (
                <tr key={p.product_id} className="hover:bg-accent/50">
                  <td className="px-4 py-2.5 font-mono text-[11px] text-muted-foreground">{p.product_id}</td>
                  <td className="px-3 py-2.5">
                    <div className="font-medium text-foreground max-w-[220px] truncate">{p.product_name}</div>
                    <div className="text-[10.5px] text-muted-foreground">Top: {p.top_size} · {p.top_colour}</div>
                  </td>
                  <td className="px-3 py-2.5">{p.brand_name}</td>
                  <td className="px-3 py-2.5 text-muted-foreground">{p.tshirt_category}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatNumber(p.units)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums font-medium">{formatINR(p.revenue)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums text-emerald-600 dark:text-emerald-400">{formatINR(p.profit)}</td>
                  <td className="px-3 py-2.5 text-right">
                    <Badge variant={p.margin_pct >= 40 ? 'emerald' : p.margin_pct < 25 ? 'rose' : 'slate'}>{formatPct(p.margin_pct)}</Badge>
                  </td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatPct(p.avg_discount_pct)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">
                    <span className={p.return_rate_pct > 15 ? 'text-rose-600 font-semibold' : ''}>{formatPct(p.return_rate_pct)}</span>
                  </td>
                  <td className="px-3 py-2.5 text-right tabular-nums">
                    {p.avg_rating ? (
                      <span className="inline-flex items-center gap-0.5"><Star className="h-3 w-3 fill-amber-400 text-amber-400" />{p.avg_rating.toFixed(1)}</span>
                    ) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between px-5 py-3 border-t border-border text-xs text-muted-foreground">
          <span>Page {data?.page || 1} of {data?.total_pages || 1}</span>
          <div className="flex items-center gap-1.5">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </Button>
            <Button variant="outline" size="sm" disabled={page >= (data?.total_pages || 1)} onClick={() => setPage((p) => p + 1)}>
              Next <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </Card>
    </div>
  )
}
