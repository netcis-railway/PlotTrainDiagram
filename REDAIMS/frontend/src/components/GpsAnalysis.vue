<script setup lang="ts">
import { basemap, basemaps, selectBasemap } from "../stores/gpsBasemap"
import { language, translate } from '../stores/language'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { channels, type GpsData, type SampleRange } from '../api/gps'
import { drawMap, drawSeries, drawSeriesTimeOverlay, fitTrack, followPosition, marker, plotLeft, plotRight, plotRow, plotTop, projectTrack, screen, timeWindow, zoomTimeWindow } from '../gpsPlots'
import { measurementUtc, measurementValue } from '../gpsMeasurements'

const props = defineProps<{ data: GpsData; saving: boolean; readOnly?: boolean }>()
const emit = defineEmits<{
  save: [kind: 'map' | 'series', image: Blob, settings: object]
  exportData: [ranges: SampleRange[]]
  saveSection: [ranges: SampleRange[]]
  saveEdits: [ranges: SampleRange[]]
}>()
const width = 1000
const mapHeight = 380
const mapCanvas = ref<HTMLCanvasElement>()
const seriesCanvas = ref<HTMLCanvasElement>()
const mapBackground = document.createElement('canvas')
mapBackground.width = width
mapBackground.height = mapHeight
const seriesBackground = document.createElement('canvas')
seriesBackground.width = width
const tiles = new Map<string, HTMLImageElement>()
const time = ref(0)
const cursorLocked = ref(false)
const t1 = ref<number | null>(null), t2 = ref<number | null>(null)
const timeDifference = computed(() => t1.value === null || t2.value === null ? null : t2.value - t1.value)
const timeMarks = computed(() => [{ label: 'T1', value: t1.value }, { label: 'T2', value: t2.value }])
const multiplier = ref(1)
const playing = ref(false)
const follow = ref(false)
type Clip = { start: number; end: number; deleted: boolean }
const clips = ref<Clip[]>([{ start: 0, end: props.data.points.length, deleted: false }])
const history: Clip[][] = []
const undoCount = ref(0)
const retained = computed<SampleRange[]>(() => clips.value
  .filter(clip => !clip.deleted).map(clip => [clip.start, clip.end]))
const hasDeleted = computed(() => clips.value.some(clip => clip.deleted))
const track = computed(() => projectTrack(props.data.points))
const position = ref(fitTrack(track.value, width, mapHeight))
const duration = computed(() => props.data.summary.duration)
const timeUnit = computed(() => props.data.summary.sample_index ? translate('点序') : 's')
const range = ref<[number, number]>([0, duration.value])
const seriesDragging = ref(false)
let seriesGesture: { pointer: number; x: number; start: number; span: number; plotWidth: number } | undefined
const keys = ref<string[]>(['speed', 'altitude', 'longitudinal', 'roll'])
const available = computed(() => channels.filter(channel => props.data.points.some(point => point[channel.index] !== null)))
const active = computed(() => available.value.filter(channel => keys.value.includes(channel.key)))
const index = computed(() => {
  const points = props.data.points
  let low = 0, high = points.length - 1
  while (low < high) {
    const mid = Math.floor((low + high + 1) / 2)
    if (points[mid][0] <= time.value) low = mid
    else high = mid - 1
  }
  return low
})
const current = computed(() => props.data.points[index.value])
const clipIndex = computed(() => clips.value.findIndex(clip => clip.start <= index.value && index.value < clip.end))
const selectedClip = computed(() => clips.value[clipIndex.value])
const splitIndex = computed(() => {
  let boundary = index.value
  while (boundary > 0 && props.data.points[boundary - 1][0] === props.data.points[index.value][0]) boundary--
  return boundary
})
const canSplit = computed(() => selectedClip.value && !selectedClip.value.deleted
  && splitIndex.value > selectedClip.value.start && clips.value.length < 500)
let frame = 0
let timer = 0
let lastTick = 0
let mounted = false
let mapDirty = true
let seriesDirty = true
let drag: { x: number; y: number; moved: boolean } | null = null
const exportError = ref('')

