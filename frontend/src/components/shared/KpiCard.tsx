import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowDownRight, ArrowUpRight, type LucideIcon } from 'lucide-react'
import { Card } from '@/components/ui/primitives'
import { cn } from '@/lib/cn'
import { formatINRCompact, formatNumber, formatPct } from '@/lib/format'

interface KpiCardProps {
  label: string
  value?: number
  displayValue?: string
  format?: 'inr' | 'number' | 'pct' | 'text'
  subtitle?: string
  delta?: number | null
  deltaLabel?: string
  icon: LucideIcon
  accent?: 'blue' | 'emerald' | 'amber' | 'rose' | 'slate'
  delay?: number
}

const ACCENT_STYLES: Record<string, string> = {
  blue: 'bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400',
  emerald: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400',
  amber: 'bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400',
  rose: 'bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400',
  slate: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
}

function useAnimatedValue(target: number, duration = 650) {
  const [current, setCurrent] = useState(0)
  useEffect(() => {
    let raf = 0
    const start = performance.now()
    const from = 0
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - t, 3)
      setCurrent(from + (target - from) * eased)
      if (t < 1) raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [target, duration])
  return current
}

export function KpiCard({
  label,
  value = 0,
  displayValue,
  format = 'number',
  subtitle,
  delta,
  deltaLabel,
  icon: Icon,
  accent = 'blue',
  delay = 0,
}: KpiCardProps) {
  const animated = useAnimatedValue(value)

  let formatted = displayValue ?? '0'
  if (displayValue === undefined) {
    if (format === 'inr') formatted = formatINRCompact(animated)
    else if (format === 'pct') formatted = formatPct(animated, 1)
    else formatted = formatNumber(animated)
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay }}
    >
      <Card className="p-4 transition-colors hover:border-slate-300 dark:hover:border-slate-700 h-full">
        <div className="flex items-start justify-between gap-2">
          <p className="text-xs font-medium text-muted-foreground tracking-tight">{label}</p>
          <span className={cn('inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md', ACCENT_STYLES[accent])}>
            <Icon className="h-3.5 w-3.5" />
          </span>
        </div>
        <div className="mt-2 flex items-baseline gap-2 flex-wrap">
          <span className="text-xl font-semibold tracking-tight text-foreground tabular-nums">{formatted}</span>
          {delta !== undefined && delta !== null && (
            <span
              className={cn(
                'inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[11px] font-medium tabular-nums',
                delta >= 0
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300',
              )}
            >
              {delta >= 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
              {formatPct(Math.abs(delta), 1)}
            </span>
          )}
        </div>
        {(subtitle || deltaLabel) && (
          <p className="mt-1.5 text-[11px] text-muted-foreground truncate">
            {subtitle || deltaLabel}
          </p>
        )}
      </Card>
    </motion.div>
  )
}
