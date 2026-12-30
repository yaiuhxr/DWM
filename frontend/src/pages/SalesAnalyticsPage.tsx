import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { IndianRupee, Percent, ShoppingCart, Undo2, Wallet } from 'lucide-react'
import { apiFetch, ApiError } from '@/lib/api'
import { useFilters } from '@/context/FilterContext'
import { formatINR, formatINRAxis, formatINRCompact, formatNumber, formatPct } from '@/lib/format'
import type { FilterOptions } from '@/types'
import { KpiCard } from '@/components/shared/KpiCard'
import { ChartCard, ErrorState, FilterBar, NoDatasetState } from '@/components/shared/States'
import { Card } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

export function SalesAnalyticsPage() {
  const { queryParams } = useFilters()

  const { data: filterOpts } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['sales-analytics', queryParams],
    queryFn: () => apiFetch<any>('/analytics/sales', { params: queryParams }),
    retry: false,
  })

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Sales Analytics" subtitle="Deep-dive revenue, margin, discount, platform, and regional analysis" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  const s = data?.summary || {}

  return (
    <div className="space-y-5">
      <PageHeader title="Sales Analytics" subtitle="Gross-to-net revenue bridge, MoM growth, platform performance, discounts & returns" />
      <FilterBar options={filterOpts} />

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <KpiCard label="Gross Sales" value={s.gross_sales || 0} format="inr" subtitle="Excludes cancelled orders" icon={ShoppingCart} accent="slate" />
        <KpiCard label="Total Discounts" value={s.total_discount || 0} format="inr" subtitle={`${formatPct(s.avg_discount_pct || 0)} avg discount`} icon={Percent} accent="amber" />
        <KpiCard label="Net Revenue" value={s.net_revenue || 0} format="inr" subtitle={formatINR(s.net_revenue || 0)} icon={IndianRupee} accent="blue" />
        <KpiCard label="Total Profit" value={s.total_profit || 0} format="inr" subtitle={`${formatPct(s.profit_margin_pct || 0)} margin`} icon={Wallet} accent="emerald" />
        <KpiCard label="Returned Units" value={s.total_returned_units || 0} format="number" subtitle={`${formatNumber(s.total_orders || 0)} orders`} icon={Undo2} accent="rose" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard title="Monthly Revenue, Cost & Profit" subtitle="Stacked economics across selected window" loading={isLoading}>
          <ResponsiveContainer width="100%" height={290}>
            <ComposedChart data={data?.monthly || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="period" tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={64} />
              <Tooltip formatter={(val: number, name: string) => [formatINR(val), name]} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="cost" name="COGS" fill="#94A3B8" stackId="a" />
              <Bar dataKey="profit" name="Profit" fill="#059669" stackId="a" radius={[4, 4, 0, 0]} />
              <Line type="monotone" dataKey="revenue" name="Net Revenue" stroke="#2563EB" strokeWidth={2.2} dot={{ r: 3 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Month-over-Month Revenue Growth (%)" subtitle="Emerald indicates expansion; rose indicates contraction" loading={isLoading}>
          <ResponsiveContainer width="100%" height={290}>
            <BarChart data={data?.monthly || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="period" tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={48} />
              <Tooltip formatter={(val: number) => [formatPct(val, 2, true), 'MoM Growth']} />
              <Bar dataKey="mom_growth_pct" radius={[4, 4, 0, 0]}>
                {(data?.monthly || []).map((m: any) => (
                  <Cell key={m.period} fill={m.mom_growth_pct >= 0 ? '#059669' : '#DC2626'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <ChartCard title="Discount Band vs Margin" subtitle="How discounting affects profitability" loading={isLoading}>
          <ResponsiveContainer width="100%" height={255}>
            <ComposedChart data={data?.discount_impact || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="band" tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis yAxisId="l" tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={58} />
              <YAxis yAxisId="r" orientation="right" tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={40} />
              <Tooltip formatter={(val: number, name: string) => [name === 'Margin %' ? formatPct(val) : formatINR(val), name]} />
              <Bar yAxisId="l" dataKey="revenue" name="Revenue" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Line yAxisId="r" type="monotone" dataKey="margin_pct" name="Margin %" stroke="#D97706" strokeWidth={2.2} dot={{ r: 3.5 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Revenue by E-Commerce Platform" subtitle="Channel mix & return exposure" loading={isLoading}>
          <ResponsiveContainer width="100%" height={255}>
            <BarChart data={data?.by_platform || []} layout="vertical" margin={{ left: 10, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" horizontal={false} />
              <XAxis type="number" tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="platform" width={104} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <Tooltip formatter={(val: number) => [formatINR(val), 'Net Revenue']} />
              <Bar dataKey="revenue" fill="#059669" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Day-of-Week Sales Pattern" subtitle="Order volume across weekdays vs weekends" loading={isLoading}>
          <ResponsiveContainer width="100%" height={255}>
            <BarChart data={data?.weekday_pattern || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="day" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={56} />
              <Tooltip formatter={(val: number) => [formatINR(val), 'Net Revenue']} />
              <Bar dataKey="revenue" fill="#2563EB" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* Top Cities + Order Status */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2 overflow-hidden">
          <div className="px-5 py-3.5 border-b border-border">
            <h3 className="text-sm font-semibold">Top Performing Cities</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                  <th className="px-5 py-2.5 font-medium">City</th>
                  <th className="px-4 py-2.5 font-medium">State</th>
                  <th className="px-4 py-2.5 font-medium text-right">Customers</th>
                  <th className="px-4 py-2.5 font-medium text-right">Orders</th>
                  <th className="px-4 py-2.5 font-medium text-right">Revenue</th>
                  <th className="px-5 py-2.5 font-medium text-right">Profit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(data?.by_city || []).slice(0, 10).map((c: any) => (
                  <tr key={`${c.city}-${c.state}`} className="hover:bg-accent/50">
                    <td className="px-5 py-2 font-medium text-foreground">{c.city}</td>
                    <td className="px-4 py-2 text-muted-foreground">{c.state}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatNumber(c.customers)}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatNumber(c.orders)}</td>
                    <td className="px-4 py-2 text-right font-medium tabular-nums">{formatINR(c.revenue)}</td>
                    <td className="px-5 py-2 text-right text-emerald-600 dark:text-emerald-400 tabular-nums">{formatINR(c.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="overflow-hidden">
          <div className="px-5 py-3.5 border-b border-border">
            <h3 className="text-sm font-semibold">Order Status Breakdown</h3>
          </div>
          <div className="p-4 space-y-3">
            {(data?.by_status || []).map((st: any) => (
              <div key={st.status} className="flex items-center justify-between text-xs border-b border-border/60 pb-2.5 last:border-0 last:pb-0">
                <div>
                  <div className="font-medium text-foreground">{st.status}</div>
                  <div className="text-[11px] text-muted-foreground">{formatNumber(st.line_items)} line items</div>
                </div>
                <div className="text-right tabular-nums">
                  <div className="font-semibold text-foreground">{formatNumber(st.orders)} orders</div>
                  <div className="text-[11px] text-muted-foreground">{formatINRCompact(st.revenue)}</div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