function render() {
  frame = 0
  if (mapDirty) {
    mapDirty = false
    drawMap(mapBackground, props.data.points, track.value, position.value,
      basemap.value.tiles, basemap.value.attribution, invalidateMap, tiles,
      basemap.value.labels, basemap.value.max_zoom)
  }
  const map = mapCanvas.value?.getContext('2d')
  if (map) {
    map.drawImage(mapBackground, 0, 0)
    const xy = track.value[index.value]
    if (xy) marker(map, screen(xy, position.value, width, mapHeight), '#fff')
  }
  const series = seriesCanvas.value?.getContext('2d')
  if (series && seriesCanvas.value) {
    if (seriesDirty) {
      seriesDirty = false
      seriesBackground.height = seriesCanvas.value.height
      drawSeries(seriesBackground, props.data.points, active.value, range.value,
        props.data.summary.gap_seconds ?? 15, props.data.summary.segmented, timeUnit.value)
    }
    series.drawImage(seriesBackground, 0, 0)
    const [start, end] = range.value
    const xAt = (second: number) => plotLeft + (second - start) / Math.max(end - start, .000001) * (width - plotLeft - plotRight)
    const bottom = seriesCanvas.value.height - 26
    for (const [clipNumber, clip] of clips.value.entries()) {
      if (!clip.deleted && clips.value.length === 1) continue
      const left = xAt(props.data.points[clip.start][0])
      const right = xAt(props.data.points[clip.end]?.[0] ?? duration.value)
      if (right < plotLeft || left > width - plotRight) continue
      const visibleLeft = Math.max(plotLeft, left)
      series.fillStyle = clip.deleted ? '#e34a5a65' : clipNumber === clipIndex.value ? '#38bdf830' : '#00000000'
      series.fillRect(visibleLeft, plotTop, Math.max(2, Math.min(width - plotRight, right) - visibleLeft), bottom - plotTop)
      if (clipNumber && left >= plotLeft) {
        series.fillStyle = '#38bdf8'
        series.fillRect(left, plotTop, 2, bottom - plotTop)
      }
    }
    drawSeriesTimeOverlay(seriesCanvas.value, time.value, range.value, props.data.summary, [t1.value, t2.value], timeUnit.value)
  }
}

function schedule() {
  if (mounted && !frame) frame = requestAnimationFrame(render)
}

function invalidateMap() { mapDirty = true; schedule() }
watch([position, basemap], invalidateMap, { flush: 'post' })
watch([active, range], () => { seriesDirty = true; schedule() }, { flush: 'post' })
watch(timeUnit, () => { seriesDirty = true; schedule() })
watch(language, () => { seriesDirty = true; invalidateMap() })
watch(time, schedule, { flush: 'post' })
watch([t1, t2], schedule, { flush: 'post' })
watch(() => props.data, () => { t1.value = null; t2.value = null; cursorLocked.value = false })
watch(clips, schedule)
watch([index, follow], followCurrent, { flush: 'post' })
onMounted(() => {
  mounted = true
  if (!active.value.length) keys.value = available.value.map(channel => channel.key)
  schedule()
})
onUnmounted(() => {
  mounted = false
  cancelAnimationFrame(frame)
  cancelAnimationFrame(timer)
})

function tick(now: number) {
  if (!playing.value) return
  if (lastTick && now - lastTick >= 40) {
    time.value = Math.min(duration.value, time.value + (now - lastTick) / 1000 * multiplier.value)
    lastTick = now
  } else if (!lastTick) lastTick = now
  if (time.value >= duration.value) playing.value = false
  if (playing.value) timer = requestAnimationFrame(tick)
}

function toggle() {
  playing.value = !playing.value
  cancelAnimationFrame(timer)
  if (playing.value) {
    cursorLocked.value = false
    if (time.value >= duration.value) time.value = 0
    lastTick = 0
    timer = requestAnimationFrame(tick)
  }
}

function seek(value: number) {
  time.value = Math.max(0, Math.min(duration.value, value))
}

function captureTime(mark: string) {
  if (!active.value.length || !Number.isFinite(time.value)) return
  if (mark === 'T1') t1.value = time.value
  else if (mark === 'T2') t2.value = time.value
}

