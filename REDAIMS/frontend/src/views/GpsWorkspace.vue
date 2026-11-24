<script setup lang="ts">
import { configureBasemaps } from "../stores/gpsBasemap"
import type { Basemap } from "../api/gps"
import { translate } from '../stores/language'
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import GpsAnalysis from '../components/GpsAnalysis.vue'
import GpsImport from '../components/GpsImport.vue'
import ItemTree from '../components/ItemTree.vue'
import CatalogSplitter from '../components/CatalogSplitter.vue'
import type { CatalogTreeNode } from '../types/catalogTree'
import type { Kind } from '../api/client'
import { formatLabels, gpsClient, type Chart, type GpsData, type GpsSection, type Line, type Named, type SampleRange, type TestDetail } from '../api/gps'

const props = defineProps<{ displayName: string }>()
const widthKey = 'redaims.gps-navigation-width'
function restoreWidth() {
  try {
    const width = Number(localStorage.getItem(widthKey) || 280)
    return Number.isFinite(width) ? Math.max(180, Math.min(520, width)) : 280
  } catch { return 280 }
}
const sidebarWidth = ref(restoreWidth())
watch(sidebarWidth, width => {
  try { localStorage.setItem(widthKey, String(width)) } catch { /* in-memory fallback */ }
})
const user = ref('localuser')
const users = ref(['localuser'])
const client = gpsClient(props.displayName, () => user.value)
const trees = ref<Record<string, Line[]>>({})
const lines = computed(() => trees.value[user.value] ?? [])
const lineId = ref('')
const testId = ref('')
const detail = shallowRef<TestDetail>()
const openSection = shallowRef<{ section: GpsSection; data: GpsData }>()
const pendingEdits = shallowRef<SampleRange[]>()
const editConfirmation = ref<HTMLDialogElement>()
const busy = ref(false)
const error = ref('')
const notice = ref('')
const preview = ref<{ url: string; id: string }>()
const line = computed(() => lines.value.find(item => item.id === lineId.value))
const linePath = computed(() => '/lines/' + lineId.value)
const path = computed(() => linePath.value + '/tests/' + testId.value)
let disposed = false

const treeLabels: Record<Kind, string> = {
  user: '用户', network: '线路', batch: 'test', run: 'sector',
  scenario: '', case: '', algorithm: '',
}
const localizedTreeLabels = computed(() => Object.fromEntries(
  Object.entries(treeLabels).map(([kind, label]) => [kind, translate(label)]),
) as Record<Kind, string>)
const treeNodes = computed(() => {
  const nodes: CatalogTreeNode[] = []
  const paths = new Map<string, string>()
  const targets = new Map<string, { user: string; line?: string; test?: string; section?: string }>()
  function add(id: string, parent_id: string | null, name: string, kind: Kind,
    target: { user: string; line?: string; test?: string; section?: string }) {
    nodes.push({ id, parent_id, name, kind, notes: '' })
    paths.set(id, parent_id ? paths.get(parent_id) + ' / ' + name : name)
    targets.set(id, target)
  }
  for (const name of users.value) {
    const userNode = 'gps-user:' + name
    add(userNode, null, name, 'user', { user: name })
    for (const route of trees.value[name] ?? []) {
      const lineNode = userNode + '/' + route.id
      add(lineNode, userNode, route.name, 'network', { user: name, line: route.id })
      for (const test of route.tests) {
        const testNode = lineNode + '/' + test.id
        const target = { user: name, line: route.id, test: test.id }
        add(testNode, lineNode, test.name, 'batch', target)
        for (const section of test.sections ?? []) {
          add(testNode + '/' + section.id, testNode, section.name, 'run', { ...target, section: section.id })
        }
      }
    }
  }
  return { nodes, targets, paths }
})
const selectedNode = computed(() => [
  'gps-user:' + user.value, lineId.value, testId.value, openSection.value?.section.id,
].filter(Boolean).join('/'))

function treePath(id: string) {
  return treeNodes.value.paths.get(id) ?? ''
}

function closePreview() {
  if (preview.value) URL.revokeObjectURL(preview.value.url)
  preview.value = undefined
}

onUnmounted(() => { disposed = true; closePreview() })

async function run(action: () => Promise<unknown>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try { await action() }
  catch (reason) { error.value = String(reason) }
  finally { busy.value = false }
}

