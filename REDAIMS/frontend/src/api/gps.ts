export const channels = [
  { key: 'speed', label: '速度', unit: 'km/h', index: 3, color: '#4ade80' },
  { key: 'longitude', label: '经度', unit: '°', index: 1, color: '#60a5fa' },
  { key: 'latitude', label: '纬度', unit: '°', index: 2, color: '#818cf8' },
  { key: 'altitude', label: '海拔', unit: 'm', index: 4, color: '#2dd4bf' },
  { key: 'longitudinal', label: '纵向 G', unit: 'G', index: 5, color: '#fbbf24' },
  { key: 'lateral', label: '横向 G', unit: 'G', index: 6, color: '#c084fc' },
  { key: 'heading', label: '航向', unit: '°', index: 7, color: '#38bdf8' },
  { key: 'roll', label: '侧倾角', unit: '°', index: 8, color: '#fb7185' },
] as const

export type Point = [
  number, number | null, number | null, number | null, number | null,
  number | null, number | null, number | null, number | null, number, boolean,
]
export interface Summary {
  valid: number; invalid: number; unordered: number; duplicates: number
  duration: number; distance: number; gap_seconds?: number; start: string | null; end: string | null
  estimated_speed: boolean; segmented?: boolean; sample_index?: boolean; issues: { line: number; reason: string }[]
}
export interface GpsData { points: Point[]; summary: Summary; file_parameters?: string }
export interface Named { id: string; name: string }
export interface Line extends Named { tests: (Named & { sections?: GpsSection[] })[] }
export interface Basemap {
  id: string; label: string; tiles: string; attribution: string; labels?: string; max_zoom?: number
}
export interface Chart { id: string; version: string; kind: 'map' | 'series'; created: string }
export type SampleRange = [number, number]
export interface GpsSection extends Named { version: string; ranges: SampleRange[]; created: string; start_time: number | null }
export const formatLabels = { 'p-gear': 'P-Gear', gpx: 'GPX', kml: 'KML', kmz: 'KMZ' } as const
type TrackFormat = keyof typeof formatLabels
export interface Test extends Named { version?: string; filename?: string; format?: TrackFormat; charts: Chart[]; sections?: GpsSection[] }
export interface TestDetail { test: Test; data: GpsData | null; source_path?: string | null; working_path?: string | null }
export type Preview = {
  format: 'p-gear'
  encoding: string; delimiter: string; headers: string[]; rows: string[][]
  suggestions: Record<string, number>; file_parameters: string
} | { format: Exclude<TrackFormat, 'p-gear'>; summary: Summary; file_parameters: string }

function workspaceKey(displayName: string): string {
  const storageKey = 'redaims.gps.' + displayName
  let key = localStorage.getItem(storageKey)
  if (!key) {
    key = Array.from(crypto.getRandomValues(new Uint8Array(32)), byte =>
      byte.toString(16).padStart(2, '0')).join('')
    localStorage.setItem(storageKey, key)
  }
  return key
}

export function gpsClient(displayName: string, user: () => string = () => 'localuser') {
  async function request(path: string, options?: RequestInit) {
    const headers = new Headers(options?.headers)
    headers.set('X-GPS-Key', workspaceKey(displayName))
    headers.set('X-GPS-User', encodeURIComponent(user()))
    const response = await fetch('/api/v1/gps' + path, { ...options, headers })
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      throw new Error(typeof body?.detail === 'string' ? body.detail : `请求失败（${response.status}）`)
    }
    return response
  }
  async function json<T>(path: string, options?: RequestInit): Promise<T> {
    return (await request(path, options)).json()
  }
  function named<T>(path: string, method: string, name: string): Promise<T> {
    return json(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }) })
  }
  function upload<T>(path: string, values: Record<string, string>, body: Blob): Promise<T> {
    return json(path + '?' + new URLSearchParams(values), { method: 'POST', body })
  }
  return { json, named, upload, image: async (path: string, options?: RequestInit) => (await request(path, options)).blob() }
}
