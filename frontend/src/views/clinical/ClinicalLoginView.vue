<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { loginClinical } from '@/api/authApi'
import { setToken, setUseDevHeaders } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const username = ref('demo')
const role = ref('radiologist')
const error = ref('')
const loading = ref(false)
const devMode = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    setUseDevHeaders(devMode.value)
    if (devMode.value) {
      localStorage.setItem('medimg.clinical.user', username.value.trim() || 'demo')
      localStorage.setItem('medimg.clinical.role', role.value)
      const redirect = (route.query.redirect as string) || '/clinical/worklist'
      await router.replace(redirect)
      return
    }
    const res = await loginClinical(username.value.trim(), role.value)
    setToken('clinical', res.access_token, { subject: username.value, role: res.role || role.value })
    const redirect = (route.query.redirect as string) || '/clinical/worklist'
    await router.replace(redirect)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="card">
    <h1>临床登录</h1>
    <p class="hint">默认使用 Bearer Token（/api/auth/clinical/token）</p>
    <input v-model="username" class="input" placeholder="用户名" />
    <select v-model="role" class="input">
      <option value="viewer">viewer</option>
      <option value="radiologist">radiologist</option>
      <option value="reviewer">reviewer</option>
      <option value="admin">admin</option>
    </select>
    <label class="dev">
      <input v-model="devMode" type="checkbox" />
      开发模式（dev_headers，无 Token）
    </label>
    <button type="button" class="btn" :disabled="loading" @click="submit">
      {{ loading ? '登录中…' : '进入临床端' }}
    </button>
    <p v-if="error" class="error">{{ error }}</p>
    <router-link to="/" class="back">回门户</router-link>
  </div>
</template>

<style scoped>
.card {
  background: var(--color-bg-elevated);
  padding: var(--space-2xl);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  max-width: 400px;
  margin: 40px auto;
}
.hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  margin-bottom: var(--space-md);
}
.input {
  width: 100%;
  padding: 10px;
  margin-bottom: var(--space-sm);
  box-sizing: border-box;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}
.dev {
  display: block;
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  margin-bottom: var(--space-md);
}
.btn {
  width: 100%;
  padding: 10px;
  background: var(--color-clinical-accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.error {
  color: var(--color-error);
  font-size: var(--font-size-sm);
  margin-top: var(--space-md);
}
.back {
  display: inline-block;
  margin-top: var(--space-lg);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
</style>