function followCurrent() {
  const xy = track.value[index.value]
  if (!follow.value || !xy || drag) return
  position.value = followPosition(xy, position.value, width, mapHeight)
}

function editClips(next: Clip[]) {
  playing.value = false
  history.push(clips.value)
  undoCount.value = history.length
  clips.value = next
}

function splitClip() {
  const clip = selectedClip.value
  if (!canSplit.value || !clip) return
  const next = clips.value.slice()
  next.splice(clipIndex.value, 1, { ...clip, end: splitIndex.value }, { ...clip, start: splitIndex.value })
  editClips(next)
}

function toggleClip() {
  const clip = selectedClip.value
  if (!clip || (!clip.deleted && retained.value.length === 1)) return
  editClips(clips.value.map((item, i) => i === clipIndex.value ? { ...item, deleted: !item.deleted } : item))
}

function undo() {
  const previous = history.pop()
  if (previous) clips.value = previous
  undoCount.value = history.length
}

function canvasPoint(event: MouseEvent, canvas: HTMLCanvasElement) {
  const box = canvas.getBoundingClientRect()
  return [(event.clientX - box.left) * canvas.width / box.width,
    (event.clientY - box.top) * canvas.height / box.height]
}

function beginDrag(event: PointerEvent) {
  if (!mapCanvas.value || event.button !== 0) return
  const [x, y] = canvasPoint(event, mapCanvas.value)
  mapCanvas.value.setPointerCapture(event.pointerId)
  drag = { x, y, moved: false }
}

function moveMap(event: PointerEvent) {
  if (!drag || !mapCanvas.value) return
  const [x, y] = canvasPoint(event, mapCanvas.value)
  const dx = x - drag.x, dy = y - drag.y
  if (Math.hypot(dx, dy) < 3 && !drag.moved) return
  follow.value = false
  const scale = 256 * 2 ** position.value.zoom
  position.value = { ...position.value, x: position.value.x - dx / scale,
    y: Math.max(0, Math.min(1, position.value.y - dy / scale)) }
  drag = { x, y, moved: true }
}

function endDrag(event: PointerEvent) {
  if (!drag || !mapCanvas.value) return
  if (!drag.moved) {
    const [x, y] = canvasPoint(event, mapCanvas.value)
    let closest = 18, best = -1
    for (const [step, xy] of track.value.entries()) {
      if (!xy) continue
      const [xx, yy] = screen(xy, position.value, width, mapHeight)
      const distance = Math.hypot(xx - x, yy - y)
      if (distance < closest) { closest = distance; best = step }
    }
    const selected = best >= 0 ? track.value[best] : null
    if (selected) {
      seek(props.data.points[best][0])
      position.value = { ...position.value, x: selected[0], y: selected[1] }
    }
  }
  drag = null
}

function zoomMap(change: number) {
  position.value = { ...position.value, zoom: Math.min(19, Math.max(0, position.value.zoom + change)) }
  followCurrent()
}

function seriesFraction(event: MouseEvent) {
  if (!seriesCanvas.value) return
  const [x] = canvasPoint(event, seriesCanvas.value)
  return Math.max(0, Math.min(1, (x - plotLeft) / (width - plotLeft - plotRight)))
}

function beginSeriesGesture(event: PointerEvent) {
  const canvas = seriesCanvas.value
  if (!canvas || event.button !== 0 || seriesGesture) return
  const [start, end] = range.value
  const plotWidth = canvas.getBoundingClientRect().width * (width - plotLeft - plotRight) / width
  if (plotWidth <= 0) return
  canvas.setPointerCapture(event.pointerId)
  seriesGesture = { pointer: event.pointerId, x: event.clientX, start, span: end - start, plotWidth }
}

function panSeries(event: PointerEvent) {
  const gesture = seriesGesture
  if (!gesture || event.pointerId !== gesture.pointer) return
  const delta = event.clientX - gesture.x
  if (!seriesDragging.value && Math.abs(delta) < 4) return
  seriesDragging.value = true
  range.value = timeWindow(gesture.start - delta / gesture.plotWidth * gesture.span, gesture.span, duration.value)
}

