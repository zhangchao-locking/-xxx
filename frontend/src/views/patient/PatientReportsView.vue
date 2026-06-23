<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchPatientReports, type PatientReport } from '@/api/patientApi'
import PatientPageShell from '@/components/shell/PatientPageShell.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const router = useRouter()
const reports = ref<PatientReport[]>([])
const loading = ref(false)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    reports.value = await fetchPatientReports()
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
}

function openReport(id: number) {
  router.push(`/patient/reports/${id}`)
}

onMounted(load)
</script>

<template>
  <PatientPageShell title="我的报告" subtitle="仅展示已归档且已同步的正式报告，可在线阅读或下载 PDF。">
    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error">{{ error }}</ErrorState>
    <ul v-else-if="reports.length" class="list">
      <li v-for="r in reports" :key="r.report_id">
        <button type="button" class="row-btn" @click="openReport(r.report_id)">
          <strong>{{ r.title || '影像报告' }}</strong>
          <span class="meta">{{ r.study_instance_uid.slice(0, 32) }}…</span>
          <span class="chevron">›</span>
        </button>
      </li>
    </ul>
    <EmptyState v-else>暂无已同步报告，请稍后再查看或联系医院。</EmptyState>
  </PatientPageShell>
</template>

<style scoped>
.list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}
.row-btn {
  width: 100%;
  text-align: left;
  padding: var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-patient-surface);
  cursor: pointer;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-xs);
  align-items: center;
}
.row-btn:hover {
  border-color: var(--color-patient-accent);
  box-shadow: var(--shadow-card);
}
.meta {
  grid-column: 1;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.chevron {
  grid-row: 1 / 3;
  grid-column: 2;
  font-size: 22px;
  color: var(--color-patient-accent);
}
</style>