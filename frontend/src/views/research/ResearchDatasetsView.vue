<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createDataset, listDatasets } from '@/api/researchApi'
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import ActionBar from '@/components/ui/ActionBar.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import StatusTag from '@/components/ui/StatusTag.vue'

const router = useRouter()
const rows = ref<Array<Record<string, unknown>>>([])
const name = ref('')
const loading = ref(false)

async function load() {
  rows.value = await listDatasets()
}
async function create() {
  if (!name.value.trim()) return
  loading.value = true
  try {
    const d = await createDataset({ name: name.value.trim() })
    name.value = ''
    await load()
    router.push(`/research/datasets/${d.id}`)
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <PageCard>
    <SectionTitle>数据集</SectionTitle>
    <ActionBar class="toolbar">
      <input v-model="name" class="input" placeholder="新数据集名称" />
      <button type="button" class="ui-btn ui-btn--research-primary" :disabled="loading" @click="create">
        创建数据集
      </button>
    </ActionBar>
    <div v-if="rows.length" class="ui-table-wrap">
      <table class="ui-table">
        <thead>
          <tr>
            <th>Code</th>
            <th>名称</th>
            <th>版本</th>
            <th>样本数</th>
            <th>状态</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in rows" :key="String(d.id)">
            <td class="mono">{{ d.code }}</td>
            <td>{{ d.name }}</td>
            <td>v{{ d.version_number }}</td>
            <td>{{ d.sample_count }}</td>
            <td><StatusTag variant="info">{{ d.status }}</StatusTag></td>
            <td>
              <router-link class="link" :to="`/research/datasets/${d.id}`">详情</router-link>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState v-else>暂无数据集，可在上方创建。</EmptyState>
  </PageCard>
</template>

<style scoped>
.toolbar {
  margin: var(--space-lg) 0;
  flex-wrap: wrap;
}
.input {
  flex: 1;
  min-width: 200px;
  padding: 8px 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-base);
}
.mono {
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
}
.link {
  color: var(--color-research-accent);
  font-weight: var(--font-weight-medium);
  text-decoration: none;
}
.link:hover {
  text-decoration: underline;
}
</style>