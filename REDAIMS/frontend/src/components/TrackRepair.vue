<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { post, request, type Change } from '../api/baseImport'
import { initialRepairRows, repairSelections, repairVisibleRows, repairLineState, setRepairLine, setRepairRowLine, setRepairDirection, setRepairLineDirection, setConflictRepairSelection, type RepairContext, type RepairRow, type RepairResult, type RepairIssue, type RouteOverride, type RouteReview } from '../api/trackRepair'
const props = defineProps<{ objectType?: 'base' | 'run'; objectId?: string; revision?: string; changes?: Change[]; dateBase?: string; jobId?: string; filename?: string }>()
const emit = defineEmits<{ close: []; applied: [changes: Change[], warnings: RepairIssue[]]; repaired: [file: File, warnings: number] }>()
const dialog = ref<HTMLDialogElement | null>(null), context = ref<RepairContext | null>(null), rows = ref<RepairRow[]>([])
const busy = ref(false), error = ref(''), result = ref<RepairResult | null>(null), search = ref('')
const repairConflicts = ref(false), routesConfirmed = ref(false), reviewDirty = ref(false)
const routeOverrides = ref<RouteOverride[]>([])
const warnings = computed(() => result.value?.warnings || context.value?.warnings || [])
const reviews = computed(() => result.value?.route_reviews || [])
let cancelled = false, saving: AbortController | null = null
const previousFocus = document.activeElement as HTMLElement | null
const url = props.jobId ? `/ingest/jobs/${props.jobId}/track-repair` : `/track-repair/${props.objectType}/${props.objectId}`
const draft = { revision: props.revision, changes: props.changes || [], date_base: props.dateBase || undefined }
const selections = computed(() => repairSelections(rows.value))
const valid = computed(() => selections.value.length > 0 && selections.value.every(train => train.lines.every(line => line.directions.length === 1)))
const shown = computed(() => repairVisibleRows(rows.value, search.value))
const lineStates = computed(() => new Map((context.value?.lines || []).map(line => [line.line_ind, repairLineState(shown.value, line.line_ind)])))
const canSave = computed(() => valid.value && !!result.value && !reviewDirty.value && !result.value.issues.length && reviews.value.every(review => review.line_ind !== null) && (!result.value.requires_confirmation || routesConfirmed.value))
function invalidate() { result.value = null; routeOverrides.value = []; routesConfirmed.value = false; reviewDirty.value = false }
function changeConflictMode() { setConflictRepairSelection(rows.value, repairConflicts.value); invalidate() }
function toggleLine(lineInd: number, checked: boolean) { setRepairLine(shown.value, lineInd, checked); invalidate() }
function toggleRowLine(line: RepairRow['lines'][number], checked: boolean) { setRepairRowLine(line, checked); invalidate() }
function chooseLineDirection(lineInd: number, direction: 'UB' | 'DB') { setRepairLineDirection(shown.value, lineInd, direction); invalidate() }
function chooseDirection(line: RepairRow['lines'][number], direction: 'UB' | 'DB') { setRepairDirection(line, direction); invalidate() }
function selectShown(selected: boolean) { shown.value.forEach(row => row.selected = selected); invalidate() }
function reviewTracks(review: RouteReview) { return review.options.find(option => option.line_ind === review.line_ind)?.tracks[review.direction] || [] }
function changeReview(review: RouteReview, field: 'line_ind' | 'direction' | 'track_code', value: string) {
  if (field === 'line_ind') {
    review.line_ind = value ? Number(value) : null
    const line = rows.value.find(row => row.train.id === review.train_id)?.lines.find(line => line.line_ind === review.line_ind)
    review.direction = line?.selected && line.DB ? 'DB' : 'UB'
  }
  else if (field === 'direction') review.direction = value as 'UB' | 'DB'
  review.track_code = field === 'track_code' && value ? Number(value) : null
  routeOverrides.value = routeOverrides.value.filter(override => override.event_id !== review.event_id)
  if (review.line_ind !== null) routeOverrides.value.push({ event_id: review.event_id, line_ind: review.line_ind, direction: review.direction, track_code: review.track_code })
  reviewDirty.value = true; routesConfirmed.value = false
}
async function load() {
  busy.value = true
  try {
    context.value = props.jobId ? await request<RepairContext>(`${url}/context`) : await post<RepairContext>(`${url}/context`, draft)
    if (!cancelled) rows.value = initialRepairRows(context.value)
  } catch (e) { error.value = String(e) } finally { busy.value = false }
}
async function submit(previewOnly: boolean) {
  if (!context.value || !valid.value || busy.value || cancelled || (!previewOnly && !canSave.value)) return
  busy.value = true; error.value = ''
  saving = new AbortController()
  try {
    const payload = { ...(!props.jobId ? draft : {}), repair_token: context.value.repair_token,
      selections: selections.value, repair_conflicts: repairConflicts.value,
      route_overrides: routeOverrides.value, routes_confirmed: !previewOnly && routesConfirmed.value, preview_only: previewOnly }
    const response = await fetch('/api/v1' + url + '/apply', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: saving.signal,
    })
    if (cancelled) return
    if (response.headers.get('content-type')?.includes('application/json')) {
      const value: RepairResult & { detail?: unknown } = await response.json()
      if (cancelled) return
      if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : JSON.stringify(value.detail))
      result.value = value; reviewDirty.value = false
      if (previewOnly) routesConfirmed.value = false
      for (const restored of value.restored_lines || []) {
        const line = rows.value.find(row => row.train.id === restored.train_id)?.lines.find(line => line.line_ind === restored.line_ind)
        if (line) setRepairRowLine(line, true)
      }
      if (!previewOnly && !props.jobId && value.can_apply) emit('applied', value.changes, value.warnings)
    } else {
      if (!response.ok) throw new Error('修复失败 (' + response.status + ')')
      const file = new File([await response.blob()], props.filename || '修复后时刻表.xlsx',
        { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
      if (!cancelled && !previewOnly) emit('repaired', file, Number(response.headers.get('X-Repair-Warnings') || 0))
    }
  } catch (e) { if (!cancelled) { error.value = String(e); if (previewOnly) { result.value = null; routesConfirmed.value = false } } }
  finally { busy.value = false; saving = null }
}
async function preview() { await submit(true) }
async function save() { await submit(false) }
function cancel() { cancelled = true; saving?.abort(); emit('close') }
onMounted(async () => { await nextTick(); dialog.value?.showModal(); await load(); dialog.value?.focus(); dialog.value?.scrollTo(0, 0) })
onUnmounted(() => { cancelled = true; saving?.abort(); previousFocus?.focus() })
</script>
<template><dialog ref="dialog" class="track-repair-dialog" tabindex="-1" @cancel.prevent="cancel" aria-labelledby="track-repair-title">
  <h2 id="track-repair-title">修复股道信息</h2>
  <p>默认补齐所选列车的空股道，缺少的 _G 列将自动插入。先生成股道预览，核对线路和方向后保存。</p>
  <details class="repair-help"><summary>线路、方向和逐站分配规则</summary>
    <p class="muted">按列车 SEQ 取得经过的车站，取 NODE_INFO 所属线路的并集，默认选择 UB。取消线路会清空并禁用 UB/DB，重新勾选默认选择 UB。每辆车的设置独立保留，搜索只改变显示内容。表头操作仅影响当前搜索结果中已勾选的列车；全选和清除也只作用于当前搜索结果。保存包含所有已勾选列车，包括搜索隐藏的列车。</p>
    <p class="muted">逐站按 NODE_INFO 确定线路：优先采用上一 SEQ 单线路车站的共同线路，其次采用下一 SEQ 单线路车站的共同线路，再取相邻车站的线路交集。交集有多条时暂选编号最小的线路，须手工核对并确认；无法确定时须手工指定有效线路。实际线路被取消时自动补回并默认用 UB，同时提示。</p>
    <p class="muted">停车优先使用到发线，通过优先使用正线。到发时刻相同按 1 秒占用。已有股道默认保留并核查冲突；勾选冲突修复后按列车显示顺序保留先占用者，调整后续冲突访问。容量或股道配置不足时提示并保留原值。</p>
  </details>
  <p v-if="jobId" class="item-context">保存后使用修复文件重新预检，再确认导入。</p><p v-else class="item-context">保存后写入当前编辑草稿，再校验并保存。</p>
  <label class="confirmation"><input v-model="repairConflicts" type="checkbox" :disabled="busy" @change="changeConflictMode" />修复已有冲突的股道分配</label>
  <p v-if="busy" role="status">正在处理…</p><p v-if="error" class="error" role="alert">{{ error }}</p>
  <template v-if="context"><fieldset :disabled="busy">
    <div class="repair-tools"><label>查找列车<input v-model="search" placeholder="输入车次号" /></label><button @click="selectShown(true)">全选当前结果</button><button @click="selectShown(false)">清除当前结果选择</button><span>已选 {{ selections.length }} / {{ rows.length }} 列车；当前显示 {{ shown.length }}</span></div>
    <div class="table-wrap repair-matrix"><table aria-label="股道修复列车线路方向选择"><thead><tr><th>列车</th><th v-for="line in context.lines" :key="line.line_ind">
      <label class="confirmation"><input type="checkbox" :disabled="lineStates.get(line.line_ind)?.disabled" :checked="lineStates.get(line.line_ind)?.checked || false" :indeterminate="lineStates.get(line.line_ind)?.indeterminate || false" :aria-label="`当前所选列车 线路 ${line.line_ind}`" @change="toggleLine(line.line_ind, ($event.target as HTMLInputElement).checked)" />线路 {{ line.line_ind }}</label><small>{{ line.line_name_chn }}</small>
      <div class="repair-directions repair-header-directions" role="group" :aria-label="`线路 ${line.line_ind} 统一方向`"><label v-for="direction in (['UB', 'DB'] as const)" :key="direction"><input type="radio" :name="`track-repair-header-${line.line_ind}`" :checked="lineStates.get(line.line_ind)?.direction === direction" :disabled="lineStates.get(line.line_ind)?.disabled || !lineStates.get(line.line_ind)?.checked" :aria-label="`当前所选列车 线路 ${line.line_ind} ${direction}`" @change="chooseLineDirection(line.line_ind, direction)" />{{ direction }}</label></div>
    </th></tr></thead><tbody>
      <tr v-for="row in shown" :key="row.train.id"><th><label class="confirmation"><input v-model="row.selected" type="checkbox" :aria-label="`修复列车 ${row.train.train_course_id}`" @change="invalidate" />{{ row.train.train_course_id }}</label><small>{{ row.train.missing_g ? '缺少 _G 列' : `空股道 ${row.train.empty_count} / ${row.train.visits}` }}</small></th>
        <td v-for="line in row.lines" :key="line.line_ind" :class="{ 'repair-line-unavailable': !line.available }" :title="!line.available ? '该列车未经过此线路' : undefined" :aria-disabled="!line.available"><label class="confirmation"><input :checked="line.selected" type="checkbox" :disabled="!row.selected || !line.available" :aria-label="`${row.train.train_course_id} 线路 ${line.line_ind}`" @change="toggleRowLine(line, ($event.target as HTMLInputElement).checked)" />线路 {{ line.line_ind }}</label><div class="repair-directions"><label v-for="direction in (['UB', 'DB'] as const)" :key="direction"><input :checked="line[direction]" type="radio" :disabled="!row.selected || !line.available || !line.selected" :name="`track-repair-${row.train.id}-${line.line_ind}`" @change="chooseDirection(line, direction)" :aria-label="`${row.train.train_course_id} 线路 ${line.line_ind} ${direction}`" />{{ direction }}</label></div></td>
      </tr>
    </tbody></table></div>
    <p v-if="!valid" class="muted">请至少选择一辆列车，并为已选线路选择 UB 或 DB。</p>
    <template v-if="result">
      <p role="status">股道预览：拟修改 {{ result.changes.length }} 个访问，{{ reviews.length }} 个访问需要人工核对。</p>
      <div v-if="reviews.length" class="table-wrap repair-route-review"><table aria-label="逐站线路股道人工确认"><thead><tr><th>车次／车站／SEQ</th><th>相邻车站／共同线路</th><th>线路</th><th>方向</th><th>股道</th><th>说明</th></tr></thead><tbody>
        <tr v-for="review in reviews" :key="review.event_id"><th>{{ review.train_course_id }} · {{ review.node_name_chn }}<small>SEQ {{ review.visit_seq }}</small></th><td>上一站：{{ review.previous_node || '无' }}<br />下一站：{{ review.next_node || '无' }}<br />共同线路：{{ review.common_lines.join('、') || '无' }}</td>
          <td><select :value="review.line_ind ?? ''" :aria-label="`${review.train_course_id} SEQ ${review.visit_seq} 线路`" @change="changeReview(review, 'line_ind', ($event.target as HTMLSelectElement).value)"><option value="">请选择</option><option v-for="option in review.options" :key="option.line_ind" :value="option.line_ind">线路 {{ option.line_ind }}</option></select></td>
          <td><select :value="review.direction" :aria-label="`${review.train_course_id} SEQ ${review.visit_seq} 方向`" @change="changeReview(review, 'direction', ($event.target as HTMLSelectElement).value)"><option>UB</option><option>DB</option></select></td>
          <td><select :value="review.track_code ?? ''" :aria-label="`${review.train_course_id} SEQ ${review.visit_seq} 股道`" @change="changeReview(review, 'track_code', ($event.target as HTMLSelectElement).value)"><option value="">自动分配／保留原值</option><option v-for="track in reviewTracks(review)" :key="track" :value="track">{{ track }}</option></select></td><td>{{ review.message }}</td>
        </tr>
      </tbody></table></div>
      <p v-if="reviewDirty" class="muted">已修改逐站设置，请重新生成股道预览，再核对确认。</p>
      <label v-if="result.requires_confirmation" class="confirmation"><input v-model="routesConfirmed" type="checkbox" :disabled="reviewDirty || !!result.issues.length || reviews.some(review => review.line_ind === null)" />已逐站核对并确认线路、方向及股道分配，审阅下方提示信息</label>
    </template>
  </fieldset></template>
  <div class="editor-actions"><button type="button" :disabled="busy || !context || !valid" @click="preview">生成股道预览</button><button type="button" :disabled="busy || !context || !canSave" @click="save">保存修复结果</button><button type="button" @click="cancel">取消</button></div>
  <div v-if="result && result.issues.length" class="validation-error" role="alert"><p>请处理以下问题后重新生成预览。</p><ul><li v-for="(issue, i) in result.issues" :key="i">{{ issue.train_course_id }} · {{ issue.node_name_chn }}：{{ issue.message }}</li></ul></div>
  <div v-if="warnings.length" class="validation-warning"><p>股道修复提示（{{ warnings.length }} 条）</p><ul><li v-for="(issue, i) in warnings" :key="i">{{ issue.train_course_id }} · {{ issue.node_name_chn }}：{{ issue.message }}</li></ul></div>
</dialog></template>