function moveSeries(event: PointerEvent) {
  if (seriesGesture) { panSeries(event); return }
  const canvas = seriesCanvas.value
  if (!canvas || cursorLocked.value || playing.value || event.pointerType === 'touch') return
  const [x, y] = canvasPoint(event, canvas)
  if (x < plotLeft || x > width - plotRight || y < plotTop || y > canvas.height - 26) return
  const fraction = (x - plotLeft) / (width - plotLeft - plotRight)
  seek(range.value[0] + fraction * (range.value[1] - range.value[0]))
}

function endSeriesGesture(event: PointerEvent) {
  if (event.pointerId !== seriesGesture?.pointer) return
  if (event.type === 'pointerup') panSeries(event)
  if (!seriesDragging.value && event.type === 'pointerup') {
    const fraction = seriesFraction(event)
    if (fraction !== undefined) {
      seek(range.value[0] + fraction * (range.value[1] - range.value[0]))
      cursorLocked.value = !cursorLocked.value
      if (cursorLocked.value) { playing.value = false; cancelAnimationFrame(timer) }
    }
  }
  seriesGesture = undefined
  seriesDragging.value = false
}

function zoomTime(scale: number, anchor?: number) {
  const [low, high] = range.value
  const cursorAnchor = high > low && time.value >= low && time.value <= high
    ? (time.value - low) / (high - low) : .5
  range.value = zoomTimeWindow(range.value, duration.value, scale, anchor ?? cursorAnchor)
}

function wheelSeries(event: WheelEvent) {
  if (!event.deltaY || seriesGesture) return
  zoomTime(event.deltaY < 0 ? .8 : 1.25, seriesFraction(event))
}

function exportPlot(kind: 'map' | 'series') {
  exportError.value = ''
  const canvas = kind === 'map' ? mapCanvas.value : seriesCanvas.value
  const settings = {
    time: time.value, range: range.value, channels: active.value.map(channel => channel.key),
    ...(kind === 'series' ? { time_markers: { T1: t1.value, T2: t2.value, difference: timeDifference.value } } : {}),
    ...(kind === 'map' ? { position: position.value, basemap: basemap.value.id } : {}),
  }
  try {
    canvas?.toBlob(image => {
      if (!mounted) return
      if (!image) { exportError.value = translate('无法生成 PNG'); return }
      emit('save', kind, image, settings)
    }, 'image/png')
  } catch (reason) { exportError.value = String(reason) }
}

function display(value: number | null, digits = 2) {
  return value === null ? '—' : value.toFixed(digits)
}
</script>

