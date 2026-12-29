import React, { useEffect, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import {
  Crosshair,
  Info,
  Layers,
  MapPin,
  Search,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  DEFAULT_MAP_STYLE_URL,
  HIMACHAL_BOUNDS,
  HIMACHAL_CENTER,
  OFFLINE_FALLBACK_STYLE,
} from '@/lib/constants'
import { cn, formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Input } from '@/components/ui/primitives'
import { ProvenanceBadge, VerificationBadge } from '@/components/layout/ProvenanceBadge'

interface LayerToggleState {
  districts: boolean
  terrain: boolean
  roads: boolean
  rainfall: boolean
  historical: boolean
  warnings: boolean
  incidents: boolean
}

interface SelectedFeature {
  kind: 'district' | 'road' | 'incident' | 'historical' | 'warning'
  props: Record<string, any>
}

export function HimachalMap({
  data,
  heightClass = 'h-[640px]',
  compact = false,
  onSelectDistrict,
  focusRoadId,
}: {
  data: any
  heightClass?: string
  compact?: boolean
  onSelectDistrict?: (districtId: string) => void
  focusRoadId?: string | null
}) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const userMarkerRef = useRef<maplibregl.Marker | null>(null)

  const [mapReady, setMapReady] = useState(false)
  const [layersOpen, setLayersOpen] = useState(!compact)
  const [legendOpen, setLegendOpen] = useState(!compact)
  const [searchQuery, setSearchQuery] = useState('')
  const [selected, setSelected] = useState<SelectedFeature | null>(null)
  const [geoMessage, setGeoMessage] = useState<string | null>(null)

  const [visibility, setVisibility] = useState<LayerToggleState>({
    districts: true,
    terrain: true,
    roads: true,
    rainfall: false,
    historical: true,
    warnings: true,
    incidents: true,
  })

  // Initialize MapLibre instance once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: DEFAULT_MAP_STYLE_URL,
      center: HIMACHAL_CENTER,
      zoom: compact ? 6.6 : 7.3,
      minZoom: 5.5,
      maxZoom: 16,
      attributionControl: { compact: true },
    })

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'bottom-right')
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left')

    let fellBack = false
    map.on('error', () => {
      if (!fellBack) {
        fellBack = true
        map.setStyle(OFFLINE_FALLBACK_STYLE as any)
      }
    })

    map.on('load', () => {
      map.fitBounds(HIMACHAL_BOUNDS, { padding: compact ? 24 : 44, duration: 0 })
      setMapReady(true)
    })

    mapRef.current = map
    return () => {
      userMarkerRef.current?.remove()
      map.remove()
      mapRef.current = null
      setMapReady(false)
    }
  }, [compact])

  // Populate / refresh GeoJSON sources and layers when data arrives
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady || !data) return

    const ensureLayers = () => {
      const upsertSource = (id: string, geojson: any, extra: Record<string, any> = {}) => {
        const existing = map.getSource(id) as maplibregl.GeoJSONSource | undefined
        if (existing) {
          existing.setData(geojson)
        } else {
          map.addSource(id, { type: 'geojson', data: geojson, ...extra })
        }
      }

      upsertSource('hp-districts', data.districts)
      upsertSource('hp-terrain', data.terrain_susceptibility)
      upsertSource('hp-roads', data.roads)
      upsertSource('hp-rainfall', data.rainfall)
      upsertSource('hp-historical', data.historical_landslides)
      upsertSource('hp-warnings', data.warnings)
      upsertSource('hp-incidents', data.incidents, {
        cluster: true,
        clusterMaxZoom: 12,
        clusterRadius: 42,
      })

      if (!map.getLayer('districts-fill')) {
        map.addLayer({
          id: 'districts-fill',
          type: 'fill',
          source: 'hp-districts',
          paint: {
            'fill-color': [
              'match', ['get', 'risk_category'],
              'VERY HIGH', 'rgba(239,68,68,0.22)',
              'HIGH', 'rgba(249,115,22,0.18)',
              'MODERATE', 'rgba(245,158,11,0.14)',
              'LOW', 'rgba(20,184,166,0.14)',
              'rgba(100,116,139,0.10)',
            ],
            'fill-opacity': 0.85,
          },
        })
        map.addLayer({
          id: 'districts-outline',
          type: 'line',
          source: 'hp-districts',
          paint: {
            'line-color': 'rgba(56, 189, 248, 0.55)',
            'line-width': 1.25,
          },
        })
        map.addLayer({
          id: 'districts-label',
          type: 'symbol',
          source: 'hp-districts',
          layout: {
            'text-field': ['get', 'name'],
            'text-size': 11,
            'text-allow-overlap': false,
          },
          paint: {
            'text-color': '#cbd5e1',
            'text-halo-color': '#040914',
            'text-halo-width': 1.5,
          },
        })
      }

      if (!map.getLayer('terrain-fill')) {
        map.addLayer({
          id: 'terrain-fill',
          type: 'fill',
          source: 'hp-terrain',
          paint: {
            'fill-color': [
              'match', ['get', 'susceptibility_class'],
              'VERY HIGH', '#dc2626',
              'HIGH', '#ea580c',
              'MODERATE', '#d97706',
              '#0d9488',
            ],
            'fill-opacity': 0.24,
          },
        })
        map.addLayer({
          id: 'terrain-outline',
          type: 'line',
          source: 'hp-terrain',
          paint: {
            'line-color': '#fb923c',
            'line-width': 1.2,
            'line-dasharray': [3, 2],
          },
        })
      }

      if (!map.getLayer('rainfall-circles')) {
        map.addLayer({
          id: 'rainfall-circles',
          type: 'circle',
          source: 'hp-rainfall',
          paint: {
            'circle-radius': ['interpolate', ['linear'], ['get', 'rainfall_24h_mm'], 0, 14, 40, 34, 90, 52],
            'circle-color': ['interpolate', ['linear'], ['get', 'rainfall_24h_mm'], 0, 'rgba(56,189,248,0.18)', 25, 'rgba(6,182,212,0.34)', 55, 'rgba(245,158,11,0.42)', 85, 'rgba(239,68,68,0.46)'],
            'circle-blur': 0.65,
            'circle-stroke-width': 1,
            'circle-stroke-color': 'rgba(56,189,248,0.45)',
          },
        })
      }

      if (!map.getLayer('roads-line')) {
        map.addLayer({
          id: 'roads-line',
          type: 'line',
          source: 'hp-roads',
          layout: { 'line-cap': 'round', 'line-join': 'round' },
          paint: {
            'line-color': [
              'match', ['get', 'road_status'],
              'CLOSED', '#ef4444',
              'RESTRICTED', '#f59e0b',
              'OPEN', '#14b8a6',
              '#94a3b8',
            ],
            'line-width': ['interpolate', ['linear'], ['zoom'], 6, 3.0, 10, 5.2],
            'line-opacity': 0.92,
          },
        })
      }

      if (!map.getLayer('historical-points')) {
        map.addLayer({
          id: 'historical-points',
          type: 'circle',
          source: 'hp-historical',
          paint: {
            'circle-radius': 4.8,
            'circle-color': '#a855f7',
            'circle-stroke-color': '#040914',
            'circle-stroke-width': 1.2,
            'circle-opacity': 0.85,
          },
        })
      }

      if (!map.getLayer('warnings-halo')) {
        map.addLayer({
          id: 'warnings-halo',
          type: 'circle',
          source: 'hp-warnings',
          paint: {
            'circle-radius': 13,
            'circle-color': [
              'match', ['get', 'severity_color'],
              'RED', 'rgba(239,68,68,0.35)',
              'ORANGE', 'rgba(249,115,22,0.35)',
              'YELLOW', 'rgba(245,158,11,0.3)',
              'rgba(20,184,166,0.25)',
            ],
            'circle-stroke-width': 1.5,
            'circle-stroke-color': [
              'match', ['get', 'severity_color'],
              'RED', '#ef4444',
              'ORANGE', '#f97316',
              'YELLOW', '#f59e0b',
              '#14b8a6',
            ],
          },
        })
      }

      if (!map.getLayer('incidents-clusters')) {
        map.addLayer({
          id: 'incidents-clusters',
          type: 'circle',
          source: 'hp-incidents',
          filter: ['has', 'point_count'],
          paint: {
            'circle-color': '#06b6d4',
            'circle-radius': ['step', ['get', 'point_count'], 15, 5, 20, 10, 25],
            'circle-stroke-width': 2,
            'circle-stroke-color': '#e0f2fe',
          },
        })
        map.addLayer({
          id: 'incidents-cluster-count',
          type: 'symbol',
          source: 'hp-incidents',
          filter: ['has', 'point_count'],
          layout: { 'text-field': '{point_count_abbreviated}', 'text-size': 12 },
          paint: { 'text-color': '#040914' },
        })
        map.addLayer({
          id: 'incidents-points',
          type: 'circle',
          source: 'hp-incidents',
          filter: ['!', ['has', 'point_count']],
          paint: {
            'circle-radius': 7,
            'circle-color': [
              'match', ['get', 'verification_status'],
              'verified', '#ef4444',
              'resolved', '#10b981',
              '#f59e0b',
            ],
            'circle-stroke-width': 2,
            'circle-stroke-color': '#ffffff',
          },
        })

        // Click handlers
        map.on('click', 'incidents-clusters', (e) => {
          const features = map.queryRenderedFeatures(e.point, { layers: ['incidents-clusters'] })
          const clusterId = features[0]?.properties?.cluster_id
          const src = map.getSource('hp-incidents') as maplibregl.GeoJSONSource
          if (clusterId != null && src) {
            src.getClusterExpansionZoom(clusterId).then((zoom) => {
              if (zoom != null && features[0].geometry.type === 'Point') {
                map.easeTo({ center: features[0].geometry.coordinates as [number, number], zoom })
              }
            }).catch(() => {})
          }
        })

        map.on('click', 'incidents-points', (e) => {
          const props = e.features?.[0]?.properties
          if (props) setSelected({ kind: 'incident', props: { ...props } })
        })
        map.on('click', 'historical-points', (e) => {
          const props = e.features?.[0]?.properties
          if (props) setSelected({ kind: 'historical', props: { ...props } })
        })
        map.on('click', 'warnings-halo', (e) => {
          const props = e.features?.[0]?.properties
          if (props) setSelected({ kind: 'warning', props: { ...props } })
        })
        map.on('click', 'roads-line', (e) => {
          const props = e.features?.[0]?.properties
          if (props) setSelected({ kind: 'road', props: { ...props } })
        })
        map.on('click', 'districts-fill', (e) => {
          // Only trigger district click if no marker/road on top
          const top = map.queryRenderedFeatures(e.point, {
            layers: ['incidents-points', 'incidents-clusters', 'warnings-halo', 'historical-points', 'roads-line'],
          })
          if (top.length > 0) return
          const props = e.features?.[0]?.properties
          if (props) {
            setSelected({ kind: 'district', props: { ...props } })
            onSelectDistrict?.(props.id)
          }
        })

        for (const lyr of ['incidents-points', 'incidents-clusters', 'historical-points', 'warnings-halo', 'roads-line', 'districts-fill']) {
          map.on('mouseenter', lyr, () => { map.getCanvas().style.cursor = 'pointer' })
          map.on('mouseleave', lyr, () => { map.getCanvas().style.cursor = '' })
        }
      }
    }

    ensureLayers()
  }, [data, mapReady, onSelectDistrict])

  // Sync layer visibility toggles
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady) return
    const setVis = (ids: string[], show: boolean) => {
      for (const id of ids) {
        if (map.getLayer(id)) {
          map.setLayoutProperty(id, 'visibility', show ? 'visible' : 'none')
        }
      }
    }
    setVis(['districts-fill', 'districts-outline', 'districts-label'], visibility.districts)
    setVis(['terrain-fill', 'terrain-outline'], visibility.terrain)
    setVis(['roads-line'], visibility.roads)
    setVis(['rainfall-circles'], visibility.rainfall)
    setVis(['historical-points'], visibility.historical)
    setVis(['warnings-halo'], visibility.warnings)
    setVis(['incidents-clusters', 'incidents-cluster-count', 'incidents-points'], visibility.incidents)
  }, [visibility, mapReady])

  // Optional external focus on road corridor
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady || !focusRoadId || !data?.roads?.features) return
    const feat = data.roads.features.find((f: any) => f.properties?.id === focusRoadId)
    if (feat?.geometry?.coordinates?.length) {
      const bounds = new maplibregl.LngLatBounds()
      for (const coord of feat.geometry.coordinates) bounds.extend(coord as [number, number])
      map.fitBounds(bounds, { padding: 70, maxZoom: 10.5 })
      setSelected({ kind: 'road', props: feat.properties })
    }
  }, [focusRoadId, data, mapReady])

  // Search suggestions across districts and roads
  const searchResults = (() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q || !data) return []
    const hits: Array<{ label: string; sub: string; onPick: () => void }> = []
    for (const f of data.districts?.features || []) {
      const p = f.properties
      if (p.name.toLowerCase().includes(q) || p.hq_town.toLowerCase().includes(q)) {
        hits.push({
          label: `${p.name} District`,
          sub: `HQ: ${p.hq_town} · Index: ${p.risk_score ?? 'N/A'}`,
          onPick: () => {
            const bounds = new maplibregl.LngLatBounds()
            f.geometry.coordinates[0].forEach((c: [number, number]) => bounds.extend(c))
            mapRef.current?.fitBounds(bounds, { padding: 60, maxZoom: 9.5 })
            setSelected({ kind: 'district', props: p })
            setSearchQuery('')
          },
        })
      }
    }
    for (const f of data.roads?.features || []) {
      const p = f.properties
      if (p.highway_code.toLowerCase().includes(q) || p.segment_name.toLowerCase().includes(q)) {
        hits.push({
          label: `${p.highway_code}: ${p.segment_name}`,
          sub: `Status: ${p.road_status} (${p.status_provenance})`,
          onPick: () => {
            const bounds = new maplibregl.LngLatBounds()
            f.geometry.coordinates.forEach((c: [number, number]) => bounds.extend(c))
            mapRef.current?.fitBounds(bounds, { padding: 70, maxZoom: 10.5 })
            setSelected({ kind: 'road', props: p })
            setSearchQuery('')
          },
        })
      }
    }
    return hits.slice(0, 6)
  })()

  // Explicit user-permission geolocation
  const handleLocateMe = () => {
    if (!navigator.geolocation) {
      setGeoMessage('Geolocation is not supported by your browser.')
      return
    }
    setGeoMessage('Requesting location permission…')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords
        userMarkerRef.current?.remove()
        if (mapRef.current) {
          userMarkerRef.current = new maplibregl.Marker({ color: '#22d3ee' })
            .setLngLat([longitude, latitude])
            .setPopup(new maplibregl.Popup().setHTML('<div class="text-xs font-semibold">Your current location</div>'))
            .addTo(mapRef.current)
          mapRef.current.flyTo({ center: [longitude, latitude], zoom: 10.5 })
        }
        setGeoMessage('Location centered (never stored on server).')
        window.setTimeout(() => setGeoMessage(null), 4000)
      },
      () => {
        setGeoMessage('Location permission denied or unavailable.')
        window.setTimeout(() => setGeoMessage(null), 4000)
      },
      { enableHighAccuracy: false, timeout: 8000 },
    )
  }

  const layerItems: Array<{ key: keyof LayerToggleState; label: string; color: string; source: string }> = [
    { key: 'districts', label: 'District Boundaries', color: '#38bdf8', source: 'DEMO_APPROXIMATE' },
    { key: 'roads', label: 'Mountain Highways (NH)', color: '#14b8a6', source: 'DEMO_CORRIDOR_APPROX' },
    { key: 'incidents', label: 'Reported Incidents (Clustered)', color: '#ef4444', source: 'Community + DEMO' },
    { key: 'warnings', label: 'Weather Warning Markers', color: '#f97316', source: 'IMD / DEMO' },
    { key: 'historical', label: 'Historical Landslides', color: '#a855f7', source: 'DEMO Ref Inventory' },
    { key: 'terrain', label: 'Terrain Susceptibility Zones', color: '#ea580c', source: 'DEMO Polygons (non-GSI)' },
    { key: 'rainfall', label: '24h Rainfall Overlay', color: '#06b6d4', source: 'Open-Meteo / DEMO' },
  ]

  return (
    <div className={cn('relative w-full overflow-hidden rounded-xl border border-cyan-500/20 bg-navy-950 shadow-command', heightClass)}>
      <div ref={containerRef} className="h-full w-full" />

      {/* Top-left Search + Locate */}
      <div className="absolute left-3 top-3 z-10 flex w-[calc(100%-96px)] max-w-xs flex-col gap-1.5">
        <div className="relative flex items-center gap-1.5">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search district, town, NH-3, NH-5…"
              className="h-9 border-cyan-500/30 bg-navy-950/90 pl-8 text-xs backdrop-blur-md"
            />
          </div>
          <Button
            size="icon"
            variant="secondary"
            onClick={handleLocateMe}
            title="Use my current location (asks permission)"
            className="h-9 w-9 border-cyan-500/30 bg-navy-950/90"
          >
            <Crosshair className="h-4 w-4 text-cyan-300" />
          </Button>
        </div>

        {searchResults.length > 0 && (
          <div className="rounded-lg border border-cyan-500/30 bg-navy-950/95 p-1 shadow-xl backdrop-blur-md">
            {searchResults.map((hit, i) => (
              <button
                key={i}
                onClick={hit.onPick}
                className="flex w-full flex-col rounded-md px-2.5 py-1.5 text-left hover:bg-cyan-500/15"
              >
                <span className="text-xs font-semibold text-slate-100">{hit.label}</span>
                <span className="text-[10px] text-slate-400">{hit.sub}</span>
              </button>
            ))}
          </div>
        )}

        {geoMessage && (
          <div className="rounded-md border border-cyan-500/30 bg-navy-950/95 px-2.5 py-1 text-[11px] text-cyan-200">
            {geoMessage}
          </div>
        )}
      </div>

      {/* Top-right Controls toggle */}
      <div className="absolute right-3 top-3 z-10 flex items-center gap-1.5">
        <Button
          size="sm"
          variant="secondary"
          onClick={() => setLayersOpen((v) => !v)}
          className="h-8 border-cyan-500/30 bg-navy-950/90 text-xs backdrop-blur-md"
        >
          <Layers className="h-3.5 w-3.5 text-cyan-300" />
          Layers
        </Button>
        {!compact && (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setLegendOpen((v) => !v)}
            className="h-8 border-cyan-500/30 bg-navy-950/90 text-xs backdrop-blur-md"
          >
            <Info className="h-3.5 w-3.5 text-cyan-300" />
            Legend
          </Button>
        )}
      </div>

      {/* Layer Controls Drawer */}
      {layersOpen && (
        <div className="absolute right-3 top-12 z-10 w-64 rounded-xl border border-cyan-500/25 bg-navy-950/92 p-3 shadow-xl backdrop-blur-md">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Map Layers & Sources</span>
            <button onClick={() => setLayersOpen(false)} className="text-slate-400 hover:text-slate-100">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="space-y-1.5">
            {layerItems.map((item) => (
              <label
                key={item.key}
                className="flex cursor-pointer items-start gap-2 rounded-md px-1.5 py-1 hover:bg-slate-800/60"
              >
                <input
                  type="checkbox"
                  checked={visibility[item.key]}
                  onChange={(e) => setVisibility((prev) => ({ ...prev, [item.key]: e.target.checked }))}
                  className="mt-0.5 accent-cyan-400"
                />
                <span className="flex-1 min-w-0">
                  <span className="flex items-center gap-1.5 text-[11px] font-medium text-slate-100">
                    <span className="h-2 w-2 rounded-full" style={{ background: item.color }} />
                    {item.label}
                  </span>
                  <span className="block truncate text-[10px] text-slate-400">{item.source}</span>
                </span>
              </label>
            ))}
          </div>
        </div>
      )}

      {/* Legend */}
      {legendOpen && (
        <div className="absolute bottom-8 left-3 z-10 hidden w-56 rounded-xl border border-slate-700/80 bg-navy-950/90 p-2.5 text-[10px] text-slate-300 backdrop-blur-md sm:block">
          <div className="mb-1.5 font-semibold uppercase tracking-wider text-slate-200">Legend (Relative Index ≠ Prob.)</div>
          <div className="grid grid-cols-2 gap-1">
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-teal-400" /> LOW / OPEN</span>
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-amber-400" /> MOD / RESTR.</span>
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-orange-500" /> HIGH</span>
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-red-500" /> VERY HIGH / CLOSED</span>
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-purple-500" /> Historical</span>
            <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-cyan-400" /> Cluster</span>
          </div>
        </div>
      )}

      {/* Selected Feature Inspector */}
      {selected && (
        <div className="absolute bottom-3 left-3 right-3 z-20 max-w-md rounded-xl border border-cyan-500/35 bg-navy-950/95 p-3.5 shadow-2xl backdrop-blur-md sm:right-auto">
          <div className="mb-2 flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                <Badge className="bg-cyan-500/15 text-cyan-300 border-cyan-500/35">
                  {selected.kind.toUpperCase()}
                </Badge>
                <ProvenanceBadge
                  provenance={selected.props.provenance || selected.props.status_provenance}
                  isDemo={Boolean(selected.props.is_demo === true || selected.props.is_demo === 'true')}
                />
              </div>
              <h4 className="text-sm font-bold text-slate-100">
                {selected.props.title ||
                  selected.props.location_name ||
                  selected.props.headline ||
                  (selected.props.highway_code ? `${selected.props.highway_code}: ${selected.props.segment_name}` : selected.props.name)}
              </h4>
            </div>
            <button onClick={() => setSelected(null)} className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white">
              <X className="h-4 w-4" />
            </button>
          </div>

          {selected.kind === 'district' && (
            <div className="space-y-1.5 text-xs text-slate-300">
              <div className="flex items-center justify-between">
                <span>Relative Index (not prob.):</span>
                <Badge className={riskBadgeClass(selected.props.risk_category)}>
                  {selected.props.risk_score ?? 'N/A'} · {selected.props.risk_category}
                </Badge>
              </div>
              <div className="flex justify-between"><span>24h Rainfall:</span><span className="font-mono">{selected.props.rain_24h_mm ?? 'N/A'} mm</span></div>
              <div className="flex justify-between"><span>Mean Slope:</span><span className="font-mono">~{selected.props.mean_slope_deg}°</span></div>
              <div className="flex justify-between"><span>DEOC Control Room:</span><span className="font-mono text-cyan-300">{selected.props.deoc_phone} (1077)</span></div>
              <Link to={`/districts/${selected.props.id}`} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-cyan-300 hover:underline">
                <MapPin className="h-3.5 w-3.5" /> Open District Intelligence Page →
              </Link>
            </div>
          )}

          {selected.kind === 'road' && (
            <div className="space-y-1.5 text-xs text-slate-300">
              <div className="flex items-center justify-between">
                <span>Corridor Status:</span>
                <Badge className={riskBadgeClass(selected.props.road_status)}>{selected.props.road_status}</Badge>
              </div>
              <p className="text-slate-400">{selected.props.status_summary}</p>
              <div className="flex justify-between"><span>Susceptibility:</span><span className="font-semibold">{selected.props.terrain_susceptibility}</span></div>
              <div className="flex justify-between"><span>Authority:</span><span>{selected.props.authority}</span></div>
              <div className="flex justify-between"><span>Updated:</span><span className="font-mono text-[11px]">{formatDateTime(selected.props.status_updated_at)}</span></div>
            </div>
          )}

          {selected.kind === 'incident' && (
            <div className="space-y-1.5 text-xs text-slate-300">
              <div className="flex items-center gap-2">
                <VerificationBadge status={selected.props.verification_status} />
                <Badge className={riskBadgeClass(selected.props.severity)}>{selected.props.severity}</Badge>
              </div>
              <p className="text-slate-400">{selected.props.description}</p>
              <div className="text-[11px] text-slate-400">
                Observed: {formatDateTime(selected.props.observed_at)} · {selected.props.location_label}
              </div>
            </div>
          )}

          {selected.kind === 'warning' && (
            <div className="space-y-1.5 text-xs text-slate-300">
              <Badge className={riskBadgeClass(selected.props.severity_color)}>
                {selected.props.severity_color} · {selected.props.warning_type}
              </Badge>
              <p className="text-slate-400">{selected.props.description}</p>
              <div className="text-[11px] text-slate-400">Valid until: {formatDateTime(selected.props.valid_until)}</div>
            </div>
          )}

          {selected.kind === 'historical' && (
            <div className="space-y-1 text-xs text-slate-300">
              <div className="flex justify-between"><span>Type:</span><span>{selected.props.landslide_type}</span></div>
              <div className="flex justify-between"><span>Year / Trigger:</span><span>{selected.props.year} · {selected.props.trigger_factor}</span></div>
              <div className="flex justify-between"><span>Elev / Slope:</span><span className="font-mono">{selected.props.elevation_m}m · {selected.props.slope_deg}°</span></div>
              <p className="text-[10px] text-amber-300/90">DEMO inventory point — cross-check with GSI Bhusanket / NRSC Bhuvan.</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
