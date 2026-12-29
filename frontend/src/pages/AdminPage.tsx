import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { RefreshCw, ShieldCheck } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Select, Switch } from '@/components/ui/primitives'
import { VerificationBadge } from '@/components/layout/ProvenanceBadge'

type AdminTab = 'moderation' | 'users' | 'sources' | 'model' | 'rules' | 'audit'

export function AdminPage() {
  const { user, hasRole } = useAuth()
  const [tab, setTab] = useState<AdminTab>('moderation')
  const [overview, setOverview] = useState<any>(null)
  const [incidents, setIncidents] = useState<any[]>([])
  const [users, setUsers] = useState<any[]>([])
  const [syncData, setSyncData] = useState<any>(null)
  const [auditLogs, setAuditLogs] = useState<any[]>([])
  const [msg, setMsg] = useState<string | null>(null)

  const canAccess = hasRole('admin', 'moderator', 'analyst')

  const loadAll = async () => {
    if (!canAccess) return
    const [ov, inc] = await Promise.all([
      apiFetch('/api/admin/overview'),
      apiFetch('/api/incidents'),
    ])
    setOverview(ov)
    setIncidents(inc.incidents || [])
    if (hasRole('admin', 'analyst')) {
      apiFetch('/api/admin/sync-logs').then(setSyncData).catch(() => {})
    }
    if (hasRole('admin')) {
      apiFetch('/api/admin/users').then((r) => setUsers(r.users || [])).catch(() => {})
      apiFetch('/api/admin/audit-logs').then((r) => setAuditLogs(r.audit_logs || [])).catch(() => {})
    }
  }

  useEffect(() => { loadAll().catch(() => {}) }, [user])

  if (!canAccess) {
    return (
      <div className="mx-auto max-w-xl p-8">
        <Card className="border-amber-500/40 text-center space-y-3">
          <ShieldCheck className="mx-auto h-8 w-8 text-amber-400" />
          <h1 className="text-lg font-bold text-slate-100">Admin / Moderator Access Required</h1>
          <p className="text-xs text-slate-400">
            Sign in with a moderator, analyst, or admin account to access this console.
          </p>
          <Link to="/auth"><Button size="sm">Sign In</Button></Link>
        </Card>
      </div>
    )
  }

  const moderate = async (id: string, status: string) => {
    setMsg(null)
    await apiFetch(`/api/incidents/${id}/moderate`, {
      method: 'PATCH',
      body: JSON.stringify({ verification_status: status, moderation_notes: `Reviewed via Admin Console (${status})` }),
    })
    setMsg(`Incident ${id} updated to ${status.toUpperCase()}.`)
    await loadAll()
  }

  const toggleDemoMode = async (enabled: boolean) => {
    await apiFetch('/api/admin/demo-mode', { method: 'PATCH', body: JSON.stringify({ enabled }) })
    setMsg(`Demo mode ${enabled ? 'ENABLED' : 'DISABLED'}.`)
    await loadAll()
  }

  const updateUserRole = async (uid: string, role: string) => {
    await apiFetch(`/api/admin/users/${uid}/role`, { method: 'PATCH', body: JSON.stringify({ role }) })
    setMsg(`Updated user role to ${role}.`)
    await loadAll()
  }

  const toggleRule = async (ruleId: string, enabled: boolean) => {
    await apiFetch(`/api/admin/alert-rules/${ruleId}`, { method: 'PATCH', body: JSON.stringify({ is_enabled: enabled }) })
    await loadAll()
  }

  const toggleSource = async (sid: string, enabled: boolean) => {
    await apiFetch(`/api/admin/data-sources/${sid}`, { method: 'PATCH', body: JSON.stringify({ is_enabled: enabled }) })
    await loadAll()
  }

  const triggerRecompute = async () => {
    const r = await apiFetch('/api/admin/risk/recompute', { method: 'POST' })
    setMsg(`Recomputed ${r.counts.districts} district & ${r.counts.corridors} corridor assessments.`)
  }

  const tabs: Array<{ id: AdminTab; label: string }> = [
    { id: 'moderation', label: `Moderation (${overview?.counts?.pending_reports ?? 0})` },
    ...(hasRole('admin') ? [{ id: 'users' as const, label: 'Users & Roles' }] : []),
    ...(hasRole('admin', 'analyst') ? [{ id: 'sources' as const, label: 'Data Sources & Sync' }] : []),
    { id: 'model', label: 'Risk Model Review' },
    ...(hasRole('admin') ? [{ id: 'rules' as const, label: 'Alert Rules & Demo' }] : []),
    ...(hasRole('admin') ? [{ id: 'audit' as const, label: 'Audit Logs' }] : []),
  ]

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <ShieldCheck className="h-6 w-6 text-amber-400" />
            Admin & Moderation Console
          </h1>
          <p className="text-xs text-slate-400">Role: <span className="font-mono text-cyan-300 uppercase">{user?.role}</span> · All privileged mutations are audit logged.</p>
        </div>
        {hasRole('admin') && (
          <div className="flex items-center gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs">
            <span className="font-semibold text-amber-200">Demo Mode</span>
            <Switch checked={Boolean(overview?.demo_mode)} onCheckedChange={toggleDemoMode} label="Toggle demo mode" />
          </div>
        )}
      </div>

      {msg && <div className="rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200">{msg}</div>}

      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <Button key={t.id} size="sm" variant={tab === t.id ? 'default' : 'secondary'} onClick={() => setTab(t.id)}>
            {t.label}
          </Button>
        ))}
      </div>

      {tab === 'moderation' && (
        <div className="space-y-2.5">
          {incidents.map((inc) => (
            <Card key={inc.id} className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <VerificationBadge status={inc.verification_status} />
                  <Badge className={riskBadgeClass(inc.severity)}>{inc.severity}</Badge>
                  <span className="font-mono text-[10px] text-slate-500">{formatDateTime(inc.observed_at)}</span>
                </div>
                <p className="text-sm font-bold text-slate-100">{inc.title}</p>
                <p className="text-xs text-slate-400">{inc.description}</p>
              </div>
              <div className="flex shrink-0 flex-wrap gap-1.5">
                <Button size="sm" variant="default" onClick={() => moderate(inc.id, 'verified')}>Verify</Button>
                <Button size="sm" variant="secondary" onClick={() => moderate(inc.id, 'resolved')}>Resolve</Button>
                <Button size="sm" variant="destructive" onClick={() => moderate(inc.id, 'rejected')}>Reject</Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === 'users' && hasRole('admin') && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Email</th>
                <th className="py-2 pr-4">Role</th>
                <th className="py-2">Last Login</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-2.5 pr-4 font-semibold text-slate-100">{u.full_name}</td>
                  <td className="py-2.5 pr-4 font-mono text-slate-300">{u.email}</td>
                  <td className="py-2.5 pr-4">
                    <Select
                      className="h-8 w-36 text-xs"
                      value={u.role}
                      disabled={u.id === user?.id}
                      onChange={(e) => updateUserRole(u.id, e.target.value)}
                    >
                      <option value="citizen">citizen</option>
                      <option value="moderator">moderator</option>
                      <option value="analyst">analyst</option>
                      <option value="admin">admin</option>
                    </Select>
                  </td>
                  <td className="py-2.5 font-mono text-[10px] text-slate-400">{formatDateTime(u.last_login_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {tab === 'sources' && syncData && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button size="sm" onClick={async () => { await apiFetch('/api/admin/sync', { method: 'POST', body: JSON.stringify({ include_live_open_meteo: true }) }); await loadAll() }}>
              <RefreshCw className="h-3.5 w-3.5" /> Run Full Provider Sync
            </Button>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {(syncData.sources || []).map((s: any) => (
              <Card key={s.id} className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-bold text-slate-100">{s.name}</div>
                  <div className="text-[11px] text-slate-400">{s.health_status} · {s.access_model}</div>
                </div>
                {hasRole('admin') && (
                  <Switch checked={Boolean(s.is_enabled)} onCheckedChange={(v) => toggleSource(s.id, v)} label={`Enable ${s.name}`} />
                )}
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === 'model' && (
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-100">Risk Model Performance & Scientific Honesty Review</h2>
            {hasRole('admin', 'analyst') && (
              <Button size="sm" onClick={triggerRecompute}>Recompute & Persist All Assessments</Button>
            )}
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
            <div className="rounded-lg bg-navy-950/75 p-3">
              <div className="text-slate-400">Active Engine</div>
              <div className="mt-1 font-mono font-bold text-cyan-300">{overview?.ml_model_status?.active_model}</div>
            </div>
            <div className="rounded-lg bg-navy-950/75 p-3">
              <div className="text-slate-400">ML Status</div>
              <div className="mt-1 font-mono font-bold text-amber-300">{overview?.ml_model_status?.status}</div>
            </div>
            <div className="rounded-lg bg-navy-950/75 p-3">
              <div className="text-slate-400">Probability Calibrated?</div>
              <div className="mt-1 font-mono font-bold text-rose-300">FALSE (Relative Index Only)</div>
            </div>
          </div>
          <p className="text-xs text-slate-300">{overview?.ml_model_status?.explanation}</p>
        </Card>
      )}

      {tab === 'rules' && hasRole('admin') && (
        <div className="space-y-3">
          {(overview?.alert_rules || []).map((r: any) => (
            <Card key={r.id} className="flex items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-slate-100">{r.name}</span>
                  <Badge className={riskBadgeClass(r.severity_output)}>{r.severity_output}</Badge>
                </div>
                <p className="mt-1 font-mono text-[11px] text-slate-400">
                  Type: {r.rule_type} · Email notify: {r.email_notify ? 'ON (SMTP required)' : 'OFF'}
                </p>
              </div>
              <Switch checked={Boolean(r.is_enabled)} onCheckedChange={(v) => toggleRule(r.id, v)} label={r.name} />
            </Card>
          ))}
        </div>
      )}

      {tab === 'audit' && hasRole('admin') && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Entity</th>
                <th className="py-2">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2 pr-3 font-mono text-[10px] text-slate-400">{formatDateTime(l.created_at)}</td>
                  <td className="py-2 pr-3">{l.actor_email} <span className="text-slate-500">({l.actor_role})</span></td>
                  <td className="py-2 pr-3 font-mono text-cyan-300">{l.action}</td>
                  <td className="py-2 pr-3 font-mono text-slate-300">{l.entity_type}:{l.entity_id}</td>
                  <td className="py-2 font-mono text-[10px] text-slate-500">{l.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
