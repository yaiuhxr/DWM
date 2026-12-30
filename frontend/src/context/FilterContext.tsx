import React, { createContext, useContext, useMemo, useState } from 'react'

export interface GlobalFilters {
  startDate: string
  endDate: string
  brand: string
  state: string
  category: string
  segment: string
}

const DEFAULT_FILTERS: GlobalFilters = {
  startDate: '',
  endDate: '',
  brand: '',
  state: '',
  category: '',
  segment: '',
}

interface FilterContextValue {
  filters: GlobalFilters
  setFilter: <K extends keyof GlobalFilters>(key: K, value: GlobalFilters[K]) => void
  resetFilters: () => void
  queryParams: Record<string, string | undefined>
  activeFilterCount: number
}

const FilterContext = createContext<FilterContextValue | undefined>(undefined)

export function FilterProvider({ children }: { children: React.ReactNode }) {
  const [filters, setFilters] = useState<GlobalFilters>(DEFAULT_FILTERS)

  const setFilter = <K extends keyof GlobalFilters>(key: K, value: GlobalFilters[K]) => {
    setFilters((prev) => ({ ...prev, [key]: value }))
  }

  const resetFilters = () => setFilters(DEFAULT_FILTERS)

  const queryParams = useMemo(
    () => ({
      start_date: filters.startDate || undefined,
      end_date: filters.endDate || undefined,
      brands: filters.brand || undefined,
      states: filters.state || undefined,
      categories: filters.category || undefined,
      segments: filters.segment || undefined,
    }),
    [filters],
  )

  const activeFilterCount = Object.values(filters).filter((v) => v && v.trim() !== '').length

  return (
    <FilterContext.Provider value={{ filters, setFilter, resetFilters, queryParams, activeFilterCount }}>
      {children}
    </FilterContext.Provider>
  )
}

export function useFilters() {
  const ctx = useContext(FilterContext)
  if (!ctx) throw new Error('useFilters must be used within FilterProvider')
  return ctx
}
