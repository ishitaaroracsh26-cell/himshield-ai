import React, { useEffect, useState } from 'react'
import { Map as MapIcon, Route } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useRealtime } from '@/context/RealtimeContext'
import { riskBadgeClass } from '@/lib/utils'
import { Badge, Card } from '@/components/ui/primitives'
import { ProvenanceBadge } from '@/components/layout/ProvenanceBadge'
import { HimachalMap } from '@/components/map/HimachalMap'

export function GisMapPage() {
  const { version } = useRealtime()
  const [mapData, setMapData] = useState<any>(null)
  const [focusRoadId, setFocusRoadId] = useState<string | null>(null)

  useEffect(() => {
    apiFetch('/api/map/layers').then(setMapData).catch(() => {})
  }, [version])

  const roads = mapData?.roads?.features || []

  return (
    <div className="mx-auto max-w-[1600px] space-y-4 p-4 sm:p-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-extrabold text-slate-100">
            <MapIcon className="h-5 w-5 text-cyan-400" />
            Interactive Himachal Pradesh GIS Hazard Map
          </h1>
          <p className="text-xs text-slate-400">
            District boundaries, NH corridors, clustered incidents, historical landslides, terrain polygons, weather warnings & rainfall overlays.
          </p>
        </div>
        <ProvenanceBadge isDemo={Boolean(mapData?.demo_mode)} provenance={mapData?.demo_mode ? 'DEMO' : 'SUPPLEMENTARY'} />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-9">
          <HimachalMap data={mapData} heightClass="h-[calc(100vh-220px)] min-h-[540px]" focusRoadId={focusRoadId} />
        </div>

        <Card className="flex flex-col xl:col-span-3 max-h-[calc(100vh-220px)] min-h-[420px]">
          <div className="mb-3 flex items-center gap-2">
            <Route className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-bold text-slate-100">Quick Focus: NH Corridors</h2>
          </div>
          <div className="flex-1 space-y-2 overflow-y-auto pr-1">
            {roads.map((f: any) => {
              const p = f.properties
              return (
                <button
                  key={p.id}
                  onClick={() => setFocusRoadId(p.id)}
                  className={`w-full rounded-lg border p-2.5 text-left transition-all ${
                    focusRoadId === p.id
                      ? 'border-cyan-400/60 bg-cyan-500/12'
                      : 'border-slate-800 bg-navy-950/70 hover:border-cyan-500/35'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-cyan-300">{p.highway_code}</span>
                    <Badge className={riskBadgeClass(p.road_status)}>{p.road_status}</Badge>
                  </div>
                  <p className="mt-1 text-xs font-medium text-slate-200">{p.segment_name}</p>
                  <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400">
                    <span>{p.length_km} km</span>
                    <span>Index: {p.risk_score ?? 'N/A'} ({p.risk_category})</span>
                  </div>
                </button>
              )
            })}
          </div>
          <p className="mt-3 text-[10px] text-amber-300/80">
            Map geometries & susceptibility polygons labelled DEMO are approximate visualizations, not survey-grade GSI/NRSC GIS layers.
          </p>
        </Card>
      </div>
    </div>
  )
}
