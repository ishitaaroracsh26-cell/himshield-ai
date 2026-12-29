import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckSquare, GitCompare, Route, Square } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useRealtime } from '@/context/RealtimeContext'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Select } from '@/components/ui/primitives'
import { ProvenanceBadge } from '@/components/layout/ProvenanceBadge'
import { RiskFactorChart } from '@/components/charts/HazardCharts'

export function CorridorsPage() {
  const { version } = useRealtime()
  const [corridors, setCorridors] = useState<any[]>([])
  const [highwayFilter, setHighwayFilter] = useState('')
  const [compareIds, setCompareIds] = useState<string[]>([])
  const [safetyNotice, setSafetyNotice] = useState('')

  useEffect(() => {
    const q = highwayFilter ? `?highway_code=${encodeURIComponent(highwayFilter)}` : ''
    apiFetch(`/api/corridors${q}`)
      .then((res) => {
        setCorridors(res.corridors || [])
        setSafetyNotice(res.safety_notice || '')
      })
      .catch(() => {})
  }, [highwayFilter, version])

  const toggleCompare = (id: string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 3 ? [...prev, id] : prev,
    )
  }

  const compared = corridors.filter((c) => compareIds.includes(c.id))
  const uniqueHighways = Array.from(new Set(['NH-3', 'NH-5', 'NH-154', 'NH-154A', 'NH-305', 'NH-505', 'NH-707']))

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <Route className="h-6 w-6 text-cyan-400" />
            Mountain Highway Risk Navigator
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Corridor-level closure records, verified incidents, historical landslides, nearby warnings, and uncertainty across Himachal Pradesh NH routes.
          </p>
        </div>
        <div className="w-48">
          <Select value={highwayFilter} onChange={(e) => setHighwayFilter(e.target.value)}>
            <option value="">All Corridors</option>
            {uniqueHighways.map((h) => <option key={h} value={h}>{h}</option>)}
          </Select>
        </div>
      </div>

      {safetyNotice && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{safetyNotice}</span>
        </div>
      )}

      {/* Side-by-side comparison table */}
      {compared.length > 0 && (
        <Card className="border-cyan-500/40">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-bold text-cyan-300">
              <GitCompare className="h-4 w-4" />
              Corridor Comparison ({compared.length}/3 selected — informational only)
            </h2>
            <Button variant="ghost" size="sm" onClick={() => setCompareIds([])}>Clear</Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-4">Metric</th>
                  {compared.map((c) => (
                    <th key={c.id} className="py-2 pr-4 text-slate-100">
                      {c.highway_code}: {c.from_town}–{c.to_town}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                <tr>
                  <td className="py-2 pr-4 text-slate-400">Recorded Status</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-2 pr-4">
                      <Badge className={riskBadgeClass(c.road_status?.status)}>{c.road_status?.status}</Badge>
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2 pr-4 text-slate-400">Relative Index (≠ prob.)</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-2 pr-4 font-mono">
                      {c.risk_assessment?.risk_score ?? 'N/A'}/100 ({c.risk_assessment?.risk_category})
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2 pr-4 text-slate-400">Terrain Susceptibility</td>
                  {compared.map((c) => <td key={c.id} className="py-2 pr-4">{c.terrain_susceptibility}</td>)}
                </tr>
                <tr>
                  <td className="py-2 pr-4 text-slate-400">Verified Incidents / Hist.</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-2 pr-4 font-mono">
                      {c.verified_incidents?.length ?? 0} verified · {c.historical_landslides?.length ?? 0} hist.
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2 pr-4 text-slate-400">Uncertainty / Coverage</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-2 pr-4">
                      {c.risk_assessment?.uncertainty_level} ({c.risk_assessment?.data_completeness_pct}%)
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-[10px] text-slate-400">
            HimShield AI never automatically marks any route as "safe" or recommends unverified alternate highways.
          </p>
        </Card>
      )}

      {/* Corridor Cards */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {corridors.map((c) => {
          const isPicked = compareIds.includes(c.id)
          const ra = c.risk_assessment
          return (
            <Card key={c.id} className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <span className="rounded bg-cyan-500/20 px-2 py-0.5 font-mono text-xs font-bold text-cyan-300">
                      {c.highway_code}
                    </span>
                    <Badge className={riskBadgeClass(c.road_status?.status)}>{c.road_status?.status}</Badge>
                    <ProvenanceBadge provenance={c.road_status?.provenance} isDemo={Boolean(c.road_status?.is_demo)} />
                  </div>
                  <h3 className="text-base font-bold text-slate-100">{c.segment_name}</h3>
                  <p className="text-[11px] text-slate-400">
                    {c.legacy_code ? `${c.legacy_code} · ` : ''}{c.length_km} km · {c.elevation_range_m} · {c.authority}
                  </p>
                </div>
                <button
                  onClick={() => toggleCompare(c.id)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-700 bg-navy-950/70 px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-400"
                >
                  {isPicked ? <CheckSquare className="h-3.5 w-3.5 text-cyan-400" /> : <Square className="h-3.5 w-3.5" />}
                  Compare
                </button>
              </div>

              <p className="rounded-lg border border-slate-800 bg-navy-950/70 p-2.5 text-xs text-slate-300">
                {c.road_status?.summary}
                <span className="mt-1 block font-mono text-[10px] text-slate-500">
                  Last updated: {formatDateTime(c.road_status?.updated_at)}
                </span>
              </p>

              <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                <div className="rounded-lg bg-navy-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Relative Index</div>
                  <div className="font-mono font-bold text-slate-100">{ra?.risk_score ?? 'N/A'}/100</div>
                </div>
                <div className="rounded-lg bg-navy-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Category</div>
                  <div className="font-semibold text-amber-300">{ra?.risk_category}</div>
                </div>
                <div className="rounded-lg bg-navy-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Verified Inc.</div>
                  <div className="font-mono font-bold text-slate-100">{c.verified_incidents?.length ?? 0}</div>
                </div>
                <div className="rounded-lg bg-navy-950/60 p-2">
                  <div className="text-[10px] text-slate-400">Uncertainty</div>
                  <div className="font-semibold text-slate-200">{ra?.uncertainty_level}</div>
                </div>
              </div>

              {ra?.contributing_factors && (
                <div>
                  <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Factor Contributions (Uncalibrated Index ≠ Probability)
                  </p>
                  <RiskFactorChart factors={ra.contributing_factors} height={190} />
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-2 text-[11px] text-slate-400">
                <span>Key stretches: {c.key_passes_tunnels}</span>
                <span>Hist. inventory: {c.historical_landslides?.length ?? 0} pt(s) · Pending: {c.pending_reports_count ?? 0}</span>
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