<template>
  <div class="gps-analysis">
    <div class="playback">
      <button type="button" :disabled="!duration" @click="toggle">{{ playing ? translate('暂停') : translate('播放') }}</button>
      <input :aria-label="translate('播放进度')" type="range" min="0" :max="duration" step="any" :value="time"
        :disabled="!duration" @input="seek(Number(($event.target as HTMLInputElement).value))" />
      <label>{{ translate('倍速') }} <select v-model.number="multiplier"><option v-for="rate in [.5, 1, 2, 4, 8]" :key="rate" :value="rate">{{ rate }}×</option></select></label>
      <span>{{ time.toFixed(1) }} / {{ duration.toFixed(1) }} {{ timeUnit }} · {{ current[9].toFixed(1) }} m</span>
      <span v-if="current[1] === null">{{ translate('当前采样点缺少坐标') }}</span>
    </div>
    <section>
      <div class="plot-header"><h3>{{ translate('地图轨迹') }}</h3>
        <label class="basemap-control">{{ translate('底图') }}
          <select :value="basemap.id" @change="selectBasemap(($event.target as HTMLSelectElement).value)">
            <option v-for="map in basemaps" :key="map.id" :value="map.id">{{ translate(map.label) }}</option>
          </select>
        </label>
        <button type="button" :aria-label="translate('放大地图')" @click="zoomMap(1)">＋</button>
        <button type="button" :aria-label="translate('缩小地图')" @click="zoomMap(-1)">−</button>
        <button type="button" @click="position = fitTrack(track, width, mapHeight)">{{ translate('全程') }}</button>
        <label class="follow"><input v-model="follow" type="checkbox" />{{ translate('跟随当前位置') }}</label>
        <button v-if="!readOnly" type="button" :disabled="saving" @click="exportPlot('map')">{{ translate('保存地图') }}</button>
      </div>
      <canvas ref="mapCanvas" class="track-map" :width="width" :height="mapHeight" :aria-label="translate('GPS 地图轨迹')"
        @pointerdown="beginDrag" @pointermove="moveMap" @pointerup="endDrag" @pointercancel="drag = null"
        @wheel.prevent="zoomMap($event.deltaY < 0 ? 1 : -1)" />
      <small v-if="available.some(channel => channel.key === 'speed')" class="legend">
        <span />{{ translate('速度') }} 0–100+ km/h{{ data.summary.estimated_speed ? translate('（轨迹估算）') : '' }}
      </small>
    </section>
    <section>
      <div class="plot-header"><h3>{{ translate('指标时序图') }}</h3>
        <button type="button" @click="zoomTime(.5)">{{ translate('缩小时间范围') }}</button>
        <button type="button" @click="zoomTime(2)">{{ translate('扩大时间范围') }}</button>
        <button type="button" @click="range = [0, duration]">{{ translate('全程') }}</button>
        <button v-if="!readOnly" type="button" :disabled="saving || !active.length" @click="exportPlot('series')">{{ translate('保存时序图') }}</button>
      </div>
      <div v-if="!readOnly" class="plot-header segment-tools" role="group" :aria-label="translate('时序图编辑')">
        <button type="button" :disabled="saving || !canSplit" @click="splitClip">{{ translate('在游标处分段') }}</button>
        <button type="button" :disabled="saving || (!selectedClip?.deleted && retained.length === 1)" @click="toggleClip">
          {{ selectedClip?.deleted ? translate('恢复片段') : translate('删除片段') }}
        </button>
        <button type="button" :disabled="saving || !undoCount" @click="undo">{{ translate('撤销') }}</button>
        <button type="button" :disabled="saving || !hasDeleted" @click="emit('saveEdits', retained)">{{ translate('保存修改') }}</button>
        <button type="button" :disabled="saving" @click="emit('exportData', retained)">{{ translate('导出保留片段 CSV') }}</button>
        <button type="button" :disabled="saving || !selectedClip || selectedClip.deleted"
          @click="selectedClip && emit('saveSection', [[selectedClip.start, selectedClip.end]])">{{ translate('保存当前片段为 section') }}</button>
      </div>
      <div class="channels">
        <label v-for="channel in channels" :key="channel.key">
          <input v-model="keys" type="checkbox" :value="channel.key" :disabled="!available.includes(channel)" />
          {{ translate(channel.label) }} {{ display(current[channel.index], channel.index < 3 ? 6 : 2) }} {{ channel.unit }}
        </label>
      </div>
      <div class="time-measurements" role="group" :aria-label="translate('时间测量工具栏')">
        <div v-for="mark in timeMarks" :key="mark.label" class="time-mark" :class="mark.label.toLowerCase()">
          <strong>{{ mark.label }}</strong>
          <label>{{ timeUnit }}<input readonly :value="measurementValue(mark.value)" :aria-label="translate('{mark} 时间值（{unit}）', { mark: mark.label, unit: timeUnit })" /></label>
          <label>UTC<input class="utc-time" readonly :value="measurementUtc(data.summary, mark.value) || '—'" :aria-label="`${mark.label} UTC`" :title="measurementUtc(data.summary, 0) ? 'UTC' : translate('数据没有绝对时间，无法换算 UTC。')" /></label>
          <button type="button" :disabled="!active.length" :aria-label="translate('将当前游标时间设为 {mark}', { mark: mark.label })" @click="captureTime(mark.label)">{{ translate('选择') }}</button>
        </div>
        <label class="time-difference"><strong>T2 − T1 =</strong><input readonly :value="measurementValue(timeDifference)" :aria-label="translate('T2−T1 时间差（{unit}）', { unit: timeUnit })" /><span>{{ timeUnit }}</span></label>
        <span class="cursor-lock-status" role="status">{{ translate(cursorLocked ? '时间线已锁定，再次单击曲线图解锁' : '时间线跟随鼠标，单击曲线图锁定') }}</span>
      </div>
      <canvas v-show="active.length" ref="seriesCanvas" :width="width" :height="plotTop + active.length * plotRow + 28"
        class="series-chart" :class="{ dragging: seriesDragging }" :aria-label="translate('GPS 指标时序图')"
        @pointerdown="beginSeriesGesture" @pointermove="moveSeries" @pointerup="endSeriesGesture"
        @pointercancel="endSeriesGesture" @lostpointercapture="endSeriesGesture" @wheel.prevent="wheelSeries" />
      <small v-if="active.length">{{ translate('单击锁定／解锁时间线 · 按住左键拖动平移 · 滚轮缩放') }}</small>
      <p v-if="!active.length">{{ translate('选择一个指标查看时序图。') }}</p>
      <div v-if="!readOnly" class="segment-editor">
        <div class="plot-header segment-list" :aria-label="translate('轨迹片段')">
          <button v-for="(clip, number) in clips" :key="clip.start" type="button"
            :aria-pressed="clipIndex === number" :class="{ deleted: clip.deleted }"
            @click="playing = false; seek(data.points[clip.start][0])">
            {{ number + 1 }} · {{ data.points[clip.start][0].toFixed(2) }}–{{ data.points[clip.end - 1][0].toFixed(2) }} {{ timeUnit }}{{ clip.deleted ? translate('（已删除）') : '' }}
          </button>
        </div>
      </div>
    </section>
    <details><summary>{{ translate('数据散度分析') }}</summary><p>{{ translate('预留 · G–G 散点图将在后续版本实现。') }}</p></details>
    <p v-if="exportError" role="alert">{{ exportError }}</p>
  </div>
