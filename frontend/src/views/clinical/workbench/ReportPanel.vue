<script setup lang="ts">
import { computed } from 'vue'
import {
  downloadClinicalReportPdf,
  type AnnotationVersion,
  type ReportDocument,
  type ReportRegenerationHint,
} from '@/api/clinicalApi'
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import ActionBar from '@/components/ui/ActionBar.vue'
import StatusTag from '@/components/ui/StatusTag.vue'

const reportHtmlEdit = defineModel<string>('reportHtmlEdit', { required: true })
const activeReportId = defineModel<number | null>('activeReportId', { required: true })

const props = defineProps<{
  studyUid: string
  reports: ReportDocument[]
  activeReport: ReportDocument | null
  reportGenerateHint?: string
  selectedAnnotationVersion?: AnnotationVersion | null
  reportRegenerationHint?: ReportRegenerationHint | null
}>()

const activeAnnotationLine = computed(() => {
  const r = props.activeReport
  if (!r) return ''
  const ids = r.annotation_version_ids?.length
    ? r.annotation_version_ids.map((id) => `#${id}`).join(', ')
    : '—'
  const src = r.annotation_sources?.length ? r.annotation_sources.join(', ') : r.primary_annotation_source || '—'
  const mode = r.annotation_selection_mode === 'explicit' ? '指定版本' : r.annotation_selection_mode === 'auto' ? '自动优选' : '—'
  const rev = r.is_revision_based ? ' · 修订版' : r.primary_annotation_source === 'ai' ? ' · 纯 AI' : ''
  return `本报告标注：${ids}（${src}）· ${mode}${rev}`
})

async function openPdf() {
  if (props.activeReport) {
    await downloadClinicalReportPdf(props.activeReport.id)
  }
}

defineEmits<{
  generate: []
  saveDraft: []
  submit: [action: 'submit' | 'approve' | 'archive']
  queueSync: []
}>()
</script>

<template>
  <PageCard class="panel">
    <SectionTitle>报告区</SectionTitle>
    <p v-if="reportGenerateHint" class="hint gen-hint">{{ reportGenerateHint }}</p>
    <p v-if="reportRegenerationHint?.should_regenerate" class="hint regen-hint">
      {{ reportRegenerationHint.message || '建议基于修订版重新生成报告草稿' }}
    </p>
    <p v-if="selectedAnnotationVersion" class="hint">
      当前选中标注：v{{ selectedAnnotationVersion.version_number }} · {{ selectedAnnotationVersion.source }}
    </p>
    <button type="button" class="btn" :disabled="!studyUid" @click="$emit('generate')">
      生成报告初稿（新建草稿）
    </button>
    <select v-if="reports.length" v-model="activeReportId" class="full">
      <option v-for="r in reports" :key="r.id" :value="r.id">
        #{{ r.id }} · 报告 v{{ r.version_number ?? 1 }} · {{ r.status }} · {{ r.title }}
      </option>
    </select>
    <textarea v-model="reportHtmlEdit" rows="8" class="full mono" />
    <ActionBar>
      <button type="button" class="btn-sm" @click="$emit('saveDraft')">保存草稿</button>
      <button type="button" class="btn-sm" @click="$emit('submit', 'submit')">提交审核</button>
      <button type="button" class="btn-sm" @click="$emit('submit', 'approve')">审核通过</button>
      <button type="button" class="btn-sm" @click="$emit('submit', 'archive')">归档</button>
      <button type="button" class="btn-sm" @click="$emit('queueSync')">排队患者同步</button>
      <button v-if="activeReport" type="button" class="btn-sm" @click="openPdf">PDF</button>
    </ActionBar>
    <p v-if="activeReport" class="hint">
      <StatusTag>{{ activeReport.status }}</StatusTag>
      · 患者端同步 {{ activeReport.patient_sync_status }}
    </p>
    <p v-if="activeReport && activeAnnotationLine" class="hint ann-line">{{ activeAnnotationLine }}</p>
  </PageCard>
</template>

<style scoped>
.panel :deep(.page-card.padded) {
  padding: var(--space-md);
}
.full {
  width: 100%;
  margin-bottom: var(--space-sm);
  box-sizing: border-box;
}
.mono {
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
}
.btn {
  padding: 6px 12px;
  background: var(--color-clinical-accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  margin-bottom: var(--space-sm);
}
.btn-sm {
  padding: 4px 10px;
  font-size: var(--font-size-xs);
  border: 1px solid var(--color-border);
  background: var(--color-bg-elevated);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.hint {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  margin-top: var(--space-sm);
}
.gen-hint {
  margin-top: 0;
  margin-bottom: var(--space-sm);
  line-height: 1.4;
}
.regen-hint {
  color: var(--color-warning, #b45309);
  font-weight: 500;
}
.ann-line {
  color: var(--color-text-secondary, var(--color-text-muted));
}
</style>