async function fetchTree(name: string) {
  const tree = await gpsClient(props.displayName, () => name)
    .json<{ lines: Line[]; tiles: string; attribution: string; basemaps?: Basemap[]; default_basemap?: string }>('')
  tree.lines.sort((a, b) => a.name.localeCompare(b.name))
  for (const item of tree.lines) item.tests.sort((a, b) => a.name.localeCompare(b.name))
  configureBasemaps({ tiles: tree.tiles, attribution: tree.attribution },
    tree.basemaps ?? [], tree.default_basemap ?? 'default')
  return tree.lines
}

async function loadTree() {
  const name = user.value
  trees.value = { ...trees.value, [name]: await fetchTree(name) }
  if (!line.value) selectLine('')
  else if (testId.value && !line.value.tests.some(test => test.id === testId.value)) selectLine(lineId.value)
}

function selectLine(id: string) {
  pendingEdits.value = undefined
  closePreview()
  openSection.value = undefined
  lineId.value = id
  testId.value = ''
  detail.value = undefined
}

async function loadTest(id: string, ownerLine = lineId.value) {
  pendingEdits.value = undefined
  if (lineId.value === ownerLine && testId.value === id && openSection.value) {
    openSection.value = undefined
    return
  }
  openSection.value = undefined
  closePreview()
  lineId.value = ownerLine
  testId.value = id
  detail.value = undefined
  detail.value = await client.json<TestDetail>(path.value)
}

function refresh() {
  void run(async () => {
    users.value = await client.json<string[]>('/users')
    trees.value = Object.fromEntries(await Promise.all(users.value.map(async name => [name, await fetchTree(name)])))
    if (!line.value) selectLine('')
    else if (testId.value && !line.value.tests.some(test => test.id === testId.value)) selectLine(lineId.value)
    else if (testId.value) {
      const section = openSection.value?.section.id
      detail.value = await client.json<TestDetail>(path.value)
      if (section && detail.value.test.sections?.some(item => item.id === section)) await loadSection(section)
      else openSection.value = undefined
    }
  })
}

onMounted(refresh)

function switchUser(name: string) {
  user.value = name
  selectLine('')
}

function selectTreeNode(node: CatalogTreeNode) {
  const target = treeNodes.value.targets.get(node.id)
  if (!target) return
  void run(async () => {
    if (user.value !== target.user) switchUser(target.user)
    if (!target.test) {
      selectLine(target.line ?? '')
      return
    }
    if (target.test !== testId.value || !detail.value) await loadTest(target.test, target.line)
    if (target.section) await loadSection(target.section)
    else openSection.value = undefined
  })
}

function createUser() {
  const name = window.prompt(translate('新建 GPS 用户名'))?.trim()
  if (!name) return
  void run(async () => {
    const result = await client.named<{ name: string }>('/users', 'POST', name)
    switchUser(result.name)
    users.value = await client.json<string[]>('/users')
    await loadTree()
  })
}

function reloadSource() {
  const version = detail.value?.test.version
  if (!version) return
  void run(async () => {
    detail.value = await client.json<TestDetail>(
      path.value + '/reload-source?' + new URLSearchParams({ expected_version: version }),
      { method: 'POST' },
    )
    closePreview()
    notice.value = translate('已重新读取原始文件并更新分析。')
  })
}

function editRequest(ranges: SampleRange[], name?: string): RequestInit {
  return {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ version: detail.value?.test.version, ranges, name }),
  }
}

