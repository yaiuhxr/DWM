import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Download,
  Eye,
  FileBarChart2,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Loader2,
  RotateCcw,
  Trash2,
  Upload,
} from 'lucide-react'
import { apiDownload, apiFetch, ApiError } from '@/lib/api'
import { formatBytes, formatDate } from '@/lib/format'
import type { FilterOptions, ReportRecord } from '@/types'
import { NoDatasetState } from '@/components/shared/States'
import { Badge, Button, Card, Input, Label, Progress, SelectNative } from '@/components/ui/primitives'
import { Checkbox, ConfirmDialog, Dialog, DialogContent } from '@/components/ui/overlays'
import { PageHeader } from './OverviewPage'

export function ReportsPage() {
  const qc = useQueryClient()
  const logoInputRef = useRef<HTMLInputElement | null>(null)

  const [templateId, setTemplateId] = useState('comprehensive_bi')
  const [title, setTitle] = useState('RetailIQ Business Intelligence Report')
  const [subtitle, setSubtitle] = useState('')
  const [preparedBy, setPreparedBy] = useState('RetailIQ Analytics Team')
  const [exportFormat, setExportFormat] = useState<'pdf' | 'xlsx' | 'csv' | 'png' | 'svg'>('pdf')
  const [orientation, setOrientation] = useState<'portrait' | 'landscape'>('portrait')
  const [theme, setTheme] = useState<'navy_blue' | 'emerald_slate' | 'charcoal_minimal' | 'royal_indigo'>('navy_blue')
  const [chartKey, setChartKey] = useState('revenue_trend')
  const [logoId, setLogoId] = useState<string | null>(null)
  const [logoName, setLogoName] = useState<string | null>(null)

  // Ordered sections list: active + order preserved
  const [sectionOrder, setSectionOrder] = useState<string[]>([])
  const [enabledSections, setEnabledSections] = useState<Set<string>>(new Set())

  // Filter overrides
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [brandFilter, setBrandFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [segmentFilter, setSegmentFilter] = useState('')

  const [creating, setCreating] = useState(false)
  const [previewHtml, setPreviewHtml] = useState<string | null>(null)
  const [previewing, setPreviewing] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<ReportRecord | null>(null)

  const { data: meta } = useQuery({
    queryKey: ['reports-meta'],
    queryFn: () => apiFetch<any>('/reports/meta'),
    staleTime: Infinity,
  })

  const { data: filterOpts, error: filterErr } = useQuery({
    queryKey: ['filters'],
    queryFn: () => apiFetch<FilterOptions>('/analytics/filters'),
    retry: false,
  })

  const { data: historyData } = useQuery({
    queryKey: ['reports-history'],
    queryFn: () => apiFetch<{ items: ReportRecord[] }>('/reports'),
    refetchInterval: (q) => {
      const items = q.state.data?.items || []
      return items.some((r) => r.status === 'queued' || r.status === 'running') ? 1800 : 12000
    },
  })

  useEffect(() => {
    if (!meta?.sections) return
    if (sectionOrder.length === 0) {
      const ids: string[] = meta.sections.map((s: any) => s.id)
      setSectionOrder(ids)
      setEnabledSections(new Set(ids))
    }
  }, [meta, sectionOrder.length])

  const applyTemplate = (tid: string) => {
    setTemplateId(tid)
    const tpl = (meta?.templates || []).find((t: any) => t.id === tid)
    if (tpl) {
      setTitle(tpl.name)
      setOrientation(tpl.default_orientation || 'portrait')
      const allIds: string[] = (meta?.sections || []).map((s: any) => s.id)
      const tplSecs: string[] = tpl.sections
      const merged = [...tplSecs, ...allIds.filter((x) => !tplSecs.includes(x))]
      setSectionOrder(merged)
      setEnabledSections(new Set(tplSecs))
    }
  }

  const moveSection = (idx: number, dir: -1 | 1) => {
    const nextIdx = idx + dir
    if (nextIdx < 0 || nextIdx >= sectionOrder.length) return
    const copy = [...sectionOrder]
    const [item] = copy.splice(idx, 1)
    copy.splice(nextIdx, 0, item)
    setSectionOrder(copy)
  }

  const toggleSection = (id: string, checked: boolean) => {
    const next = new Set(enabledSections)
    if (checked) next.add(id)
    else next.delete(id)
    setEnabledSections(next)
  }

  const buildPayload = () => ({
    title: title.trim() || 'RetailIQ Report',
    subtitle: subtitle.trim() || null,
    prepared_by: preparedBy.trim() || 'RetailIQ Analytics',
    template_id: templateId,
    export_format: exportFormat,
    orientation,
    theme,
    sections: sectionOrder.filter((s) => enabledSections.has(s)),
    start_date: startDate || null,
    end_date: endDate || null,
    brands: brandFilter ? [brandFilter] : [],
    categories: categoryFilter ? [categoryFilter] : [],
    segments: segmentFilter ? [segmentFilter] : [],
    chart_key: exportFormat === 'png' || exportFormat === 'svg' ? chartKey : null,
    logo_id: logoId,
  })

  const handleLogoUpload = async (file: File) => {
    try {
      const fd = new FormData()
      fd.append('file', file)
      const res = await apiFetch<{ logo_id: string; filename: string }>('/reports/logo', { method: 'POST', body: fd })
      setLogoId(res.logo_id)
      setLogoName(res.filename)
      toast.success('Custom logo uploaded for report cover.')
    } catch (err: any) {
      toast.error(err?.message || 'Logo upload failed.')
    }
  }

  const handlePreview = async () => {
    setPreviewing(true)
    try {
      const html = await apiFetch<string>('/reports/preview', {
        method: 'POST',
        body: JSON.stringify({ ...buildPayload(), export_format: 'pdf' }),
      })
      setPreviewHtml(html)
    } catch (err: any) {
      toast.error(err?.message || 'Could not generate preview.')
    } finally {
      setPreviewing(false)
    }
  }

  const handleGenerate = async () => {
    setCreating(true)
    try {
      await apiFetch('/reports', {
        method: 'POST',
        body: JSON.stringify(buildPayload()),
      })
      toast.success(`${exportFormat.toUpperCase()} export queued! Progress updates below.`)
      qc.invalidateQueries({ queryKey: ['reports-history'] })
    } catch (err: any) {
      toast.error(err?.message || 'Failed to start report generation.')
    } finally {
      setCreating(false)
    }
  }

  const handleRetry = async (r: ReportRecord) => {
    try {
      await apiFetch(`/reports/${r.id}/retry`, { method: 'POST' })
      toast.info('Retrying report export...')
      qc.invalidateQueries({ queryKey: ['reports-history'] })
    } catch (err: any) {
      toast.error(err?.message || 'Retry failed.')
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    try {
      await apiFetch(`/reports/${deleteTarget.id}`, { method: 'DELETE' })
      toast.success('Report deleted.')
      setDeleteTarget(null)
      qc.invalidateQueries({ queryKey: ['reports-history'] })
    } catch (err: any) {
      toast.error(err?.message || 'Could not delete report.')
    }
  }

  if (filterErr instanceof ApiError && filterErr.status === 404) {
    return (
      <div className="space-y-4">
        <PageHeader title="Report Studio & Exports" subtitle="Graphical multi-page PDF, XLSX, CSV, PNG & SVG report engine" />
        <NoDatasetState />
      </div>
    )
  }

  const sectionLabelMap: Record<string, { label: string; description: string }> = {}
  ;(meta?.sections || []).forEach((s: any) => {
    sectionLabelMap[s.id] = { label: s.label, description: s.description }
  })

  const reports = historyData?.items || []

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <PageHeader
          title="Report Studio & Exports"
          subtitle="Build publication-grade PDF reports (Playwright + Plotly SVG), formatted XLSX workbooks, CSV data, and high-res chart images"
        />
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={handlePreview} disabled={previewing}>
            {previewing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Eye className="h-3.5 w-3.5" />}
            Preview Report
          </Button>
          <Button size="sm" onClick={handleGenerate} disabled={creating}>
            {creating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileBarChart2 className="h-3.5 w-3.5" />}
            Export {exportFormat.toUpperCase()}
          </Button>
        </div>
      </div>

      {/* Templates Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-2.5">
        {(meta?.templates || []).map((tpl: any) => (
          <button
            key={tpl.id}
            onClick={() => applyTemplate(tpl.id)}
            className={`text-left rounded-lg border p-3 transition-all ${
              templateId === tpl.id
                ? 'border-primary bg-primary/10 ring-1 ring-primary/30'
                : 'border-border bg-card hover:bg-accent/50'
            }`}
          >
            <div className="text-[11px] font-semibold text-foreground leading-snug">{tpl.name.replace(' Report', '')}</div>
            <div className="mt-1 text-[10px] text-muted-foreground">{tpl.sections.length} sections · {tpl.default_orientation}</div>
          </button>
        ))}
      </div>

      {/* Builder Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        {/* Left: Configuration */}
        <Card className="xl:col-span-2 p-5 space-y-5">
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label>Report Title</Label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} className="h-9 text-xs" />
            </div>
            <div className="space-y-1.5">
              <Label>Prepared By</Label>
              <Input value={preparedBy} onChange={(e) => setPreparedBy(e.target.value)} className="h-9 text-xs" />
            </div>
            <div className="sm:col-span-2 space-y-1.5">
              <Label>Subtitle (optional)</Label>
              <Input value={subtitle} onChange={(e) => setSubtitle(e.target.value)} placeholder="e.g. Q4 Festive Season Performance & RFM Segment Review" className="h-9 text-xs" />
            </div>
          </div>

          {/* Format, Orientation, Theme */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <Label>Export Format</Label>
              <SelectNative className="mt-1.5 w-full h-9 text-xs" value={exportFormat} onChange={(e) => setExportFormat(e.target.value as any)}>
                <option value="pdf">PDF (Graphical Report)</option>
                <option value="xlsx">XLSX (Workbook + Charts)</option>
                <option value="csv">CSV (Raw Filtered Data)</option>
                <option value="png">PNG (High-Res Chart)</option>
                <option value="svg">SVG (Vector Chart)</option>
              </SelectNative>
            </div>
            <div>
              <Label>Page Orientation</Label>
              <SelectNative className="mt-1.5 w-full h-9 text-xs" value={orientation} onChange={(e) => setOrientation(e.target.value as any)}>
                <option value="portrait">A4 Portrait</option>
                <option value="landscape">A4 Landscape</option>
              </SelectNative>
            </div>
            <div>
              <Label>Colour Theme</Label>
              <SelectNative className="mt-1.5 w-full h-9 text-xs" value={theme} onChange={(e) => setTheme(e.target.value as any)}>
                {(meta?.themes || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </SelectNative>
            </div>
            <div>
              <Label>Company Logo</Label>
              <input ref={logoInputRef} type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={(e) => e.target.files?.[0] && handleLogoUpload(e.target.files[0])} />
              <Button variant="outline" size="sm" className="mt-1.5 w-full h-9 text-xs" onClick={() => logoInputRef.current?.click()}>
                <Upload className="h-3.5 w-3.5" /> {logoName ? 'Change Logo' : 'Upload Logo'}
              </Button>
            </div>
          </div>

          {(exportFormat === 'png' || exportFormat === 'svg') && (
            <div className="rounded-md border border-border bg-secondary/40 p-3 space-y-1.5">
              <Label>Select Chart for {exportFormat.toUpperCase()} Export</Label>
              <SelectNative className="w-full h-9 text-xs" value={chartKey} onChange={(e) => setChartKey(e.target.value)}>
                {(meta?.charts || []).map((c: any) => <option key={c.key} value={c.key}>{c.label}</option>)}
              </SelectNative>
            </div>
          )}

          {/* Report Filters */}
          <div className="border-t border-border pt-4">
            <h4 className="text-xs font-semibold mb-2.5">Report Scope &amp; Filters</h4>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
              <div>
                <Label className="text-[11px] text-muted-foreground">Start Date</Label>
                <Input type="date" className="mt-1 h-8 text-xs" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              </div>
              <div>
                <Label className="text-[11px] text-muted-foreground">End Date</Label>
                <Input type="date" className="mt-1 h-8 text-xs" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
              </div>
              <div>
                <Label className="text-[11px] text-muted-foreground">Brand</Label>
                <SelectNative className="mt-1 w-full h-8 text-xs" value={brandFilter} onChange={(e) => setBrandFilter(e.target.value)}>
                  <option value="">All Brands</option>
                  {(filterOpts?.brands || []).map((b) => <option key={b} value={b}>{b}</option>)}
                </SelectNative>
              </div>
              <div>
                <Label className="text-[11px] text-muted-foreground">Category</Label>
                <SelectNative className="mt-1 w-full h-8 text-xs" value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
                  <option value="">All Categories</option>
                  {(filterOpts?.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
                </SelectNative>
              </div>
              <div>
                <Label className="text-[11px] text-muted-foreground">Segment</Label>
                <SelectNative className="mt-1 w-full h-8 text-xs" value={segmentFilter} onChange={(e) => setSegmentFilter(e.target.value)}>
                  <option value="">All Segments</option>
                  {(filterOpts?.segments || []).map((s) => <option key={s} value={s}>{s}</option>)}
                </SelectNative>
              </div>
            </div>
          </div>
        </Card>

        {/* Right: Select & Reorder Sections */}
        <Card className="p-5 flex flex-col">
          <div className="mb-3">
            <h3 className="text-sm font-semibold">Report Sections</h3>
            <p className="text-xs text-muted-foreground">Toggle checkboxes and reorder sections using arrows</p>
          </div>
          <div className="space-y-1.5 flex-1 overflow-y-auto max-h-[380px] pr-1">
            {sectionOrder.map((secId, idx) => {
              const info = sectionLabelMap[secId] || { label: secId, description: '' }
              const checked = enabledSections.has(secId)
              return (
                <div
                  key={secId}
                  className={`flex items-center justify-between gap-2 rounded-md border px-2.5 py-2 text-xs transition-colors ${
                    checked ? 'border-border bg-background' : 'border-border/50 bg-muted/30 opacity-65'
                  }`}
                >
                  <label className="flex items-start gap-2.5 cursor-pointer min-w-0 flex-1">
                    <Checkbox checked={checked} onCheckedChange={(v) => toggleSection(secId, Boolean(v))} className="mt-0.5" />
                    <div className="min-w-0">
                      <div className="font-medium text-foreground truncate">{info.label}</div>
                      <div className="text-[10px] text-muted-foreground truncate">{info.description}</div>
                    </div>
                  </label>
                  <div className="flex items-center gap-0.5 shrink-0">
                    <button
                      onClick={() => moveSection(idx, -1)}
                      disabled={idx === 0}
                      className="rounded p-1 text-muted-foreground hover:bg-accent disabled:opacity-30"
                      aria-label={`Move ${info.label} up`}
                    >
                      <ArrowUp className="h-3 w-3" />
                    </button>
                    <button
                      onClick={() => moveSection(idx, 1)}
                      disabled={idx === sectionOrder.length - 1}
                      className="rounded p-1 text-muted-foreground hover:bg-accent disabled:opacity-30"
                      aria-label={`Move ${info.label} down`}
                    >
                      <ArrowDown className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
          {logoName && (
            <div className="mt-3 flex items-center justify-between rounded-md bg-secondary/60 px-2.5 py-1.5 text-[11px]">
              <span className="truncate">Logo: <strong>{logoName}</strong></span>
              <button onClick={() => { setLogoId(null); setLogoName(null) }} className="text-rose-500 hover:underline ml-2">Remove</button>
            </div>
          )}
        </Card>
      </div>

      {/* Report History */}
      <Card className="overflow-hidden">
        <div className="px-5 py-3.5 border-b border-border flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold">Generated Reports History ({reports.length})</h3>
            <p className="text-xs text-muted-foreground">Snapshot-isolated exports with automated PyMuPDF QA inspection</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-5 py-2.5 font-medium">Report Title</th>
                <th className="px-3 py-2.5 font-medium">Format</th>
                <th className="px-3 py-2.5 font-medium">Status &amp; QA</th>
                <th className="px-3 py-2.5 font-medium text-right">Size / Pages</th>
                <th className="px-3 py-2.5 font-medium">Created</th>
                <th className="px-5 py-2.5 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {reports.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-muted-foreground">No reports exported yet. Customize above and click &ldquo;Export PDF&rdquo;.</td></tr>
              ) : (
                reports.map((r) => (
                  <tr key={r.id} className="hover:bg-accent/40">
                    <td className="px-5 py-3">
                      <div className="font-medium text-foreground">{r.title}</div>
                      <div className="text-[10.5px] text-muted-foreground capitalize">{r.orientation} · {r.theme.replace('_', ' ')}</div>
                    </td>
                    <td className="px-3 py-3">
                      <Badge variant="slate" className="uppercase">
                        {r.export_format === 'xlsx' ? <FileSpreadsheet className="h-3 w-3" /> : r.export_format === 'pdf' ? <FileText className="h-3 w-3" /> : <ImageIcon className="h-3 w-3" />}
                        {r.export_format}
                      </Badge>
                    </td>
                    <td className="px-3 py-3 min-w-[180px]">
                      {r.status === 'completed' ? (
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <Badge variant="emerald"><CheckCircle2 className="h-3 w-3" /> Ready</Badge>
                          {r.qa_summary?.passed && <Badge variant="blue">QA Passed</Badge>}
                          {(r.qa_summary?.charts_embedded ?? 0) > 0 && (
                            <span className="text-[10.5px] text-muted-foreground">{r.qa_summary?.charts_embedded} charts</span>
                          )}
                        </div>
                      ) : r.status === 'failed' ? (
                        <div>
                          <Badge variant="rose">Failed</Badge>
                          {r.error_message && <div className="text-[10px] text-rose-500 mt-0.5 max-w-[220px] truncate">{r.error_message}</div>}
                        </div>
                      ) : (
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5 text-[11px] text-primary"><Loader2 className="h-3 w-3 animate-spin" /> Generating ({r.progress}%)...</div>
                          <Progress value={r.progress} className="h-1.5" />
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3 text-right tabular-nums text-muted-foreground">
                      {r.status === 'completed' ? (
                        <>
                          <div>{formatBytes(r.file_size_bytes)}</div>
                          {r.page_count > 0 && <div className="text-[10.5px]">{r.page_count} pages</div>}
                        </>
                      ) : '—'}
                    </td>
                    <td className="px-3 py-3 text-muted-foreground whitespace-nowrap">{formatDate(r.created_at)}</td>
                    <td className="px-5 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        {r.status === 'completed' && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => apiDownload(`/reports/${r.id}/download`, r.file_name || `report.${r.export_format}`)}
                          >
                            <Download className="h-3.5 w-3.5" /> Download
                          </Button>
                        )}
                        {r.status === 'failed' && (
                          <Button variant="outline" size="sm" onClick={() => handleRetry(r)}>
                            <RotateCcw className="h-3.5 w-3.5" /> Retry
                          </Button>
                        )}
                        <Button variant="ghost" size="icon" className="text-rose-500" onClick={() => setDeleteTarget(r)} aria-label="Delete report">
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Live HTML Preview Dialog */}
      <Dialog open={!!previewHtml} onOpenChange={(o) => !o && setPreviewHtml(null)}>
        <DialogContent className="max-w-5xl w-[96vw] h-[88vh] flex flex-col p-4" title="Report Preview" description="Vector SVG preview matching server-side PDF output.">
          {previewHtml && (
            <iframe
              title="RetailIQ Report Preview"
              srcDoc={previewHtml}
              sandbox="allow-same-origin"
              className="flex-1 w-full rounded-md border border-border bg-white"
            />
          )}
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={!!deleteTarget}
        onOpenChange={(o) => !o && setDeleteTarget(null)}
        title="Delete Exported Report?"
        description={`Remove "${deleteTarget?.title}" and its generated file from disk?`}
        confirmLabel="Delete"
        destructive
        onConfirm={handleDelete}
      />
    </div>
  )
}
