import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  Loader2,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { apiDownload, apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { formatDate, formatINR, formatNumber } from '@/lib/format'
import type { BackgroundJob, Dataset, QualityReport } from '@/types'
import { Badge, Button, Card, Input, Label, Progress } from '@/components/ui/primitives'
import { Checkbox, ConfirmDialog, Dialog, DialogContent } from '@/components/ui/overlays'
import { PageHeader } from './OverviewPage'

interface PreviewPayload {
  stage_token: string
  source_filename: string
  duplicate_dataset_warning: { exists: boolean; existing_dataset_name: string | null }
  columns: string[]
  preview_rows: Record<string, any>[]
  quality_report: QualityReport
}

export function DatasetManagementPage() {
  const qc = useQueryClient()
  const { user, refreshUser } = useAuth()
  const fileRef = useRef<HTMLInputElement | null>(null)

  const [dragActive, setDragActive] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [preview, setPreview] = useState<PreviewPayload | null>(null)
  const [importName, setImportName] = useState('')
  const [importDesc, setImportDesc] = useState('')
  const [isSynthetic, setIsSynthetic] = useState(false)
  const [autoTrain, setAutoTrain] = useState(true)
  const [allowDup, setAllowDup] = useState(false)
  const [importing, setImporting] = useState(false)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Dataset | null>(null)
  const [deleting, setDeleting] = useState(false)

  const { data: datasets = [], isLoading } = useQuery({
    queryKey: ['datasets'],
    queryFn: () => apiFetch<Dataset[]>('/datasets'),
  })

  const { data: jobStatus } = useQuery({
    queryKey: ['ds-job', activeJobId],
    queryFn: () => apiFetch<BackgroundJob>(`/jobs/${activeJobId}`),
    enabled: !!activeJobId,
    refetchInterval: 1500,
  })

  useEffect(() => {
    if (!jobStatus) return
    if (jobStatus.status === 'completed') {
      toast.success('Dataset imported & indexed successfully!')
      setActiveJobId(null)
      refreshUser()
      qc.invalidateQueries()
    } else if (jobStatus.status === 'failed') {
      toast.error(jobStatus.error_message || 'Dataset import failed.')
      setActiveJobId(null)
    }
  }, [jobStatus, qc, refreshUser])

  const handleFileStage = async (file: File) => {
    const name = file.name.toLowerCase()
    if (!name.endsWith('.csv') && !name.endsWith('.xlsx')) {
      toast.error('Please upload a .csv or .xlsx file.')
      return
    }
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const data = await apiFetch<PreviewPayload>('/datasets/preview', { method: 'POST', body: fd })
      setPreview(data)
      setImportName(file.name.replace(/\.(csv|xlsx)$/i, '').replace(/[_-]+/g, ' '))
      setImportDesc('')
      setIsSynthetic(false)
      setAllowDup(false)
      toast.success(`Validated ${formatNumber(data.quality_report.valid_row_count)} rows — review quality report before importing.`)
    } catch (err: any) {
      toast.error(err?.message || 'File validation failed.')
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const handleConfirmImport = async () => {
    if (!preview) return
    setImporting(true)
    try {
      const fd = new FormData()
      fd.append('stage_token', preview.stage_token)
      fd.append('name', importName.trim() || preview.source_filename)
      fd.append('description', importDesc)
      fd.append('is_synthetic', String(isSynthetic))
      fd.append('auto_train_ml', String(autoTrain))
      fd.append('allow_duplicate_file', String(allowDup))
      const resp = await apiFetch<{ job_id: string }>('/datasets/import', { method: 'POST', body: fd })
      setPreview(null)
      setActiveJobId(resp.job_id)
      toast.info('Importing cleaned dataset in background...')
    } catch (err: any) {
      toast.error(err?.message || 'Import failed.')
    } finally {
      setImporting(false)
    }
  }

  const handleLoadDemo = async () => {
    try {
      const resp = await apiFetch<{ job_id: string }>('/datasets/load-demo', { method: 'POST' })
      setActiveJobId(resp.job_id)
      toast.info('Loading synthetic demonstration dataset (18,000+ rows)...')
    } catch (err: any) {
      toast.error(err?.message || 'Failed to load demo dataset.')
    }
  }

  const handleActivate = async (ds: Dataset) => {
    try {
      await apiFetch(`/datasets/${ds.id}/activate`, { method: 'POST' })
      await refreshUser()
      qc.invalidateQueries()
      toast.success(`Switched active dataset to "${ds.name}".`)
    } catch (err: any) {
      toast.error(err?.message || 'Failed to activate dataset.')
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await apiFetch(`/datasets/${deleteTarget.id}`, { method: 'DELETE' })
      setDeleteTarget(null)
      await refreshUser()
      qc.invalidateQueries()
      toast.success('Dataset deleted.')
    } catch (err: any) {
      toast.error(err?.message || 'Delete failed.')
    } finally {
      setDeleting(false)
    }
  }

  const qr = preview?.quality_report

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <PageHeader
          title="Dataset Management"
          subtitle="Upload CSV/XLSX sales records with automatic validation, cleaning, duplicate detection, and preview"
        />
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => apiDownload('/datasets/sample', 'retailiq_demo_tshirt_sales.csv', { fmt: 'csv' })}
          >
            <Download className="h-3.5 w-3.5" /> Sample CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => apiDownload('/datasets/sample', 'retailiq_demo_tshirt_sales.xlsx', { fmt: 'xlsx' })}
          >
            <FileSpreadsheet className="h-3.5 w-3.5" /> Sample XLSX
          </Button>
          <Button size="sm" onClick={handleLoadDemo} disabled={!!activeJobId}>
            <Sparkles className="h-3.5 w-3.5" /> Load Demo Dataset
          </Button>
        </div>
      </div>

      {/* Upload Dropzone */}
      <Card
        onDragOver={(e) => { e.preventDefault(); setDragActive(true) }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragActive(false)
          const f = e.dataTransfer.files?.[0]
          if (f) handleFileStage(f)
        }}
        className={`border-2 border-dashed p-8 text-center transition-colors ${
          dragActive ? 'border-primary bg-primary/5' : 'border-border hover:border-slate-300 dark:hover:border-slate-700'
        }`}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".csv,.xlsx"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) handleFileStage(f)
          }}
        />
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
          {uploading ? <Loader2 className="h-6 w-6 animate-spin" /> : <UploadCloud className="h-6 w-6" />}
        </div>
        <h3 className="text-sm font-semibold text-foreground">
          {uploading ? 'Validating & generating data quality report...' : 'Drop a CSV or XLSX sales file here'}
        </h3>
        <p className="mt-1 text-xs text-muted-foreground max-w-lg mx-auto">
          Supports flexible column headers (Customer ID, Order ID, Product ID, Brand, Category, Colour, Size, Quantity, Unit Price, Discount, Unit Cost, Order Date, Status, Payment Method, Platform, Rating, Returned Qty). Max 50 MB.
        </p>
        <Button className="mt-4" size="sm" variant="outline" disabled={uploading} onClick={() => fileRef.current?.click()}>
          Browse Files
        </Button>
      </Card>

      {activeJobId && jobStatus && (
        <Card className="p-4 border-blue-200 dark:border-blue-900/50 bg-blue-50/60 dark:bg-blue-950/20">
          <div className="flex items-center justify-between text-xs font-medium text-blue-900 dark:text-blue-200 mb-2">
            <span className="flex items-center gap-2"><Loader2 className="h-3.5 w-3.5 animate-spin" /> {jobStatus.stage_message || 'Importing dataset...'}</span>
            <span className="tabular-nums">{jobStatus.progress}%</span>
          </div>
          <Progress value={jobStatus.progress} />
        </Card>
      )}

      {/* Existing Datasets Table */}
      <Card className="overflow-hidden">
        <div className="px-5 py-3.5 border-b border-border flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold">Your Datasets ({datasets.length})</h3>
            <p className="text-xs text-muted-foreground">Strictly isolated to your account</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-muted-foreground">
                <th className="px-5 py-2.5 font-medium">Dataset Name</th>
                <th className="px-3 py-2.5 font-medium text-right">Records</th>
                <th className="px-3 py-2.5 font-medium text-right">Customers</th>
                <th className="px-3 py-2.5 font-medium text-right">Brands</th>
                <th className="px-3 py-2.5 font-medium">Date Span</th>
                <th className="px-3 py-2.5 font-medium text-right">Quality</th>
                <th className="px-5 py-2.5 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                <tr><td colSpan={7} className="px-5 py-8 text-center text-muted-foreground">Loading datasets...</td></tr>
              ) : datasets.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-muted-foreground">
                    <Database className="h-6 w-6 mx-auto mb-2 opacity-60" />
                    No datasets yet. Upload a file or click &ldquo;Load Demo Dataset&rdquo;.
                  </td>
                </tr>
              ) : (
                datasets.map((ds) => {
                  const isActive = ds.id === user?.active_dataset_id
                  return (
                    <tr key={ds.id} className={isActive ? 'bg-primary/5' : 'hover:bg-accent/50'}>
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-foreground">{ds.name}</span>
                          {isActive && <Badge variant="blue">Active</Badge>}
                          {ds.is_synthetic && <Badge variant="amber">Synthetic Demo</Badge>}
                        </div>
                        <div className="text-[11px] text-muted-foreground mt-0.5">
                          v{ds.data_version} · {ds.source_filename || 'Uploaded'} · Added {formatDate(ds.created_at)}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-right tabular-nums">
                        <div>{formatNumber(ds.row_count)}</div>
                        {(ds.duplicate_count > 0 || ds.invalid_row_count > 0) && (
                          <div className="text-[10px] text-muted-foreground">-{ds.duplicate_count} dup · -{ds.invalid_row_count} inv</div>
                        )}
                      </td>
                      <td className="px-3 py-3 text-right tabular-nums">{formatNumber(ds.unique_customers)}</td>
                      <td className="px-3 py-3 text-right tabular-nums">{ds.unique_brands}</td>
                      <td className="px-3 py-3 text-muted-foreground whitespace-nowrap">
                        {ds.date_min && ds.date_max ? `${ds.date_min} → ${ds.date_max}` : '—'}
                      </td>
                      <td className="px-3 py-3 text-right">
                        {ds.quality_report?.quality_score !== undefined ? (
                          <Badge variant={ds.quality_report.quality_score >= 95 ? 'emerald' : 'amber'}>
                            {ds.quality_report.quality_score}%
                          </Badge>
                        ) : '—'}
                      </td>
                      <td className="px-5 py-3 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          {!isActive && (
                            <Button variant="outline" size="sm" onClick={() => handleActivate(ds)}>
                              Set Active
                            </Button>
                          )}
                          <Button variant="ghost" size="icon" className="text-rose-500 hover:text-rose-600" onClick={() => setDeleteTarget(ds)} aria-label="Delete dataset">
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Preview & Quality Report Dialog BEFORE import */}
      <Dialog open={!!preview} onOpenChange={(o) => !o && setPreview(null)}>
        <DialogContent
          className="max-w-4xl"
          title="Dataset Preview & Data-Quality Report"
          description="Inspect validation findings, duplicates, and sample cleaned rows before importing into the database."
        >
          {preview && qr && (
            <div className="space-y-4">
              {preview.duplicate_dataset_warning.exists && (
                <div className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                  <div>
                    An identical file was already imported as <strong>{preview.duplicate_dataset_warning.existing_dataset_name}</strong>.
                    <label className="mt-1.5 flex items-center gap-2 cursor-pointer">
                      <Checkbox checked={allowDup} onCheckedChange={(v) => setAllowDup(Boolean(v))} />
                      <span>Import as a separate dataset anyway</span>
                    </label>
                  </div>
                </div>
              )}

              {/* Quality Summary Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
                <div className="rounded-md border border-border bg-secondary/40 p-2.5">
                  <div className="text-[10px] text-muted-foreground uppercase">Quality Score</div>
                  <div className="mt-1 text-base font-bold text-emerald-600 tabular-nums">{qr.quality_score}%</div>
                </div>
                <div className="rounded-md border border-border bg-secondary/40 p-2.5">
                  <div className="text-[10px] text-muted-foreground uppercase">Valid Rows</div>
                  <div className="mt-1 text-base font-bold tabular-nums">{formatNumber(qr.valid_row_count)}</div>
                </div>
                <div className="rounded-md border border-border bg-secondary/40 p-2.5">
                  <div className="text-[10px] text-muted-foreground uppercase">Duplicates Drop</div>
                  <div className="mt-1 text-base font-bold text-amber-600 tabular-nums">{formatNumber(qr.duplicate_count)}</div>
                </div>
                <div className="rounded-md border border-border bg-secondary/40 p-2.5">
                  <div className="text-[10px] text-muted-foreground uppercase">Invalid Rows</div>
                  <div className="mt-1 text-base font-bold text-rose-600 tabular-nums">{formatNumber(qr.invalid_row_count)}</div>
                </div>
                <div className="rounded-md border border-border bg-secondary/40 p-2.5">
                  <div className="text-[10px] text-muted-foreground uppercase">Net Revenue</div>
                  <div className="mt-1 text-sm font-bold tabular-nums">{formatINR(qr.total_net_revenue)}</div>
                </div>
              </div>

              {qr.warnings.length > 0 && (
                <div className="rounded-md border border-border bg-muted/40 p-3 space-y-1 text-xs">
                  {qr.warnings.map((w, i) => (
                    <div key={i} className="flex items-center gap-2 text-muted-foreground">
                      <CheckCircle2 className="h-3.5 w-3.5 text-amber-500 shrink-0" /> {w}
                    </div>
                  ))}
                </div>
              )}

              {/* Import Metadata */}
              <div className="grid sm:grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label>Dataset Name</Label>
                  <Input value={importName} onChange={(e) => setImportName(e.target.value)} className="h-9 text-xs" />
                </div>
                <div className="space-y-1.5">
                  <Label>Description (optional)</Label>
                  <Input value={importDesc} onChange={(e) => setImportDesc(e.target.value)} placeholder="Notes about source & scope" className="h-9 text-xs" />
                </div>
              </div>

              <div className="flex flex-wrap gap-5 text-xs">
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox checked={autoTrain} onCheckedChange={(v) => setAutoTrain(Boolean(v))} />
                  <span>Auto-train K-Means customer segmentation after import</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox checked={isSynthetic} onCheckedChange={(v) => setIsSynthetic(Boolean(v))} />
                  <span>Mark as synthetic demonstration data</span>
                </label>
              </div>

              {/* Sample Preview Table */}
              <div className="border border-border rounded-lg overflow-hidden">
                <div className="px-3 py-2 bg-muted/50 border-b border-border text-[11px] font-medium text-muted-foreground">
                  Preview of cleaned rows (first {preview.preview_rows.length})
                </div>
                <div className="overflow-x-auto max-h-56">
                  <table className="w-full text-[11px]">
                    <thead>
                      <tr className="border-b border-border bg-card text-left text-muted-foreground">
                        {['order_date', 'order_id', 'customer_id', 'brand_name', 'tshirt_category', 'size', 'quantity', 'unit_price', 'net_revenue', 'order_status'].map((col) => (
                          <th key={col} className="px-2.5 py-1.5 font-medium whitespace-nowrap">{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {preview.preview_rows.slice(0, 12).map((row, idx) => (
                        <tr key={idx}>
                          {['order_date', 'order_id', 'customer_id', 'brand_name', 'tshirt_category', 'size', 'quantity', 'unit_price', 'net_revenue', 'order_status'].map((col) => (
                            <td key={col} className="px-2.5 py-1 whitespace-nowrap tabular-nums">{String(row[col] ?? '—')}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" onClick={() => setPreview(null)}>Cancel</Button>
                <Button
                  onClick={handleConfirmImport}
                  disabled={importing || (preview.duplicate_dataset_warning.exists && !allowDup)}
                >
                  {importing && <Loader2 className="h-4 w-4 animate-spin" />}
                  Confirm &amp; Import {formatNumber(qr.valid_row_count)} Rows
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={!!deleteTarget}
        onOpenChange={(o) => !o && setDeleteTarget(null)}
        title="Delete Dataset?"
        description={`This will permanently remove "${deleteTarget?.name}", its sales records, and associated K-Means models.`}
        confirmLabel="Delete Permanently"
        destructive
        loading={deleting}
        onConfirm={handleDelete}
      />
    </div>
  )
}
