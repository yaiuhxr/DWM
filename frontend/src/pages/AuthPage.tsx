import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { BarChart3, CheckCircle2, Loader2, ShieldCheck, Sparkles } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { Button, Card, Input, Label } from '@/components/ui/primitives'
import { Checkbox } from '@/components/ui/overlays'

export function AuthPage() {
  const navigate = useNavigate()
  const { login, register } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [includeDemo, setIncludeDemo] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email.trim(), password)
        toast.success('Signed in to RetailIQ.')
      } else {
        if (password.length < 8) {
          setError('Password must be at least 8 characters long.')
          setSubmitting(false)
          return
        }
        await register(email.trim(), fullName.trim(), password, includeDemo)
        toast.success(
          includeDemo
            ? 'Workspace created with 18,000+ synthetic demo records & trained K-Means model!'
            : 'Account created successfully.',
        )
      }
      navigate('/')
    } catch (err: any) {
      setError(err?.message || 'Authentication failed. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.08fr_0.92fr] bg-background">
      {/* Left Narrative Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-slate-950 p-12 text-slate-100 relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgba(37,99,235,0.22),transparent_48%),radial-gradient(circle_at_85%_80%,rgba(16,185,129,0.16),transparent_45%)]" />
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 border border-slate-700/80">
            <svg width="20" height="20" viewBox="0 0 32 32" fill="none">
              <path d="M5 23L11.5 14L17 18.5L26.5 7.5" stroke="#60A5FA" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="11.5" cy="14" r="2.6" fill="#34D399" />
              <circle cx="17" cy="18.5" r="2.6" fill="#60A5FA" />
              <circle cx="26.5" cy="7.5" r="2.6" fill="#34D399" />
            </svg>
          </div>
          <div>
            <div className="text-base font-bold tracking-tight">RetailIQ</div>
            <div className="text-[11px] text-slate-400">Customer Segmentation &amp; Sales Analytics</div>
          </div>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-400/30 bg-blue-500/10 px-3 py-1 text-xs font-medium text-blue-300">
            <Sparkles className="h-3.5 w-3.5" /> Powered by Real K-Means RFM Clustering
          </div>
          <h1 className="text-3xl font-semibold tracking-tight leading-tight text-white">
            Turn multi-brand e-commerce transactions into executive intelligence.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Analyse T-shirt sales across Nike, Adidas, Puma, Zara, Levi&apos;s, H&amp;M, Uniqlo, Roadster, HRX and US Polo Assn. Discover high-value and at-risk segments with Scikit-learn K-Means, automate insights, and export publication-grade graphical PDF reports.
          </p>

          <div className="grid gap-3 pt-2">
            {[
              { icon: BarChart3, text: 'Dynamic INR sales, profitability, return rate & brand market share KPIs' },
              { icon: Sparkles, text: 'Interactive 2D & 3D RFM scatter plots, Elbow & Silhouette evaluation' },
              { icon: ShieldCheck, text: 'Per-user isolated datasets, Argon2 auth & automated PyMuPDF report QA' },
            ].map(({ icon: Icon, text }) => (
              <div key={text} className="flex items-start gap-2.5 text-xs text-slate-300">
                <Icon className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{text}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between text-[11px] text-slate-400 border-t border-slate-800/80 pt-5">
          <span>FastAPI • PostgreSQL / SQLite • React • Scikit-learn</span>
          <span>Synthetic Demo Ready</span>
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-[410px] space-y-6">
          <div className="lg:hidden flex items-center gap-2.5 mb-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900">
              <svg width="18" height="18" viewBox="0 0 32 32" fill="none">
                <path d="M5 23L11.5 14L17 18.5L26.5 7.5" stroke="#60A5FA" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                <circle cx="11.5" cy="14" r="2.6" fill="#34D399" />
                <circle cx="17" cy="18.5" r="2.6" fill="#60A5FA" />
                <circle cx="26.5" cy="7.5" r="2.6" fill="#34D399" />
              </svg>
            </div>
            <span className="text-base font-bold">RetailIQ</span>
          </div>

          <div>
            <h2 className="text-xl font-semibold tracking-tight text-foreground">
              {mode === 'login' ? 'Sign in to your workspace' : 'Create your RetailIQ account'}
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {mode === 'login'
                ? 'Enter your credentials to access your isolated analytics workspace.'
                : 'Each account receives strictly isolated datasets, ML models, and PDF reports.'}
            </p>
          </div>

          <Card className="p-6">
            <div className="mb-5 grid grid-cols-2 rounded-lg bg-muted p-1 text-xs font-medium">
              <button
                type="button"
                onClick={() => {
                  setMode('login')
                  setError(null)
                }}
                className={`rounded-md py-1.5 transition-all ${mode === 'login' ? 'bg-card text-foreground shadow-subtle' : 'text-muted-foreground hover:text-foreground'}`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode('register')
                  setError(null)
                }}
                className={`rounded-md py-1.5 transition-all ${mode === 'register' ? 'bg-card text-foreground shadow-subtle' : 'text-muted-foreground hover:text-foreground'}`}
              >
                Create Account
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'register' && (
                <div className="space-y-1.5">
                  <Label htmlFor="full-name">Full Name</Label>
                  <Input
                    id="full-name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Aarav Sharma"
                  />
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="auth-email">Work Email</Label>
                <Input
                  id="auth-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@example.com"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="auth-password">Password</Label>
                <Input
                  id="auth-password"
                  type="password"
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'register' ? 'Minimum 8 characters' : '••••••••'}
                />
              </div>

              {mode === 'register' && (
                <label className="flex items-start gap-2.5 rounded-md border border-border bg-secondary/40 p-3 cursor-pointer">
                  <Checkbox
                    checked={includeDemo}
                    onCheckedChange={(v) => setIncludeDemo(Boolean(v))}
                    className="mt-0.5"
                  />
                  <div className="text-[11px] leading-relaxed">
                    <span className="font-medium text-foreground">Pre-load synthetic demo dataset</span>
                    <p className="text-muted-foreground">
                      Automatically populates 18,000+ generated T-shirt sales records (clearly marked demo) and trains a K-Means RFM model.
                    </p>
                  </div>
                </label>
              )}

              {error && (
                <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
                  {error}
                </div>
              )}

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {submitting
                  ? mode === 'register' && includeDemo
                    ? 'Setting up workspace & ML model...'
                    : 'Signing in...'
                  : mode === 'login'
                    ? 'Sign In'
                    : 'Create Workspace'}
              </Button>
            </form>
          </Card>

          <div className="flex items-center gap-2 text-[11px] text-muted-foreground justify-center">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
            <span>Zero hardcoded credentials • Argon2id password hashing</span>
          </div>
        </div>
      </div>
    </div>
  )
}
