import React from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatShortDate, riskColor } from '@/lib/utils'

export function RainfallTrendChart({
  data,
  height = 240,
}: {
  data: Array<{ record_date: string; record_type: string; avg_rainfall_mm?: number; rainfall_mm?: number }>
  height?: number
}) {
  const chartData = data.map((d) => {
    const val = d.avg_rainfall_mm ?? d.rainfall_mm ?? 0
    return {
      date: formatShortDate(d.record_date),
      observed: d.record_type === 'observed' ? Number(val) : null,
      forecast: d.record_type === 'forecast' ? Number(val) : null,
    }
  })

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="rainObs" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.5} />
              <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="rainFc" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 11 }} stroke="#334155" />
          <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} stroke="#334155" unit="mm" />
          <Tooltip
            contentStyle={{ background: '#0a1528', border: '1px solid #1e3a5f', borderRadius: 8, fontSize: 12 }}
            labelStyle={{ color: '#e2e8f0' }}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Area type="monotone" dataKey="observed" name="Observed / Sim (mm)" stroke="#06b6d4" fill="url(#rainObs)" strokeWidth={2} connectNulls={false} />
          <Area type="monotone" dataKey="forecast" name="Forecast (mm)" stroke="#f59e0b" fill="url(#rainFc)" strokeDasharray="4 4" strokeWidth={2} connectNulls={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function RiskFactorChart({
  factors,
  height = 240,
}: {
  factors: Array<{ factor: string; normalized_score: number | null; weighted_contribution: number | null; data_available: boolean }>
  height?: number
}) {
  const chartData = factors.map((f) => ({
    name: f.factor.length > 22 ? `${f.factor.slice(0, 20)}…` : f.factor,
    fullName: f.factor,
    score: f.data_available && f.normalized_score !== null ? f.normalized_score : 0,
    available: f.data_available,
  }))

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 20, left: 10, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
          <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} stroke="#334155" />
          <YAxis type="category" dataKey="name" width={145} tick={{ fill: '#cbd5e1', fontSize: 11 }} stroke="#334155" />
          <Tooltip
            contentStyle={{ background: '#0a1528', border: '1px solid #1e3a5f', borderRadius: 8, fontSize: 12 }}
            formatter={(val: any, _n: any, item: any) =>
              item.payload.available ? [`${val} / 100 (relative index)`, item.payload.fullName] : ['Unavailable', item.payload.fullName]
            }
          />
          <Bar dataKey="score" radius={[0, 4, 4, 0]}>
            {chartData.map((entry, idx) => (
              <Cell
                key={idx}
                fill={!entry.available ? '#334155' : entry.score >= 75 ? '#ef4444' : entry.score >= 55 ? '#f97316' : entry.score >= 32 ? '#f59e0b' : '#14b8a6'}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function DistrictHazardChart({
  districts,
  height = 260,
}: {
  districts: Array<{ district_name: string; risk_assessment?: { risk_score: number | null; risk_category: string } | null }>
  height?: number
}) {
  const data = districts
    .map((d) => ({
      name: d.district_name.replace('Lahaul-Spiti', 'Lahaul'),
      score: d.risk_assessment?.risk_score ?? 0,
      category: d.risk_assessment?.risk_category ?? 'UNKNOWN',
    }))
    .sort((a, b) => b.score - a.score)

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 20 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="name" angle={-28} textAnchor="end" interval={0} tick={{ fill: '#cbd5e1', fontSize: 10 }} stroke="#334155" />
          <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} stroke="#334155" />
          <Tooltip
            contentStyle={{ background: '#0a1528', border: '1px solid #1e3a5f', borderRadius: 8, fontSize: 12 }}
            formatter={(val: any, _n: any, item: any) => [`${val}/100 (${item.payload.category})`, 'Relative Index (not prob.)']}
          />
          <Bar dataKey="score" radius={[4, 4, 0, 0]}>
            {data.map((entry, idx) => (
              <Cell key={idx} fill={riskColor(entry.category)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
