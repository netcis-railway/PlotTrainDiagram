import { channels, type Point, type Summary } from './api/gps'
import { measurementUtc, measurementValue } from './gpsMeasurements'

import { translate } from './stores/language'

const tileSize = 256
export type MapPosition = { x: number; y: number; zoom: number }
type XY = [number, number]
export type Track = (XY | null)[]
type Channel = typeof channels[number]

export function projectTrack(points: Point[]): Track {
  let previousX: number | undefined
  return points.map((point) => {
    if (point[1] === null || point[2] === null) return null
    const lat = Math.max(-85.0511, Math.min(85.0511, point[2])) * Math.PI / 180
    let x = (point[1] + 180) / 360
    if (previousX !== undefined) x += Math.round(previousX - x)
    previousX = x
    return [x, (1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2]
  })
}

export function fitTrack(track: Track, width: number, height: number): MapPosition {
  let left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity
  for (const xy of track) {
    if (!xy) continue
    left = Math.min(left, xy[0]); right = Math.max(right, xy[0])
    top = Math.min(top, xy[1]); bottom = Math.max(bottom, xy[1])
  }
  if (!Number.isFinite(left)) return { x: .5, y: .5, zoom: 1 }
  const scale = Math.min((width - 100) / (right - left), (height - 90) / (bottom - top))
  return { x: (left + right) / 2, y: (top + bottom) / 2, zoom: Math.max(0, Math.min(18, Math.floor(Math.log2(scale / tileSize)))) }
}

export function screen(xy: XY, position: MapPosition, width: number, height: number): XY {
  const scale = tileSize * 2 ** position.zoom
  return [(xy[0] - position.x) * scale + width / 2, (xy[1] - position.y) * scale + height / 2]
}

export function followPosition(xy: XY, position: MapPosition, width: number, height: number): MapPosition {
  const [x, y] = screen(xy, position, width, height)
  return Math.abs(x - width / 2) > width / 3 || Math.abs(y - height / 2) > height / 3
    ? { ...position, x: xy[0], y: xy[1] }
    : position
}

export function marker(context: CanvasRenderingContext2D, xy: XY, color: string, label = '') {
  context.beginPath()
  context.arc(...xy, label ? 6 : 7, 0, Math.PI * 2)
  context.fillStyle = color
  context.fill()
  context.strokeStyle = '#10212a'
  context.lineWidth = 2
  context.stroke()
  if (label) {
    context.font = '15px sans-serif'
    context.lineWidth = 4
    context.strokeText(label, xy[0] + 10, xy[1] - 8)
    context.fillStyle = '#fff'
    context.fillText(label, xy[0] + 10, xy[1] - 8)
  }
}

export function drawMap(
  canvas: HTMLCanvasElement, points: Point[], track: Track, position: MapPosition,
  template: string, attribution: string, redraw: () => void,
  tiles: Map<string, HTMLImageElement>,
  labels = '', maxZoom = 19,
) {
  const context = canvas.getContext('2d')
  if (!context) return
  const { width, height } = canvas
  context.fillStyle = '#263845'
  context.fillRect(0, 0, width, height)
  const zoom = Math.min(position.zoom, maxZoom)
  const pixels = tileSize * 2 ** (position.zoom - zoom)
  const count = 2 ** zoom
  const left = position.x * count - width / (2 * pixels)
  const top = position.y * count - height / (2 * pixels)
  let loaded = 0
  for (const layer of template ? [template, labels].filter(Boolean) : []) {
    for (let x = Math.floor(left); x < left + width / pixels; x++) {
      for (let y = Math.max(0, Math.floor(top)); y < Math.min(count, top + height / pixels); y++) {
        const url = layer.replaceAll('{z}', String(zoom))
          .replaceAll('{x}', String((x % count + count) % count)).replaceAll('{y}', String(y))
        let image = tiles.get(url)
        if (!image) {
          if (tiles.size >= 160) {
            const oldest = tiles.keys().next().value
            if (oldest) tiles.delete(oldest)
          }
          image = new Image()
          image.crossOrigin = 'anonymous'
          image.onload = redraw
          image.onerror = redraw
          image.src = url
          tiles.set(url, image)
        }
        if (image.complete && image.naturalWidth) {
          loaded++
          context.drawImage(image, Math.round((x - left) * pixels), Math.round((y - top) * pixels), pixels, pixels)
        }
      }
    }
  }
  let first: XY | null = null, last: XY | null = null, final: XY | null = null
  context.lineCap = 'round'
  for (let step = 0; step < track.length; step++) {
    const xy = track[step]
    if (!xy) { last = null; continue }
    const next = screen(xy, position, width, height)
    first ??= next
    final = next
    if (last && !points[step][10]) {
      const speed = points[step][3]
      context.strokeStyle = speed === null ? '#36d8ed' : `hsl(${Math.min(120, Math.max(0, speed) * 1.2)} 90% 50%)`
      context.lineWidth = 4
      context.beginPath()
      context.moveTo(...last)
      context.lineTo(...next)
      context.stroke()
    }
    last = next
  }
  if (first) marker(context, first, '#4ade80', translate('起点'))
  if (final) marker(context, final, '#fb7185', translate('终点'))
  context.fillStyle = '#101a25e8'
  context.fillRect(0, height - 25, width, 25)
  context.fillStyle = '#fff'
  context.font = '14px sans-serif'
  const caption = !template ? translate('仅轨迹')
    : loaded ? attribution : translate('底图正在加载或不可用 · GPS 轨迹仍可查看')
  context.fillText(caption, 12, height - 8)
}

export const plotLeft = 102
export const plotRight = 20
export const plotRow = 115
export const plotTop = 44

export function timeWindow(start: number, span: number, duration: number): [number, number] {
  const left = Math.max(0, Math.min(duration - span, start))
  return [left, Math.min(duration, left + span)]
}

export function zoomTimeWindow(
  [start, end]: [number, number], duration: number, scale: number, anchor: number,
): [number, number] {
  const span = end - start
  const nextSpan = Math.min(duration, Math.max(Math.min(1, duration), span * scale))
  return timeWindow(start + (span - nextSpan) * anchor, nextSpan, duration)
}

export function drawSeries(
  canvas: HTMLCanvasElement, points: Point[], active: readonly Channel[],
  range: [number, number], gapSeconds: number, preserveBreaks = false, timeUnit = 's',
) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const { width, height } = canvas
  const [start, end] = range
  const size = width - plotLeft - plotRight
  const x = (value: number) => plotLeft + (value - start) / Math.max(end - start, .001) * size
  ctx.fillStyle = '#111d2a'
  ctx.fillRect(0, 0, width, height)
  ctx.font = '14px sans-serif'
  const times = points.filter(point => point[0] >= start && point[0] <= end)
  for (const [row, channel] of active.entries()) {
    let low = Infinity, high = -Infinity
    for (const point of times) {
      const value = point[channel.index]
      if (value === null) continue
      low = Math.min(low, value)
      high = Math.max(high, value)
    }
    const top = plotTop + row * plotRow + 12
    const bottom = top + plotRow - 26
    ctx.fillStyle = channel.color
    ctx.fillText(`${translate(channel.label)} ${channel.unit}`, 10, top + 13)
    if (!Number.isFinite(low)) { ctx.fillText(translate('当前时间范围无数据'), plotLeft + 12, top + 30); continue }
    if (high === low) { low -= .5; high += .5 }
    const digits = channel.index === 1 || channel.index === 2 ? 5 : 2
    ctx.fillStyle = '#cfe0ee'
    ctx.fillText(high.toFixed(digits), 10, top + 36)
    ctx.fillText(low.toFixed(digits), 10, bottom)
    ctx.strokeStyle = '#536477'
    ctx.strokeRect(plotLeft, top, size, bottom - top)
    ctx.strokeStyle = channel.color
    ctx.lineWidth = 1.5
    ctx.beginPath()
    let previous: number | null = null
    let previousTime = 0
    for (const point of times) {
      const value = point[channel.index]
      if (value === null) { previous = null; continue }
      const xx = x(point[0])
      const yy = bottom - (value - low) / (high - low) * (bottom - top)
      if (previous === null || point[0] <= previousTime || point[0] - previousTime > gapSeconds
        || (preserveBreaks && point[10])
        || (channel.key === 'heading' && Math.abs(previous - value) > 180)) {
        ctx.moveTo(xx, yy)
        ctx.lineTo(xx + 1, yy)
      } else ctx.lineTo(xx, yy)
      previous = value
      previousTime = point[0]
    }
    ctx.stroke()
  }
  ctx.fillStyle = '#cfe0ee'
  for (let tick = 0; tick <= 5; tick++) {
    const timeValue = start + (end - start) * tick / 5
    ctx.textAlign = tick === 0 ? 'left' : tick === 5 ? 'right' : 'center'
    ctx.fillText(`${timeValue.toFixed(1)} ${timeUnit}`, x(timeValue), height - 8)
  }
  ctx.textAlign = 'left'
}

