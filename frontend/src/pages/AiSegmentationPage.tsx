import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Activity, Clock, Cpu, Layers, Loader2, Play, Sigma, Sparkles } from 'lucide-react'
import { apiFetch, ApiError } from '@/lib/api'
import { formatINR, formatINRAxis, formatINRCompact, formatNumber, formatPct } from '@/lib/format'
import type { BackgroundJob, MLModelData, ScatterPoint } from '@/types'
import { KpiCard } from '@/components/shared/KpiCard'
import { ChartCard, EmptyState, ErrorState, NoDatasetState } from '@/components/shared/States'
import { PlotlyChart } from '@/components/charts/PlotlyChart'
import { Badge, Button, Card, Input, Label, Progress, SelectNative } from '@/components/ui/primitives'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/overlays'
import { PageHeader } from './OverviewPage'

export function AiSegmentationPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()

  const [kMode, setKMode] = useState<'auto' | 'manual'>('auto')
  const [requestedK, setRequestedK] = useState(5)
  const [maxK, setMaxK] = useState(8)
  const [outlierMethod, setOutlierMethod] = useState('winsorize_iqr')
  const [randomState, setRandomState] = useState(42)
  const [nInit, setNInit] = useState(20)
  const [scatterAxes, setScatterAxes] = useState<'rm' | 'rf' | 'fm' | 'pca'>('rm')
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [trainingSubmitting, setTrainingSubmitting] = useState(false)

  const { data: activeResp, isLoading, error, refetch } = useQuery({
    queryKey: ['ml-active'],
    queryFn: () => apiFetch<{ has_model: boolean; dataset_id: string; model: MLModelData | null }>('/ml/active'),
    retry: false,
  })

  const { data: modelsList } = useQuery({
    queryKey: ['ml-models'],
    queryFn: () => apiFetch<{ models: MLModelData[] }>('/ml/models'),
    retry: false,
  })

  const model = activeResp?.model || null

  const { data: scatter } = useQuery({
    queryKey: ['ml-scatter', model?.id],
    queryFn: () =>
      apiFetch<{ has_model: boolean; points: ScatterPoint[]; centroids: any[]; cluster_profiles: any[] }>('/ml/scatter', {
        params: { model_id: model?.id, limit: 2500 },
      }),
    enabled: !!model?.id,
  })

  const { data: explain } = useQuery({
    queryKey: ['ml-explain'],
    queryFn: () => apiFetch<any>('/ml/explain'),
    staleTime: Infinity,
  })

  // Poll training job if active
  const { data: jobStatus } = useQuery({
    queryKey: ['job-poll', activeJobId],
    queryFn: () => apiFetch<BackgroundJob>(`/jobs/${activeJobId}`),
    enabled: !!activeJobId,
    refetchInterval: 1500,
  })

  useEffect(() => {
    if (!jobStatus) return
    if (jobStatus.status === 'completed') {
      toast.success(jobStatus.stage_message || 'K-Means model trained successfully!')
      setActiveJobId(null)
      qc.invalidateQueries({ queryKey: ['ml-active'] })
      qc.invalidateQueries({ queryKey: ['ml-models'] })
      qc.invalidateQueries({ queryKey: ['ml-scatter'] })
      qc.invalidateQueries({ queryKey: ['overview'] })
      qc.invalidateQueries({ queryKey: ['filters'] })
      qc.invalidateQueries({ queryKey: ['insights'] })
      qc.invalidateQueries({ queryKey: ['customers'] })
    } else if (jobStatus.status === 'failed') {
      toast.error(jobStatus.error_message || 'Model training failed.')
      setActiveJobId(null)
    }
  }, [jobStatus, qc])

  const handleTrain = async () => {
    setTrainingSubmitting(true)
    try {
      const resp = await apiFetch<{ job_id: string }>('/ml/train', {
        method: 'POST',
        body: JSON.stringify({
          k_mode: kMode,
          requested_k: kMode === 'manual' ? requestedK : null,
          max_k: maxK,
          outlier_method: outlierMethod,
          random_state: randomState,
          n_init: nInit,
        }),
      })
      setActiveJobId(resp.job_id)
      toast.info('K-Means training started in background...')
    } catch (err: any) {
      toast.error(err?.message || 'Could not start K-Means training.')
    } finally {
      setTrainingSubmitting(false)
    }
  }

  const handleActivateVersion = async (modelId: string) => {
    try {
      await apiFetch(`/ml/models/${modelId}/activate`, { method: 'POST' })
      toast.success('Switched active model version.')
      qc.invalidateQueries({ queryKey: ['ml-active'] })
      qc.invalidateQueries({ queryKey: ['ml-models'] })
      qc.invalidateQueries({ queryKey: ['ml-scatter'] })
      qc.invalidateQueries({ queryKey: ['overview'] })
      qc.invalidateQueries({ queryKey: ['customers'] })
    } catch (err: any) {
      toast.error(err?.message || 'Failed to activate version.')
    }
  }

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="AI Customer Segmentation (K-Means)" subtitle="RFM clustering, Elbow & Silhouette evaluation, 2D/3D visualizations" />
        <NoDatasetState />
      </div>
    )
  }
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />

  // Build Plotly 2D scatter traces
  const points = scatter?.points || []
  const bySeg: Record<string, ScatterPoint[]> = {}
  points.forEach((p) => {
    if (!bySeg[p.segment_name]) bySeg[p.segment_name] = []
    bySeg[p.segment_name].push(p)
  })

  const axisMeta = {
    rm: { xKey: 'recency_days', yKey: 'monetary', xTitle: 'Recency (Days Since Last Order)', yTitle: 'Monetary Spend (₹)', cx: 'recency_days', cy: 'monetary' },
    rf: { xKey: 'recency_days', yKey: 'frequency', xTitle: 'Recency (Days Since Last Order)', yTitle: 'Order Frequency', cx: 'recency_days', cy: 'frequency' },
    fm: { xKey: 'frequency', yKey: 'monetary', xTitle: 'Order Frequency', yTitle: 'Monetary Spend (₹)', cx: 'frequency', cy: 'monetary' },
    pca: { xKey: 'pca_x', yKey: 'pca_y', xTitle: 'Principal Component 1 (RFM)', yTitle: 'Principal Component 2 (RFM)', cx: null, cy: null },
  }[scatterAxes]

  const scatter2dData: Record<string, unknown>[] = Object.entries(bySeg).map(([segName, pts]) => ({
    type: 'scattergl',
    mode: 'markers',
    name: segName,
    x: pts.map((p) => (p as any)[axisMeta.xKey]),
    y: pts.map((p) => (p as any)[axisMeta.yKey]),
    text: pts.map((p) => `${p.customer_id}<br>${p.segment_name}<br>R:${p.recency_days}d · F:${p.frequency} · M:${formatINR(p.monetary)}<br>${p.preferred_brand} (${p.state})`),
    hoverinfo: 'text',
    marker: { size: 5.5, opacity: 0.72, color: pts[0]?.color || '#2563EB' },
  }))

  if (axisMeta.cx && axisMeta.cy && model?.centroids?.length) {
    scatter2dData.push({
      type: 'scatter',
      mode: 'markers',
      name: 'Centroids',
      x: model.centroids.map((c) => (c as any)[axisMeta.cx!]),
      y: model.centroids.map((c) => (c as any)[axisMeta.cy!]),
      text: model.centroids.map((c) => `Centroid C${c.cluster_id}: ${c.segment_name}<br>R:${c.recency_days.toFixed(1)}d · F:${c.frequency.toFixed(2)} · M:${formatINR(c.monetary)}`),
      hoverinfo: 'text',
      marker: { size: 13, color: '#0F172A', symbol: 'diamond', line: { color: '#FFFFFF', width: 2 } },
    })
  }

  const scatter3dData: Record<string, unknown>[] = Object.entries(bySeg).map(([segName, pts]) => ({
    type: 'scatter3d',
    mode: 'markers',
    name: segName,
    x: pts.map((p) => p.recency_days),
    y: pts.map((p) => p.frequency),
    z: pts.map((p) => p.monetary),
    text: pts.map((p) => `${p.customer_id}<br>${p.segment_name}<br>R:${p.recency_days}d · F:${p.frequency} · M:${formatINR(p.monetary)}`),
    hoverinfo: 'text',
    marker: { size: 3.2, opacity: 0.75, color: pts[0]?.color || '#2563EB' },
  }))

  if (model?.centroids?.length) {
    scatter3dData.push({
      type: 'scatter3d',
      mode: 'markers',
      name: 'Centroids',
      x: model.centroids.map((c) => c.recency_days),
      y: model.centroids.map((c) => c.frequency),
      z: model.centroids.map((c) => c.monetary),
      text: model.centroids.map((c) => `Centroid C${c.cluster_id}: ${c.segment_name}`),
      hoverinfo: 'text',
      marker: { size: 8, color: '#0F172A', symbol: 'diamond' },
    })
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <PageHeader
          title="AI Customer Segmentation (K-Means)"
          subtitle="Unsupervised RFM clustering using Scikit-learn K-Means with StandardScaler, Elbow Method & Silhouette validation"
        />
        {model && (
          <Badge variant="emerald" className="self-start sm:self-auto px-2.5 py-1 text-xs">
            Model v{model.version} · K={model.selected_k} · Silhouette {model.silhouette_score.toFixed(3)}
          </Badge>
        )}
      </div>

      {/* Training Controls */}
      <Card className="p-4 sm:p-5">
        <div className="flex flex-col lg:flex-row lg:items-end gap-4">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 flex-1">
            <div>
              <Label>Cluster Mode</Label>
              <SelectNative className="mt-1.5 w-full h-9 text-xs" value={kMode} onChange={(e) => setKMode(e.target.value as 'auto' | 'manual')}>
                <option value="auto">Auto Optimal K</option>
                <option value="manual">Manual K</option>
              </SelectNative>
            </div>
            {kMode === 'manual' ? (
              <div>
                <Label>Clusters (K)</Label>
                <Input type="number" min={2} max={12} className="mt-1.5 h-9 text-xs" value={requestedK} onChange={(e) => setRequestedK(Number(e.target.value) || 4)} />
              </div>
            ) : (
              <div>
                <Label>Max K Search</Label>
                <Input type="number" min={3} max={10} className="mt-1.5 h-9 text-xs" value={maxK} onChange={(e) => setMaxK(Number(e.target.value) || 8)} />
              </div>
            )}
            <div>
              <Label>Outlier Handling</Label>
              <SelectNative className="mt-1.5 w-full h-9 text-xs" value={outlierMethod} onChange={(e) => setOutlierMethod(e.target.value)}>
                <option value="winsorize_iqr">IQR Winsorize</option>
                <option value="log1p_iqr">Log1p + IQR</option>
                <option value="clip_p99">Percentile 1–99%</option>
                <option value="none">None</option>
              </SelectNative>
            </div>
            <div>
              <Label>n_init Restarts</Label>
              <Input type="number" min={5} max={50} className="mt-1.5 h-9 text-xs" value={nInit} onChange={(e) => setNInit(Number(e.target.value) || 20)} />
            </div>
            <div>
              <Label>Random Seed</Label>
              <Input type="number" min={0} max={99999} className="mt-1.5 h-9 text-xs" value={randomState} onChange={(e) => setRandomState(Number(e.target.value) || 42)} />
            </div>
          </div>

          <Button onClick={handleTrain} disabled={trainingSubmitting || !!activeJobId} className="shrink-0">
            {trainingSubmitting || activeJobId ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {activeJobId ? 'Training K-Means...' : 'Train K-Means Model'}
          </Button>
        </div>

        {activeJobId && jobStatus && (
          <div className="mt-4 rounded-md border border-blue-200 bg-blue-50/70 p-3 dark:border-blue-900/50 dark:bg-blue-950/30">
            <div className="flex justify-between text-xs font-medium text-blue-900 dark:text-blue-200 mb-1.5">
              <span>{jobStatus.stage_message || 'Executing ML pipeline...'}</span>
              <span className="tabular-nums">{jobStatus.progress}%</span>
            </div>
            <Progress value={jobStatus.progress} />
          </div>
        )}
      </Card>

      {!model && !isLoading ? (
        <EmptyState
          icon={Sparkles}
          title="No K-Means Model Trained Yet"
          description="Click 'Train K-Means Model' above to run RFM feature engineering, StandardScaler normalization, Elbow & Silhouette evaluation, and segment assignment on your active dataset."
          actionLabel="Train K-Means Now"
          onAction={handleTrain}
        />
      ) : model && (
        <>
          {/* Model Evaluation KPI Strip */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            <KpiCard label="Selected Clusters (K)" displayValue={`${model.selected_k} (rec ${model.recommended_k})`} subtitle={`Mode: ${model.k_mode} · ${model.outlier_method}`} icon={Layers} accent="blue" />
            <KpiCard label="Silhouette Score" displayValue={model.silhouette_score.toFixed(4)} subtitle="Range [-1, 1] · Higher is better" icon={Activity} accent="emerald" />
            <KpiCard label="WCSS Inertia" displayValue={model.inertia.toLocaleString('en-IN', { maximumFractionDigits: 1 })} subtitle={`Converged in ${model.iterations_run} iters`} icon={Cpu} accent="slate" />
            <KpiCard label="Segmented Customers" value={model.customer_count} format="number" subtitle={`Ref date: ${model.reference_date || 'N/A'}`} icon={Sparkles} accent="blue" />
            <KpiCard label="Training Time" displayValue={`${model.training_time_ms.toFixed(0)} ms`} subtitle={`DB: ${model.davies_bouldin.toFixed(3)} · CH: ${model.calinski_harabasz.toFixed(0)}`} icon={Clock} accent="emerald" />
          </div>

          <Tabs defaultValue="visuals" className="space-y-4">
            <TabsList>
              <TabsTrigger value="visuals">Interactive Clusters (2D / 3D)</TabsTrigger>
              <TabsTrigger value="evaluation">Elbow &amp; Silhouette</TabsTrigger>
              <TabsTrigger value="profiles">Segment Profiles &amp; Centroids</TabsTrigger>
              <TabsTrigger value="math">Mathematical Formulation</TabsTrigger>
              <TabsTrigger value="versions">Model Versions ({modelsList?.models.length || 0})</TabsTrigger>
            </TabsList>

            <TabsContent value="visuals" className="space-y-4">
              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                <ChartCard
                  title="Interactive 2D Cluster Scatter Plot"
                  subtitle="Switch feature axes; dark diamonds indicate K-Means centroids"
                  actions={
                    <SelectNative className="h-7 text-[11px]" value={scatterAxes} onChange={(e) => setScatterAxes(e.target.value as any)}>
                      <option value="rm">Recency vs Monetary</option>
                      <option value="rf">Recency vs Frequency</option>
                      <option value="fm">Frequency vs Monetary</option>
                      <option value="pca">PCA1 vs PCA2</option>
                    </SelectNative>
                  }
                >
                  <PlotlyChart
                    className="w-full h-[360px]"
                    data={scatter2dData}
                    layout={{
                      margin: { l: 58, r: 16, t: 18, b: 56 },
                      legend: { orientation: 'h', y: -0.22, x: 0.5, xanchor: 'center', font: { size: 10 } },
                      xaxis: { title: { text: axisMeta.xTitle, font: { size: 11 } } },
                      yaxis: { title: { text: axisMeta.yTitle, font: { size: 11 } } },
                    }}
                  />
                </ChartCard>

                <ChartCard title="Interactive 3D RFM Scatter Plot" subtitle="Drag to rotate, scroll to zoom across Recency, Frequency & Monetary">
                  <PlotlyChart
                    className="w-full h-[360px]"
                    data={scatter3dData}
                    layout={{
                      margin: { l: 0, r: 0, t: 10, b: 0 },
                      legend: { orientation: 'h', y: -0.04, x: 0.5, xanchor: 'center', font: { size: 10 } },
                      scene: {
                        xaxis: { title: 'Recency (d)' },
                        yaxis: { title: 'Frequency' },
                        zaxis: { title: 'Monetary (₹)' },
                        camera: { eye: { x: 1.8, y: 1.7, z: 1.25 } },
                      },
                    }}
                  />
                </ChartCard>
              </div>

              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                <ChartCard title="Customer Distribution by Cluster" subtitle="Share of segmented customers per cluster">
                  <ResponsiveContainer width="100%" height={260}>
                    <PieChart>
                      <Pie data={model.cluster_profiles} dataKey="customer_count" nameKey="segment_name" innerRadius={52} outerRadius={86} paddingAngle={2} isAnimationActive={false}>
                        {model.cluster_profiles.map((p) => <Cell key={p.cluster_id} fill={p.color} />)}
                      </Pie>
                      <Tooltip formatter={(val: number, _n, p: any) => [`${formatNumber(val)} (${p.payload.customer_share_pct}%)`, p.payload.segment_name]} />
                    </PieChart>
                  </ResponsiveContainer>
                </ChartCard>

                <ChartCard title="Revenue Contribution by Cluster" subtitle="Total realized INR revenue per discovered segment">
                  <ResponsiveContainer width="100%" height={260}>
                    <BarChart data={model.cluster_profiles} margin={{ bottom: 18 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                      <XAxis dataKey="segment_name" angle={-16} textAnchor="end" interval={0} tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                      <YAxis tickFormatter={(v) => formatINRAxis(v)} tick={{ fontSize: 10.5, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={60} />
                      <Tooltip formatter={(val: number, _n, p: any) => [`${formatINR(val)} (${p.payload.revenue_share_pct}%)`, 'Revenue']} />
                      <Bar dataKey="total_revenue" radius={[4, 4, 0, 0]}>
                        {model.cluster_profiles.map((p) => <Cell key={p.cluster_id} fill={p.color} />)}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </ChartCard>
              </div>
            </TabsContent>

            <TabsContent value="evaluation" className="grid grid-cols-1 xl:grid-cols-2 gap-4">
              <ChartCard title="Elbow Method (WCSS Inertia vs K)" subtitle={`Auto-detected elbow knee: K=${model.preprocessing_summary?.elbow_detected_k ?? 'N/A'} · Active: K=${model.selected_k}`}>
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={model.elbow_data}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                    <XAxis dataKey="k" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={56} />
                    <Tooltip formatter={(val: number) => [val.toLocaleString('en-IN', { maximumFractionDigits: 2 }), 'Inertia (WCSS)']} />
                    <ReferenceLine x={model.selected_k} stroke="#059669" strokeDasharray="4 4" label={{ value: `K=${model.selected_k}`, position: 'top', fill: '#059669', fontSize: 11 }} />
                    <Line type="monotone" dataKey="inertia" stroke="#2563EB" strokeWidth={2.5} dot={{ r: 5 }} />
                  </LineChart>
                </ResponsiveContainer>
              </ChartCard>

              <ChartCard title="Silhouette Score Across Candidate K" subtitle={`Peak actionable score: K=${model.recommended_k}`}>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={model.elbow_data}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                    <XAxis dataKey="k" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 'auto']} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} width={48} />
                    <Tooltip formatter={(val: number) => [val.toFixed(4), 'Silhouette Score']} />
                    <Bar dataKey="silhouette" radius={[4, 4, 0, 0]}>
                      {model.elbow_data.map((e) => (
                        <Cell key={e.k} fill={e.k === model.selected_k ? '#059669' : e.k === model.recommended_k ? '#2563EB' : '#94A3B8'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>

              <Card className="xl:col-span-2 overflow-hidden">
                <div className="px-5 py-3.5 border-b border-border"><h3 className="text-sm font-semibold">Candidate K Evaluation Metrics</h3></div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                        <th className="px-5 py-2 font-medium">K</th>
                        <th className="px-4 py-2 font-medium text-right">Inertia (WCSS)</th>
                        <th className="px-4 py-2 font-medium text-right">Silhouette ↑</th>
                        <th className="px-4 py-2 font-medium text-right">Calinski-Harabasz ↑</th>
                        <th className="px-4 py-2 font-medium text-right">Davies-Bouldin ↓</th>
                        <th className="px-5 py-2 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {model.elbow_data.map((e) => (
                        <tr key={e.k} className={e.k === model.selected_k ? 'bg-emerald-50/40 dark:bg-emerald-950/20' : ''}>
                          <td className="px-5 py-2 font-semibold tabular-nums">K = {e.k}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{e.inertia.toLocaleString('en-IN', { maximumFractionDigits: 1 })}</td>
                          <td className="px-4 py-2 text-right tabular-nums font-medium">{e.silhouette.toFixed(4)}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{e.calinski_harabasz.toFixed(1)}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{e.davies_bouldin.toFixed(4)}</td>
                          <td className="px-5 py-2">
                            {e.k === model.selected_k && <Badge variant="emerald">Active</Badge>}
                            {e.k === model.recommended_k && e.k !== model.selected_k && <Badge variant="blue">Recommended</Badge>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </TabsContent>

            <TabsContent value="profiles" className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {model.cluster_profiles.map((p) => (
                  <Card key={p.cluster_id} className="p-4 flex flex-col justify-between">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="h-3 w-3 rounded-full shrink-0" style={{ backgroundColor: p.color }} />
                          <h4 className="text-sm font-semibold text-foreground">{p.segment_name}</h4>
                        </div>
                        <Badge variant="slate">C{p.cluster_id}</Badge>
                      </div>
                      <p className="mt-1.5 text-xs text-muted-foreground">{p.description}</p>
                      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                        <div className="rounded bg-secondary/60 p-2"><span className="text-[10px] text-muted-foreground block">Customers</span><strong>{formatNumber(p.customer_count)} ({formatPct(p.customer_share_pct)})</strong></div>
                        <div className="rounded bg-secondary/60 p-2"><span className="text-[10px] text-muted-foreground block">Revenue Share</span><strong>{formatPct(p.revenue_share_pct)}</strong></div>
                        <div className="rounded bg-secondary/60 p-2"><span className="text-[10px] text-muted-foreground block">Avg Recency</span><strong>{p.avg_recency_days.toFixed(0)} days</strong></div>
                        <div className="rounded bg-secondary/60 p-2"><span className="text-[10px] text-muted-foreground block">Avg Freq / Spend</span><strong>{p.avg_frequency.toFixed(1)} · {formatINRCompact(p.avg_monetary)}</strong></div>
                      </div>
                      <p className="mt-2.5 text-[11px] text-muted-foreground">Top affinity: <strong className="text-foreground">{p.top_brand}</strong> · {p.top_category} · {p.top_state}</p>
                      <p className="mt-2 rounded border border-border bg-background p-2 text-[11px] text-foreground/90"><strong>Playbook:</strong> {p.recommended_action}</p>
                    </div>
                    <Button variant="outline" size="sm" className="mt-3 w-full" onClick={() => navigate(`/customers`)}>
                      View Customers in Workspace
                    </Button>
                  </Card>
                ))}
              </div>

              <Card className="overflow-hidden">
                <div className="px-5 py-3.5 border-b border-border"><h3 className="text-sm font-semibold">Cluster Centroids (Original &amp; Standardized Space)</h3></div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                        <th className="px-5 py-2 font-medium">Cluster</th>
                        <th className="px-4 py-2 font-medium">Segment</th>
                        <th className="px-4 py-2 font-medium text-right">Recency (d)</th>
                        <th className="px-4 py-2 font-medium text-right">Frequency</th>
                        <th className="px-4 py-2 font-medium text-right">Monetary (₹)</th>
                        <th className="px-5 py-2 font-medium text-right">z-Scaled (R, F, M)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {model.centroids.map((c) => (
                        <tr key={c.cluster_id}>
                          <td className="px-5 py-2 font-mono">C{c.cluster_id}</td>
                          <td className="px-4 py-2 font-medium">{c.segment_name}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{c.recency_days.toFixed(1)}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{c.frequency.toFixed(2)}</td>
                          <td className="px-4 py-2 text-right tabular-nums font-medium">{formatINR(c.monetary)}</td>
                          <td className="px-5 py-2 text-right font-mono text-[11px] text-muted-foreground">
                            ({c.recency_scaled.toFixed(2)}, {c.frequency_scaled.toFixed(2)}, {c.monetary_scaled.toFixed(2)})
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </TabsContent>

            <TabsContent value="math">
              <Card className="p-6 space-y-5">
                <div className="flex items-center gap-2">
                  <Sigma className="h-5 w-5 text-primary" />
                  <div>
                    <h3 className="text-base font-semibold">{explain?.algorithm || 'K-Means Clustering Mathematical Formulation'}</h3>
                    <p className="text-xs text-muted-foreground">Core mathematical steps executed by the RetailIQ Scikit-learn pipeline</p>
                  </div>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {(explain?.steps || []).map((st: any) => (
                    <div key={st.step} className="rounded-lg border border-border bg-secondary/30 p-4 space-y-2">
                      <div className="flex items-center gap-2">
                        <Badge variant="blue">Step {st.step}</Badge>
                        <h4 className="text-xs font-semibold text-foreground">{st.title}</h4>
                      </div>
                      <div className="rounded bg-card border border-border px-3 py-2 font-mono text-xs text-primary">{st.formula}</div>
                      <p className="text-xs text-muted-foreground leading-relaxed">{st.explanation}</p>
                    </div>
                  ))}
                </div>
                {model.scaler_params && (
                  <div className="rounded-lg border border-border bg-muted/40 p-4 text-xs">
                    <strong className="text-foreground">Fitted StandardScaler Parameters (Model v{model.version}):</strong>
                    <div className="mt-2 grid sm:grid-cols-3 gap-2 font-mono text-[11px]">
                      {model.scaler_params.features.map((f, i) => (
                        <div key={f} className="rounded bg-card border border-border p-2">
                          <div className="font-semibold text-foreground">{f}</div>
                          <div>μ = {model.scaler_params!.mean[i].toFixed(2)}</div>
                          <div>σ = {model.scaler_params!.scale[i].toFixed(2)}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </Card>
            </TabsContent>

            <TabsContent value="versions">
              <Card className="overflow-hidden">
                <div className="px-5 py-3.5 border-b border-border"><h3 className="text-sm font-semibold">Saved Model Version History</h3></div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                        <th className="px-5 py-2 font-medium">Version</th>
                        <th className="px-4 py-2 font-medium">K</th>
                        <th className="px-4 py-2 font-medium">Outlier Method</th>
                        <th className="px-4 py-2 font-medium text-right">Silhouette</th>
                        <th className="px-4 py-2 font-medium text-right">Inertia</th>
                        <th className="px-4 py-2 font-medium text-right">Time</th>
                        <th className="px-5 py-2 font-medium text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {(modelsList?.models || []).map((m) => (
                        <tr key={m.id}>
                          <td className="px-5 py-2.5 font-semibold">v{m.version} {m.is_active && <Badge variant="emerald" className="ml-1.5">Active</Badge>}</td>
                          <td className="px-4 py-2.5 tabular-nums">{m.selected_k} ({m.k_mode})</td>
                          <td className="px-4 py-2.5 text-muted-foreground">{m.outlier_method}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums font-medium">{m.silhouette_score.toFixed(4)}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums">{m.inertia.toFixed(1)}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums">{m.training_time_ms.toFixed(0)} ms</td>
                          <td className="px-5 py-2.5 text-right">
                            {!m.is_active && (
                              <Button variant="outline" size="sm" onClick={() => handleActivateVersion(m.id)}>Activate</Button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}
