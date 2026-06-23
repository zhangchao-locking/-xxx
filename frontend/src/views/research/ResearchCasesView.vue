<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { addDatasetMembers, searchCases } from '@/api/researchApi'
import ResearchPageShell from '@/components/shell/ResearchPageShell.vue'
import ActionBar from '@/components/ui/ActionBar.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const cases = ref<Array<Record<string, unknown>>>([])
const modality = ref('')
const hasAi = ref(false)
const hasAnnotation = ref(false)
const selected = ref<Set<string>>(new Set())
const datasetId = ref('')
const msg = ref('')

async function load() {
  cases.value = await searchCases({
    modality: modality.value || undefined,
    hasAi: hasAi.value || undefined,
    hasAnnotation: hasAnnotation.value || undefined,
  })
}

function toggle(uid: string) {
  if (selected.value.has(uid)) selected.value.delete(uid)
  else selected.value.add(uid)
}

async function addToDataset() {
  const id = Number(datasetId.value)
  if (!id || !selected.value.size) return
  const res = await addDatasetMembers(id, [...selected.value])
  msg.value = `已加入 ${res.added} 例，当前样本数 ${res.sample_count}`
  selected.value.clear()
}

onMounted(load)
</script>

<template>
  <ResearchPageShell title="病例筛选" subtitle="按模态与标注/AI 条件检索，勾选后加入数据集。">
    <template #toolbar>
      <ActionBar class="filters">
        <input v-model="modality" class="input" placeholder="模态 CT/MR" />
        <label class="chk"><input v-model="hasAi" type="checkbox" /> 含 AI</label>
        <label class="chk"><input v-model="hasAnnotation" type="checkbox" /> 含标注</label>
        <button type="button" class="ui-btn ui-btn--research-primary" @click="load">筛选</button>
      </ActionBar>
      <ActionBar class="filters">
        <input v-model="datasetId" class="input" placeholder="目标数据集 ID" />
        <button type="button" class="ui-btn ui-btn--secondary" @click="addToDataset">加入数据集</button>
      </ActionBar>
    </template>
    <p v-if="msg" class="msg"><StatusTag variant="success">{{ msg }}</StatusTag></p>
    <div v-if="cases.length" class="ui-table-wrap">
      <table class="ui-table">
        <thead>
          <tr>
            <th></th>
            <th>Study UID</th>
            <th>日期</th>
            <th>模态</th>
            <th>标注</th>
            <th>AI</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in cases" :key="String(c.study_instance_uid)">
            <td>
              <input
                type="checkbox"
                :checked="selected.has(String(c.study_instance_uid))"
                @change="toggle(String(c.study_instance_uid))"
              />
            </td>
            <td class="uid">{{ c.study_instance_uid }}</td>
            <td>{{ c.study_date }}</td>
            <td>{{ c.modalities }}</td>
            <td>{{ c.annotation_version_count }}</td>
            <td>{{ c.ai_result_count }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState v-else>无匹配病例，请调整筛选条件。</EmptyState>
  </ResearchPageShell>
</template>

<style scoped>
.filters {
  flex-wrap: wrap;
  margin-bottom: var(--space-sm);
}
.input {
  padding: 8px 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  min-width: 140px;
}
.chk {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  display: flex;
  align-items: center;
  gap: 6px;
}
.uid {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
}
.msg {
  margin-bottom: var(--space-md);
}
</style>