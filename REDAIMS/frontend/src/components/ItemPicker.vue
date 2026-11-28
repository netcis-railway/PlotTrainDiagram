<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { translate } from '../stores/language'
import ItemTree from './ItemTree.vue'
import type { CatalogNode, Kind } from '../api/client.js'
import { labels } from '../api/baseImport.js'
const props = defineProps<{ nodes: CatalogNode[]; current: string | null; batchOnly?: boolean }>()
const emit = defineEmits<{ choose: [id: string]; close: [] }>()
const selected = ref(props.current || '')
const dialog = ref<HTMLDialogElement | null>(null)
const previousFocus = document.activeElement as HTMLElement | null
const categories = computed(() => props.nodes.filter(n => n.kind !== 'run'))
const localizedLabels = computed(() => Object.fromEntries(Object.entries(labels).map(([kind, label]) => [kind, translate(label)])) as Record<Kind, string>)
const allowed = computed(() => categories.value.some(n => n.id === selected.value && (!props.batchOnly || n.kind === 'batch')))
function path(id: string) { const parts: string[] = []; const seen = new Set<string>(); let node = categories.value.find(n => n.id === id); while (node && !seen.has(node.id)) { seen.add(node.id); parts.unshift(`${translate(labels[node.kind])}${translate('：')}${node.name}`); node = categories.value.find(n => n.id === node?.parent_id) }; return parts.join(' → ') }
onMounted(async () => { await nextTick(); dialog.value?.showModal() })
onUnmounted(() => previousFocus?.focus())
</script>
<template><dialog ref="dialog" class="item-picker" @cancel.prevent="emit('close')" aria-labelledby="item-picker-title">
  <h2 id="item-picker-title">{{ translate('选择所属类别') }}</h2><p>{{ translate(batchOnly ? 'run 请选择目标批次，可展开浏览全部类别。' : '选择基本图实际存储的类别。') }}</p>
  <div class="picker-tree"><ItemTree :nodes="categories" :selected="selected" :labels="localizedLabels" :path="path" @select="selected = $event.id" /></div>
  <p class="item-context">{{ translate('拟选择：') }}{{ path(selected) || translate('尚未选择') }}</p>
  <div class="editor-actions"><button :disabled="!allowed" @click="emit('choose', selected)">{{ translate('选定类别') }}</button><button @click="emit('close')">{{ translate('取消') }}</button></div>
</dialog></template>
