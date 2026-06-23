<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchPatientExams, fetchPatientMe, type PatientExam } from '@/api/patientApi'
import PageCard from '@/components/ui/PageCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import StatusTag from '@/components/ui/StatusTag.vue'

const router = useRouter()
const loading = ref(false)
const name = ref('')
const exams = ref<PatientExam[]>([])
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const me = await fetchPatientMe()
    name.value = me.patient_name || me.patient_id
    exams.value = await fetchPatientExams()
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
}

function openDetail(uid: string) {
  router.push({ path: `/patient/exams/${encodeURIComponent(uid)}` })
}

onMounted(load)
</script>

<template>
  <PageCard class="patient-page">
    <h1 class="title">我的检查</h1>
    <p v-if="name" class="greeting">您好，{{ name }}</p>
    <p class="hint">点选一项可查看检查详情与影像（只读）。</p>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error">{{ error }}</ErrorState>

    <ul v-else-if="exams.length" class="exam-list">
      <li v-for="e in exams" :key="e.study_instance_uid" class="exam-item">
        <button type="button" class="exam-btn" @click="openDetail(e.study_instance_uid)">
          <span class="exam-date">{{ e.study_date || '日期待定' }}</span>
          <span class="exam-desc">{{ e.study_description || '医学影像检查' }}</span>
          <span class="exam-meta">{{ e.modalities || '—' }}</span>
          <StatusTag v-if="e.has_synced_report" variant="success">报告已同步</StatusTag>
          <StatusTag v-else variant="default">报告待发布</StatusTag>
          <span class="chevron">›</span>
        </button>
      </li>
    </ul>

    <EmptyState v-else>暂无检查记录，如有疑问请联系医院。</EmptyState>
  </PageCard>
</template>

<style scoped>
.patient-page :deep(.page-card.padded) {
  padding: var(--space-2xl);
}
.title {
  margin: 0 0 var(--space-sm);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
.greeting {
  margin: 0 0 var(--space-xs);
  color: var(--color-patient-accent);
  font-size: var(--font-size-md);
}
.hint {
  margin: 0 0 var(--space-xl);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
.exam-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}
.exam-btn {
  width: 100%;
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  gap: var(--space-xs) var(--space-md);
  align-items: center;
  text-align: left;
  padding: var(--space-lg);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-patient-surface);
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.exam-btn:hover {
  border-color: var(--color-patient-accent);
  box-shadow: var(--shadow-card);
}
.exam-date {
  font-weight: var(--font-weight-semibold);
  font-size: var(--font-size-md);
  color: var(--color-text-primary);
}
.exam-desc {
  grid-column: 1;
  font-size: var(--font-size-base);
  color: var(--color-text-secondary);
}
.exam-meta {
  grid-column: 1;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.exam-btn :deep(.status-tag) {
  grid-row: 1 / 3;
  grid-column: 2;
}
.chevron {
  grid-row: 1 / 3;
  grid-column: 3;
  font-size: 24px;
  color: var(--color-patient-accent);
  line-height: 1;
}
</style>