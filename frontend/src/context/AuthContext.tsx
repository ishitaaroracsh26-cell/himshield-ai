import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiFetch, getStoredToken, setStoredToken } from '@/lib/api'

export interface UserProfile {
  id: string
  email: string
  full_name: string
  role: 'citizen' | 'moderator' | 'analyst' | 'admin'
  organization?: string | null
  is_active: boolean
  is_demo: boolean
}

interface AuthContextValue {
  user: UserProfile | null
  token: string | null
  loading: boolean
  login: (email: string, password: string) => Promise<UserProfile>
  register: (payload: { full_name: string; email: string; password: string; organization?: string }) => Promise<UserProfile>
  logout: () => void
  hasRole: (...roles: UserProfile['role'][]) => boolean
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [token, setToken] = useState<string | null>(() => getStoredToken())
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    async function hydrate() {
      const stored = getStoredToken()
      if (!stored) {
        if (active) setLoading(false)
        return
      }
      try {
        const me = await apiFetch<UserProfile>('/api/auth/me', { token: stored })
        if (active) {
          setUser(me)
          setToken(stored)
        }
      } catch {
        setStoredToken(null)
        if (active) {
          setUser(null)
          setToken(null)
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    hydrate()
    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: UserProfile }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
      token: null,
    })
    setStoredToken(res.access_token)
    setToken(res.access_token)
    setUser(res.user)
    return res.user
  }, [])

  const register = useCallback(
    async (payload: { full_name: string; email: string; password: string; organization?: string }) => {
      const res = await apiFetch<{ access_token: string; user: UserProfile }>('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify(payload),
        token: null,
      })
      setStoredToken(res.access_token)
      setToken(res.access_token)
      setUser(res.user)
      return res.user
    },
    [],
  )

  const logout = useCallback(() => {
    setStoredToken(null)
    setToken(null)
    setUser(null)
  }, [])

  const hasRole = useCallback(
    (...roles: UserProfile['role'][]) => Boolean(user && roles.includes(user.role)),
    [user],
  )

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout, hasRole }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
