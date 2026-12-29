import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, MapPin, Mountain, PhoneCall } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { riskBadgeClass } from '@/lib/utils'
import { Badge, Card } from '@/components/ui/primitives'
import { ProvenanceBadge } from '@/components/layout/ProvenanceBadge'

export function DistrictsPage() {
  const [districts, setDistricts] = useState<any[]>([])

  useEffect(() => {
    apiFetch('/api/districts').then((r) => setDistricts(r.districts || [])).catch(() => {})
  }, [])

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
          <MapPin className="h-6 w-6 text-cyan-400" />
          District Intelligence (All 12 Districts)
        </h1>
        <p className="text-xs text-slate-400">
          Select any Himachal Pradesh district for weather, warnings, 30-day rainfall trends, road history, susceptibility context, and DEOC emergency lines.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {districts.map((d) => {
          const ra = d.risk_assessment
          return (
            <Link key={d.id} to={`/districts/${d.id}`} className="group">
              <Card className="h-full transition-all hover:border-cyan-400/50 hover:shadow-glowCyan">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-slate-100 group-hover:text-cyan-300">{d.name}</h2>
                    <p className="text-[11px] text-slate-400">{d.hq_town} · {d.division} Div.</p>
                  </div>
                  <Badge className={riskBadgeClass(ra?.risk_category)}>
                    {ra?.risk_category || 'UNKNOWN'}
                  </Badge>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded bg-navy-950/70 p-2">
                    <span className="text-[10px] text-slate-400">Rel. Index (≠ prob.)</span>
                    <div className="font-mono font-bold text-slate-100">{ra?.risk_score ?? 'N/A'}/100</div>
                  </div>
                  <div className="rounded bg-navy-950/70 p-2">
                    <span className="text-[10px] text-slate-400">Coverage</span>
                    <div className="font-mono font-bold text-cyan-300">{ra?.data_completeness_pct ?? 0}%</div>
                  </div>
                </div>

                <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400">
                  <span className="inline-flex items-center gap-1"><Mountain className="h-3 w-3" /> Slope ~{d.mean_slope_deg}°</span>
                  <span>{d.active_incidents_count} inc · {d.historical_landslides_count} hist</span>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-800/80 pt-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 font-mono text-cyan-300">
                    <PhoneCall className="h-3 w-3" /> {d.deoc_phone}
                  </span>
                  <span className="inline-flex items-center gap-1 text-slate-400 group-hover:text-cyan-300">
                    Open <ArrowRight className="h-3 w-3" />
                  </span>
                </div>
                {ra?.includes_demo_data && (
                  <div className="mt-2"><ProvenanceBadge isDemo /></div>
                )}
              </Card>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
