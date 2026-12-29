import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, PhoneCall, Route } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Skeleton } from '@/components/ui/primitives'
import { ProvenanceBadge, VerificationBadge } from '@/components/layout/ProvenanceBadge'
import { RainfallTrendChart, RiskFactorChart } from '@/components/charts/HazardCharts'

export function DistrictDetailPage() {
  const { districtId } = useParams<{ districtId: string }>()
  const [data, setData] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!districtId) return
    setData(null)
    apiFetch(`/api/districts/${districtId}`)
      .then(setData)
      .catch((e) => setError(e?.message || 'District not found'))
  }, [districtId])

  if (error) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <Card className="border-red-500/40 text-center">
          <p className="text-red-300">{error}</p>
          <Link to="/districts" className="mt-3 inline-block text-xs text-cyan-300 hover:underline">← Back to districts</Link>
        </Card>
      </div>
    )
  }

  if (!data) {
    return <div className="mx-auto max-w-[1400px] space-y-4 p-6"><Skeleton className="h-24" /><Skeleton className="h-80" /></div>
  }

  const d = data.district
  const ra = data.risk_assessment

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <Link to="/districts" className="mb-2 inline-flex items-center gap-1 text-xs text-cyan-300 hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" /> All 12 Districts
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-extrabold text-slate-100">{d.name} District</h1>
            <Badge className={riskBadgeClass(ra?.risk_category)}>
              {ra?.risk_category} · {ra?.risk_score ?? 'N/A'}/100
            </Badge>
            <ProvenanceBadge isDemo={Boolean(ra?.includes_demo_data)} provenance={ra?.includes_demo_data ? 'DEMO' : 'MODEL_ESTIMATE'} />
          </div>
          <p className="mt-1 text-xs text-slate-400">
            HQ: {d.hq_town} · Area: {d.area_sq_km} km² · Elev: {d.elevation_min_m}–{d.elevation_max_m} m · Mean slope ~{d.mean_slope_deg}°
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-3 py-1.5 font-mono text-xs text-cyan-200">
            <PhoneCall className="h-3.5 w-3.5" />
            DEOC: {d.deoc_phone} (1077)
          </div>
          <Link to={`/copilot?district=${d.id}`}>
            <Button size="sm"><Bot className="h-3.5 w-3.5" /> Ask Copilot about {d.name}</Button>
          </Link>
        </div>
      </div>

      {/* Explainable Risk Summary */}
      <Card className="border-violet-500/25">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-100">Explainable Relative Hazard Assessment (NOT a Probability)</h2>
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <Badge className="bg-slate-800 text-slate-200 border-slate-700">Coverage: {ra?.data_completeness_pct}%</Badge>
            <Badge className="bg-amber-500/15 text-amber-200 border-amber-500/35">Uncertainty: {ra?.uncertainty_level}</Badge>
            <Badge className="bg-slate-800 text-slate-300 border-slate-700">Threshold Cal.: UNAVAILABLE</Badge>
          </div>
        </div>
        <p className="mb-3 text-xs text-slate-300">{ra?.explanation}</p>
        <RiskFactorChart factors={ra?.contributing_factors || []} height={240} />
      </Card>

      {/* Rainfall + Susceptibility & Corridors */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <h2 className="mb-2 text-sm font-bold text-slate-100">30-Day Rainfall & Forecast Trend</h2>
          <RainfallTrendChart data={data.rainfall_trend || []} height={250} />
        </Card>

        <Card className="space-y-3 lg:col-span-5">
          <div>
            <h2 className="text-sm font-bold text-slate-100">Terrain Susceptibility Context</h2>
            <p className="mt-1 text-xs text-slate-300">{d.susceptibility_notes}</p>
          </div>
          <div>
            <h3 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
              <Route className="h-3.5 w-3.5" /> Major Highway Corridors
            </h3>
            <div className="space-y-1.5">
              {(data.corridors || []).map((c: any) => (
                <div key={c.id} className="flex items-center justify-between rounded bg-navy-950/75 px-2.5 py-1.5 text-xs">
                  <span className="text-slate-200">
                    <strong className="font-mono text-cyan-300">{c.highway_code}</strong> · {c.segment_name}
                  </span>
                  <Badge className={riskBadgeClass(c.terrain_susceptibility)}>{c.terrain_susceptibility}</Badge>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>

      {/* Warnings, Incidents, Historical */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <h2 className="mb-2 text-sm font-bold text-slate-100">Active Warnings</h2>
          <div className="space-y-2">
            {(data.warnings || []).length === 0 ? (
              <p className="text-xs text-slate-500">No active warnings loaded.</p>
            ) : data.warnings.map((w: any) => (
              <div key={w.id} className="rounded border border-slate-800 bg-navy-950/70 p-2.5 text-xs">
                <div className="mb-1 flex justify-between gap-1">
                  <Badge className={riskBadgeClass(w.severity_color)}>{w.severity_color}</Badge>
                  <ProvenanceBadge provenance={w.provenance} isDemo={Boolean(w.is_demo)} />
                </div>
                <p className="font-semibold text-slate-100">{w.headline}</p>
                <p className="mt-1 text-[11px] text-slate-400">{w.description}</p>
                <p className="mt-1 font-mono text-[10px] text-slate-500">Valid: {formatDateTime(w.valid_until)}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="mb-2 text-sm font-bold text-slate-100">Reported Incidents</h2>
          <div className="space-y-2">
            {(data.incidents || []).length === 0 ? (
              <p className="text-xs text-slate-500">No reported incidents.</p>
            ) : data.incidents.map((i: any) => (
              <div key={i.id} className="rounded border border-slate-800 bg-navy-950/70 p-2.5 text-xs">
                <div className="mb-1 flex justify-between gap-1">
                  <VerificationBadge status={i.verification_status} />
                  <Badge className={riskBadgeClass(i.severity)}>{i.severity}</Badge>
                </div>
                <p className="font-semibold text-slate-100">{i.title}</p>
                <p className="mt-1 text-[11px] text-slate-400">{i.location_label}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="mb-2 text-sm font-bold text-slate-100">Historical Landslide Records</h2>
          <div className="space-y-2">
            {(data.historical_landslides || []).length === 0 ? (
              <p className="text-xs text-slate-500">No historical records loaded.</p>
            ) : data.historical_landslides.map((h: any) => (
              <div key={h.id} className="rounded border border-slate-800 bg-navy-950/70 p-2.5 text-xs">
                <div className="flex justify-between">
                  <span className="font-semibold text-slate-100">{h.location_name}</span>
                  <span className="font-mono text-purple-300">{h.year}</span>
                </div>
                <p className="text-[11px] text-slate-400">{h.landslide_type} · {h.trigger_factor}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
