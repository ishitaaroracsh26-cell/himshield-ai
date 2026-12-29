import React, { useEffect, useState } from 'react'
import { Bell, ShieldCheck } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useRealtime } from '@/context/RealtimeContext'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Card, Select } from '@/components/ui/primitives'
import { ProvenanceBadge, VerificationBadge } from '@/components/layout/ProvenanceBadge'

export function AlertsPage() {
  const { version, connected } = useRealtime()
  const [alerts, setAlerts] = useState<any[]>([])
  const [category, setCategory] = useState('')
  const [severity, setSeverity] = useState('')

  useEffect(() => {
    const p = new URLSearchParams()
    if (category) p.set('category', category)
    if (severity) p.set('severity', severity)
    apiFetch(`/api/alerts?${p.toString()}`).then((r) => setAlerts(r.alerts || [])).catch(() => {})
  }, [category, severity, version])

  return (
    <div className="mx-auto max-w-[1300px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <Bell className="h-6 w-6 text-cyan-400" />
            Alert & Notification Center
          </h1>
          <p className="text-xs text-slate-400">
            Realtime feed ({connected ? 'WebSocket LIVE' : 'reconnecting'}). Model-generated advisories are NEVER disguised as official government warnings.
          </p>
        </div>
        <div className="flex gap-2">
          <Select className="w-48" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            <option value="official_warning">Official Warnings</option>
            <option value="verified_road_closure">Road Closures</option>
            <option value="new_incident">Incident Reports</option>
            <option value="elevated_model_risk">Model Risk Index (Non-Official)</option>
            <option value="data_availability_change">Data Availability</option>
          </Select>
          <Select className="w-36" value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MODERATE">MODERATE</option>
            <option value="INFO">INFO</option>
          </Select>
        </div>
      </div>

      <div className="space-y-3">
        {alerts.length === 0 ? (
          <Card className="py-12 text-center text-xs text-slate-500">No alerts match your current filter.</Card>
        ) : (
          alerts.map((a) => (
            <Card key={a.id} className={a.is_official ? 'border-emerald-500/40' : a.is_demo ? 'border-amber-500/30' : ''}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge className={riskBadgeClass(a.severity)}>{a.severity}</Badge>
                  <Badge className="bg-slate-800 text-slate-300 border-slate-700">
                    {a.alert_category.replace(/_/g, ' ').toUpperCase()}
                  </Badge>
                  <VerificationBadge status={a.verification_status} />
                  {a.is_official ? (
                    <Badge className="bg-emerald-500/20 text-emerald-200 border-emerald-400/50">
                      <ShieldCheck className="h-3 w-3" /> OFFICIAL GOV
                    </Badge>
                  ) : (
                    <ProvenanceBadge
                      isDemo={Boolean(a.is_demo)}
                      provenance={a.alert_category === 'elevated_model_risk' ? 'MODEL_ESTIMATE' : a.is_demo ? 'DEMO' : 'OBSERVED'}
                      label={a.is_demo ? 'DEMO — NOT OFFICIAL' : 'NON-OFFICIAL'}
                    />
                  )}
                </div>
                <span className="font-mono text-[10px] text-slate-500">{formatDateTime(a.created_at)}</span>
              </div>
              <h3 className="mt-2 text-sm font-bold text-slate-100">{a.title}</h3>
              <p className="mt-1 text-xs text-slate-300">{a.message}</p>
              <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-400">
                <span>Location: {a.location_label || 'Statewide'}</span>
                <span>Source: {a.source_name}</span>
                {a.valid_until && <span>Valid until: {formatDateTime(a.valid_until)}</span>}
              </div>
            </Card>
          ))
        )}
      </div>
    </div>
  )
}
