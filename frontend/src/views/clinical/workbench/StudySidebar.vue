<script setup lang="ts">
import type { StudyWorklistItem } from '@/api/studiesApi'
import SectionTitle from '@/components/ui/SectionTitle.vue'

defineProps<{
  studies: StudyWorklistItem[]
  studyUid: string
  listLoading: boolean
  syncLoading?: boolean
}>()

const emit = defineEmits<{
  refresh: []
  sync: []
  select: [uid: string]
}>()
</script>

<template>
  <aside class="study-list">
    <SectionTitle>检查列表</SectionTitle>
    <div class="actions">
      <button type="button" class="btn-sm" :disabled="listLoading" @click="emit('refresh')">
        {{ listLoading ? '刷新中…' : '刷新' }}
      </button>
      <button
        type="button"
        class="btn-sm btn-sync"
        :disabled="syncLoading"
        title="从 Orthanc 同步到 PostgreSQL 工作列表"
        @click="emit('sync')"
      >
        {{ syncLoading ? '同步中…' : '同步 Orthanc' }}
      </button>
    </div>
    <ul>
      <li
        v-for="s in studies"
        :key="s.id"
        :class="{ active: s.study_instance_uid === studyUid }"
        @click="emit('select', s.study_instance_uid)"
      >
        <strong>{{ s.patient_name || s.patient_id }}</strong>
        <span>{{ s.study_date || '—' }}</span>
        <small>{{ s.modalities || '' }}</small>
      </li>
    </ul>
  </aside>
</template>

<style scoped>
.study-list {
  width: 240px;
  flex-shrink: 0;
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: var(--space-md);
  max-height: calc(100vh - 120px);
  overflow: auto;
}
.study-list ul {
  list-style: none;
  padding: 0;
  margin: var(--space-sm) 0 0;
}
.study-list li {
  padding: var(--space-sm);
  border-radius: var(--radius-sm);
  cursor: pointer;
  border: 1px solid transparent;
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: var(--font-size-sm);
}
.study-list li.active {
  border-color: var(--color-clinical-accent);
  background: var(--color-clinical-accent-soft);
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
}
.btn-sm {
  padding: 4px 10px;
  font-size: var(--font-size-xs);
  border: 1px solid var(--color-border);
  background: var(--color-bg-elevated);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.btn-sync {
  border-color: var(--color-clinical-accent);
  color: var(--color-clinical-accent);
}
</style>