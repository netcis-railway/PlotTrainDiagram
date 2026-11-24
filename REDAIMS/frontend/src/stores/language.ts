import { ref } from 'vue'
import { english } from './messages'

export type Language = 'zh-CN' | 'en'
const storageKey = 'redaims.language'

function initialLanguage(): Language {
  try { return localStorage.getItem(storageKey) === 'en' ? 'en' : 'zh-CN' }
  catch { return 'zh-CN' }
}

export const language = ref<Language>(initialLanguage())
export const languageMode = ref<Language | 'auto' | 'unavailable'>('unavailable')

export function translate(text: string): string {
  return language.value === 'en' ? (english.get(text) ?? text) : text
}

function updateDocument() {
  document.documentElement.lang = language.value
  document.title = translate('REDAIMS 调度数据分析')
}

export function setLanguage(value: Language) {
  if (languageMode.value !== 'auto') return
  language.value = value
  updateDocument()
  try { localStorage.setItem(storageKey, value) } catch { /* keep the in-memory selection */ }
}

export async function startLanguage() {
  try {
    const response = await fetch('/api/v1/settings/ui', {
      cache: 'no-store', signal: AbortSignal.timeout(5000),
    })
    if (response.ok) {
      const { language: configured } = await response.json()
      if (configured === 'en' || configured === 'zh-CN') {
        languageMode.value = configured
        language.value = configured
      } else if (configured === 'auto') {
        languageMode.value = configured
      }
    }
  } catch { /* Keep the language selector disabled until settings can be loaded. */ }
  updateDocument()
  window.addEventListener('storage', event => {
    if (languageMode.value === 'auto' && (event.key === storageKey || event.key === null)) {
      language.value = event.newValue === 'en' ? 'en' : 'zh-CN'
      updateDocument()
    }
  })
}
