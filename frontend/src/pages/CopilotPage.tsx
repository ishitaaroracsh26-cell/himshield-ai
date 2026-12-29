import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bot, Send, Sparkles } from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { HP_DISTRICT_NAMES } from '@/lib/constants'
import { Badge, Button, Card, Input, Select } from '@/components/ui/primitives'
import { ProvenanceBadge } from '@/components/layout/ProvenanceBadge'

interface ChatEntry {
  role: 'user' | 'assistant'
  content: string
  citations?: any[]
  facts?: string[]
  estimates?: string[]
  modelUsed?: string
  isLiveLlm?: boolean
  demoIncluded?: boolean
}

const SUGGESTIONS = [
  'What weather warnings apply to this district right now?',
  'Summarize recent rainfall trends and terrain susceptibility.',
  'What reported incidents exist around NH-3 or NH-5?',
  'Which data sources were used in this risk assessment?',
  'What should travellers verify before departure?',
]

export function CopilotPage() {
  const [searchParams] = useSearchParams()
  const [districtId, setDistrictId] = useState(searchParams.get('district') || 'mandi')
  const [roadSegmentId, setRoadSegmentId] = useState('')
  const [corridors, setCorridors] = useState<any[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      role: 'assistant',
      content:
        'Hello! I am **HimShield Copilot**, your grounded hazard awareness assistant. Select a Himachal district or highway corridor above and ask a question. I cite database sources, separate facts from model estimates, and never claim a road is safe.',
    },
  ])

  useEffect(() => {
    apiFetch('/api/corridors').then((r) => setCorridors(r.corridors || [])).catch(() => {})
  }, [])

  const sendMessage = async (text: string) => {
    const q = text.trim()
    if (!q || sending) return
    setInput('')
    const history = messages.slice(-6).map((m) => ({ role: m.role, content: m.content }))
    setMessages((prev) => [...prev, { role: 'user', content: q }])
    setSending(true)
    try {
      const res = await apiFetch('/api/copilot/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: q,
          district_id: districtId || undefined,
          road_segment_id: roadSegmentId || undefined,
          history,
        }),
      })
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          citations: res.citations,
          facts: res.facts_summary,
          estimates: res.model_estimates_summary,
          modelUsed: res.model_used,
          isLiveLlm: res.is_live_llm,
          demoIncluded: res.demo_data_included,
        },
      ])
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Unable to reach Copilot endpoint: ${e?.message || 'Unknown error'}.` },
      ])
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="mx-auto flex h-[calc(100vh-110px)] max-w-5xl flex-col gap-3 p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-100">
            <Bot className="h-6 w-6 text-cyan-400" />
            HimShield Copilot
          </h1>
          <p className="text-xs text-slate-400">
            Backend-proxied Google Gemini assistant grounded strictly in database records & citations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Select className="w-40" value={districtId} onChange={(e) => setDistrictId(e.target.value)}>
            <option value="">Statewide</option>
            {Object.entries(HP_DISTRICT_NAMES).map(([id, n]) => <option key={id} value={id}>{n}</option>)}
          </Select>
          <Select className="w-52" value={roadSegmentId} onChange={(e) => setRoadSegmentId(e.target.value)}>
            <option value="">No specific highway</option>
            {corridors.map((c) => <option key={c.id} value={c.id}>{c.highway_code} — {c.from_town}–{c.to_town}</option>)}
          </Select>
        </div>
      </div>

      {/* Chat Thread */}
      <Card className="flex-1 overflow-y-auto space-y-4">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[88%] rounded-xl px-4 py-3 text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'border border-cyan-400/40 bg-cyan-500/15 text-slate-100'
                  : 'border border-slate-700/80 bg-navy-950/90 text-slate-200'
              }`}
            >
              <div className="whitespace-pre-wrap">{m.content}</div>

              {m.role === 'assistant' && m.modelUsed && (
                <div className="mt-3 space-y-2 border-t border-slate-800 pt-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge className={m.isLiveLlm ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35' : 'bg-sky-500/15 text-sky-300 border-sky-500/35'}>
                      <Sparkles className="h-3 w-3" /> {m.isLiveLlm ? `Live Gemini (${m.modelUsed})` : 'Grounded Local Briefing (no GEMINI_API_KEY)'}
                    </Badge>
                    {m.demoIncluded && <ProvenanceBadge isDemo label="INCLUDES DEMO DATA" />}
                  </div>

                  {m.citations && m.citations.length > 0 && (
                    <div className="text-[10px] text-slate-400">
                      <span className="font-semibold text-slate-300">Citations: </span>
                      {m.citations.map((c: any, ci: number) => (
                        <span key={ci} className="mr-2 inline-block">
                          [{c.provenance}] {c.label}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="text-xs italic text-cyan-300">Retrieving live context & composing grounded response…</div>
        )}
      </Card>

      {/* Suggestions */}
      <div className="flex flex-wrap gap-1.5">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => sendMessage(s)}
            className="rounded-full border border-slate-700 bg-navy-900/90 px-3 py-1 text-[11px] text-slate-300 hover:border-cyan-400/60 hover:text-cyan-200"
          >
            {s}
          </button>
        ))}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          sendMessage(input)
        }}
        className="flex gap-2"
      >
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about warnings, rainfall, road incidents, susceptibility, or data sources…"
          className="h-11"
        />
        <Button type="submit" size="lg" disabled={sending || !input.trim()}>
          <Send className="h-4 w-4" /> Send
        </Button>
      </form>
    </div>
  )
}
