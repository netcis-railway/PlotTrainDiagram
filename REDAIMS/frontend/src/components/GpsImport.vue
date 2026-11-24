<script setup lang="ts">
import { translate } from '../stores/language'
import { computed, ref } from 'vue'
import { channels, formatLabels, type Preview, type Summary, type TestDetail } from '../api/gps'
import type { gpsClient } from '../api/gps'

const props = defineProps<{ client: ReturnType<typeof gpsClient>; path: string; version?: string }>()
const emit = defineEmits<{ imported: [detail: TestDetail] }>()
const file = ref<File>()
const encoding = ref('auto')
const delimiter = ref('auto')
const format = ref('auto')
const preview = ref<Preview>()
const summary = ref<Summary>()
const checked = ref('')
const columns = ref<Record<string, number>>({})
const timeFormat = ref('iso')
const timezone = ref(Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC')
const speed = ref('km/h')
const altitude = ref('m')
const acceleration = ref('G')
const angle = ref('degrees')
const gap = ref(15)
const busy = ref(false)
const error = ref('')
const fields = [{ key: 'time', label: '时间' }, ...channels]
const required = new Set(['time', 'longitude', 'latitude'])
const mappingIssue = computed(() => {
  if (preview.value && preview.value.format !== 'p-gear') return ''
  const missing = fields.filter(field => required.has(field.key) && !(columns.value[field.key] >= 0))
  if (missing.length) return translate('请选择必填字段：') + ' ' + missing.map(field => translate(field.label)).join(', ')
  const selected = new Map<number, string>()
  for (const field of fields) {
    const index = columns.value[field.key]
    if (!(index >= 0)) continue
    const previous = selected.get(index)
    if (previous) return `${previous}和${field.label}重复选择了第 ${index + 1} 列，请改选或取消选填字段。`
    selected.set(index, field.label)
  }
  return ''
})

function choose(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0]
  preview.value = summary.value = undefined
  checked.value = ''
  error.value = ''
  if (file.value) void inspect()
}

async function inspect() {
  if (!file.value) return
  busy.value = true
  error.value = ''
  preview.value = summary.value = undefined
  checked.value = ''
  try {
    const result = await props.client.upload<Preview>(
      props.path + '/preview', { encoding: encoding.value, delimiter: delimiter.value,
        filename: file.value.name, format: format.value }, file.value,
    )
    preview.value = result
    if (result.format === 'p-gear') {
      columns.value = Object.fromEntries(fields.map(field => [field.key, result.suggestions[field.key] ?? -1]))
      if (result.headers.includes('REDAIMS segment')) {
        timeFormat.value = result.headers[0] === 'Timestamp' ? 'iso' : 'elapsed_s'
        speed.value = 'km/h'
        altitude.value = 'm'
        acceleration.value = 'G'
        angle.value = 'degrees'
      }
    } else {
      summary.value = result.summary
      checked.value = mapping()
    }
  } catch (reason) { error.value = String(reason) }
  finally { busy.value = false }
}

function mapping() {
  if (preview.value && preview.value.format !== 'p-gear') return '{}'
  return JSON.stringify({
    columns: Object.fromEntries(Object.entries(columns.value).filter(([, value]) => value >= 0)),
    time_format: timeFormat.value, timezone: timezone.value, speed_unit: speed.value,
    altitude_unit: altitude.value, acceleration_unit: acceleration.value, angle_unit: angle.value,
    gap_seconds: gap.value,
  })
}

async function submit(commit: boolean) {
  if (!file.value || !preview.value || mappingIssue.value) return
  const options = mapping()
  if (commit && checked.value !== options) return
  if (commit && (props.version || summary.value?.invalid) &&
    !window.confirm(translate(props.version ? '替换当前轨迹数据？旧图表会保留为历史结果。' : '继续导入并保留有效数据？'))) return
  busy.value = true
  error.value = ''
  const query = {
    ...(preview.value.format === 'p-gear'
      ? { encoding: preview.value.encoding, delimiter: preview.value.delimiter } : {}),
    format: preview.value.format, mapping: options,
    filename: file.value.name, expected_version: props.version ?? '', commit: String(commit),
  }
  try {
    if (commit) {
      const result = await props.client.upload<TestDetail>(props.path + '/import', query, file.value)
      emit('imported', result)
      file.value = preview.value = summary.value = undefined
      checked.value = ''
    } else {
      summary.value = undefined
      checked.value = ''
      summary.value = await props.client.upload<Summary>(props.path + '/import', query, file.value)
      checked.value = options
    }
  } catch (reason) { error.value = String(reason) }
  finally { busy.value = false }
}
</script>

