import React, { createContext, useContext, useEffect, useRef, useState } from 'react'
import { WS_BASE_URL } from '@/lib/constants'

export interface RealtimeEvent {
  event: string
  data?: any
  timestamp?: string
}

interface RealtimeContextValue {
  connected: boolean
  lastEvent: RealtimeEvent | null
  unreadAlerts: number
  clearUnread: () => void
  version: number
}

const RealtimeContext = createContext<RealtimeContextValue | null>(null)

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const [connected, setConnected] = useState(false)
  const [lastEvent, setLastEvent] = useState<RealtimeEvent | null>(null)
  const [unreadAlerts, setUnreadAlerts] = useState(0)
  const [version, setVersion] = useState(0)
  const retryRef = useRef<number | null>(null)

  useEffect(() => {
    let ws: WebSocket | null = null
    let closed = false

    const connect = () => {
      if (closed) return
      try {
        ws = new WebSocket(`${WS_BASE_URL}/ws/live`)
        ws.onopen = () => setConnected(true)
        ws.onclose = () => {
          setConnected(false)
          if (!closed) {
            retryRef.current = window.setTimeout(connect, 5000)
          }
        }
        ws.onerror = () => {
          setConnected(false)
        }
        ws.onmessage = (evt) => {
          try {
            const payload = JSON.parse(evt.data) as RealtimeEvent
            setLastEvent(payload)
            if (['alert_created', 'incident_created', 'incident_updated', 'demo_mode_changed', 'sync_completed'].includes(payload.event)) {
              setVersion((v) => v + 1)
            }
            if (payload.event === 'alert_created') {
              setUnreadAlerts((n) => n + 1)
            }
          } catch {
            // ignore non-json frames
          }
        }
      } catch {
        setConnected(false)
        if (!closed) {
          retryRef.current = window.setTimeout(connect, 6000)
        }
      }
    }

    connect()
    const ping = window.setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 25000)

    return () => {
      closed = true
      window.clearInterval(ping)
      if (retryRef.current) window.clearTimeout(retryRef.current)
      ws?.close()
    }
  }, [])

  return (
    <RealtimeContext.Provider
      value={{
        connected,
        lastEvent,
        unreadAlerts,
        clearUnread: () => setUnreadAlerts(0),
        version,
      }}
    >
      {children}
    </RealtimeContext.Provider>
  )
}

export function useRealtime() {
  const ctx = useContext(RealtimeContext)
  if (!ctx) throw new Error('useRealtime must be used inside RealtimeProvider')
  return ctx
}
