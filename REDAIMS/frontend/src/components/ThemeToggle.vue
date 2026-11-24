<script setup lang="ts">
import { translate } from '../stores/language'
import { theme, setTheme } from '../stores/theme'
</script>
<template>
  <button class="theme-toggle" type="button" :aria-label="theme === 'light' ? translate('切换深色模式') : translate('切换浅色模式')" :aria-pressed="theme === 'dark'" @click="setTheme(theme === 'light' ? 'dark' : 'light')">
    <span aria-hidden="true">{{ theme === 'light' ? '☾' : '☀' }}</span> {{ theme === 'light' ? translate('Dark 深色') : translate('Light 浅色') }}
  </button>
</template>
