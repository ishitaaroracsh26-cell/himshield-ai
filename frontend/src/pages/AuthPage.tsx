import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { KeyRound, Mountain } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { useAuth } from '@/context/AuthContext'
import { loginSchema, registerSchema } from '@/lib/schemas'
import { Button, Card, Input } from '@/components/ui/primitives'

export function AuthPage() {
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [org, setOrg] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [demoAccounts, setDemoAccounts] = useState<any[]>([])

  useEffect(() => {
    apiFetch('/api/auth/demo-accounts').then((r) => setDemoAccounts(r.accounts || [])).catch(() => {})
  }, [])

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        const p = loginSchema.safeParse({ email, password })
        if (!p.success) throw new Error(p.error.issues[0].message)
        await login(p.data.email, p.data.password)
      } else {
        const p = registerSchema.safeParse({ full_name: fullName, email, password, organization: org || undefined })
        if (!p.success) throw new Error(p.error.issues[0].message)
        await register(p.data)
      }
      navigate('/')
    } catch (err: any) {
      setError(err?.message || 'Authentication failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 p-6 lg:flex-row lg:items-start lg:pt-12">
      <Card className="flex-1 p-6 space-y-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/40 bg-cyan-500/15">
            <Mountain className="h-5 w-5 text-cyan-300" />
          </div>
          <div>
            <h1 className="text-lg font-extrabold text-slate-100">
              {mode === 'login' ? 'Sign In to HIMSHIELD AI' : 'Create Reporter Account'}
            </h1>
            <p className="text-xs text-slate-400">Backend JWT / Supabase Auth ready</p>
          </div>
        </div>

        <div className="flex gap-2">
          <Button size="sm" variant={mode === 'login' ? 'default' : 'secondary'} onClick={() => setMode('login')}>Sign In</Button>
          <Button size="sm" variant={mode === 'register' ? 'default' : 'secondary'} onClick={() => setMode('register')}>Register</Button>
        </div>

        {error && <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-200">{error}</div>}

        <form onSubmit={onSubmit} className="space-y-3">
          {mode === 'register' && (
            <>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">Full Name</label>
                <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-300">Organization (Optional)</label>
                <Input value={org} onChange={(e) => setOrg(e.target.value)} placeholder="e.g. NIT Hamirpur" />
              </div>
            </>
          )}
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-300">Email</label>
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-300">Password</label>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? 'Authenticating…' : mode === 'login' ? 'Sign In' : 'Create Citizen Account'}
          </Button>
        </form>
      </Card>

      {demoAccounts.length > 0 && (
        <Card className="w-full lg:w-80 border-amber-500/35 space-y-3">
          <div className="flex items-center gap-2 text-amber-300">
            <KeyRound className="h-4 w-4" />
            <h2 className="text-sm font-bold">Demo Evaluation Accounts</h2>
          </div>
          <p className="text-[11px] text-slate-400">
            Click any role below to auto-fill credentials for hackathon evaluation. Remove/disable demo mode before production use.
          </p>
          <div className="space-y-2">
            {demoAccounts.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setMode('login')
                  setEmail(acc.email)
                  setPassword(acc.password_hint)
                }}
                className="w-full rounded-lg border border-slate-800 bg-navy-950/80 p-2.5 text-left hover:border-amber-400/50"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-slate-100">{acc.label}</span>
                  <span className="font-mono text-[10px] uppercase text-amber-300">{acc.role}</span>
                </div>
                <div className="mt-0.5 font-mono text-[10px] text-slate-400">{acc.email}</div>
              </button>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