function downloadFile(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function exportData(ranges: SampleRange[]) {
  void run(async () => {
    const blob = await client.image(path.value + '/export', editRequest(ranges))
    if (!disposed) downloadFile(blob, detail.value?.test.name + '-edited.csv')
  })
}

function saveSection(ranges: SampleRange[]) {
  const name = window.prompt(translate('输入 section 名称'))?.trim()
  if (!name) return
  void run(async () => {
    const current = detail.value
    if (!current) return
    const section = await client.json<GpsSection>(path.value + '/sections', editRequest(ranges, name))
    updateSection(section)
    notice.value = `${translate('已保存 section：')} ${section.name}`
  })
}

function updateSection(section: GpsSection) {
  const current = detail.value
  if (!current) return
  const sections = [...(current.test.sections ?? []).filter(item => item.id !== section.id), section]
  sections.sort((a, b) => (a.start_time ?? Infinity) - (b.start_time ?? Infinity) || a.name.localeCompare(b.name))
  detail.value = { ...current, test: { ...current.test, sections } }
  const test = line.value?.tests.find(item => item.id === current.test.id)
  if (test) test.sections = sections
}

function renameSection() {
  const current = openSection.value
  if (!current) return
  const name = window.prompt(translate('修改 section 名称'), current.section.name)?.trim()
  if (!name || name === current.section.name) return
  void run(async () => {
    const section = await client.named<GpsSection>(path.value + '/sections/' + current.section.id, 'PATCH', name)
    updateSection(section)
    openSection.value = { ...current, section }
  })
}

function saveEdits(target: 'working' | 'original') {
  const ranges = pendingEdits.value
  const version = detail.value?.test.version
  if (!ranges || !version) return
  void run(async () => {
    detail.value = await client.json<TestDetail>(path.value + '/save-edits', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ version, ranges, target }),
    })
    closeEditConfirmation()
    closePreview()
    notice.value = target === 'original' ? translate('已覆盖原始文件和工作数据。') : translate('已更新工作数据，原始文件已保留。')
  })
}

async function confirmEdits(ranges: SampleRange[]) {
  if (busy.value || pendingEdits.value) return
  error.value = ''
  pendingEdits.value = ranges
  await nextTick()
  editConfirmation.value?.showModal()
}

function closeEditConfirmation() {
  editConfirmation.value?.close()
  pendingEdits.value = undefined
}

async function loadSection(id: string) {
  openSection.value = await client.json<typeof openSection.value>(path.value + '/sections/' + id)
}

function downloadSection() {
  const section = openSection.value?.section
  if (!section) return
  void run(async () => {
    const file = await client.image(path.value + '/sections/' + section.id + '/export')
    if (!disposed) downloadFile(file, section.name + '.csv')
  })
}

function edit(kind: 'line' | 'test', rename = false) {
  const existing = kind === 'line' ? line.value?.name : detail.value?.test.name
  const label = kind === 'line' ? '线路' : 'test'
  const name = window.prompt(translate(rename ? `修改${label}名称` : `新建${label}名称`), rename ? existing : '')?.trim()
  if (!name) return
  void run(async () => {
    if (kind === 'line') {
      const entity = await client.named<Named>(rename ? linePath.value : '/lines', rename ? 'PATCH' : 'POST', name)
      await loadTree()
      selectLine(entity.id)
    } else {
      const entity = await client.named<Named>(rename ? path.value : linePath.value + '/tests', rename ? 'PATCH' : 'POST', name)
      await loadTree()
      await loadTest(entity.id)
    }
  })
}

function remove() {
  if (!window.confirm(translate('删除此 test 及其轨迹文件、配置和已保存图表？'))) return
  void run(async () => {
    await client.json(path.value, { method: 'DELETE' })
    selectLine(lineId.value)
    await loadTree()
  })
}

function save(kind: 'map' | 'series', image: Blob, settings: object) {
  const current = detail.value
  if (!current?.test.version) return
  void run(async () => {
    const chart = await client.upload<Chart>(path.value + '/charts', {
      kind, version: current.test.version!, settings_json: JSON.stringify(settings),
    }, image)
    detail.value = { ...current, test: { ...current.test, charts: [chart, ...current.test.charts] } }
    notice.value = translate('图表已保存到当前 test。')
  })
}

function showChart(chart: Chart, download = false) {
  void run(async () => {
    const image = await client.image(path.value + '/charts/' + chart.id)
    if (disposed) return
    const url = URL.createObjectURL(image)
    if (download) {
      const link = document.createElement('a')
      link.href = url
      link.download = `gps-${chart.kind}-${chart.id.slice(0, 8)}.png`
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } else {
      closePreview()
      preview.value = { id: chart.id, url }
    }
  })
}
</script>

