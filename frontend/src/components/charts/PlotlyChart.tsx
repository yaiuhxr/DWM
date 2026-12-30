import { useEffect, useRef } from 'react'
// @ts-expect-error plotly.js-dist-min ships without bundled TS types
import Plotly from 'plotly.js-dist-min'
import { useTheme } from '@/context/ThemeContext'

export function PlotlyChart({
  data,
  layout,
  config,
  className = 'w-full h-[380px]',
}: {
  data: Record<string, unknown>[]
  layout: Record<string, unknown>
  config?: Record<string, unknown>
  className?: string
}) {
  const ref = useRef<HTMLDivElement | null>(null)
  const { resolvedTheme } = useTheme()

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const isDark = resolvedTheme === 'dark'
    const textColor = isDark ? '#CBD5E1' : '#334155'
    const gridColor = isDark ? '#1E293B' : '#F1F5F9'

    const mergedLayout = {
      autosize: true,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      font: { family: 'Inter, system-ui, sans-serif', size: 11, color: textColor },
      xaxis: { gridcolor: gridColor, zerolinecolor: gridColor, ...(layout.xaxis as object | undefined) },
      yaxis: { gridcolor: gridColor, zerolinecolor: gridColor, ...(layout.yaxis as object | undefined) },
      ...layout,
      ...(layout.scene
        ? {
            scene: {
              xaxis: { gridcolor: gridColor, color: textColor, backgroundcolor: 'transparent', ...(layout.scene as any).xaxis },
              yaxis: { gridcolor: gridColor, color: textColor, backgroundcolor: 'transparent', ...(layout.scene as any).yaxis },
              zaxis: { gridcolor: gridColor, color: textColor, backgroundcolor: 'transparent', ...(layout.scene as any).zaxis },
              ...(layout.scene as object),
            },
          }
        : {}),
    }

    const mergedConfig = {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
      ...config,
    }

    Plotly.react(el, data, mergedLayout, mergedConfig)

    const onResize = () => {
      if (ref.current) Plotly.Plots.resize(ref.current)
    }
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
    }
  }, [data, layout, config, resolvedTheme])

  useEffect(() => {
    return () => {
      if (ref.current) {
        try {
          Plotly.purge(ref.current)
        } catch {}
      }
    }
  }, [])

  return <div ref={ref} className={className} />
}
