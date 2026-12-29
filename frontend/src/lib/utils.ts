import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return 'Unavailable'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  })
}

export function formatShortDate(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })
}

export function formatRelativeTime(iso?: string | null): string {
  if (!iso) return 'Never'
  const ms = Date.now() - new Date(iso).getTime()
  if (Number.isNaN(ms)) return iso
  const min = Math.floor(ms / 60000)
  if (min < 1) return 'Just now'
  if (min < 60) return `${min}m ago`
  const hrs = Math.floor(min / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

export function riskColor(category?: string | null): string {
  switch ((category || 'UNKNOWN').toUpperCase()) {
    case 'VERY HIGH':
    case 'RED':
    case 'CLOSED':
    case 'CRITICAL':
      return '#ef4444'
    case 'HIGH':
    case 'ORANGE':
    case 'RESTRICTED':
      return '#f97316'
    case 'MODERATE':
    case 'YELLOW':
      return '#f59e0b'
    case 'LOW':
    case 'GREEN':
    case 'OPEN':
      return '#14b8a6'
    default:
      return '#64748b'
  }
}

export function riskBadgeClass(category?: string | null): string {
  switch ((category || 'UNKNOWN').toUpperCase()) {
    case 'VERY HIGH':
    case 'RED':
    case 'CLOSED':
    case 'CRITICAL':
      return 'bg-red-500/15 text-red-300 border-red-500/35'
    case 'HIGH':
    case 'ORANGE':
    case 'RESTRICTED':
      return 'bg-orange-500/15 text-orange-300 border-orange-500/35'
    case 'MODERATE':
    case 'YELLOW':
      return 'bg-amber-500/15 text-amber-300 border-amber-500/35'
    case 'LOW':
    case 'GREEN':
    case 'OPEN':
      return 'bg-teal-500/15 text-teal-300 border-teal-500/35'
    default:
      return 'bg-slate-500/15 text-slate-300 border-slate-500/35'
  }
}
