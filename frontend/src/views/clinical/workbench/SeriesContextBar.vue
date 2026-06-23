<script setup lang="ts">
import type { SeriesItem } from '@/api/studiesApi'

const seriesUID = defineModel<string | null>('seriesUID', { required: true })

defineProps<{
  studyUID: string
  seriesList: SeriesItem[]
  seriesLoading: boolean
}>()

const emit = defineEmits<{
  select: [uid: string | null]
}>()

function onPick(uid: string) {
  const next = seriesUID.value === uid ? null : uid
  emit('select', next)
}
</script>

<template>
  <div class="series-bar" data-slot="series-context">
    <div class="row-head">
      <span class="label">序列</span>
      <span v-if="seriesLoading" class="hint">加载中…</span>
      <span v-else-if="!studyUID" class="hint">请先选择检查</span>
      <span v-else-if="!seriesList.length" class="hint">无序列（可先同步 Orthanc）</span>
    </div>
    <div v-if="studyUID && seriesList.length" class="chips">
      <button
        v-for="s in seriesList"
        :key="s.series_instance_uid"
        type="button"
        class="chip"
        :class="{ active: seriesUID === s.series_instance_uid }"
        :title="s.series_instance_uid"
        @click="onPick(s.series_instance_uid)"
      >
        <strong>{{ s.modality || '?' }}</strong>
        <span>{{ s.series_description || '—' }}</span>
        <small>{{ s.instance_count }} 张</small>
      </button>
    </div>
    <details class="manual">
      <summary>手动输入 SeriesInstanceUID</summary>
      <input
        v-model="seriesUID"
        class="input"
        placeholder="可选：与 OHIF 选择一致"
        :disabled="!studyUID"
      />
    </details>
    <span v-if="studyUID && !seriesUID" class="hint block">未选序列时，标注/分割按 Study 级处理</span>
  </div>
</template>

<style scoped>
.series-bar {
  margin-bottom: var(--space-md);
  padding: var(--space-sm) var(--space-md);
  background: var(--color-bg-panel);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: var(--font-size-xs);
}
.row-head {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  margin-bottom: var(--space-sm);
}
.label {
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-secondary);
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
  margin-bottom: var(--space-sm);
}
.chip {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 6px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-bg-elevated);
  cursor: pointer;
  text-align: left;
  max-width: 220px;
}
.chip.active {
  border-color: var(--color-clinical-accent);
  background: var(--color-clinical-accent-soft);
}
.chip strong {
  color: var(--color-clinical-accent);
  font-size: var(--font-size-sm);
}
.manual {
  margin-top: var(--space-xs);
}
.input {
  width: 100%;
  margin-top: var(--space-xs);
  padding: 6px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
  box-sizing: border-box;
}
.hint {
  color: var(--color-text-muted);
}
.hint.block {
  display: block;
  margin-top: var(--space-xs);
}
</style>