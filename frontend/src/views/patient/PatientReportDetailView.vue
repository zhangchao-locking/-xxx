<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { downloadPatientReportPdf, fetchPatientReport, type PatientReport } from '@/api/patientApi'
import PatientPageShell from '@/components/shell/PatientPageShell.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'

const route = useRoute()
const router = useRouter()
const reportId = computed(() => Number(route.params.reportId))
const report = ref<PatientReport | null>(null)
const error = ref('')
const loading = ref(false)

async function load() {
  loading.value = true
  error.value = ''
  try {
    report.value = await fetchPatientReport(reportId.value)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '无法查看报告'
  } finally {
    loading.value = false
  }
}

async function openPdf() {
  await downloadPatientReportPdf(reportId.value, `report-${reportId.value}.pdf`)
}

onMounted(load)
</script>

<template>
  <PatientPageShell :title="report?.title || '正式报告'" subtitle="以下为医生审核后的报告正文，仅供阅读。">
    <button type="button" class="back" @click="router.push('/patient/reports')">← 返回报告列表</button>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error">{{ error }}</ErrorState>

    <template v-else-if="report">
      <p class="meta">Study {{ report.study_instance_uid }}</p>
      <button type="button" class="ui-btn ui-btn--patient-primary" @click="openPdf">下载 PDF</button>
      <div class="html-body" v-html="report.content_html || '<p>无正文</p>'" />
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
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  margin: 0 0 var(--space-md);
}
.html-body {
  margin-top: var(--space-lg);
  padding: var(--space-lg);
  background: var(--color-bg-page);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border-light);
  line-height: var(--line-height-relaxed);
  font-size: var(--font-size-base);
}
</style>