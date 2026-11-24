<script setup lang="ts">
import { ref } from 'vue'
import SettingsButton from '../components/SettingsButton.vue'
import ThemeToggle from '../components/ThemeToggle.vue'
import { language } from '../stores/language'
import LoginViewEn from './LoginViewEn.vue'
import LoginViewZh from './LoginViewZh.vue'

defineProps<{ busy: boolean; error: string }>()
const emit = defineEmits<{ login: [displayName: string] }>()
const displayName = ref('')
const dots = Array.from({ length: 20 }, (_, i) => ({
  left: `${(i * 37 + 7) % 100}%`, top: `${(i * 23 + 11) % 100}%`,
  animationDelay: `${i % 5}s`, width: `${2 + i % 4}px`, height: `${2 + i % 4}px`,
}))
</script>

<template>
  <div class="login-page">
    <div class="login-background" aria-hidden="true">
      <span v-for="(dot, i) in dots" :key="i" class="floating-dot" :style="dot" />
    </div>
    <div class="login-toolbar"><SettingsButton /><ThemeToggle /></div>
    <component :is="language === 'en' ? LoginViewEn : LoginViewZh"
      v-model="displayName" :busy="busy" :error="error" @login="emit('login', $event)" />
  </div>
</template>

<style scoped>
.login-toolbar { display: flex; gap: .5rem; }
</style>