<template>
  <details :open="!version || undefined">
    <summary>{{ version ? translate('替换轨迹文件') : translate('导入轨迹文件') }}</summary>
    <fieldset :disabled="busy" class="import-options">
      <input :aria-label="translate('选择 GPS 轨迹文件')" type="file" accept=".csv,.gpx,.kml,.mkl,.kmz" @change="choose" />
      <label>{{ translate('数据格式') }} <select v-model="format" @change="inspect">
        <option value="auto">{{ translate('自动检测') }}</option><option value="p-gear">{{ translate('P-Gear（CSV）') }}</option><option value="gpx">GPX</option>
        <option value="kml">KML / MKL</option><option value="kmz">KMZ</option>
      </select></label>
      <label v-if="preview ? preview.format === 'p-gear' : ['auto', 'p-gear'].includes(format)">{{ translate('编码') }} <select v-model="encoding" @change="inspect">
        <option value="auto">{{ translate('自动') }}</option><option value="utf-8-sig">UTF-8</option>
        <option value="gb18030">GB18030</option><option value="utf-16">UTF-16</option>
      </select></label>
      <label v-if="preview ? preview.format === 'p-gear' : ['auto', 'p-gear'].includes(format)">{{ translate('分隔符') }} <select v-model="delimiter" @change="inspect">
        <option value="auto">{{ translate('自动') }}</option><option value=",">{{ translate('逗号') }}</option>
        <option value=";">{{ translate('分号') }}</option><option :value="'\t'">{{ translate('制表符') }}</option>
      </select></label>
      <template v-if="preview?.format === 'p-gear'">
        <p>{{ translate('识别结果') }} P-Gear · {{ preview.encoding }} · {{ preview.delimiter === '\t' ? translate('制表符') : preview.delimiter }}</p>
        <p class="file-parameters"><strong>{{ translate('文件参数') }}</strong> {{ preview.file_parameters || translate('（空）') }}</p>
        <div class="sample">
          <table><thead><tr><th v-for="(header, index) in preview.headers" :key="index">{{ header || translate('未命名列') }}</th></tr></thead>
            <tbody><tr v-for="(row, index) in preview.rows" :key="index">
              <td v-for="(_, column) in preview.headers" :key="column">{{ row[column] }}</td>
            </tr></tbody></table>
        </div>
        <div class="mapping">
          <label v-for="field in fields" :key="field.key">{{ translate(field.label) }}{{ required.has(field.key) ? translate('（必填）') : '' }}
            <select v-model.number="columns[field.key]">
              <option :value="-1">{{ translate('未映射') }}</option>
              <option v-for="(header, index) in preview.headers" :key="index" :value="index">{{ index + 1 }} · {{ header }}</option>
            </select>
          </label>
          <label>{{ translate('时间格式') }} <select v-model="timeFormat">
            <option value="iso">{{ translate('日期与时间（ISO）') }}</option><option value="elapsed_s">{{ translate('相对秒') }}</option>
            <option value="elapsed_ms">{{ translate('相对毫秒') }}</option><option value="epoch_s">{{ translate('Unix 秒') }}</option>
            <option value="epoch_ms">{{ translate('Unix 毫秒') }}</option>
          </select></label>
          <label v-if="timeFormat === 'iso' || timeFormat.startsWith('epoch')">{{ translate('时区') }} <input v-model="timezone" /></label>
          <label>{{ translate('源速度单位') }} <select v-model="speed"><option>km/h</option><option>m/s</option><option>mph</option></select></label>
          <label>{{ translate('源海拔单位') }} <select v-model="altitude"><option>m</option><option>ft</option></select></label>
          <label>{{ translate('源加速度单位') }} <select v-model="acceleration"><option>G</option><option>m/s²</option></select></label>
          <label>{{ translate('源角度单位') }} <select v-model="angle"><option value="degrees">{{ translate('度') }}</option><option value="radians">{{ translate('弧度') }}</option></select></label>
          <label>{{ translate('断点间隔（秒）') }} <input v-model.number="gap" type="number" min="0.001" max="86400" step="any" /></label>
        </div>
        <p v-if="mappingIssue" role="status">{{ mappingIssue }}</p>
        <button type="button" :disabled="!!mappingIssue" @click="submit(false)">{{ translate('校验完整 CSV') }}</button>
      </template>
      <p v-else-if="preview">{{ translate('识别结果') }} {{ formatLabels[preview.format] }}{{ preview.file_parameters ? ' · ' + preview.file_parameters : '' }}</p>
        <template v-if="summary && checked === mapping()">
          <p>{{ translate('有效轨迹点') }} {{ summary.valid }} · {{ translate('无效轨迹行') }} {{ summary.invalid }} · {{ translate('乱序') }} {{ summary.unordered }} · {{ translate('重复时间') }} {{ summary.duplicates }}</p>
          <p v-if="summary.sample_index">{{ translate('文件没有采样时间，横轴按采样序号显示。') }}</p>
          <ul v-if="summary.issues.length"><li v-for="issue in summary.issues" :key="issue.line">第 {{ issue.line }} {{ preview?.format === 'p-gear' ? '行' : '个轨迹点' }} · {{ issue.reason }}</li></ul>
          <button type="button" @click="submit(true)">{{ translate('确认导入') }}</button>
        </template>
    </fieldset>
    <p v-if="busy" role="status">{{ translate('正在处理轨迹文件…') }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
  </details>
</template>

<style scoped>
summary { cursor: pointer; font-weight: 600 }
.import-options { border: 0; margin: .6rem 0; padding: 0; min-width: 0 }
.import-options > label { display: inline-block; margin: .4rem }
.sample { max-height: 13rem; overflow: auto; margin: .75rem 0 }
.file-parameters { white-space: pre-wrap; overflow-wrap: anywhere }
table { border-collapse: collapse; font-size: .85rem; white-space: nowrap }
th, td { text-align: left; padding: .3rem .55rem; border-bottom: 1px solid #8192a34d }
.mapping { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .6rem; margin-bottom: .75rem }
.mapping label { display: grid; gap: .2rem; min-width: 0 }
.mapping select, .mapping input { min-width: 0; width: 100% }
</style>
