import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { ExternalLink, KeyRound, Moon, Monitor, Server, Shield, Sun } from 'lucide-react'
import { apiFetch, setTokens } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { useTheme } from '@/context/ThemeContext'
import { Badge, Button, Card, Input, Label } from '@/components/ui/primitives'
import { PageHeader } from './OverviewPage'

export function SettingsPage() {
  const { user } = useAuth()
  const { theme, setTheme } = useTheme()
  const [curPw, setCurPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [savingPw, setSavingPw] = useState(false)

  const { data: ready } = useQuery({
    queryKey: ['system-ready'],
    queryFn: () => apiFetch<any>('/ready', { skipAuth: true }),
    refetchInterval: 30000,
  })

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newPw.length < 8) {
      toast.error('New password must be at least 8 characters.')
      return
    }
    setSavingPw(true)
    try {
      const res = await apiFetch<any>('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: curPw, new_password: newPw }),
      })
      setTokens(res.access_token, res.refresh_token)
      setCurPw('')
      setNewPw('')
      toast.success('Password updated and previous sessions invalidated.')
    } catch (err: any) {
      toast.error(err?.message || 'Password change failed.')
    } finally {
      setSavingPw(false)
    }
  }

  return (
    <div className="space-y-5 max-w-4xl">
      <PageHeader title="Settings & System Status" subtitle="Account security, appearance preferences, database readiness, and API documentation" />

      {/* Account & Appearance */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-primary" />
            <h3 className="text-sm font-semibold">Workspace Account</h3>
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between border-b border-border pb-2">
              <span className="text-muted-foreground">Name</span>
              <span className="font-medium text-foreground">{user?.full_name}</span>
            </div>
            <div className="flex justify-between border-b border-border pb-2">
              <span className="text-muted-foreground">Email</span>
              <span className="font-medium text-foreground">{user?.email}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Role</span>
              <Badge variant="blue" className="capitalize">{user?.role}</Badge>
            </div>
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold">Appearance</h3>
          <p className="text-xs text-muted-foreground">Choose light, dark, or automatic system theme.</p>
          <div className="grid grid-cols-3 gap-2 pt-1">
            {[
              { id: 'light', label: 'Light', icon: Sun },
              { id: 'dark', label: 'Dark', icon: Moon },
              { id: 'system', label: 'System', icon: Monitor },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setTheme(id as any)}
                className={`flex flex-col items-center gap-1.5 rounded-lg border p-3 text-xs font-medium transition-colors ${
                  theme === id
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-border bg-background text-muted-foreground hover:bg-accent'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>
        </Card>
      </div>

      {/* Password Change */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold">Change Password</h3>
        </div>
        <form onSubmit={handlePasswordChange} className="grid sm:grid-cols-3 gap-3 items-end">
          <div className="space-y-1.5">
            <Label>Current Password</Label>
            <Input type="password" required value={curPw} onChange={(e) => setCurPw(e.target.value)} className="h-9 text-xs" />
          </div>
          <div className="space-y-1.5">
            <Label>New Password (8+ chars)</Label>
            <Input type="password" required minLength={8} value={newPw} onChange={(e) => setNewPw(e.target.value)} className="h-9 text-xs" />
          </div>
          <Button type="submit" size="sm" className="h-9" disabled={savingPw}>
            {savingPw ? 'Updating...' : 'Update Password'}
          </Button>
        </form>
      </Card>

      {/* System Status & Swagger */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-emerald-600" />
            <h3 className="text-sm font-semibold">Backend Readiness &amp; APIs</h3>
          </div>
          <Badge variant={ready?.status === 'ready' ? 'emerald' : 'amber'}>
            {ready?.status || 'Checking...'}
          </Badge>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="rounded-md border border-border bg-secondary/40 p-3">
            <div className="text-[10px] text-muted-foreground uppercase">Database</div>
            <div className="mt-1 font-semibold capitalize">{ready?.database || '—'}</div>
          </div>
          <div className="rounded-md border border-border bg-secondary/40 p-3">
            <div className="text-[10px] text-muted-foreground uppercase">Engine Dialect</div>
            <div className="mt-1 font-semibold uppercase">{ready?.dialect || '—'}</div>
          </div>
          <div className="rounded-md border border-border bg-secondary/40 p-3">
            <div className="text-[10px] text-muted-foreground uppercase">Analytics Cache Hits</div>
            <div className="mt-1 font-semibold tabular-nums">{ready?.cache?.analytics?.hits ?? 0}</div>
          </div>
          <div className="rounded-md border border-border bg-secondary/40 p-3">
            <div className="text-[10px] text-muted-foreground uppercase">Cached Frames</div>
            <div className="mt-1 font-semibold tabular-nums">{ready?.cache?.dataframes?.entries ?? 0}</div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 pt-1">
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="h-3.5 w-3.5" /> Interactive Swagger API Docs
          </a>
          <a
            href="/openapi.json"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium hover:bg-accent"
          >
            OpenAPI Specification JSON
          </a>
        </div>
      </Card>
    </div>
  )
}
