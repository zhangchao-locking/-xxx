<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchResearchMe } from '@/api/researchApi'

const me = ref<Record<string, unknown> | null>(null)

async function load() {
  me.value = await fetchResearchMe()
}

onMounted(load)
</script>

<template>
  <div class="card">
    <h1>科研入口</h1>
    <p>数据集 → 病例入组 → 特征/实验 → 论文与文献。</p>
    <pre v-if="me">{{ me }}</pre>
    <router-link to="/research/datasets">进入数据集 →</router-link>
  </div>
</template>

<style scoped>
.card {
  background: var(--color-bg-elevated);
  padding: var(--space-xl);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
}
</style>