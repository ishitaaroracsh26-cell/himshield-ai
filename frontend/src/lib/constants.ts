export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export const WS_BASE_URL = (() => {
  if (import.meta.env.VITE_WS_BASE_URL) return String(import.meta.env.VITE_WS_BASE_URL).replace(/\/$/, '')
  if (typeof window === 'undefined') return 'ws://localhost:8000'
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}`
})()

// Free OSM-compatible dark cartographic style (CARTO Dark Matter) — overridable via VITE_MAP_STYLE_URL
export const DEFAULT_MAP_STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL ||
  'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json'

// Fallback minimal inline style if external raster/vector tiles cannot be reached offline
export const OFFLINE_FALLBACK_STYLE = {
  version: 8 as const,
  name: 'HimShield Offline Grid',
  sources: {},
  layers: [
    {
      id: 'bg',
      type: 'background' as const,
      paint: { 'background-color': '#061021' },
    },
  ],
}

export const HIMACHAL_BOUNDS: [[number, number], [number, number]] = [
  [75.4, 30.25],
  [79.15, 33.3],
]

export const HIMACHAL_CENTER: [number, number] = [77.18, 31.82]

export const HAZARD_CATEGORIES = [
  { value: 'landslide', label: 'Landslide' },
  { value: 'road_blockage', label: 'Road Blockage' },
  { value: 'rockfall', label: 'Rockfall' },
  { value: 'flooding', label: 'Flooding / Runoff' },
  { value: 'heavy_rainfall', label: 'Heavy Rainfall' },
  { value: 'road_damage', label: 'Road Damage' },
] as const

export const OFFICIAL_RESOURCES = [
  { label: 'IMD Shimla / Mausam', url: 'https://mausam.imd.gov.in/', desc: 'Official India Meteorological Department warnings' },
  { label: 'IMD API Reference', url: 'https://api.imd.gov.in/public/api_reference.html', desc: 'Official API portal (registration + IP whitelist)' },
  { label: 'HPSDMA Portal', url: 'https://sdma.hp.gov.in/', desc: 'Himachal Pradesh State Disaster Management Authority' },
  { label: 'GSI Bhusanket', url: 'https://bhusanket.gsi.gov.in/', desc: 'Geological Survey of India landslide portal' },
  { label: 'ISRO / NRSC Bhuvan', url: 'https://bhuvan.nrsc.gov.in/', desc: 'Landslide Atlas & disaster geospatial layers' },
  { label: 'Open-Meteo Docs', url: 'https://open-meteo.com/en/docs', desc: 'Supplementary public weather forecasts' },
]

export const EMERGENCY_HELPLINES = [
  { code: '112', label: 'National Emergency' },
  { code: '1070', label: 'HPSDMA SEOC (Toll-Free)' },
  { code: '1077', label: 'District DEOC (Toll-Free)' },
  { code: '108', label: 'Ambulance' },
  { code: '100', label: 'Police' },
]

export const HP_DISTRICT_NAMES: Record<string, string> = {
  bilaspur: 'Bilaspur',
  chamba: 'Chamba',
  hamirpur: 'Hamirpur',
  kangra: 'Kangra',
  kinnaur: 'Kinnaur',
  kullu: 'Kullu',
  'lahaul-spiti': 'Lahaul-Spiti',
  mandi: 'Mandi',
  shimla: 'Shimla',
  sirmaur: 'Sirmaur',
  solan: 'Solan',
  una: 'Una',
}
