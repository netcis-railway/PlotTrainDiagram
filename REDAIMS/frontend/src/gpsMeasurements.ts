import type { Summary } from './api/gps'

export function measurementValue(value: number | null): string {
  return value === null || !Number.isFinite(value) ? '—' : String(Number(value.toFixed(6)))
}

export function measurementUtc(summary: Summary, seconds: number | null): string | null {
  if (seconds === null || !Number.isFinite(seconds) || summary.sample_index || !summary.start
    || !/(?:Z|[+-]\d{2}:\d{2})$/i.test(summary.start)) return null
  const milliseconds = Date.parse(summary.start) + seconds * 1000
  if (!Number.isFinite(milliseconds) || Math.abs(milliseconds) > 8640000000000000) return null
  return new Date(milliseconds).toISOString().replace('T', ' ').replace(/Z$/, '')
}
