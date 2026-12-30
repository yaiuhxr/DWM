import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Award,
  IndianRupee,
  Package,
  RefreshCcw,
  RotateCcw,
  ShoppingBag,
  Sparkles,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react'
import { apiFetch, ApiError } from '@/lib/api'
import { useFilters } from '@/context/FilterContext'
import { formatINR, formatINRAxis, formatINRCompact, formatNumber, formatPct } from '@/lib/format'
import type { FilterOptions, OverviewResponse } from '@/types'
import { KpiCard } from '@/components/shared/KpiCard'
import { ChartCard, ErrorState, FilterBar, NoDatasetState } from '@/components/shared/States'
import { Button, Card, Skeleton } from '@/components/ui/primitives'

const CHART_COLORS = ['#2563EB', '#059669', '#0891B2', '#4F46E5', '#D97706', '#7C3AED', '#DC2626', '#0D9488']

export function OverviewPage() {
  const navigate = useNavigate()
  const { queryParams, setFilter } = useFilters()
  const [granularity, setGranularity] = useState<'daily' | 'monthly' | 'yearly'>('monthly')

  const { data: filterOpts } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['overview', queryParams],
    queryFn: () => apiFetch<OverviewResponse>('/analytics/overview', { params: queryParams }),
    retry: false,
  })

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Executive Overview" subtitle="Real-time T-shirt commerce KPIs and customer intelligence" />
        <NoDatasetState />
      </div>
    )
  }

  if (error) {
    return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />
  }

  const k = data?.kpis
  const trendData = data?.trends?.[granularity] || []

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <PageHeader
          title="Executive Overview"
          subtitle="Dynamic sales, profitability, brand share, and K-Means customer segmentation metrics (INR)"
        />
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => navigate('/segmentation')}>
            <Sparkles className="h-3.5 w-3.5 text-primary" /> AI Segmentation
          </Button>
          <Button size="sm" onClick={() => navigate('/reports')}>
            Generate PDF Report
          </Button>
        </div>
      </div>

      <FilterBar options={filterOpts} />

      {/* 10 Executive KPI Cards */}
      {isLoading || !k ? (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
          {Array.from({ length: 10 }).map((_, i) => (
            <Skeleton key={i} className="h-[108px] w-full rounded-lg" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
          <KpiCard label="Total Revenue" value={k.total_revenue} format="inr" subtitle={formatINR(k.total_revenue)} icon={IndianRupee} accent="blue" delay={0} />
          <KpiCard label="Total Profit" value={k.total_profit} format="inr" subtitle={`${formatPct(k.profit_margin_pct)} net margin`} icon={Wallet} accent="emerald" delay={0.03} />
          <KpiCard label="Total Customers" value={k.total_customers} format="number" subtitle="Unique active buyers" icon={Users} accent="blue" delay={0.06} />
          <KpiCard label="Total Orders" value={k.total_orders} format="number" subtitle={`${formatNumber(k.completed_orders)} completed`} icon={ShoppingBag} accent="slate" delay={0.09} />
          <KpiCard label="Avg Order Value" value={k.average_order_value} format="inr" subtitle={formatINR(k.average_order_value)} icon={TrendingUp} accent="emerald" delay={0.12} />
          <KpiCard label="Products Sold" value={k.total_products_sold} format="number" subtitle="Net units retained" icon={Package} accent="blue" delay={0.15} />
          <KpiCard label="Repeat Purchase Rate" value={k.repeat_purchase_rate_pct} format="pct" subtitle="≥2 completed orders" icon={RefreshCcw} accent="emerald" delay={0.18} />
          <KpiCard label="Return Rate" value={k.return_rate_pct} format="pct" subtitle="Returned / ordered qty" icon={RotateCcw} accent={k.return_rate_pct > 10 ? 'rose' : 'amber'} delay={0.21} />
          <KpiCard label="Best Brand" displayValue={k.best_performing_brand} subtitle={`${formatINRCompact(k.best_brand_revenue)} net rev`} icon={Award} accent="blue" delay={0.24} />
          <KpiCard label="Revenue Growth" displayValue={formatPct(k.revenue_growth_pct, 1, true)} delta={k.revenue_growth_pct} subtitle={k.revenue_growth_label} icon={TrendingUp} accent={k.revenue_growth_pct >= 0 ? 'emerald' : 'rose'} delay={0.27} />
        </div>
      )}

      {/* Row 1: Revenue vs Profit Trend + Customer Segment Distribution */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <ChartCard
          className="xl:col-span-2"
          title="Revenue vs Profit Trend"
          subtitle="Interactive time-series calculated from net completed orders"
          loading={isLoading}
          actions={
            <div className="inline-flex rounded-md border border-border bg-muted p-0.5 text-[11px] font-medium">
              {(['daily', 'monthly', 'yearly'] as const).map((g) => (
                <button
                  key={g}
                  onClick={() => setGranularity(g)}
                  className={`rounded px-2 py-0.5 capitalize transition-colors ${granularity === g ? 'bg-card text-foreground shadow-subtle' : 'text-muted-foreground hover:text-foreground'}`}
                >
                  {g}
                </button>
              ))}
            </div>
          }
        >
          <ResponsiveContainer width="100%" height={290}>
            <AreaChart data={trendData} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
              <defs>
                <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#2563EB" stopOpacity={0.18} />
                  <stop offset="95%" stopColor="#2563EB" stopOpacity={0.01} />
                </linearGradient>
                <linearGradient id="profGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#059669" stopOpacity={0.16} />
                  <stop offset="95%" stopColor="#059669" stopOpacity={0.01} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="period" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={62} />
              <Tooltip formatter={(val: number, name: string) => [formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Area type="monotone" dataKey="revenue" name="Net Revenue" stroke="#2563EB" strokeWidth={2} fill="url(#revGrad)" />
              <Area type="monotone" dataKey="profit" name="Net Profit" stroke="#059669" strokeWidth={2} fill="url(#profGrad)" />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Customer Segmentation"
          subtitle={data?.has_ml_model ? 'K-Means RFM clusters (click to filter)' : 'Train K-Means to view segments'}
          loading={isLoading}
        >
          {data?.segment_distribution && data.segment_distribution.length > 0 ? (
            <div className="flex flex-col h-full justify-between">
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie
                    data={data.segment_distribution}
                    dataKey="customers"
                    nameKey="segment_name"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={2}
                    isAnimationActive={false}
                    onClick={(entry) => setFilter('segment', entry.segment_name)}
                    className="cursor-pointer outline-none"
                  >
                    {data.segment_distribution.map((s) => (
                      <Cell key={s.segment_name} fill={s.color} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v: number, _n, p: any) => [`${formatNumber(v)} customers (${p.payload.customer_share_pct}%)`, p.payload.segment_name]} />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-1.5 mt-2">
                {data.segment_distribution.map((s) => (
                  <button
                    key={s.segment_name}
                    onClick={() => setFilter('segment', s.segment_name)}
                    className="flex w-full items-center justify-between text-xs rounded px-1.5 py-0.5 hover:bg-accent transition-colors"
                  >
                    <span className="flex items-center gap-2 truncate">
                      <span className="h-2 w-2 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
                      <span className="truncate text-foreground">{s.segment_name}</span>
                    </span>
                    <span className="font-medium text-muted-foreground tabular-nums ml-2">{s.revenue_share_pct}% rev</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex h-[260px] flex-col items-center justify-center text-center">
              <Sparkles className="h-7 w-7 text-muted-foreground mb-2" />
              <p className="text-xs text-muted-foreground">No trained K-Means model yet.</p>
              <Button size="sm" variant="outline" className="mt-3" onClick={() => navigate('/segmentation')}>
                Train Model
              </Button>
            </div>
          )}
        </ChartCard>
      </div>

      {/* Row 2: Brand-wise Revenue Comparison + Category Performance */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard title="Brand-Wise Revenue & Profit" subtitle="Click any brand bar to drill down into Brand Analytics" loading={isLoading}>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={data?.brand_comparison || []} margin={{ top: 8, right: 8, left: 4, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="brand_name" angle={-22} textAnchor="end" interval={0} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={60} />
              <Tooltip formatter={(val: number, name: string) => [formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 10 }} />
              <Bar
                dataKey="revenue"
                name="Revenue"
                fill="#2563EB"
                radius={[4, 4, 0, 0]}
                className="cursor-pointer"
                onClick={(entry: any) => {
                  setFilter('brand', entry.brand_name)
                  navigate('/brands')
                }}
              />
              <Bar dataKey="profit" name="Profit" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Category-Wise Performance" subtitle="Revenue vs profit margin % across T-shirt styles" loading={isLoading}>
          <ResponsiveContainer width="100%" height={280}>
            <ComposedChart data={data?.category_performance || []} margin={{ top: 8, right: 12, left: 4, bottom: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis yAxisId="left" tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={60} />
              <YAxis yAxisId="right" orientation="right" tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={44} />
              <Tooltip formatter={(val: number, name: string) => [name === 'Margin %' ? formatPct(val) : formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar yAxisId="left" dataKey="revenue" name="Revenue" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Line yAxisId="right" type="monotone" dataKey="margin_pct" name="Margin %" stroke="#059669" strokeWidth={2.2} dot={{ r: 3.5 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* Row 3: Geographic Sales + Payment Methods + Monthly Customer Acquisition */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <ChartCard title="Sales by Geographic Region" subtitle="Top Indian states by net revenue" loading={isLoading}>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={(data?.geo_sales || []).slice(0, 8)} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" horizontal={false} />
              <XAxis type="number" tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="state" width={92} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <Tooltip formatter={(val: number) => [formatINR(val), 'Net Revenue']} />
              <Bar
                dataKey="revenue"
                fill="#0F172A"
                className="cursor-pointer dark:fill-blue-500"
                radius={[0, 4, 4, 0]}
                onClick={(e: any) => setFilter('state', e.state)}
              />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Payment Method Distribution" subtitle="Share of net revenue by payment rail" loading={isLoading}>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie
                data={data?.payment_distribution || []}
                dataKey="revenue"
                nameKey="payment_method"
                innerRadius={48}
                outerRadius={78}
                paddingAngle={2}
                isAnimationActive={false}
              >
                {(data?.payment_distribution || []).map((p, i) => (
                  <Cell key={p.payment_method} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(val: number, _n, p: any) => [`${formatINR(val)} (${p.payload.share_pct}%)`, p.payload.payment_method]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
            </PieChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Monthly Customer Acquisition" subtitle="First-time buyers & cumulative customer base" loading={isLoading}>
          <ResponsiveContainer width="100%" height={260}>
            <ComposedChart data={data?.customer_acquisition || []} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="period" tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis yAxisId="l" tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={34} />
              <YAxis yAxisId="r" orientation="right" tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={40} />
              <Tooltip />
              <Bar yAxisId="l" dataKey="new_customers" name="New Customers" fill="#2563EB" radius={[3, 3, 0, 0]} />
              <Line yAxisId="r" type="monotone" dataKey="cumulative" name="Cumulative" stroke="#059669" strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* Row 4: Top-Selling Products Table */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-border">
          <div>
            <h3 className="text-sm font-semibold text-foreground">Top-Selling Products</h3>
            <p className="text-xs text-muted-foreground">Ranked by realized net revenue (INR)</p>
          </div>
          <Button variant="ghost" size="sm" onClick={() => navigate('/products')}>
            View All Products →
          </Button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-5 py-2.5 font-medium">SKU</th>
                <th className="px-4 py-2.5 font-medium">Product Name</th>
                <th className="px-4 py-2.5 font-medium">Brand</th>
                <th className="px-4 py-2.5 font-medium">Category</th>
                <th className="px-4 py-2.5 font-medium text-right">Net Units</th>
                <th className="px-4 py-2.5 font-medium text-right">Revenue</th>
                <th className="px-5 py-2.5 font-medium text-right">Profit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(data?.top_products || []).map((p) => (
                <tr key={p.product_id} className="hover:bg-accent/50 transition-colors">
                  <td className="px-5 py-2.5 font-mono text-[11px] text-muted-foreground">{p.product_id}</td>
                  <td className="px-4 py-2.5 font-medium text-foreground">{p.product_name}</td>
                  <td className="px-4 py-2.5">{p.brand_name}</td>
                  <td className="px-4 py-2.5 text-muted-foreground">{p.tshirt_category}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{formatNumber(p.units)}</td>
                  <td className="px-4 py-2.5 text-right font-medium tabular-nums">{formatINR(p.revenue)}</td>
                  <td className="px-5 py-2.5 text-right font-medium text-emerald-600 dark:text-emerald-400 tabular-nums">{formatINR(p.profit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

export function PageHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight text-foreground">{title}</h1>
      <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>
    </div>
  )
}
