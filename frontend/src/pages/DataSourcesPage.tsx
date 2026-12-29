import React, { useEffect, useState } from 'react'
import { Database, ExternalLink, RefreshCw } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import { Badge, Button, Card } from '@/components/ui/primitives'

export function DataSourcesPage() {
  const [data, setData] = useState<any>(null)
  const [syncing, setSyncing] = useState(false)

  const load = () => apiFetch('/api/data-sources').then(setData).catch(() => {})
  useEffect(() => { load() }, [])

  const handleSync = async () => {
    setSyncing(true)
    try {
      await apiFetch('/api/weather/sync', { method: 'POST', body: JSON.stringify({ include_live_open_meteo: true }) })
      await load()
    } finally {
      setSyncing(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <Database className="h-6 w-6 text-cyan-400" />
            Data Sources & Integration Transparency
          </h1>
          <p className="text-xs text-slate-400">
            Honest status of every provider: live public APIs, credential/IP-whitelisted feeds, portal-only agencies, and simulated DEMO records.
          </p>
        </div>
        <Button size="sm" onClick={handleSync} disabled={syncing}>
          <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
          Check & Sync Providers
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {(data?.sources || []).map((s: any) => {
          const badgeCls =
            s.health_status === 'HEALTHY'
              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
              : s.health_status === 'DEMO_ONLY'
                ? 'bg-amber-500/20 text-amber-200 border-amber-400/50'
                : s.health_status === 'NOT_CONFIGURED'
                  ? 'bg-slate-600/20 text-slate-300 border-slate-500/40'
                  : 'bg-sky-500/15 text-sky-300 border-sky-500/40'
          return (
            <Card key={s.id} className="flex flex-col justify-between gap-3">
              <div>
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-1">
                  <Badge className={badgeCls}>{s.health_status}</Badge>
                  <span className="font-mono text-[10px] text-slate-400">{s.official_status}</span>
                </div>
                <h2 className="text-sm font-bold text-slate-100">{s.name}</h2>
                <p className="mt-1 text-xs text-slate-400">{s.notes}</p>
              </div>
              <div className="space-y-1 border-t border-slate-800/80 pt-2 text-[11px] text-slate-400">
                <div>Access: <span className="font-mono text-slate-300">{s.access_model}</span></div>
                <div>Credentials: {s.requires_credentials ? (s.credentials_configured ? 'Configured' : 'Missing (.env)') : 'Not required'}</div>
                <div>Last success: <span className="font-mono">{formatDateTime(s.last_success_at)}</span></div>
                {s.docs_url && (
                  <a href={s.docs_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 pt-1 text-cyan-300 hover:underline">
                    Official docs <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            </Card>
          )
        })}
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-bold text-slate-100">Recent Synchronization Logs</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Records</th>
                <th className="py-2 pr-3">HTTP / ms</th>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(data?.recent_sync_logs || []).length === 0 ? (
                <tr><td colSpan={6} className="py-6 text-center text-slate-500">No sync runs logged yet. Click “Check & Sync Providers”.</td></tr>
              ) : (
                data.recent_sync_logs.map((l: any) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 font-mono text-cyan-300">{l.source_id}</td>
                    <td className="py-2 pr-3"><Badge className="bg-slate-800 text-slate-200 border-slate-700">{l.status}</Badge></td>
                    <td className="py-2 pr-3 font-mono">{l.records_ingested}</td>
                    <td className="py-2 pr-3 font-mono">{l.http_status ?? '—'} / {l.duration_ms ?? '—'}ms</td>
                    <td className="py-2 pr-3 font-mono text-[10px]">{formatDateTime(l.started_at)}</td>
                    <td className="py-2 text-slate-400 max-w-md truncate">{l.error_message || 'OK'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
