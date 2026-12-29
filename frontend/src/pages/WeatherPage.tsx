import React, { useEffect, useState } from 'react'
import { CloudRain, Droplets, RefreshCw, Thermometer, Wind } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Select } from '@/components/ui/primitives'
import { ProvenanceBadge } from '@/components/layout/ProvenanceBadge'
import { RainfallTrendChart } from '@/components/charts/HazardCharts'
import { HP_DISTRICT_NAMES } from '@/lib/constants'

export function WeatherPage() {
  const [data, setData] = useState<any>(null)
  const [districtId, setDistrictId] = useState('')
  const [rainfall, setRainfall] = useState<any[]>([])
  const [syncing, setSyncing] = useState(false)
  const [syncMsg, setSyncMsg] = useState<string | null>(null)

  const load = async () => {
    const q = districtId ? `?district_id=${encodeURIComponent(districtId)}` : ''
    const [ov, rf] = await Promise.all([
      apiFetch(`/api/weather/overview${q}`),
      apiFetch(`/api/weather/rainfall${q ? q + '&' : '?'}days=30`),
    ])
    setData(ov)
    setRainfall(rf.records || [])
  }

  useEffect(() => {
    load().catch(() => {})
  }, [districtId])

  const handleSync = async () => {
    setSyncing(true)
    setSyncMsg(null)
    try {
      const res = await apiFetch('/api/weather/sync', {
        method: 'POST',
        body: JSON.stringify({ source_ids: ['imd', 'open_meteo'], include_live_open_meteo: true }),
      })
      const summary = (res.results || []).map((r: any) => `${r.source_id.toUpperCase()}: ${r.status}`).join(' · ')
      setSyncMsg(summary)
      await load()
    } catch (e: any) {
      setSyncMsg(e?.message || 'Sync error')
    } finally {
      setSyncing(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <CloudRain className="h-6 w-6 text-cyan-400" />
            Weather Intelligence & Rainfall Trends
          </h1>
          <p className="text-xs text-slate-400">
            Official IMD feeds, supplementary Open-Meteo forecasts, and simulated DEMO records are strictly separated — never fabricated or merged.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select className="w-44" value={districtId} onChange={(e) => setDistrictId(e.target.value)}>
            <option value="">All 12 Districts</option>
            {Object.entries(HP_DISTRICT_NAMES).map(([id, n]) => <option key={id} value={id}>{n}</option>)}
          </Select>
          <Button size="sm" onClick={handleSync} disabled={syncing}>
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
            Sync Weather
          </Button>
        </div>
      </div>

      {syncMsg && (
        <div className="rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-3 py-2 font-mono text-xs text-cyan-200">
          Sync result → {syncMsg}
        </div>
      )}

      {/* Provider Separation Banner */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <Card className="border-emerald-500/25">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-emerald-300">Official IMD Feed (api.imd.gov.in)</h2>
            <Badge className="bg-slate-700/60 text-slate-200 border-slate-500/40">
              {data?.imd_source_status?.health_status || 'NOT_CONFIGURED'}
            </Badge>
          </div>
          <p className="mt-1.5 text-xs text-slate-400">
            Requires government/portal registration, API key + JWT Bearer token, and static IP whitelisting.
            When unconfigured, HimShield never fabricates official IMD weather readings.
          </p>
        </Card>

        <Card className="border-sky-500/25">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-sky-300">Open-Meteo (Supplementary Public API)</h2>
            <Badge className="bg-sky-500/15 text-sky-300 border-sky-500/35">
              {data?.open_meteo_source_status?.health_status || 'READY'}
            </Badge>
          </div>
          <p className="mt-1.5 text-xs text-slate-400">
            Public non-key global weather forecast API used strictly as supplementary context — NOT an official IMD warning feed.
          </p>
        </Card>
      </div>

      {/* 30d Chart */}
      <Card>
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-100">
            30-Day Observed / Simulated & Forecast Rainfall {districtId ? `— ${HP_DISTRICT_NAMES[districtId]}` : '(Statewide Avg)'}
          </h2>
          <ProvenanceBadge isDemo={Boolean(data?.demo_mode)} provenance={data?.demo_mode ? 'DEMO' : 'SUPPLEMENTARY'} />
        </div>
        <RainfallTrendChart data={rainfall} height={280} />
      </Card>

      {/* District Weather Grid */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {(data?.districts || []).map((d: any) => {
          const active = d.official_imd || d.supplementary_open_meteo || d.demo_simulated
          return (
            <Card key={d.district_id} className="space-y-2.5">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-100">{d.district_name}</h3>
                  <p className="text-[11px] text-slate-400">{d.hq_town}</p>
                </div>
                {active ? (
                  <ProvenanceBadge provenance={active.provenance} isDemo={Boolean(active.is_demo)} />
                ) : (
                  <ProvenanceBadge provenance="UNKNOWN" />
                )}
              </div>

              {active ? (
                <>
                  <div className="grid grid-cols-3 gap-2 text-center text-xs">
                    <div className="rounded bg-navy-950/70 p-2">
                      <Thermometer className="mx-auto mb-0.5 h-3.5 w-3.5 text-amber-300" />
                      <div className="font-mono font-bold">{active.temperature_c ?? '—'}°C</div>
                    </div>
                    <div className="rounded bg-navy-950/70 p-2">
                      <Droplets className="mx-auto mb-0.5 h-3.5 w-3.5 text-cyan-300" />
                      <div className="font-mono font-bold">{active.humidity_pct ?? '—'}%</div>
                    </div>
                    <div className="rounded bg-navy-950/70 p-2">
                      <Wind className="mx-auto mb-0.5 h-3.5 w-3.5 text-slate-300" />
                      <div className="font-mono font-bold">{active.wind_speed_kmh ?? '—'}</div>
                    </div>
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-400">{active.weather_condition}</span>
                    <span className="font-mono text-cyan-300">24h: {active.precipitation_mm_24h ?? '—'} mm</span>
                  </div>
                  <div className="text-[10px] text-slate-500">
                    Source: {active.source_id} · Updated: {formatDateTime(active.observed_at)}
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-500">No observation available. Run sync or enable demo mode.</p>
              )}

              {(d.warnings || []).length > 0 && (
                <div className="border-t border-slate-800 pt-2">
                  {d.warnings.map((w: any) => (
                    <div key={w.id} className="flex items-center justify-between gap-2 text-[11px]">
                      <Badge className={riskBadgeClass(w.severity_color)}>{w.severity_color}</Badge>
                      <span className="truncate text-slate-300 flex-1">{w.warning_type}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )
        })}
      </div>
    </div>
  )
}