<template>
  <main class="workspace" :style="{ '--catalog-width': `${sidebarWidth}px` }">
    <aside id="gps-navigation" class="item-sidebar" :aria-label="translate('GPS 分类树')">
      <div class="item-sidebar-heading">
        <h2>GPS Data</h2>
        <button type="button" :disabled="busy" @click="refresh">{{ translate('刷新') }}</button>
      </div>
      <ItemTree :nodes="treeNodes.nodes" :selected="selectedNode" :labels="localizedTreeLabels" :path="treePath"
        storage-key="redaims.gps-tree-collapsed" :tree-label="translate('GPS 分类')" @select="selectTreeNode">
        <template #actions>
          <button type="button" :disabled="busy" @click="createUser">{{ translate('新建用户') }}</button>
        </template>
        <template #icon="{ row, expanded }">
          <svg v-if="row.node.kind === 'run'" class="tree-diagram" viewBox="0 0 20 18" aria-hidden="true">
            <path d="M3 1h9l5 5v11H3Z M12 1v5h5 M6 9h8 M6 12h8" />
          </svg>
          <svg v-else class="tree-folder" viewBox="0 0 20 18" aria-hidden="true">
            <path v-if="expanded" d="M2 6V3h6l2 2h7v2M2 7h17l-3 9H2Z" />
            <path v-else d="M2 3h6l2 2h8v11H2Z" />
          </svg>
        </template>
      </ItemTree>
    </aside>
    <CatalogSplitter v-model="sidebarWidth" controls="gps-navigation" :label="translate('调整 GPS 导航栏宽度')" />
    <section class="gps-main" :aria-label="translate('GPS 工作区')">
      <p v-if="error && !pendingEdits" role="alert" class="gps-error">{{ error }}</p>
      <p v-if="notice" role="status">{{ notice }}</p>
      <header v-if="!testId" class="page-heading">
        <h2>{{ line?.name || user }}</h2>
        <button v-if="line" type="button" :disabled="busy" @click="edit('line', true)">{{ translate('重命名线路') }}</button>
        <button type="button" :disabled="busy" @click="edit(line ? 'test' : 'line')">{{ line ? translate('新建 test') : translate('新建线路') }}</button>
      </header>
      <template v-if="!testId">
        <p v-if="!(line ? line.tests : lines).length">{{ line ? translate('该线路还没有 test。') : translate('新建线路后即可添加 test。') }}</p>
        <ul class="overview-list"><li v-for="item in line ? line.tests : lines" :key="item.id">
          <button type="button" :disabled="busy" @click="line ? run(() => loadTest(item.id)) : selectLine(item.id)">{{ item.name }}</button>
        </li></ul>
      </template>
      <template v-else-if="detail">
        <section v-if="openSection">
          <header class="page-heading">
            <h2>{{ detail.test.name }} / {{ openSection.section.name }}</h2>
            <button type="button" :disabled="busy" @click="openSection = undefined">{{ translate('返回 test') }}</button>
            <button type="button" :disabled="busy" @click="renameSection">{{ translate('重命名 section') }}</button>
            <button type="button" :disabled="busy" @click="downloadSection">{{ translate('下载 section CSV') }}</button>
          </header>
          <GpsAnalysis :key="openSection.section.id" :data="openSection.data"
            :saving="busy" read-only />
        </section>
        <div v-show="!openSection">
        <header class="page-heading"><h2>{{ detail.test.name }}</h2>
          <button type="button" :disabled="busy" @click="edit('test', true)">{{ translate('重命名') }}</button>
          <button type="button" :disabled="busy" @click="remove">{{ translate('删除 test') }}</button>
        </header>
        <p v-if="detail.test.filename" class="filename">{{ detail.test.filename }} · {{ formatLabels[detail.test.format ?? 'p-gear'] }}</p>
        <p v-if="detail.source_path" class="filename">
          {{ translate('原始文件（相对于 GPS 数据目录）') }} <code>{{ detail.source_path }}</code>
          <button type="button" :disabled="busy" @click="reloadSource">{{ translate('重新读取原始文件') }}</button>
        </p>
        <p v-if="detail.working_path" class="filename">
          {{ translate('工作数据（相对于 GPS 数据目录）') }} <code>{{ detail.working_path }}</code>
        </p>
        <p v-if="detail.data?.file_parameters !== undefined" class="file-parameters">
          <strong>{{ translate('文件参数') }}</strong> {{ detail.data.file_parameters || translate('（空）') }}
        </p>
        <GpsImport :key="testId + (detail.test.version || '')" :client="client" :path="path" :version="detail.test.version"
          @imported="pendingEdits = undefined; detail = $event; closePreview()" />
        <template v-if="detail.data">
          <div class="overview">
            <span>{{ translate('有效点') }} {{ detail.data.summary.valid }}</span>
            <span>{{ translate('无效轨迹行') }} {{ detail.data.summary.invalid }}</span>
            <span v-if="!detail.data.summary.sample_index">{{ translate('用时') }} {{ detail.data.summary.duration.toFixed(1) }} s</span>
            <span>{{ translate('估算距离') }} {{ (detail.data.summary.distance / 1000).toFixed(3) }} km</span>
            <span v-if="detail.data.summary.start">{{ detail.data.summary.start }} ～ {{ detail.data.summary.end }}</span>
          </div>
          <GpsAnalysis :key="detail.test.version" :data="detail.data"
            :saving="busy || !!pendingEdits" @save="save" @export-data="exportData" @save-section="saveSection"
            @save-edits="confirmEdits" />
          <dialog v-if="pendingEdits" ref="editConfirmation" class="edit-confirmation"
            aria-labelledby="gps-edit-title" @cancel.prevent="!busy && closeEditConfirmation()">
            <h3 id="gps-edit-title">{{ translate('保存修改') }}</h3>
            <p>{{ translate('保存后，已删除的区段将从当前工作数据中移除，且无法通过撤销恢复。') }}</p>
            <p>{{ translate('覆盖原始文件会用 REDAIMS 生成的同格式文件替换服务器内的原始副本。生成文件保留已识别的轨迹字段。') }}</p>
            <p v-if="error" role="alert" class="gps-error">{{ error }}</p>
            <p v-if="busy" role="status">{{ translate('正在保存…') }}</p>
            <div class="edit-confirmation-actions">
              <button type="button" :disabled="busy" @click="saveEdits('working')">{{ translate('只覆盖工作数据') }}</button>
              <button v-if="detail.test.format !== 'kml' && detail.test.format !== 'kmz'"
                type="button" class="danger" :disabled="busy" @click="saveEdits('original')">{{ translate('同时覆盖原始文件') }}</button>
              <button type="button" autofocus :disabled="busy" @click="closeEditConfirmation">{{ translate('取消') }}</button>
            </div>
          </dialog>
        </template>
        <section v-if="detail.test.charts.length" class="saved">
          <h3>{{ translate('已保存图表') }}</h3>
          <ul><li v-for="chart in detail.test.charts" :key="chart.id">
            <span>{{ chart.kind === 'map' ? translate('地图轨迹') : translate('指标时序图') }} · {{ new Date(chart.created).toLocaleString() }}{{ chart.version !== detail.test.version ? ' · 历史结果' : '' }}</span>
            <button type="button" :disabled="busy" @click="showChart(chart)">{{ translate('预览') }}</button>
            <button type="button" :disabled="busy" @click="showChart(chart, true)">{{ translate('下载') }}</button>
          </li></ul>
          <figure v-if="preview"><button type="button" @click="closePreview">{{ translate('关闭预览') }}</button><img :src="preview.url" alt="已保存的 GPS 图表" /></figure>
        </section>
        </div>
      </template>
      <p v-else-if="busy" role="status">{{ translate('正在加载 test…') }}</p>
    </section>
  </main>
</template>

<style scoped>
.gps-main { padding: .95rem }
.page-heading, .overview, .saved li { display: flex; flex-wrap: wrap; align-items: center; gap: .55rem }
.page-heading h2 { margin: 0 auto 0 0 }
.overview-list { padding-left: 1.2rem }
.overview-list li { margin: .35rem 0 }
.filename, .overview { overflow-wrap: anywhere }
.file-parameters { white-space: pre-wrap; overflow-wrap: anywhere }
.overview { margin: .9rem 0; font-size: .85rem }
.overview span { padding: .35rem .55rem; border: 1px solid #8192a34d; border-radius: 5px }
.gps-error { color: #dc5454 }
.edit-confirmation { width: min(32rem, calc(100% - 2rem)); margin: auto; padding: 1.25rem; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); color: var(--text); box-shadow: var(--shadow) }
.edit-confirmation::backdrop { background: #071423a8 }
.edit-confirmation h3 { margin-top: 0 }
.edit-confirmation-actions { display: flex; flex-wrap: wrap; gap: .5rem }
.saved ul { padding: 0 }
.saved li { margin: .4rem 0 }
figure { margin: .5rem 0 }
figure img { display: block; margin-top: .5rem; max-width: 100% }
</style>
