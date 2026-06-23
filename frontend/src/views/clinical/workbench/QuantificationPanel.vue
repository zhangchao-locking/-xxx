<script setup lang="ts">
import { computed } from 'vue'
import type { QuantificationResult } from '@/api/clinicalApi'
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'

const props = defineProps<{
  studyUid: string
  seriesUid?: string | null
  quant: QuantificationResult | null
  loading?: boolean
}>()

const metricRows = computed(() => {
  const m = props.quant?.metrics ?? {}
  const keys = [
    'total_volume_mm3',
    'volume_mm3',
    'max_diameter_mm',
    'mean_hu',
    'region_count',
    'segment_count',
    'model_type',
    'source',
  ]
  return keys
    .filter((k) => m[k] !== undefined && m[k] !== null)
    .map((k) => ({ key: k, value: m[k] }))
})

const regions = computed(() => props.quant?.regions ?? [])
</script>

<template>
  <PageCard class="quant-panel">
    <SectionTitle>量化分析</SectionTitle>
    <p v-if="loading" class="quant-muted">加载量化结果…</p>
    <p v-else-if="!quant" class="quant-muted">
      暂无量化数据。完成 AI 分割后将自动生成。
    </p>
    <template v-else>
      <p class="quant-meta">
        任务 #{{ quant.task_id ?? '—' }} · 模型 {{ quant.model_type ?? '—' }} ·
        {{ quant.profile ?? 'ct_organ_v1' }}
      </p>
      <table v-if="metricRows.length" class="quant-table">
        <tbody>
          <tr v-for="row in metricRows" :key="row.key">
            <th>{{ row.key }}</th>
            <td>{{ row.value }}</td>
          </tr>
        </tbody>
      </table>
      <div v-if="regions.length" class="quant-regions">
        <h4>区域 ({{ regions.length }})</h4>
        <ul>
          <li v-for="(r, i) in regions" :key="String(r.id ?? i)">
            <strong>{{ r.label ?? `region_${i + 1}` }}</strong>
            <span v-if="r.volume_mm3 != null"> · {{ r.volume_mm3 }} mm³</span>
            <span v-if="r.mean_hu != null"> · HU {{ r.mean_hu }}</span>
          </li>
        </ul>
      </div>
    </template>
  </PageCard>
</template>

<style scoped>
.quant-panel {
  margin-top: 8px;
}
.quant-muted {
  color: #9aa8b8;
  font-size: 13px;
  margin: 0;
}
.quant-meta {
  font-size: 12px;
  color: #b4c4d8;
  margin: 0 0 8px;
}
.quant-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.quant-table th {
  text-align: left;
  color: #9aa8b8;
  font-weight: 500;
  padding: 4px 8px 4px 0;
  width: 40%;
}
.quant-table td {
  color: #eef2f8;
  padding: 4px 0;
}
.quant-regions h4 {
  margin: 12px 0 6px;
  font-size: 13px;
  color: #eef2f8;
}
.quant-regions ul {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  color: #b4c4d8;
}
</style>
