<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import {
  createAutoResearchJob,
  getAutoResearchJob,
  getAutoResearchResult,
  getAutoResearchAssets,
  getCamylaPreflight,
  listDatasets,
  type AutoResearchJob,
  type AutoResearchResult,
} from '@/api/researchApi'

const camylaMode = ref('debug_baseline')
const preflight = ref<Record<string, unknown> | null>(null)
const assetPaths = ref<Record<string, unknown> | null>(null)

const route = useRoute()
const datasets = ref<Array<{ id: number; name: string; code?: string }>>([])
const datasetId = ref<number | null>(null)
const researchGoal = ref('')
const literatureQuery = ref('')
const includeLiterature = ref(true)
const loading = ref(false)
const jobs = ref<AutoResearchJob[]>([])
const activeJob = ref<AutoResearchJob | null>(null)
const result = ref<AutoResearchResult | null>(null)
let pollTimer: ReturnType<typeof setInterval> | null = null

const stageLabel = computed(() => {
  const s = activeJob.value?.status || '—'
  const r = activeJob.value?.runner_status || ''
  return `${s}${r ? ` / ${r}` : ''}`
})

const planPreview = computed(() => result.value?.plan || {})
const stages = computed(() => result.value?.experiment_stages || [])

onMounted(async () => {
  const list = await listDatasets()
  datasets.value = Array.isArray(list) ? list : list.datasets || []
  const q = route.query.datasetId
  if (q) datasetId.value = Number(q)
  else if (datasets.value.length) datasetId.value = datasets.value[0].id
  const goal = route.query.goal
  if (typeof goal === 'string') researchGoal.value = goal
  try {
    preflight.value = await getCamylaPreflight()
  } catch {
    preflight.value = null
  }
})

async function submitJob() {
  if (!datasetId.value) return
  loading.value = true
  result.value = null
  try {
    const job = await createAutoResearchJob({
      dataset_id: datasetId.value,
      research_topic: researchGoal.value || undefined,
      literature_query: literatureQuery.value || undefined,
      include_literature: includeLiterature.value,
      camyla_mode: camylaMode.value,
    })
    jobs.value.unshift(job)
    watchJob(job.job_id)
  } finally {
    loading.value = false
  }
}

function watchJob(jobId: string) {
  if (pollTimer) clearInterval(pollTimer)
  result.value = null
  pollTimer = setInterval(async () => {
    try {
      activeJob.value = await getAutoResearchJob(jobId)
      const st = activeJob.value.status
      if (st === 'completed' || st === 'failed') {
        if (pollTimer) clearInterval(pollTimer)
        pollTimer = null
        try {
          result.value = await getAutoResearchResult(jobId)
          try {
            assetPaths.value = await getAutoResearchAssets(jobId)
          } catch {
            assetPaths.value = null
          }
        } catch {
          if (activeJob.value.error) {
            result.value = {
              job_id: jobId,
              runner_status: activeJob.value.runner_status || 'failed',
              errors: [{ code: activeJob.value.runner_status, message: activeJob.value.error }],
            }
          }
        }
      }
    } catch {
      /* ignore transient poll errors */
    }
  }, 2000)
}

onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<template>
  <div class="auto-research">
    <h1>自动科研（Camyla）</h1>
    <p class="lead">
      数据集 → 自动计划 → Camyla 执行 → 结构化结果回流。主执行器为 Camyla，失败时会返回明确错误分类（如 camylanet_missing）。
    </p>

    <section class="panel">
      <SectionTitle>发起任务</SectionTitle>
      <div class="form-grid">
        <label>
          数据集
          <select v-model="datasetId">
            <option v-for="d in datasets" :key="d.id" :value="d.id">
              #{{ d.id }} {{ d.name }} {{ d.code ? `(${d.code})` : '' }}
            </option>
          </select>
        </label>
        <label>
          研究目标 / 问题
          <input v-model="researchGoal" type="text" placeholder="例如：胰腺 PNG 分割 benchmark 方法对比" />
        </label>
        <label>
          文献检索词（可选）
          <input v-model="literatureQuery" type="text" placeholder="默认使用研究目标" />
        </label>
        <label class="checkbox">
          <input v-model="includeLiterature" type="checkbox" />
          注入文献检索上下文
        </label>
        <label>
          Camyla 模式
          <select v-model="camylaMode">
            <option value="debug_baseline">debug-baseline（默认，可 completed）</option>
            <option value="baseline_only">baseline only</option>
            <option value="with_literature">with literature</option>
            <option value="full">full（需 LLM/GPU）</option>
          </select>
        </label>
      </div>
      <p v-if="preflight" class="preflight">
        环境：{{ preflight.ready_for_platform_completed ? '可跑 completed' : '依赖未齐' }}
      </p>
      <button
        type="button"
        class="ui-btn ui-btn--research-primary"
        :disabled="!datasetId || loading"
        @click="submitJob"
      >
        {{ loading ? '提交中…' : '一键启动自动科研' }}
      </button>
    </section>

    <section v-if="activeJob" class="panel status-panel">
      <SectionTitle>任务状态</SectionTitle>
      <p><strong>Job ID：</strong>{{ activeJob.job_id }}</p>
      <p><strong>阶段：</strong>{{ stageLabel }}</p>
      <p><strong>进度：</strong>{{ activeJob.progress ?? 0 }}%</p>
      <p v-if="activeJob.error" class="error">{{ activeJob.error }}</p>
    </section>

    <section v-if="jobs.length" class="panel">
      <SectionTitle>近期任务</SectionTitle>
      <ul class="job-list">
        <li v-for="j in jobs" :key="j.job_id">
          <button type="button" class="link-btn" @click="watchJob(j.job_id)">{{ j.job_id }}</button>
          — {{ j.status }} ({{ j.runner_status || '—' }})
        </li>
      </ul>
    </section>

    <section v-if="result" class="panel result-panel">
      <SectionTitle>结构化结果</SectionTitle>
      <p><strong>Runner：</strong>{{ result.runner_status }}</p>

      <div v-if="planPreview" class="block">
        <h3>计划 (plan)</h3>
        <pre>{{ JSON.stringify(planPreview, null, 2) }}</pre>
      </div>

      <div v-if="stages.length" class="block">
        <h3>执行阶段</h3>
        <div v-for="(st, i) in stages" :key="i" class="stage-card">
          {{ st.stage }} — {{ st.status }} — {{ st.detail }}
        </div>
      </div>

      <div v-if="result.run_summary" class="block">
        <h3>运行摘要</h3>
        <pre>{{ JSON.stringify(result.run_summary, null, 2) }}</pre>
      </div>

      <div v-if="result.related_work_summary" class="block">
        <h3>文献 / Related Work</h3>
        <p>{{ result.related_work_summary }}</p>
      </div>

      <div v-if="result.references?.length" class="block">
        <h3>参考文献 ({{ result.references.length }})</h3>
        <ul>
          <li v-for="(ref, i) in result.references" :key="i">
            {{ ref.title }} ({{ ref.year || '—' }})
          </li>
        </ul>
      </div>

      <div v-if="result.paper_draft" class="block">
        <h3>论文草稿</h3>
        <p>状态：{{ result.paper_draft.status }}</p>
        <ul v-if="result.paper_draft.outline">
          <li v-for="(o, i) in result.paper_draft.outline" :key="i">{{ o }}</li>
        </ul>
        <div v-for="(sec, i) in result.paper_draft.sections || []" :key="i" class="section-card">
          <strong>{{ sec.title }}</strong>
          <p>{{ sec.content }}</p>
        </div>
      </div>

      <div v-if="result.artifacts?.length" class="block">
        <h3>Artifacts ({{ result.artifacts.length }})</h3>
        <ul>
          <li v-for="(a, i) in result.artifacts" :key="i">{{ a.type }} — {{ a.path }}</li>
        </ul>
      </div>

      <div v-if="assetPaths?.found" class="block">
        <h3>磁盘资产</h3>
        <pre>{{ JSON.stringify(assetPaths, null, 2) }}</pre>
      </div>
      <div v-if="result.errors?.length" class="block error-block">
        <h3>错误</h3>
        <pre>{{ JSON.stringify(result.errors, null, 2) }}</pre>
      </div>

      <div v-if="result.logs_tail" class="block">
        <h3>日志尾部</h3>
        <pre class="logs">{{ result.logs_tail }}</pre>
      </div>

      <p v-if="result.note" class="note">{{ result.note }}</p>
    </section>
  </div>
</template>

<style scoped>
.auto-research h1 {
  margin: 0 0 var(--space-sm);
  color: var(--color-research-accent);
}
.lead {
  color: var(--color-text-secondary);
  margin-bottom: var(--space-lg);
  max-width: 720px;
}
.panel {
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: var(--space-lg);
  margin-bottom: var(--space-lg);
}
.form-grid {
  display: grid;
  gap: var(--space-md);
  margin-bottom: var(--space-md);
  max-width: 640px;
}
label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-size-sm);
}
label.checkbox {
  flex-direction: row;
  align-items: center;
}
input,
select {
  padding: 8px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}
.job-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.link-btn {
  background: none;
  border: none;
  color: var(--color-research-accent);
  cursor: pointer;
  text-decoration: underline;
}
.block {
  margin-top: var(--space-md);
}
.block pre {
  background: var(--color-bg-page);
  padding: var(--space-sm);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-xs);
  overflow-x: auto;
}
.logs {
  max-height: 200px;
  overflow-y: auto;
}
.stage-card,
.section-card {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: var(--space-sm);
  margin-bottom: var(--space-xs);
}
.error {
  color: var(--color-danger, #c0392b);
}
.error-block {
  border-left: 3px solid var(--color-danger, #c0392b);
  padding-left: var(--space-sm);
}
.note {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
</style>
