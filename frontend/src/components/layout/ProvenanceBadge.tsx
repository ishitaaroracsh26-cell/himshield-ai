import React from 'react'
import { Badge } from '@/components/ui/primitives'

export type ProvenanceLabel =
  | 'OFFICIAL'
  | 'OBSERVED'
  | 'SUPPLEMENTARY'
  | 'MODEL_ESTIMATE'
  | 'DEMO'
  | 'UNKNOWN'
  | string

export function ProvenanceBadge({
  provenance,
  isDemo,
  label,
}: {
  provenance?: ProvenanceLabel | null
  isDemo?: boolean
  label?: string
}) {
  const effective = isDemo ? 'DEMO' : (provenance || 'UNKNOWN').toUpperCase()
  const styles: Record<string, { cls: string; text: string }> = {
    OFFICIAL: {
      cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
      text: label || 'OFFICIAL',
    },
    OBSERVED: {
      cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
      text: label || 'OBSERVED',
    },
    SUPPLEMENTARY: {
      cls: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
      text: label || 'SUPPLEMENTARY',
    },
    MODEL_ESTIMATE: {
      cls: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
      text: label || 'MODEL ESTIMATE',
    },
    DEMO: {
      cls: 'bg-amber-500/20 text-amber-200 border-amber-400/50',
      text: label || 'SIMULATED DEMO',
    },
    UNKNOWN: {
      cls: 'bg-slate-600/20 text-slate-300 border-slate-500/40',
      text: label || 'UNAVAILABLE',
    },
  }
  const s = styles[effective] || styles.UNKNOWN
  return <Badge className={s.cls}>{s.text}</Badge>
}

export function VerificationBadge({ status }: { status?: string | null }) {
  const key = (status || 'pending').toLowerCase()
  const map: Record<string, string> = {
    verified: 'bg-teal-500/15 text-teal-300 border-teal-500/40',
    resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    pending: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    unverified: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    rejected: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    official: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    model_estimate: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
    demo: 'bg-amber-500/20 text-amber-200 border-amber-400/50',
    system: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
  }
  const label = key === 'pending' ? 'UNVERIFIED / PENDING' : key.replace('_', ' ').toUpperCase()
  return <Badge className={map[key] || map.pending}>{label}</Badge>
}
