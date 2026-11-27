<script setup lang="ts">
import iscorLogo from '../assets/ISCOR_lab.png'

defineProps<{ busy: boolean; error: string }>()
const displayName = defineModel<string>({ required: true })
const emit = defineEmits<{ login: [displayName: string] }>()
</script>

<template>
  <div class="login-content">
    <div class="login-brand"><span class="brand-kicker">Rescheduling Experiment Data Analysis and Information Management System </span>
    <h1>调度实验数据分析和信息管理系统</h1>
    <p class="brand-logo"><span class="brand-red"><span class="brand-init">R</span>ED</span>AIMS</p>
    <p class="contact-line">For partnerships and research collaboration, please contact: <a href="https://www.efores.net" target="_blank" rel="noopener">www.efores.net</a></p>
    </div>
    
    <section class="login-card" aria-labelledby="login-title">
      <img class="login-emblem" :src="iscorLogo" alt="ISCOR 实验室标志" width="128" height="128" /><h2 id="login-title">欢迎使用</h2><p class="muted">进入你的调度数据分析和运行图管理工作区</p>
      <form @submit.prevent="emit('login', displayName)">
        <label>显示名称（选填）<input v-model="displayName" maxlength="80" autocomplete="nickname" placeholder="本地用户" :disabled="busy" /></label>
        <p class="login-hint">当前无需账号或密码，点击登录即可进入。</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button class="login-button" :disabled="busy">{{ busy ? '正在进入…' : '登录 · 进入主界面' }}</button>
      </form>
    </section>
    <footer class="login-footer">REDAIMS V0.1 · 高铁智能调度与协同优化实室</footer>
  </div>
</template>

<style scoped>
.login-content { width: 100%; display: flex; flex-direction: column; align-items: center; }
</style>
