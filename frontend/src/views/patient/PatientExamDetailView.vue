<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchPatientExamDetail, type PatientExamDetail } from '@/api/patientApi'
import PatientPageShell from '@/components/shell/PatientPageShell.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import ActionBar from '@/components/ui/ActionBar.vue'

const route = useRoute()
const router = useRouter()
const studyUID = computed(() => decodeURIComponent(String(route.params.studyUID || '')))
const detail = ref<PatientExamDetail | null>(null)
const error = ref('')
const loading = ref(false)

async function load() {
  loading.value = true
  error.value = ''
  try {
    detail.value = await fetchPatientExamDetail(studyUID.value)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
}

function openViewer() {
  router.push({
    path: '/patient/viewer',
    query: { studyUID: studyUID.value },
  })
}

function openReport() {
  if (!detail.value?.report_id) return
  router.push({ path: `/patient/reports/${detail.value.report_id}` })
}

onMounted(load)
</script>

<template>
  <PatientPageShell title="检查详情" subtitle="可查看本次检查的影像与正式报告（只读）。">
    <button type="button" class="back" @click="router.push('/patient/exams')">← 返回我的检查</button>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error">{{ error }}</ErrorState>

    <template v-else-if="detail">
      <dl class="meta">
        <dt>日期</dt>
        <dd>{{ detail.study_date || '—' }}</dd>
        <dt>描述</dt>
        <dd>{{ detail.study_description || '—' }}</dd>
        <dt>模态</dt>
        <dd>{{ detail.modalities || '—' }}</dd>
        <dt>检查号</dt>
        <dd>{{ detail.accession_number || '—' }}</dd>
      </dl>
      <ActionBar class="actions">
        <button type="button" class="ui-btn ui-btn--patient-primary" @click="openViewer">
          查看影像
        </button>
        <button
          type="button"
          class="ui-btn ui-btn--secondary"
          :disabled="!detail.has_synced_report"
          @click="openReport"
        >
          查看正式报告
        </button>
      </ActionBar>
      <p v-if="!detail.has_synced_report" class="hint">正式报告尚未同步，请稍后再试或联系医院。</p>
    </template>
  </PatientPageShell>
</template>

<style scoped>
.back {
  background: none;
  border: none;
  color: var(--color-patient-accent);
  cursor: pointer;
  padding: 0;
  margin-bottom: var(--space-md);
  font-size: var(--font-size-sm);
}
.meta {
  display: grid;
  grid-template-columns: 88px 1fr;
  gap: var(--space-sm) var(--space-md);
  font-size: var(--font-size-base);
  margin: 0 0 var(--space-xl);
}
.meta dt {
  color: var(--color-text-muted);
}
.meta dd {
  margin: 0;
  color: var(--color-text-primary);
}
.actions {
  flex-wrap: wrap;
}
.hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  margin-top: var(--space-md);
}
</style>