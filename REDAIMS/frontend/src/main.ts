import { createApp } from 'vue'
import App from './App.vue'
import { startLanguage } from './stores/language'
import './style.css'

void startLanguage().then(() => createApp(App).mount('#app'))
