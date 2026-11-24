import { computed, ref, shallowRef } from 'vue'
import type { Basemap } from '../api/gps'

const storageKey = 'redaims.gps-basemap'
const trackOnly: Basemap = { id: 'none', label: '仅轨迹', tiles: '', attribution: '' }
const basemaps = shallowRef([trackOnly])
const defaultId = ref(trackOnly.id)
const preference = ref<string | null>(null)
try { preference.value = localStorage.getItem(storageKey) } catch { /* use deployment default */ }

const basemap = computed(() => basemaps.value.find(map => map.id === preference.value)
  ?? basemaps.value.find(map => map.id === defaultId.value) ?? basemaps.value[0])

export function configureBasemaps(legacy: Omit<Basemap, 'id' | 'label'>, custom: Basemap[], preferred: string) {
  const options = new Map([[trackOnly.id, trackOnly]])
  if (legacy.tiles) {
    const label = legacy.tiles.startsWith('https://tile.openstreetmap.org/')
      ? 'OpenStreetMap' : '服务器底图'
    options.set('default', { id: 'default', label, ...legacy })
  }
  for (const map of custom) {
    if (map.tiles && !options.has(map.id)) options.set(map.id, map)
  }
  basemaps.value = [...options.values()]
  defaultId.value = options.has(preferred) ? preferred : options.has('default') ? 'default' : trackOnly.id
}

export function selectBasemap(id: string) {
  if (!basemaps.value.some(map => map.id === id)) return
  preference.value = id
  try { localStorage.setItem(storageKey, id) } catch { /* apply without persistence */ }
}

export { basemap, basemaps }
