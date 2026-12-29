import React from 'react'
import { AlertTriangle, FlaskConical, PhoneCall } from 'lucide-react'

export function SafetyBanner({ demoMode, compact = false }: { demoMode: boolean; compact?: boolean }) {
  return (
    <div className="flex flex-col gap-1 border-b border-slate-800/80 bg-navy-950/95 px-4 py-1.5 text-[11px] sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-wrap items-center gap-2 text-slate-300">
        <span className="inline-flex items-center gap-1 font-semibold text-amber-300">
          <AlertTriangle className="h-3.5 w-3.5" />
          Decision-Support Only
        </span>
        {!compact && (
          <span className="text-slate-400">
            Not a certified landslide prediction or dispatch system. Never assume a road is safe from an AI score.
          </span>
        )}
        {demoMode && (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/45 bg-amber-500/15 px-2 py-0.5 font-semibold text-amber-200">
            <FlaskConical className="h-3 w-3" />
            DEMO DATA ACTIVE
          </span>
        )}
      </div>
      <div className="flex items-center gap-3 font-mono text-[11px] text-cyan-300">
        <span className="inline-flex items-center gap-1">
          <PhoneCall className="h-3 w-3" />
          SEOC 1070
        </span>
        <span>DEOC 1077</span>
        <span className="text-rose-300 font-semibold">Emergency 112</span>
      </div>
    </div>
  )
}