export function drawSeriesTimeOverlay(
  canvas: HTMLCanvasElement, time: number, range: [number, number], summary: Summary,
  marks: readonly (number | null)[], unit = 's',
) {
  const ctx = canvas.getContext('2d')
  const size = canvas.width - plotLeft - plotRight
  if (!ctx || size <= 0) return
  const [start, end] = range
  const xAt = (value: number) => plotLeft + (value - start) / Math.max(end - start, .000001) * size
  const bottom = canvas.height - 26
  const visible = (value: number | null): value is number => value !== null
    && Number.isFinite(value) && value >= start && value <= end
  const groups = new Map<number, string[]>()
  marks.forEach((value, index) => {
    if (visible(value)) groups.set(value, [...(groups.get(value) || []), `T${index + 1}`])
  })
  ctx.save()
  for (const [value, labels] of groups) {
    const x = xAt(value)
    ctx.strokeStyle = labels.includes('T1') ? '#fbbf24' : '#38bdf8'
    ctx.lineWidth = 1
    ctx.setLineDash([5, 4])
    ctx.beginPath(); ctx.moveTo(x, plotTop); ctx.lineTo(x, bottom); ctx.stroke()
  }
  ctx.setLineDash([])
  if (visible(time)) {
    const x = xAt(time)
    ctx.strokeStyle = '#f1f5f9'
    ctx.lineWidth = 1
    ctx.beginPath(); ctx.moveTo(x, plotTop); ctx.lineTo(x, bottom); ctx.stroke()
    const utc = measurementUtc(summary, time)
    const lines = [`${measurementValue(time)} ${unit}`, ...(utc ? [`${utc} UTC`] : [])]
    ctx.font = '13px sans-serif'
    const boxWidth = Math.min(size, Math.max(...lines.map(text => ctx.measureText(text).width)) + 16)
    const left = Math.max(plotLeft, Math.min(canvas.width - plotRight - boxWidth, x - boxWidth / 2))
    const boxHeight = lines.length * 17 + 4
    const top = (plotTop - boxHeight) / 2
    ctx.fillStyle = '#24364b'
    ctx.fillRect(left, top, boxWidth, boxHeight)
    ctx.fillStyle = '#f8fafc'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    lines.forEach((text, index) => ctx.fillText(text, left + boxWidth / 2, top + 2 + index * 17, boxWidth - 8))
  }
  ctx.font = '12px sans-serif'
  ctx.textAlign = 'left'
  ctx.textBaseline = 'top'
  for (const [value, labels] of groups) {
    const label = labels.join('/'), labelWidth = ctx.measureText(label).width + 8
    const left = Math.max(plotLeft, Math.min(canvas.width - plotRight - labelWidth, xAt(value) - labelWidth / 2))
    ctx.fillStyle = '#111d2a'
    ctx.fillRect(left, bottom - 15, labelWidth, 15)
    ctx.fillStyle = labels.includes('T1') ? '#fbbf24' : '#38bdf8'
    ctx.fillText(label, left + 4, bottom - 14)
  }
  ctx.restore()
}