</template>

<style scoped>
.gps-analysis { display: grid; gap: 1rem }
.playback, .plot-header, .channels { display: flex; align-items: center; flex-wrap: wrap; gap: .55rem }
.playback input { flex: 1; min-width: 9rem }
.playback label, .channels label { display: flex; align-items: center }
.channels input { width: auto; margin: 0 }
.follow, .basemap-control { display: flex; align-items: center }
.follow input { width: auto }
.segment-list, .segment-tools { margin-top: .55rem }
.segment-list button[aria-pressed="true"] { outline: 2px solid var(--selected) }
.segment-list .deleted { text-decoration: line-through; opacity: .65 }
h3 { margin: 0 auto 0 0 }
canvas { display: block; width: 100%; margin-top: .5rem; border-radius: 6px; cursor: crosshair }
.track-map { cursor: grab; touch-action: none }
.track-map:active { cursor: grabbing }
.series-chart { cursor: grab; touch-action: pan-y }
.series-chart.dragging { cursor: grabbing }
.channels { margin-top: .55rem }
.time-measurements { display: flex; flex-wrap: wrap; gap: .65rem 1rem; align-items: center; margin-top: .65rem; padding: .65rem; border: 1px solid var(--border); border-radius: 6px; background: var(--soft); font-size: .85rem; }
.time-mark { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; }
.time-mark > strong { border-left: 3px solid #fbbf24; padding-left: .35rem; }
.time-mark.t2 > strong { border-color: #38bdf8; }
.time-mark label, .time-difference { display: flex; align-items: center; gap: .3rem; margin: 0; }
.time-measurements input { width: 7.5rem; padding: .35rem .4rem; margin: 0; font-variant-numeric: tabular-nums; }
.time-measurements .utc-time { width: 14.5rem; }
.time-measurements button { padding: .4rem .65rem; }
.time-difference { flex-wrap: wrap; }
.channels label, .legend { padding: .25rem .4rem; font-size: .85rem }
.legend { display: flex; gap: .5rem; align-items: center }
.legend span { width: 70px; height: 5px; background: linear-gradient(90deg, red, yellow, green); border-radius: 5px }
</style>
