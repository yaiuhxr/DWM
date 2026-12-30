import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiFetch, ApiError } from '@/lib/api'
import { useFilters } from '@/context/FilterContext'
import { formatINR, formatINRAxis, formatINRCompact, formatNumber, formatPct } from '@/lib/format'
import type { FilterOptions } from '@/types'
import { ChartCard, ErrorState, FilterBar, NoDatasetState } from '@/components/shared/States'
import { Badge, Card } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

const BRAND_PALETTE = ['#2563EB', '#059669', '#D97706', '#7C3AED', '#DC2626', '#0891B2', '#0F172A', '#EC4899', '#14B8A6', '#64748B']

export function BrandAnalyticsPage() {
  const { queryParams } = useFilters()
  const [selectedBrands, setSelectedBrands] = useState<string[]>([])

  const { data: filterOpts } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['brand-analytics', queryParams],
    queryFn: () => apiFetch<any>('/analytics/brands', { params: queryParams }),
    retry: false,
  })

  const brands: any[] = data?.brands || []

  useEffect(() => {
    if (brands.length > 0 && selectedBrands.length === 0) {
      setSelectedBrands(brands.slice(0, 4).map((b) => b.brand_name))
    }
  }, [brands, selectedBrands.length])

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Brand Analytics" subtitle="Compare revenue, profitability, loyalty, and growth across brands" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  const toggleBrand = (name: string) => {
    setSelectedBrands((prev) =>
      prev.includes(name) ? (prev.length > 1 ? prev.filter((x) => x !== name) : prev) : [...prev, name],
    )
  }

  const comparedBrands = brands.filter((b) => selectedBrands.includes(b.brand_name))

  return (
    <div className="space-y-5">
      <PageHeader title="Brand Analytics" subtitle="Side-by-side comparison of brand market share, margins, ASP, customer loyalty, and return rate" />
      <FilterBar options={filterOpts} />

      {/* Side-by-side brand selector */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
          <div>
            <h3 className="text-xs font-semibold text-foreground">Select Brands to Compare Side by Side</h3>
            <p className="text-[11px] text-muted-foreground">Toggle brands to update comparison trendlines and metrics below</p>
          </div>
          <div className="flex gap-1.5 text-[11px]">
            <button onClick={() => setSelectedBrands(brands.map((b) => b.brand_name))} className="text-primary hover:underline font-medium">
              Select All
            </button>
            <span className="text-muted-foreground">·</span>
            <button onClick={() => setSelectedBrands(brands.slice(0, 3).map((b) => b.brand_name))} className="text-muted-foreground hover:text-foreground">
              Top 3
            </button>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {brands.map((b, i) => {
            const active = selectedBrands.includes(b.brand_name)
            return (
              <button
                key={b.brand_name}
                onClick={() => toggleBrand(b.brand_name)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-all ${
                  active
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-border bg-background text-muted-foreground hover:bg-accent'
                }`}
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: BRAND_PALETTE[i % BRAND_PALETTE.length] }} />
                {b.brand_name}
              </button>
            )
          })}
        </div>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <ChartCard className="xl:col-span-2" title="Selected Brand Revenue & Profit" subtitle="Direct side-by-side comparison (INR)" loading={isLoading}>
          <ResponsiveContainer width="100%" height={285}>
            <BarChart data={comparedBrands}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="brand_name" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={60} />
              <Tooltip formatter={(val: number, name: string) => [formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="revenue" name="Revenue" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Bar dataKey="profit" name="Profit" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Dataset Market Share" subtitle="Percentage of total net revenue" loading={isLoading}>
          <ResponsiveContainer width="100%" height={285}>
            <PieChart>
              <Pie data={brands} dataKey="revenue" nameKey="brand_name" innerRadius={50} outerRadius={86} paddingAngle={1.5} isAnimationActive={false}>
                {brands.map((b, i) => (
                  <Cell key={b.brand_name} fill={BRAND_PALETTE[i % BRAND_PALETTE.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(val: number, _n, p: any) => [`${formatINR(val)} (${p.payload.market_share_pct}%)`, p.payload.brand_name]} />
              <Legend wrapperStyle={{ fontSize: 10.5 }} />
            </PieChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <ChartCard title="Monthly Brand Revenue Trajectory" subtitle="Tracks seasonality and growth momentum for selected brands" loading={isLoading}>
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={data?.monthly_by_brand || []}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
            <XAxis dataKey="period" tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
            <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={58} />
            <Tooltip formatter={(val: number, name: string) => [formatINR(val), name]} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {comparedBrands.map((b, idx) => (
              <Line
                key={b.brand_name}
                type="monotone"
                dataKey={b.brand_name}
                stroke={BRAND_PALETTE[idx % BRAND_PALETTE.length]}
                strokeWidth={2}
                dot={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* Comparative Brand Table */}
      <Card className="overflow-hidden">
        <div className="px-5 py-3.5 border-b border-border">
          <h3 className="text-sm font-semibold">Comparative Brand Performance Matrix</h3>
          <p className="text-xs text-muted-foreground">Dataset-scoped share, loyalty (% repeat buyers), return rate, ASP, and growth</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">Brand</th>
                <th className="px-3 py-2.5 font-medium text-right">Revenue</th>
                <th className="px-3 py-2.5 font-medium text-right">Profit</th>
                <th className="px-3 py-2.5 font-medium text-right">Margin</th>
                <th className="px-3 py-2.5 font-medium text-right">Share</th>
                <th className="px-3 py-2.5 font-medium text-right">Units</th>
                <th className="px-3 py-2.5 font-medium text-right">ASP</th>
                <th className="px-3 py-2.5 font-medium text-right">Loyalty</th>
                <th className="px-3 py-2.5 font-medium text-right">Return %</th>
                <th className="px-3 py-2.5 font-medium text-right">Growth</th>
                <th className="px-4 py-2.5 font-medium">Top Pref</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {brands.map((b) => (
                <tr key={b.brand_name} className="hover:bg-accent/50 transition-colors">
                  <td className="px-4 py-2.5 font-semibold text-foreground">{b.brand_name}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums font-medium">{formatINR(b.revenue)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums text-emerald-600 dark:text-emerald-400">{formatINR(b.profit)}</td>
                  <td className="px-3 py-2.5 text-right">
                    <Badge variant={b.margin_pct >= 40 ? 'emerald' : b.margin_pct < 30 ? 'rose' : 'slate'}>
                      {formatPct(b.margin_pct)}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatPct(b.market_share_pct)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatNumber(b.units_sold)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(b.asp)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">{formatPct(b.loyalty_rate_pct)}</td>
                  <td className="px-3 py-2.5 text-right tabular-nums">
                    <span className={b.return_rate_pct > 10 ? 'text-rose-600 font-medium' : ''}>{formatPct(b.return_rate_pct)}</span>
                  </td>
                  <td className="px-3 py-2.5 text-right tabular-nums">
                    <span className={b.growth_pct >= 0 ? 'text-emerald-600 font-medium' : 'text-rose-600 font-medium'}>
                      {formatPct(b.growth_pct, 1, true)}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-[11px] text-muted-foreground">
                    {b.top_category} · {b.top_size} · {b.top_colour}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
