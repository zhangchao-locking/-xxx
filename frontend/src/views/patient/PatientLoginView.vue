<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { loginPatient } from '@/api/authApi'
import { fetchPatientMe } from '@/api/patientApi'
import { setToken, setUseDevHeaders } from '@/stores/auth'
import PatientPageShell from '@/components/shell/PatientPageShell.vue'
import ErrorState from '@/components/ui/ErrorState.vue'

const router = useRouter()
const route = useRoute()
const patientId = ref('')
const error = ref('')
const loading = ref(false)
const devMode = ref(false)

async function login() {
  error.value = ''
  if (!patientId.value.trim()) {
    error.value = '请输入患者 ID'
    return
  }
  loading.value = true
  try {
    setUseDevHeaders(devMode.value)
    if (devMode.value) {
      localStorage.setItem('medimg_patient_id', patientId.value.trim())
      await fetchPatientMe()
      const redirect = (route.query.redirect as string) || '/patient/exams'
      await router.replace(redirect)
      return
    }
    const res = await loginPatient(patientId.value.trim())
    setToken('patient', res.access_token, {
      patient_id: patientId.value.trim(),
      subject: patientId.value.trim(),
    })
    await fetchPatientMe()
    const redirect = (route.query.redirect as string) || '/patient/exams'
    await router.replace(redirect)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '登录失败，请确认患者 ID'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <PatientPageShell
    title="患者登录"
    subtitle="输入与医院归档一致的患者 ID，即可查看检查、报告与影像（只读）。"
  >
    <input
      v-model="patientId"
      class="input"
      placeholder="患者 ID"
      autocomplete="username"
      @keyup.enter="login"
    />
    <label class="dev">
      <input v-model="devMode" type="checkbox" />
      开发模式（X-Patient-Id header）
    </label>
    <button type="button" class="ui-btn ui-btn--patient-primary enter" :disabled="loading" @click="login">
      {{ loading ? '验证中…' : '进入我的检查' }}
    </button>
    <ErrorState v-if="error">{{ error }}</ErrorState>
    <router-link to="/" class="back">← 返回门户</router-link>
  </PatientPageShell>
</template>

<style scoped>
.input {
  width: 100%;
  padding: 14px var(--space-md);
  font-size: var(--font-size-md);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  box-sizing: border-box;
}
.dev {
  display: block;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.enter {
  width: 100%;
  padding: 14px;
  font-size: var(--font-size-md);
}
.back {
  display: inline-block;
  margin-top: var(--space-md);
  font-size: var(--font-size-sm);
  color: var(--color-patient-accent);
  text-decoration: none;
}
</style>