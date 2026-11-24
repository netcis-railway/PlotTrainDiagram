<script setup lang="ts">
import { ref, useId } from 'vue'
import { language, languageMode, setLanguage, translate } from '../stores/language'

const dialog = ref<HTMLDialogElement>()
const titleId = useId()
</script>

<template>
  <button class="theme-toggle" type="button" aria-haspopup="dialog" @click="dialog?.showModal()">
    {{ translate('设置') }}
  </button>
  <Teleport to="body">
    <dialog ref="dialog" class="settings-dialog" :aria-labelledby="titleId">
      <h2 :id="titleId">{{ translate('设置') }}</h2>
      <label>
        {{ translate('界面语言') }}
        <select :value="language" :disabled="languageMode !== 'auto'"
          @change="setLanguage(($event.target as HTMLSelectElement).value === 'en' ? 'en' : 'zh-CN')">
          <option value="zh-CN" lang="zh-CN">中文</option>
          <option value="en" lang="en">English</option>
        </select>
      </label>
      <p class="muted">{{ translate(languageMode === 'auto' ? '语言选择自动保存在此浏览器。'
        : languageMode === 'unavailable' ? '无法读取系统语言配置，请重新加载页面。'
        : '界面语言由系统配置锁定。') }}</p>
      <h3>{{ translate('账户') }}</h3>
      <div class="settings-actions">
        <button type="button" disabled>{{ translate('修改密码') }}</button>
        <button type="button" disabled>{{ translate('注册邮箱') }}</button>
      </div>
      <p class="muted">{{ translate('账户功能预留。') }}</p>
      <form method="dialog"><button autofocus>{{ translate('关闭') }}</button></form>
    </dialog>
  </Teleport>
</template>

<style scoped>
.settings-dialog {
  width: min(28rem, calc(100% - 2rem)); padding: 1.5rem; border: 1px solid var(--border);
  border-radius: 9px; background: var(--surface); color: var(--text); box-shadow: var(--shadow);
}
.settings-dialog::backdrop { background: #071423a8; }
.settings-actions { display: flex; flex-wrap: wrap; gap: .5rem; }
.settings-dialog form { justify-content: end; }
</style>
