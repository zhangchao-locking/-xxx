<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchPatientExamDetail } from '@/api/patientApi'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'

const route = useRoute()
const router = useRouter()
const studyUID = computed(() => String(route.query.studyUID || ''))
const viewerUrl = ref('')
const loading = ref(false)
const error = ref('')

async function load() {
  if (!studyUID.value) {
    error.value = '缺少检查 UID'
    return
  }
  loading.value = true
  try {
    const detail = await fetchPatientExamDetail(studyUID.value)
    viewerUrl.value = detail.viewer_url
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '无法加载影像'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="viewer-shell">
    <header class="bar">
      <span class="title">影像浏览（只读）</span>
      <button type="button" class="ui-btn ui-btn--secondary back" @click="router.back()">返回</button>
    </header>
    <ErrorState v-if="error" class="banner">{{ error }}</ErrorState>
    <LoadingState v-else-if="loading" class="banner" />
    <iframe
      v-else-if="viewerUrl"
      class="frame"
      :src="viewerUrl"
      title="Patient OHIF Viewer"
      allow="fullscreen"
    />
  </div>
</template>

<style scoped>
.viewer-shell {
  display: flex;
  flex-direction: column;
  min-height: 420px;
  height: calc(100vh - 120px);
  background: #0f172a;
  border-radius: var(--radius-lg);
  overflow: hidden;
  border: 1px solid var(--color-border);
}
.bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--space-sm) var(--space-lg);
  background: var(--color-patient-surface);
  border-bottom: 2px solid var(--color-patient-accent);
  flex-shrink: 0;
}
.title {
  font-weight: var(--font-weight-semibold);
  color: var(--color-patient-accent);
}
.back {
  font-size: var(--font-size-sm);
}
.banner {
  padding: var(--space-md);
  background: #fff;
  margin: 0;
}
.frame {
  flex: 1;
  width: 100%;
  border: none;
  background: #000;
  min-height: 0;
}
</style>