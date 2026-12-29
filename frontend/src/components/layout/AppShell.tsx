import React, { useEffect, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  Bot,
  CloudRain,
  Compass,
  Database,
  LayoutDashboard,
  LogIn,
  LogOut,
  Map as MapIcon,
  MapPin,
  Menu,
  Mountain,
  Route,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { apiFetch } from '@/lib/api'
import { cn } from '@/lib/utils'
import { SafetyBanner } from './SafetyBanner'
import { Button } from '@/components/ui/primitives'

const NAV_ITEMS = [
  { to: '/', label: 'Command Center', icon: LayoutDashboard, end: true },
  { to: '/map', label: 'GIS Hazard Map', icon: MapIcon },
  { to: '/corridors', label: 'Highway Navigator', icon: Route },
  { to: '/weather', label: 'Weather Intel', icon: CloudRain },
  { to: '/districts', label: 'Districts (12)', icon: MapPin },
  { to: '/incidents', label: 'Report Incident', icon: ShieldAlert },
  { to: '/alerts', label: 'Alerts Center', icon: Bell, badgeKey: 'alerts' as const },
  { to: '/copilot', label: 'HimShield Copilot', icon: Bot },
  { to: '/sources', label: 'Data Sources', icon: Database },
]

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout, hasRole } = useAuth()
  const { connected, unreadAlerts, clearUnread, version } = useRealtime()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [demoMode, setDemoMode] = useState(true)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    apiFetch('/api/health')
      .then((d) => setDemoMode(Boolean(d?.demo_mode)))
      .catch(() => {})
  }, [version])

  useEffect(() => {
    setMobileOpen(false)
    if (location.pathname === '/alerts') clearUnread()
  }, [location.pathname, clearUnread])

  const navContent = (
    <div className="flex h-full flex-col">
      <Link to="/" className="flex items-center gap-3 border-b border-slate-800/80 px-4 py-4">
        <div className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/40 bg-gradient-to-br from-cyan-500/25 to-teal-500/15 shadow-glowCyan">
          <Mountain className="h-5 w-5 text-cyan-300" />
          <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border border-navy-950 bg-teal-400" />
        </div>
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-extrabold tracking-wider text-slate-100">HIMSHIELD</span>
            <span className="rounded bg-cyan-500/20 px-1 py-0.5 font-mono text-[10px] font-semibold text-cyan-300">
              AI
            </span>
          </div>
          <p className="truncate text-[10px] text-slate-400">Himachal Hazard Command</p>
        </div>
      </Link>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cn(
                  'flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-all',
                  isActive
                    ? 'border border-cyan-500/35 bg-cyan-500/12 text-cyan-200 shadow-sm'
                    : 'border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-100',
                )
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </span>
              {item.badgeKey === 'alerts' && unreadAlerts > 0 && (
                <span className="rounded-full bg-red-500 px-1.5 py-0.5 font-mono text-[10px] font-bold text-white">
                  {unreadAlerts}
                </span>
              )}
            </NavLink>
          )
        })}

        {hasRole('admin', 'moderator', 'analyst') && (
          <NavLink
            to="/admin"
            className={({ isActive }) =>
              cn(
                'mt-2 flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-all',
                isActive
                  ? 'border border-amber-400/40 bg-amber-500/15 text-amber-200'
                  : 'border border-transparent text-amber-300/80 hover:bg-amber-500/10',
              )
            }
          >
            <ShieldCheck className="h-4 w-4 shrink-0" />
            Admin Console
          </NavLink>
        )}
      </nav>

      <div className="border-t border-slate-800/80 p-3 space-y-2.5">
        <div className="flex items-center justify-between rounded-lg bg-navy-950/70 px-3 py-2 text-[11px]">
          <span className="flex items-center gap-1.5 text-slate-400">
            <Activity className={cn('h-3.5 w-3.5', connected ? 'text-emerald-400' : 'text-amber-400')} />
            Realtime Stream
          </span>
          <span className={cn('font-mono font-semibold', connected ? 'text-emerald-300' : 'text-amber-300')}>
            {connected ? 'LIVE' : 'RETRY'}
          </span>
        </div>

        {user ? (
          <div className="rounded-lg border border-slate-800 bg-navy-950/80 p-2.5">
            <p className="truncate text-xs font-semibold text-slate-100">{user.full_name}</p>
            <div className="mt-0.5 flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase text-cyan-300">{user.role}</span>
              <button
                onClick={() => {
                  logout()
                  navigate('/')
                }}
                className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-rose-300"
              >
                <LogOut className="h-3 w-3" /> Sign out
              </button>
            </div>
          </div>
        ) : (
          <Link to="/auth" className="block">
            <Button variant="outline" size="sm" className="w-full">
              <LogIn className="h-3.5 w-3.5" />
              Sign In / Register
            </Button>
          </Link>
        )}
      </div>
    </div>
  )

  return (
    <div className="flex h-screen overflow-hidden bg-navy-950 text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800/80 bg-navy-900/95 lg:block">
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 border-r border-slate-800 bg-navy-900">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 rounded-lg p-1 text-slate-400 hover:bg-slate-800"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Top bar */}
        <header className="flex h-12 shrink-0 items-center justify-between border-b border-slate-800/80 bg-navy-900/80 px-4 backdrop-blur-md">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <Compass className="hidden h-4 w-4 text-cyan-400 sm:block" />
              <span className="truncate text-xs font-medium tracking-wide text-slate-300">
                Navigate the Mountains. Understand the Risks.
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link to="/copilot" className="hidden sm:inline-flex">
              <Button size="sm" variant="secondary" className="h-7 text-xs">
                <Bot className="h-3.5 w-3.5 text-cyan-300" />
                Ask Copilot
              </Button>
            </Link>
            <Link to="/incidents">
              <Button size="sm" className="h-7 text-xs">
                <ShieldAlert className="h-3.5 w-3.5" />
                Report
              </Button>
            </Link>
          </div>
        </header>

        <SafetyBanner demoMode={demoMode} />

        <main className="flex-1 overflow-y-auto command-grid-bg">
          {children}
        </main>
      </div>
    </div>
  )
}
