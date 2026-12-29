import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ImagePlus, ShieldAlert } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { HAZARD_CATEGORIES, HP_DISTRICT_NAMES } from '@/lib/constants'
import { incidentFormSchema } from '@/lib/schemas'
import { formatDateTime, riskBadgeClass } from '@/lib/utils'
import { Badge, Button, Card, Input, Select, Textarea } from '@/components/ui/primitives'
import { ProvenanceBadge, VerificationBadge } from '@/components/layout/ProvenanceBadge'
import { LocationPickerMap } from '@/components/map/LocationPickerMap'

export function IncidentsPage() {
  const { user } = useAuth()
  const { version } = useRealtime()
  const [incidents, setIncidents] = useState<any[]>([])
  const [corridors, setCorridors] = useState<any[]>([])
  const [tab, setTab] = useState<'all' | 'mine'>('all')

  const [category, setCategory] = useState('landslide')
  const [severity, setSeverity] = useState('MODERATE')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [districtId, setDistrictId] = useState('mandi')
  const [roadSegmentId, setRoadSegmentId] = useState('')
  const [locationLabel, setLocationLabel] = useState('')
  const [lat, setLat] = useState(31.674)
  const [lon, setLon] = useState(77.053)
  const [observedAt, setObservedAt] = useState(() => new Date().toISOString().slice(0, 16))
  const [contactPref, setContactPref] = useState<'none' | 'email' | 'phone'>('none')
  const [reporterContact, setReporterContact] = useState('')
  const [photo, setPhoto] = useState<File | null>(null)

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const load = async () => {
    try {
      const [inc, cor] = await Promise.all([
        apiFetch(`/api/incidents${tab === 'mine' ? '?mine_only=true' : ''}`),
        apiFetch('/api/corridors'),
      ])
      setIncidents(inc.incidents || [])
      setCorridors(cor.corridors || [])
    } catch {
      // handled silently
    }
  }

  useEffect(() => {
    load()
  }, [tab, version, user])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSuccess(null)

    const parsed = incidentFormSchema.safeParse({
      category,
      severity,
      title,
      description,
      district_id: districtId || undefined,
      road_segment_id: roadSegmentId || undefined,
      location_label: locationLabel || undefined,
      lat: Number(lat),
      lon: Number(lon),
      observed_at: new Date(observedAt).toISOString(),
      contact_preference: contactPref,
      reporter_contact: contactPref === 'none' ? undefined : reporterContact,
    })
    if (!parsed.success) {
      setError(parsed.error.issues.map((i) => i.message).join(' · '))
      return
    }

    setSubmitting(true)
    try {
      const created = await apiFetch('/api/incidents', {
        method: 'POST',
        body: JSON.stringify(parsed.data),
      })
      const incId = created.incident?.id
      if (photo && incId) {
        const fd = new FormData()
        fd.append('file', photo)
        await apiFetch(`/api/incidents/${incId}/media`, { method: 'POST', body: fd })
      }
      setSuccess('Incident submitted! It is marked UNVERIFIED / PENDING until reviewed by a moderator.')
      setTitle('')
      setDescription('')
      setLocationLabel('')
      setPhoto(null)
      setTab('mine')
      await load()
    } catch (err: any) {
      setError(err?.message || 'Submission failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-5 p-4 sm:p-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
          <ShieldAlert className="h-6 w-6 text-cyan-400" />
          Incident Reporting & Community Verification
        </h1>
        <p className="text-xs text-slate-400">
          Community observations are ALWAYS marked <strong>UNVERIFIED / PENDING</strong> until reviewed by an authorized moderator.
          In emergencies call <strong>112</strong> or <strong>1070 / 1077</strong> first!
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Reporting Form */}
        <Card className="xl:col-span-5">
          <h2 className="mb-3 text-sm font-bold text-slate-100">Submit Hazard Observation</h2>

          {!user ? (
            <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-4 text-center text-xs text-slate-200">
              <p className="mb-3">Registered users can submit geo-tagged incident reports and track moderator verification status.</p>
              <Link to="/auth"><Button size="sm">Sign In / Register to Report</Button></Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-3">
              {error && <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-200">{error}</div>}
              {success && (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-200">
                  <CheckCircle2 className="h-4 w-4 shrink-0" /> {success}
                </div>
              )}

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">Category</label>
                  <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                    {HAZARD_CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                  </Select>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">Perceived Severity</label>
                  <Select value={severity} onChange={(e) => setSeverity(e.target.value)}>
                    <option value="LOW">LOW</option>
                    <option value="MODERATE">MODERATE</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </Select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">Brief Headline</label>
                <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Loose boulders near Pandoh 6-Mile curve" required />
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">Observation Details</label>
                <Textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Describe road obstruction, runoff, visible cracks, or debris size…" required />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">District</label>
                  <Select value={districtId} onChange={(e) => setDistrictId(e.target.value)}>
                    {Object.entries(HP_DISTRICT_NAMES).map(([id, n]) => <option key={id} value={id}>{n}</option>)}
                  </Select>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">Highway Corridor (Optional)</label>
                  <Select value={roadSegmentId} onChange={(e) => setRoadSegmentId(e.target.value)}>
                    <option value="">None / Local Road</option>
                    {corridors.map((c) => <option key={c.id} value={c.id}>{c.highway_code} — {c.from_town}–{c.to_town}</option>)}
                  </Select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">Location Description</label>
                <Input value={locationLabel} onChange={(e) => setLocationLabel(e.target.value)} placeholder="Landmark / km marker" />
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">
                  Pin Exact Location ({lat.toFixed(4)}, {lon.toFixed(4)})
                </label>
                <LocationPickerMap lat={lat} lon={lon} onPick={(a, b) => { setLat(a); setLon(b) }} />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">Time Observed</label>
                  <Input type="datetime-local" value={observedAt} onChange={(e) => setObservedAt(e.target.value)} required />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-300">Contact Preference</label>
                  <Select value={contactPref} onChange={(e) => setContactPref(e.target.value as any)}>
                    <option value="none">None (Anonymous to public)</option>
                    <option value="email">Email (Moderator only)</option>
                    <option value="phone">Phone (Moderator only)</option>
                  </Select>
                </div>
              </div>

              {contactPref !== 'none' && (
                <Input
                  value={reporterContact}
                  onChange={(e) => setReporterContact(e.target.value)}
                  placeholder={contactPref === 'email' ? 'your@email.com' : '+91-XXXXXXXXXX'}
                />
              )}

              <div>
                <label className="mb-1 flex items-center gap-1.5 text-[11px] font-medium text-slate-300">
                  <ImagePlus className="h-3.5 w-3.5 text-cyan-300" />
                  Optional Image Evidence (JPEG/PNG/WEBP, max 5 MB)
                </label>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => setPhoto(e.target.files?.[0] || null)}
                  className="block w-full text-xs text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-cyan-500/20 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-cyan-200 hover:file:bg-cyan-500/30"
                />
              </div>

              <Button type="submit" disabled={submitting} className="w-full">
                {submitting ? 'Submitting Report…' : 'Submit Incident Report (Unverified)'}
              </Button>
            </form>
          )}
        </Card>

        {/* Tracker List */}
        <Card className="xl:col-span-7">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-100">Reported Incidents & Status Tracker</h2>
            <div className="flex gap-1.5">
              <Button size="sm" variant={tab === 'all' ? 'default' : 'secondary'} onClick={() => setTab('all')}>All Visible</Button>
              {user && (
                <Button size="sm" variant={tab === 'mine' ? 'default' : 'secondary'} onClick={() => setTab('mine')}>My Reports</Button>
              )}
            </div>
          </div>

          <div className="space-y-3">
            {incidents.length === 0 ? (
              <p className="py-10 text-center text-xs text-slate-500">No incident reports found for this view.</p>
            ) : (
              incidents.map((inc) => (
                <div key={inc.id} className="rounded-lg border border-slate-800 bg-navy-950/75 p-3.5">
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <VerificationBadge status={inc.verification_status} />
                      <Badge className={riskBadgeClass(inc.severity)}>{inc.severity}</Badge>
                      <Badge className="bg-slate-800 text-slate-300 border-slate-700">{inc.category.replace('_', ' ')}</Badge>
                      {inc.is_demo && <ProvenanceBadge isDemo />}
                    </div>
                    <span className="font-mono text-[10px] text-slate-500">{formatDateTime(inc.observed_at)}</span>
                  </div>
                  <h3 className="text-sm font-bold text-slate-100">{inc.title}</h3>
                  <p className="mt-1 text-xs text-slate-300">{inc.description}</p>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                    <span>{inc.location_label || HP_DISTRICT_NAMES[inc.district_id] || inc.district_id} ({Number(inc.lat).toFixed(3)}, {Number(inc.lon).toFixed(3)})</span>
                    {inc.moderation_notes && (
                      <span className="italic text-cyan-300/90">Note: {inc.moderation_notes}</span>
                    )}
                  </div>
                  {inc.media?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {inc.media.map((m: any) => (
                        <a key={m.id} href={m.url} target="_blank" rel="noreferrer" className="block overflow-hidden rounded border border-slate-700">
                          <img src={m.url} alt={m.file_name} className="h-20 w-28 object-cover" />
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
