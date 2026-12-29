import React, { useEffect, useRef } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { DEFAULT_MAP_STYLE_URL, HIMACHAL_CENTER, OFFLINE_FALLBACK_STYLE } from '@/lib/constants'

export function LocationPickerMap({
  lat,
  lon,
  onPick,
}: {
  lat: number
  lon: number
  onPick: (lat: number, lon: number) => void
}) {
  const ref = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const markerRef = useRef<maplibregl.Marker | null>(null)

  useEffect(() => {
    if (!ref.current || mapRef.current) return
    const map = new maplibregl.Map({
      container: ref.current,
      style: DEFAULT_MAP_STYLE_URL,
      center: [lon || HIMACHAL_CENTER[0], lat || HIMACHAL_CENTER[1]],
      zoom: 7.4,
    })
    let fellBack = false
    map.on('error', () => {
      if (!fellBack) {
        fellBack = true
        map.setStyle(OFFLINE_FALLBACK_STYLE as any)
      }
    })
    const marker = new maplibregl.Marker({ color: '#06b6d4', draggable: true })
      .setLngLat([lon, lat])
      .addTo(map)
    marker.on('dragend', () => {
      const pos = marker.getLngLat()
      onPick(Number(pos.lat.toFixed(4)), Number(pos.lng.toFixed(4)))
    })
    map.on('click', (e) => {
      marker.setLngLat(e.lngLat)
      onPick(Number(e.lngLat.lat.toFixed(4)), Number(e.lngLat.lng.toFixed(4)))
    })
    mapRef.current = map
    markerRef.current = marker
    return () => {
      map.remove()
      mapRef.current = null
      markerRef.current = null
    }
  }, [])

  useEffect(() => {
    markerRef.current?.setLngLat([lon, lat])
  }, [lat, lon])

  return (
    <div className="relative h-60 w-full overflow-hidden rounded-lg border border-cyan-500/30">
      <div ref={ref} className="h-full w-full" />
      <div className="pointer-events-none absolute left-2 top-2 rounded bg-navy-950/90 px-2 py-1 text-[10px] font-medium text-cyan-200">
        Click map or drag pin to select coordinates
      </div>
    </div>
  )
}
