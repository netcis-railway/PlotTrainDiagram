<script setup lang="ts">
import unnLogo from '../assets/UNN_Logo.png'
import unnLogoWhite from '../assets/UNN_Logo_white.png'
import { theme } from '../stores/theme'

defineProps<{ busy: boolean; error: string }>()
const displayName = defineModel<string>({ required: true })
const emit = defineEmits<{ login: [displayName: string] }>()
</script>

<template>
  <div class="login-content login-page-english">
    <div class="english-brand">
      <h1 class="brand-logo"><span class="brand-red"><span class="brand-init">R</span>ED</span>AIMS</h1>
      <p class="subtitle"><b>R</b>escheduling <b>E</b>xperiment <b>D</b>ata <b>A</b>nalysis and <b>I</b>nformation <b>M</b>anagement <b>S</b>ystem</p>
      <img :src="theme === 'dark' ? unnLogoWhite : unnLogo" alt="UNN CO-NET Lab logo" width="240" />
      <p class="contact-line">For partnerships and research collaboration, please contact: <a href="https://www.efores.net" target="_blank" rel="noopener">www.efores.net</a></p>
    </div>
    <section class="login-card" aria-labelledby="login-title">
      <h2 id="login-title">Welcome</h2><p class="muted">Open your rescheduling data analysis and train diagram workspace.</p>
      <form @submit.prevent="emit('login', displayName)">
        <label>Display name (optional)<input v-model="displayName" maxlength="80" autocomplete="nickname" placeholder="Local user" :disabled="busy" /></label>
        <p class="login-hint">Enter the workspace using an optional display name.</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button class="login-button" :disabled="busy">{{ busy ? 'Opening…' : 'Sign in · Open workspace' }}</button>
      </form>
    </section>
    <footer class="login-footer">REDAIMS V0.2 · Control and Optimisation for Networks, Energy and Transport Systems (CO-NETs) Lab at <a href="https://www.efores.net"> www.efores.net</a></footer>

    

  </div>
</template>
<style scoped>
.login-page-english { width: 100%; display: grid; grid-template-columns: minmax(0, 32rem) minmax(0, 28rem); justify-content: center; gap: clamp(2rem, 6vw, 6rem); }
.english-brand { align-self: center; text-align: center; }
.english-brand h1 { margin: .5rem 0; color: var(--primary); font-size: clamp(2.5rem, 7vw, 5rem); line-height: 1; }
.english-brand p { max-width: 33ch; margin-inline: auto; font-size: 1.2rem; color: var(--landing-muted); }
.english-brand img { display: block; max-width: 100%; height: auto; margin-inline: auto; }
.english-brand .contact-line { max-width: none; margin: 1rem auto 0; font-size: .9rem; color: var(--landing-muted); }
.english-brand .contact-line a { color: var(--primary); text-decoration: none; }
.english-brand .contact-line a:hover { text-decoration: underline; }
.login-page-english .login-card { width: 100%; margin: 0; text-align: left; }
.login-page-english .login-footer { grid-column: 1 / -1; text-align: center; }
@media (max-width: 760px) {
  .login-page-english { grid-template-columns: minmax(0, 28rem); justify-content: center; }
}
</style>
