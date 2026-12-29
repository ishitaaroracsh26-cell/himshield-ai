import React, { createContext, useContext, useState } from 'react'

export interface FilterState {
  districtId: string
  roadSegmentId: string
  days: number
  hazardCategory: string
}

interface FilterContextValue extends FilterState {
  setDistrictId: (v: string) => void
  setRoadSegmentId: (v: string) => void
  setDays: (v: number) => void
  setHazardCategory: (v: string) => void
  resetFilters: () => void
}

const FilterContext = createContext<FilterContextValue | null>(null)

export function FilterProvider({ children }: { children: React.ReactNode }) {
  const [districtId, setDistrictId] = useState('')
  const [roadSegmentId, setRoadSegmentId] = useState('')
  const [days, setDays] = useState(14)
  const [hazardCategory, setHazardCategory] = useState('')

  const resetFilters = () => {
    setDistrictId('')
    setRoadSegmentId('')
    setDays(14)
    setHazardCategory('')
  }

  return (
    <FilterContext.Provider
      value={{
        districtId,
        roadSegmentId,
        days,
        hazardCategory,
        setDistrictId,
        setRoadSegmentId,
        setDays,
        setHazardCategory,
        resetFilters,
      }}
    >
      {children}
    </FilterContext.Provider>
  )
}

export function useFilters() {
  const ctx = useContext(FilterContext)
  if (!ctx) throw new Error('useFilters must be used inside FilterProvider')
  return ctx
}
