import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CloudRain,
  Droplets,
  ExternalLink,
  Filter,
  RefreshCw,
  Route,
  ShieldAlert,
  Thermometer,
} from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useFilters } from '@/context/FilterContext'
import { useRealtime } from '@/context/RealtimeContext'
import { HAZARD_CATEGORIES, HP_DISTRICT_NAMES } from '@/lib/constants'
import { formatDateTime, formatRelativeTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Select, Skeleton } from '@/components/ui/primitives'
import { ProvenanceBadge, VerificationBadge } from '@/components/layout/ProvenanceBadge'
import { HimachalMap } from '@/components/map/HimachalMap'
import { DistrictHazardChart, RainfallTrendChart } from '@/components/charts/HazardCharts'

export function CommandCenterPage() {
  const { districtId, roadSegmentId, days, hazardCategory, setDistrictId, setRoadSegmentId, setDays, setHazardCategory, resetFilters } = useFilters()
  const { version } = useRealtime()
  const [overview, setOverview] = useState<any>(null)
  const [mapData, setMapData] = useState<any>(null)
  const [corridors, setCorridors] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [syncing, setSyncing] = useState(false)

  const load = async () => {
    try {
      setError(null)
      const params = new URLSearchParams()
      if (districtId) params.set('district_id', districtId)
      if (roadSegmentId) params.set('road_segment_id', roadSegmentId)
      if (hazardCategory) params.set('hazard_category', hazardCategory)
      params.set('days', String(days))

      const [ov, mp, cr] = await Promise.all([
        apiFetch(`/api/dashboard/overview?${params.toString()}`),
        apiFetch(`/api/map/layers?${params.toString()}`),
        apiFetch('/api/corridors'),
      ])
      setOverview(ov)
      setMapData(mp)
      setCorridors(cr.corridors || [])
    } catch (err: any) {
      setError(err?.message || 'Failed to load command center data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [districtId, roadSegmentId, days, hazardCategory, version])

  const handleRefreshSync = async () => {
    setSyncing(true)
    try {
      await apiFetch('/api/weather/sync', {
        method: 'POST',
        body: JSON.stringify({ include_live_open_meteo: true }),
      })
      await load()
    } catch {
      // handled in UI status
    } finally {
      setSyncing(false)
    }
  }

  if (loading && !overview) {
    return (
      <div className="mx-auto max-w-[1600px] space-y-4 p-4 sm:p-6">
        <Skeleton className="h-16 w-full" />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-28" />)}
        </div>
        <Skeleton className="h-[460px] w-full" />
      </div>
    )
  }

  const k = overview?.kpis || {}

  return (
    <div className="mx-auto max-w-[1600px] space-y-5 p-4 sm:p-6">
      {/* Header & Global Filters */}
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <span className="inline-flex h-2 w-2 rounded-full bg-cyan-400 animate-pulse-slow" />
            <span className="font-mono text-[11px] uppercase tracking-widest text-cyan-300">
              Himachal Pradesh Hazard Command Center
            </span>
            {overview?.demo_mode && <ProvenanceBadge isDemo label="DEMO MODE ACTIVE" />}
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-100 sm:text-3xl">
            HIMSHIELD <span className="text-cyan-400">AI</span>
          </h1>
          <p className="mt-0.5 text-xs text-slate-400 sm:text-sm">
            Last successful sync:{' '}
            <span className="font-mono text-slate-200">
              {overview?.last_successful_sync_at ? formatRelativeTime(overview.last_successful_sync_at) : 'No live sync yet'}
            </span>
            {' · '}Coverage:{' '}
            <span className="font-mono text-cyan-300">{k.risk_assessment_coverage_pct ?? 0}%</span> ({k.districts_assessed ?? 0}/{k.total_districts ?? 12} districts)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={handleRefreshSync} disabled={syncing}>
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing Feeds…' : 'Sync Public Feeds'}
          </Button>
          <Link to="/map">
            <Button size="sm">
              Full GIS Map <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      </div>

      {/* Filters Bar */}
      <Card className="p-3">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
          <div className="flex items-center gap-2 text-xs font-semibold text-cyan-300 lg:hidden">
            <Filter className="h-3.5 w-3.5" /> Filters
          </div>
          <Select value={districtId} onChange={(e) => setDistrictId(e.target.value)} aria-label="Filter by district">
            <option value="">All 12 Districts</option>
            {Object.entries(HP_DISTRICT_NAMES).map(([id, name]) => (
              <option key={id} value={id}>{name}</option>
            ))}
          </Select>
          <Select value={roadSegmentId} onChange={(e) => setRoadSegmentId(e.target.value)} aria-label="Filter by highway corridor">
            <option value="">All NH Corridors</option>
            {corridors.map((c) => (
              <option key={c.id} value={c.id}>{c.highway_code} — {c.segment_name.slice(0, 32)}</option>
            ))}
          </Select>
          <Select value={hazardCategory} onChange={(e) => setHazardCategory(e.target.value)} aria-label="Filter by hazard category">
            <option value="">All Hazard Categories</option>
            {HAZARD_CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </Select>
          <Select value={String(days)} onChange={(e) => setDays(Number(e.target.value))} aria-label="Time period">
            <option value="7">Last 7 Days + Forecast</option>
            <option value="14">Last 14 Days + Forecast</option>
            <option value="30">Last 30 Days + Forecast</option>
          </Select>
          <Button variant="ghost" size="sm" className="h-9 border border-slate-700/70" onClick={resetFilters}>
            Reset Filters
          </Button>
        </div>
      </Card>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <Card className="relative overflow-hidden">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Weather Warnings</span>
            <AlertTriangle className="h-4 w-4 text-orange-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-100">{k.active_warnings_count ?? 0}</span>
            <span className="text-[11px] text-slate-400">
              {k.official_warnings_count ?? 0} IMD · {k.demo_warnings_count ?? 0} DEMO
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">
            {k.official_warnings_count > 0 ? 'Official IMD feed connected' : 'IMD API not configured (DEMO shown)'}
          </p>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Verified Landslides / Rockfall</span>
            <ShieldAlert className="h-4 w-4 text-red-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-100">{k.active_landslide_incidents ?? 0}</span>
            <span className="text-[11px] text-amber-300">+{k.pending_unverified_reports ?? 0} pending</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">Unverified community reports separated</p>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Affected NH Corridors</span>
            <Route className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-100">{k.affected_road_corridors ?? 0}</span>
            <span className="text-[11px] text-red-300">{k.closed_road_corridors ?? 0} closed</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">Closed or restricted status records</p>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Peak 24h Rainfall</span>
            <CloudRain className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-slate-100">
              {k.peak_24h_rainfall_mm != null ? k.peak_24h_rainfall_mm : '—'}
            </span>
            <span className="text-xs text-slate-400">mm</span>
          </div>
          <div className="mt-1 flex items-center gap-3 text-[11px] text-slate-400">
            <span className="inline-flex items-center gap-1"><Thermometer className="h-3 w-3" /> {k.avg_temperature_c ?? '—'}°C</span>
            <span className="inline-flex items-center gap-1"><Droplets className="h-3 w-3" /> {k.avg_humidity_pct ?? '—'}%</span>
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Assessment Coverage</span>
            <Activity className="h-4 w-4 text-teal-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-teal-300">{k.risk_assessment_coverage_pct ?? 0}%</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">Uncalibrated relative index (≠ prob.)</p>
        </Card>
      </div>

      {/* Map + Warnings Split */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <HimachalMap data={mapData} heightClass="h-[460px]" compact focusRoadId={roadSegmentId || null} />
        </div>

        <Card className="flex flex-col xl:col-span-4 max-h-[460px]">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-100">Active Advisories & Warnings</h2>
            <Link to="/weather" className="text-xs text-cyan-300 hover:underline">View all</Link>
          </div>
          <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
            {(overview?.warnings || []).length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                No active warnings loaded. Connect IMD API credentials for official real-time bulletins.
              </p>
            ) : (
              overview.warnings.map((w: any) => (
                <div key={w.id} className="rounded-lg border border-slate-800 bg-navy-950/75 p-3">
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                    <Badge className={riskBadgeClass(w.severity_color)}>
                      {w.severity_color} · {HP_DISTRICT_NAMES[w.district_id] || w.district_id}
                    </Badge>
                    <ProvenanceBadge provenance={w.provenance} isDemo={Boolean(w.is_demo)} />
                  </div>
                  <p className="text-xs font-semibold text-slate-100">{w.headline}</p>
                  <p className="mt-1 text-[11px] text-slate-400 line-clamp-2">{w.description}</p>
                  <p className="mt-1.5 font-mono text-[10px] text-slate-500">
                    Valid until: {formatDateTime(w.valid_until)}
                  </p>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <div className="mb-2 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-100">Rainfall Observations & Forecast</h2>
              <p className="text-[11px] text-slate-400">
                {districtId ? HP_DISTRICT_NAMES[districtId] : 'Statewide district average'} · Source labelled per series
              </p>
            </div>
            <ProvenanceBadge isDemo={overview?.demo_mode} provenance={overview?.demo_mode ? 'DEMO' : 'SUPPLEMENTARY'} />
          </div>
          <RainfallTrendChart data={overview?.rainfall_trend || []} height={250} />
        </Card>

        <Card>
          <div className="mb-2 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-100">District Relative Hazard Index</h2>
              <p className="text-[11px] text-slate-400">
                Transparent baseline heuristic (0–100) — NOT calibrated probability
              </p>
            </div>
            <ProvenanceBadge provenance="MODEL_ESTIMATE" />
          </div>
          <DistrictHazardChart districts={overview?.district_overview || []} height={250} />
        </Card>
      </div>

      {/* Bottom Row: Recent Incidents + Source Health + Emergency Links */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-100">Recent Incident Reports</h2>
            <Link to="/incidents" className="text-xs text-cyan-300 hover:underline">Submit / Track</Link>
          </div>
          <div className="space-y-2">
            {(overview?.recent_incidents || []).slice(0, 5).map((inc: any) => (
              <div key={inc.id} className="rounded-lg border border-slate-800/90 bg-navy-950/70 p-2.5">
                <div className="flex flex-wrap items-center justify-between gap-1">
                  <span className="text-xs font-semibold text-slate-100">{inc.title}</span>
                  <VerificationBadge status={inc.verification_status} />
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                  <span>{inc.location_label || HP_DISTRICT_NAMES[inc.district_id] || inc.district_id}</span>
                  <span className="font-mono">{formatRelativeTime(inc.observed_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-100">Data Source Health</h2>
            <Link to="/sources" className="text-xs text-cyan-300 hover:underline">Details</Link>
          </div>
          <div className="space-y-2">
            {(overview?.data_sources_summary || []).slice(0, 7).map((s: any) => {
              const cls =
                s.health_status === 'HEALTHY'
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35'
                  : s.health_status === 'DEMO_ONLY'
                    ? 'bg-amber-500/15 text-amber-200 border-amber-500/35'
                    : s.health_status === 'DEGRADED'
                      ? 'bg-sky-500/15 text-sky-300 border-sky-500/35'
                      : 'bg-slate-600/20 text-slate-300 border-slate-500/35'
              return (
                <div key={s.id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-navy-950/60 px-2.5 py-1.5 text-xs">
                  <span className="truncate text-slate-200">{s.name}</span>
                  <Badge className={cls}>{s.health_status}</Badge>
                </div>
              )
            })}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-bold text-slate-100">Emergency & Official Authorities</h2>
          <div className="mb-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg border border-rose-500/35 bg-rose-500/10 p-2">
              <div className="font-mono text-lg font-extrabold text-rose-300">112</div>
              <div className="text-[10px] text-rose-200/80">Emergency</div>
            </div>
            <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-2">
              <div className="font-mono text-lg font-extrabold text-amber-300">1070</div>
              <div className="text-[10px] text-amber-200/80">HP SEOC</div>
            </div>
            <div className="rounded-lg border border-cyan-500/35 bg-cyan-500/10 p-2">
              <div className="font-mono text-lg font-extrabold text-cyan-300">1077</div>
              <div className="text-[10px] text-cyan-200/80">Dist. DEOC</div>
            </div>
          </div>
          <div className="space-y-1.5">
            {(overview?.emergency_contacts?.official_links || []).map((lnk: any) => (
              <a
                key={lnk.url}
                href={lnk.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950/70 px-2.5 py-1.5 text-xs text-cyan-300 hover:border-cyan-500/40"
              >
                <span>{lnk.label}</span>
                <ExternalLink className="h-3 w-3 shrink-0" />
              </a>
            ))}
          </div>
          <p className="mt-3 text-[10px] text-slate-500">{overview?.disclaimer}</p>
        </Card>
      </div>
    </div>
  )
}
