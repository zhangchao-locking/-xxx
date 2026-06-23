<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  createPaperJob,
  getDataset,
  listDatasetMembers,
  fetchStudyArtifacts,
  launchResearchAnnotation,
  listResearchAnnotationJobs,
  importResearchAnnotation,
  type PaperJob,
  type ResearchAnnotationJob,
} from '@/api/researchApi'
import ResearchPageShell from '@/components/shell/ResearchPageShell.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const id = computed(() => Number(route.params.id))
const ds = ref<Record<string, unknown> | null>(null)
const members = ref<Array<Record<string, unknown>>>([])
const artifactPreview = ref<unknown>(null)
const paperJob = ref<PaperJob | null>(null)
const paperLoading = ref(false)
const paperError = ref('')
const annotationJob = ref<ResearchAnnotationJob | null>(null)
const annotationJobs = ref<ResearchAnnotationJob[]>([])
const annotationLoading = ref(false)
const annotationError = ref('')

async function load() {
  ds.value = await getDataset(id.value)
  members.value = await listDatasetMembers(id.value)
  try {
    annotationJobs.value = await listResearchAnnotationJobs(id.value)
  } catch {
    annotationJobs.value = []
  }
}

async function startAnnotation() {
  annotationLoading.value = true
  annotationError.value = ''
  try {
    const job = await launchResearchAnnotation(id.value)
    annotationJob.value = job
    annotationJobs.value.unshift(job)
    if (job.launch_url) window.open(job.launch_url, '_blank', 'noopener')
  } catch (e) {
    annotationError.value = e instanceof Error ? e.message : '发起标注失败'
  } finally {
    annotationLoading.value = false
  }
}

async function syncAnnotation(sessionId: number) {
  annotationLoading.value = true
  annotationError.value = ''
  try {
    await importResearchAnnotation(sessionId, { results: [], format: 'medimg.labelstudio.v1' })
    await load()
  } catch (e) {
    annotationError.value = e instanceof Error ? e.message : '同步标注失败'
  } finally {
    annotationLoading.value = false
  }
}

async function previewArtifacts(studyUID: string) {
  artifactPreview.value = await fetchStudyArtifacts(studyUID)
}

function goLiterature() {
  const name = ds.value ? String(ds.value.name) : ''
  router.push({ path: '/research/literature', query: { q: name } })
}

async function startPaperJob() {
  paperLoading.value = true
  paperError.value = ''
  paperJob.value = null
  try {
    const topic = ds.value ? String(ds.value.name) : undefined
    const job = await createPaperJob(id.value, topic)
    paperJob.value = job
    router.push({
      path: '/research/experiments',
      query: { datasetId: String(id.value), paperJobId: job.job_id },
    })
  } catch (e) {
    paperError.value = e instanceof Error ? e.message : '创建论文任务失败'
  } finally {
    paperLoading.value = false
  }
}

onMounted(load)
</script>

<template>
  <ResearchPageShell v-if="ds" :title="String(ds.name)" :subtitle="`${ds.code} · v${ds.version_number} · ${ds.sample_count} 样本`">
    <button type="button" class="back" @click="router.push('/research/datasets')">← 数据集列表</button>
    <p class="policy"><StatusTag variant="info">{{ ds.anonymization_policy }}</StatusTag></p>

    <div class="actions">
      <router-link class="exp-link" :to="`/research/experiments?datasetId=${id}`">创建/查看实验 →</router-link>
      <router-link class="exp-link primary" :to="`/research/auto-research?datasetId=${id}`">一键自动科研 (Camyla) →</router-link>
      <button type="button" class="ui-btn ui-btn--secondary" :disabled="annotationLoading" @click="startAnnotation">
        {{ annotationLoading ? '标注任务…' : '进入标注 (Label Studio)' }}
      </button>
      <button type="button" class="ui-btn ui-btn--secondary" @click="goLiterature">查看关联文献</button>
      <button type="button" class="ui-btn ui-btn--research-primary" :disabled="paperLoading" @click="startPaperJob">
        {{ paperLoading ? '提交中…' : '生成论文草稿' }}
      </button>
    </div>
    <p v-if="paperError" class="err">{{ paperError }}</p>
    <p v-if="annotationError" class="err">{{ annotationError }}</p>
    <p v-if="annotationJob" class="job-hint">
      标注任务 #{{ annotationJob.session_id }}（{{ annotationJob.status }}）
      <a v-if="annotationJob.launch_url" :href="annotationJob.launch_url" target="_blank" rel="noopener">打开 Label Studio</a>
    </p>
    <ul v-if="annotationJobs.length" class="ann-list">
      <li v-for="j in annotationJobs" :key="j.session_id">
        #{{ j.session_id }} — {{ j.status }}
        <button type="button" class="ui-btn ui-btn--ghost" @click="syncAnnotation(j.session_id)">回流 provenance</button>
      </li>
    </ul>
    <p v-if="paperJob" class="job-hint">论文任务已创建：{{ paperJob.job_id }}（{{ paperJob.status }}）</p>

    <h2 class="sub">样本清单</h2>
    <ul v-if="members.length" class="members">
      <li v-for="m in members" :key="String(m.id)">
        <span class="uid">{{ m.study_instance_uid }}</span>
        <button type="button" class="ui-btn ui-btn--ghost" @click="previewArtifacts(String(m.study_instance_uid))">
          标注/AI 视图
        </button>
      </li>
    </ul>
    <EmptyState v-else>暂无样本，请从病例筛选加入。</EmptyState>
    <pre v-if="artifactPreview" class="pre">{{ artifactPreview }}</pre>
  </ResearchPageShell>
</template>

<style scoped>
.back {
  border: none;
  background: none;
  color: var(--color-research-accent);
  cursor: pointer;
  padding: 0;
  margin-bottom: var(--space-md);
}
.policy {
  margin: 0 0 var(--space-md);
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-md);
  align-items: center;
  margin-bottom: var(--space-lg);
}
.exp-link {
  color: var(--color-research-accent);
  font-weight: var(--font-weight-medium);
}
.err {
  color: var(--color-danger, #c0392b);
  font-size: var(--font-size-sm);
}
.job-hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  margin-bottom: var(--space-md);
}
.sub {
  font-size: var(--font-size-md);
  margin: var(--space-xl) 0 var(--space-md);
}
.members {
  list-style: none;
  padding: 0;
  margin: 0;
}
.members li {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-sm) 0;
  border-bottom: 1px solid var(--color-border-light);
  flex-wrap: wrap;
}
.uid {
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pre {
  font-size: var(--font-size-xs);
  max-height: 240px;
  overflow: auto;
  background: var(--color-bg-panel);
  padding: var(--space-md);
  border-radius: var(--radius-sm);
  margin-top: var(--space-lg);
}
</style>
