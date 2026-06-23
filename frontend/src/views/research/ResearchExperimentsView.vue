<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  createCamylaJob,
  createExperiment,
  createPaperJob,
  createSegEvalExperiment,
  exportExperimentFeatures,
  exportExperimentMl,
  getCamylaJob,
  getCamylaResult,
  getExperiment,
  getPaperJob,
  getPaperResult,
  listExperiments,
  type CamylaJob,
  type CamylaResult,
  type PaperJob,
  type PaperResult,
} from '@/api/researchApi'
import ResearchPageShell from '@/components/shell/ResearchPageShell.vue'
import ActionBar from '@/components/ui/ActionBar.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const route = useRoute()
const datasetId = computed(() => (route.query.datasetId ? Number(route.query.datasetId) : undefined))
const rows = ref<Array<Record<string, unknown>>>([])
const name = ref('特征提取实验')
const active = ref<Record<string, unknown> | null>(null)
const activeExpId = ref<number | null>(null)
const showRawJson = ref(false)
let poll: ReturnType<typeof setInterval> | null = null

const paperRunnerType = ref<'outline' | 'camyla'>('outline')
const paperJobs = ref<PaperJob[]>([])
const activePaperJob = ref<PaperJob | null>(null)
const paperResult = ref<PaperResult | null>(null)
let paperPoll: ReturnType<typeof setInterval> | null = null

const camylaJobs = ref<CamylaJob[]>([])
const activeCamylaJob = ref<CamylaJob | null>(null)
const camylaResult = ref<CamylaResult | null>(null)
let camylaPoll: ReturnType<typeof setInterval> | null = null

const mlSelection = ref('variance')
const mlModel = ref('logistic_regression')
const mlLabelMode = ref('modality_binary')
const mlError = ref('')
const segEvalDir = ref('data/benchmarks/pancreas_png_mini/predictions_identity')
const segEvalError = ref('')

const EXP_TYPE_LABELS: Record<string, string> = {
  feature_extraction: '特征提取',
  ml_modeling: 'ML 建模',
  png_segmentation_eval: 'PNG 分割评估',
}

function expTypeLabel(t: unknown) {
  return EXP_TYPE_LABELS[String(t)] || String(t || '—')
}

function statusVariant(st: unknown): 'success' | 'error' | 'warning' | 'info' {
  const s = String(st)
  if (s === 'completed') return 'success'
  if (s === 'failed') return 'error'
  if (s === 'running') return 'warning'
  return 'info'
}

const featurePreview = computed(() => {
  const r = active.value?.result as Record<string, unknown> | undefined
  if (!r || r.schema !== 'medimg.research.features.v2') return null
  return {
    feature_count: r.feature_count,
    sample_count: r.sample_count,
    feature_names: (r.feature_names as string[]) || [],
    extractor: r.extractor,
  }
})

const mlPreview = computed(() => {
  const r = active.value?.result as Record<string, unknown> | undefined
  if (!r || r.schema !== 'medimg.research.ml.v1') return null
  const metrics = (r.metrics as Record<string, unknown>) || {}
  const report = metrics.classification_report as Record<string, Record<string, number>> | undefined
  const cm = metrics.confusion_matrix as number[][] | undefined
  return {
    experiment_type: r.experiment_type || 'ml_modeling',
    model_type: r.model_type,
    sample_count: r.sample_count,
    train_size: r.train_size,
    test_size: r.test_size,
    selected_feature_count: r.selected_feature_count,
    feature_names: (r.feature_names as string[]) || [],
    label_mode: r.label_mode,
    selection: (r.selection as Record<string, unknown>)?.method,
    accuracy: metrics.accuracy,
    auc: metrics.auc,
    f1: metrics.f1,
    sensitivity: metrics.sensitivity,
    specificity: metrics.specificity,
    confusion_matrix: cm,
    classification_report: report,
  }
})

const segEvalPreview = computed(() => {
  const r = active.value?.result as Record<string, unknown> | undefined
  if (!r || r.schema !== 'medimg.research.png_segmentation_eval.v1') return null
  const summary = (r.summary as Record<string, number>) || {}
  const agg = (r.aggregate as Record<string, Record<string, number>>) || {}
  const coverage = (r.prediction_coverage as Record<string, number>) || {}
  const failures = (r.failures as Array<Record<string, unknown>>) || []
  const anomalies = (r.anomalies as Array<Record<string, unknown>>) || []
  return {
    total: summary.total_cases,
    ok: summary.evaluated_ok,
    failed: summary.failed,
    anomaly_count: summary.anomaly_count,
    dice_mean: agg.dice?.mean,
    iou_mean: agg.iou?.mean,
    precision_mean: agg.precision?.mean,
    recall_mean: agg.recall?.mean,
    prediction_dir: r.prediction_dir,
    evaluated_at: r.evaluated_at,
    evaluator_version: r.evaluator_version,
    coverage_found: coverage.found,
    coverage_expected: coverage.expected,
    coverage_ratio: coverage.ratio,
    failure_count: failures.length,
    failures: failures.slice(0, 5),
    anomalies: anomalies.slice(0, 5),
  }
})

const camylaStages = computed(() => {
  const stages = camylaResult.value?.experiment_stages || []
  return stages.map((st) => {
    if (typeof st === 'string') return { title: st, detail: '' }
    if (st && typeof st === 'object') {
      const o = st as Record<string, unknown>
      return {
        title: String(o.name || o.stage || o.title || '阶段'),
        detail: String(o.description || o.goal || o.summary || ''),
      }
    }
    return { title: String(st), detail: '' }
  })
})

async function load() {
  rows.value = await listExperiments(datasetId.value)
}

async function start() {
  const e = await createExperiment({
    dataset_id: datasetId.value,
    experiment_type: 'feature_extraction',
    name: name.value,
  })
  await load()
  watchExp(Number(e.id))
}

async function watchExp(id: number) {
  activeExpId.value = id
  if (poll) clearInterval(poll)
  active.value = await getExperiment(id)
  poll = setInterval(async () => {
    active.value = await getExperiment(id)
    if (active.value?.status === 'completed' || active.value?.status === 'failed') {
      if (poll) clearInterval(poll)
      poll = null
      await load()
    }
  }, 1200)
}

async function downloadFeatures(format: 'csv' | 'json') {
  if (!activeExpId.value) return
  const blob = await exportExperimentFeatures(activeExpId.value, format)
  triggerDownload(blob, `features-${activeExpId.value}.${format}`)
}

async function startMlExperiment() {
  if (!datasetId.value) return
  mlError.value = ''
  try {
    const body: Record<string, unknown> = {
      dataset_id: datasetId.value,
      experiment_type: 'ml_modeling',
      name: `ML-${mlModel.value}-${Date.now()}`,
      input_params: {
        selection_method: mlSelection.value,
        model_type: mlModel.value,
        label_mode: mlLabelMode.value,
        top_k: 20,
      },
    }
    if (activeExpId.value && featurePreview.value) {
      ;(body.input_params as Record<string, unknown>).feature_source_experiment_id = activeExpId.value
    }
    const e = await createExperiment(body as Parameters<typeof createExperiment>[0])
    await load()
    watchExp(Number(e.id))
  } catch (e) {
    mlError.value = e instanceof Error ? e.message : 'ML 实验启动失败'
  }
}

async function startSegEval() {
  if (!datasetId.value || !segEvalDir.value.trim()) return
  segEvalError.value = ''
  try {
    const e = await createSegEvalExperiment(datasetId.value, segEvalDir.value.trim())
    await load()
    watchExp(Number(e.id))
  } catch (e) {
    segEvalError.value = e instanceof Error ? e.message : '分割评估启动失败'
  }
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

async function downloadMl(format: 'json' | 'csv' | 'txt') {
  if (!activeExpId.value) return
  const blob = await exportExperimentMl(activeExpId.value, format)
  triggerDownload(blob, `ml-${activeExpId.value}.${format === 'txt' ? 'summary.txt' : format}`)
}

async function startPaperJob() {
  if (!datasetId.value) return
  const job = await createPaperJob(datasetId.value, undefined, paperRunnerType.value)
  paperJobs.value.unshift(job)
  watchPaperJob(job.job_id)
}

function watchPaperJob(jobId: string) {
  if (paperPoll) clearInterval(paperPoll)
  paperResult.value = null
  paperPoll = setInterval(async () => {
    try {
      activePaperJob.value = await getPaperJob(jobId)
      const st = activePaperJob.value.status
      if (st === 'completed') {
        if (paperPoll) clearInterval(paperPoll)
        paperPoll = null
        try {
          paperResult.value = await getPaperResult(jobId)
        } catch {
          paperResult.value = null
        }
      } else if (st === 'failed') {
        if (paperPoll) clearInterval(paperPoll)
        paperPoll = null
      }
    } catch {
      /* keep polling */
    }
  }, 1500)
}

async function viewPaperResult(jobId: string) {
  watchPaperJob(jobId)
  try {
    const job = await getPaperJob(jobId)
    activePaperJob.value = job
    if (job.status === 'completed') {
      paperResult.value = await getPaperResult(jobId)
    }
  } catch {
    paperResult.value = null
  }
}

async function startCamylaJob() {
  if (!datasetId.value) return
  const job = await createCamylaJob(datasetId.value)
  camylaJobs.value.unshift(job)
  watchCamylaJob(job.job_id)
}

function watchCamylaJob(jobId: string) {
  if (camylaPoll) clearInterval(camylaPoll)
  camylaResult.value = null
  camylaPoll = setInterval(async () => {
    try {
      activeCamylaJob.value = await getCamylaJob(jobId)
      if (activeCamylaJob.value.status === 'completed') {
        if (camylaPoll) clearInterval(camylaPoll)
        camylaPoll = null
        try {
          camylaResult.value = await getCamylaResult(jobId)
        } catch {
          camylaResult.value = null
        }
      } else if (activeCamylaJob.value.status === 'failed') {
        if (camylaPoll) clearInterval(camylaPoll)
        camylaPoll = null
      }
    } catch {
      /* keep polling */
    }
  }, 1500)
}

watch(
  () => route.query.paperJobId,
  (id) => {
    if (typeof id === 'string' && id) {
      if (!paperJobs.value.find((j) => j.job_id === id)) {
        paperJobs.value.unshift({ job_id: id, status: 'pending', progress: 0 })
      }
      watchPaperJob(id)
    }
  },
  { immediate: true },
)

onMounted(load)
onUnmounted(() => {
  if (poll) clearInterval(poll)
  if (paperPoll) clearInterval(paperPoll)
  if (camylaPoll) clearInterval(camylaPoll)
})
</script>

<template>
  <ResearchPageShell
    title="实验与论文任务"
    :subtitle="datasetId ? `当前数据集 #${datasetId}` : '请从数据集详情带 datasetId 进入'"
  >
    <section class="block">
      <SectionTitle>特征提取实验</SectionTitle>
      <ActionBar>
        <input v-model="name" class="input" />
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="!datasetId" @click="start">
          启动特征提取
        </button>
      </ActionBar>
      <ul v-if="rows.length" class="exp-list">
        <li v-for="e in rows" :key="String(e.id)" class="exp-row">
          <StatusTag variant="info">{{ expTypeLabel(e.experiment_type) }}</StatusTag>
          <span>#{{ e.id }} {{ e.name }}</span>
          <StatusTag :variant="statusVariant(e.status)">{{ e.status }} ({{ e.progress }}%)</StatusTag>
          <button type="button" class="ui-btn ui-btn--ghost link" @click="watchExp(Number(e.id))">查看</button>
        </li>
      </ul>
      <EmptyState v-else>暂无实验记录。</EmptyState>
      <div v-if="featurePreview" class="result-card">
        <p class="result-title">特征矩阵</p>
        <p>
          {{ featurePreview.feature_count }} 维 × {{ featurePreview.sample_count }} 样本 ·
          {{ featurePreview.extractor }}
        </p>
        <p class="mono feature-names">{{ featurePreview.feature_names.join(', ') }}</p>
        <ActionBar>
          <button type="button" class="ui-btn ui-btn--ghost" @click="downloadFeatures('csv')">导出 CSV</button>
          <button type="button" class="ui-btn ui-btn--ghost" @click="downloadFeatures('json')">导出 JSON</button>
        </ActionBar>
      </div>
      <details v-if="active" class="raw-json">
        <summary @click="showRawJson = !showRawJson">原始 JSON（调试）</summary>
        <pre class="pre">{{ active }}</pre>
      </details>
    </section>

    <section class="block">
      <SectionTitle>特征筛选与 ML 建模</SectionTitle>
      <p class="hint">
        基于特征矩阵进行筛选 + 经典 ML（需 ≥4 样本）。推荐标签：
        <code>modality_binary</code>（CT=0 / 非CT=1）；<code>platform_proxy</code> 为平台派生标签（非临床结局）。
      </p>
      <ActionBar>
        <select v-model="mlSelection" class="input select">
          <option value="variance">variance filter</option>
          <option value="correlation">correlation filter</option>
          <option value="univariate">univariate (SelectKBest)</option>
          <option value="lasso">LASSO</option>
          <option value="mrmr">mRMR (fallback univariate)</option>
        </select>
        <select v-model="mlModel" class="input select">
          <option value="logistic_regression">Logistic Regression</option>
          <option value="svm">SVM</option>
          <option value="random_forest">Random Forest</option>
          <option value="xgboost">XGBoost</option>
        </select>
        <select v-model="mlLabelMode" class="input select">
          <option value="modality_binary">modality_binary</option>
          <option value="platform_proxy">platform_proxy (has_ai)</option>
          <option value="synthetic_demo">synthetic_demo</option>
        </select>
        <button
          type="button"
          class="ui-btn ui-btn--research-primary"
          :disabled="!datasetId"
          @click="startMlExperiment"
        >
          启动 ML 实验
        </button>
      </ActionBar>
      <p v-if="mlError" class="err">{{ mlError }}</p>
      <div v-if="mlPreview" class="result-card">
        <p class="result-title">ML 实验结果</p>
        <div class="metric-grid">
          <div><span class="lbl">实验类型</span>{{ mlPreview.experiment_type }}</div>
          <div><span class="lbl">模型</span>{{ mlPreview.model_type }}</div>
          <div><span class="lbl">样本</span>{{ mlPreview.sample_count }} (训 {{ mlPreview.train_size }} / 测 {{ mlPreview.test_size }})</div>
          <div><span class="lbl">特征</span>{{ mlPreview.selected_feature_count }} / 筛选 {{ mlPreview.selection }}</div>
          <div><span class="lbl">标签</span>{{ mlPreview.label_mode }}</div>
          <div><span class="lbl">Accuracy</span>{{ mlPreview.accuracy }}</div>
          <div><span class="lbl">AUC</span>{{ mlPreview.auc ?? '—' }}</div>
          <div><span class="lbl">F1</span>{{ mlPreview.f1 }}</div>
          <div><span class="lbl">Sensitivity</span>{{ mlPreview.sensitivity }}</div>
          <div><span class="lbl">Specificity</span>{{ mlPreview.specificity }}</div>
        </div>
        <p class="mono feature-names">{{ mlPreview.feature_names.join(', ') }}</p>
        <div v-if="mlPreview.confusion_matrix" class="cm-block">
          <p class="sub">混淆矩阵 (行=真实, 列=预测)</p>
          <table class="cm-table">
            <thead>
              <tr>
                <th></th>
                <th>Pred 0</th>
                <th>Pred 1</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, ri) in mlPreview.confusion_matrix" :key="ri">
                <th>True {{ ri }}</th>
                <td v-for="(cell, ci) in row" :key="ci">{{ cell }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="mlPreview.classification_report" class="report-block">
          <p class="sub">分类报告摘要</p>
          <table class="cm-table">
            <thead>
              <tr>
                <th>类</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>F1</th>
                <th>Support</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="cls in ['0', '1']" :key="cls">
                <td>{{ cls }}</td>
                <td>{{ mlPreview.classification_report[cls]?.precision ?? '—' }}</td>
                <td>{{ mlPreview.classification_report[cls]?.recall ?? '—' }}</td>
                <td>{{ mlPreview.classification_report[cls]?.['f1-score'] ?? '—' }}</td>
                <td>{{ mlPreview.classification_report[cls]?.support ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <ActionBar>
          <button type="button" class="ui-btn ui-btn--ghost" @click="downloadMl('json')">导出 JSON</button>
          <button type="button" class="ui-btn ui-btn--ghost" @click="downloadMl('csv')">导出指标 CSV</button>
          <button type="button" class="ui-btn ui-btn--ghost" @click="downloadMl('txt')">导出摘要 TXT</button>
        </ActionBar>
      </div>
    </section>

    <section class="block">
      <SectionTitle>PNG 分割评估</SectionTitle>
      <p class="hint">
        对外部 PNG benchmark（如 BENCH-PANCREAS-PNG-MINI）读取 GT mask 与 prediction_dir 下
        <code>case_XXXX.png</code> 预测，计算 Dice / IoU / Precision / Recall。
      </p>
      <ActionBar>
        <input v-model="segEvalDir" class="input wide" placeholder="prediction_dir 相对项目根路径" />
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="!datasetId" @click="startSegEval">
          启动分割评估
        </button>
      </ActionBar>
      <p v-if="segEvalError" class="err">{{ segEvalError }}</p>
      <div v-if="segEvalPreview" class="result-card">
        <p class="result-title">分割评估结果</p>
        <div class="metric-grid">
          <div><span class="lbl">样本</span>{{ segEvalPreview.total }} (成功 {{ segEvalPreview.ok }} / 失败 {{ segEvalPreview.failed }})</div>
          <div><span class="lbl">预测覆盖</span>{{ segEvalPreview.coverage_found ?? '—' }}/{{ segEvalPreview.coverage_expected ?? '—' }}</div>
          <div><span class="lbl">Dice (mean)</span>{{ segEvalPreview.dice_mean?.toFixed(4) ?? '—' }}</div>
          <div><span class="lbl">IoU (mean)</span>{{ segEvalPreview.iou_mean?.toFixed(4) ?? '—' }}</div>
          <div><span class="lbl">Precision</span>{{ segEvalPreview.precision_mean?.toFixed(4) ?? '—' }}</div>
          <div><span class="lbl">Recall</span>{{ segEvalPreview.recall_mean?.toFixed(4) ?? '—' }}</div>
          <div v-if="segEvalPreview.evaluated_at"><span class="lbl">评估时间</span>{{ segEvalPreview.evaluated_at }}</div>
          <div v-if="segEvalPreview.evaluator_version"><span class="lbl">评估器</span>{{ segEvalPreview.evaluator_version }}</div>
        </div>
        <p class="mono">{{ segEvalPreview.prediction_dir }}</p>
        <ul v-if="segEvalPreview.failures.length" class="anomaly-list">
          <li v-for="(f, i) in segEvalPreview.failures" :key="'f'+i">
            {{ f.case_id || f.sample_id }} · {{ f.code }} · {{ f.message }}
          </li>
        </ul>
      </div>
    </section>

    <section class="block">
      <SectionTitle>自动论文任务</SectionTitle>
      <ActionBar>
        <select v-model="paperRunnerType" class="input select">
          <option value="outline">outline runner</option>
          <option value="camyla">camyla runner</option>
        </select>
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="!datasetId" @click="startPaperJob">
          从当前数据集生成论文草稿
        </button>
      </ActionBar>
      <ul v-if="paperJobs.length" class="exp-list">
        <li v-for="job in paperJobs" :key="job.job_id" class="exp-row">
          <span class="mono">{{ job.job_id }}</span>
          <StatusTag :variant="statusVariant(job.status)">{{ job.status }} ({{ job.progress ?? 0 }}%)</StatusTag>
          <span v-if="job.runner" class="runner">{{ job.runner }}</span>
          <button type="button" class="ui-btn ui-btn--ghost link" @click="viewPaperResult(job.job_id)">查看结果</button>
        </li>
      </ul>
      <EmptyState v-else>暂无论文任务。可从数据集详情页发起。</EmptyState>

      <div v-if="activePaperJob" class="paper-detail">
        <p class="meta">任务 {{ activePaperJob.job_id }} · {{ activePaperJob.status }}</p>
        <p v-if="activePaperJob.error" class="err">{{ activePaperJob.error }}</p>
      </div>
      <div v-if="paperResult" class="paper-result">
        <h3 class="sub">大纲</h3>
        <ol>
          <li v-for="(item, i) in paperResult.outline || []" :key="i">{{ item }}</li>
        </ol>
        <h3 class="sub">章节草稿</h3>
        <div v-for="sec in paperResult.sections || []" :key="sec.key" class="section-card">
          <h4>{{ sec.title }}</h4>
          <p>{{ sec.content }}</p>
        </div>
        <p v-if="paperResult.note" class="note">{{ paperResult.note }}</p>
      </div>
    </section>

    <section class="block">
      <SectionTitle>Camyla 自动科研（骨架）</SectionTitle>
      <ActionBar>
        <button type="button" class="ui-btn ui-btn--research-primary" :disabled="!datasetId" @click="startCamylaJob">
          从数据集发起 Camyla 任务
        </button>
      </ActionBar>
      <ul v-if="camylaJobs.length" class="exp-list">
        <li v-for="job in camylaJobs" :key="job.job_id" class="exp-row">
          <span class="mono">{{ job.job_id }}</span>
          <StatusTag :variant="statusVariant(job.status)">{{ job.status }}</StatusTag>
          <span class="runner">{{ job.runner_status || 'skeleton' }}</span>
        </li>
      </ul>
      <div v-if="camylaResult" class="paper-result">
        <p class="lead">{{ camylaResult.proposal_summary }}</p>
        <p><strong>Baseline 计划：</strong>{{ camylaResult.baseline_plan }}</p>
        <h3 class="sub">实验阶段</h3>
        <div v-for="(st, i) in camylaStages" :key="i" class="section-card">
          <h4>{{ st.title }}</h4>
          <p v-if="st.detail">{{ st.detail }}</p>
        </div>
        <h3 class="sub">稿件大纲</h3>
        <ol>
          <li v-for="(item, i) in camylaResult.manuscript_outline || []" :key="i">{{ item }}</li>
        </ol>
        <p v-if="camylaResult.note" class="note">{{ camylaResult.note }}</p>
      </div>
    </section>
  </ResearchPageShell>
</template>

<style scoped>
.block {
  margin-bottom: var(--space-xl);
}
.input {
  flex: 1;
  min-width: 200px;
  padding: 8px 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}
.input.wide {
  min-width: 320px;
}
.anomaly-list {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  margin: var(--space-sm) 0 0;
  padding-left: var(--space-lg);
}
.select {
  flex: 0 0 auto;
  min-width: 160px;
}
.exp-list {
  list-style: none;
  padding: 0;
  margin: var(--space-md) 0 0;
}
.exp-row {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-md);
  border-bottom: 1px solid var(--color-border-light);
  flex-wrap: wrap;
}
.mono {
  font-family: ui-monospace, monospace;
  font-size: var(--font-size-xs);
}
.runner {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.pre {
  margin-top: var(--space-sm);
  padding: var(--space-md);
  background: var(--color-bg-panel);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-xs);
  overflow: auto;
}
.raw-json {
  margin-top: var(--space-md);
  font-size: var(--font-size-sm);
}
.link {
  margin-left: auto;
}
.result-card {
  margin-top: var(--space-md);
  padding: var(--space-md);
  background: var(--color-bg-panel);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
}
.result-title {
  font-weight: 600;
  margin: 0 0 var(--space-sm);
}
.feature-names {
  word-break: break-all;
  margin: var(--space-sm) 0;
}
.metric-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: var(--space-sm);
  margin-bottom: var(--space-md);
}
.metric-grid .lbl {
  display: block;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.cm-block,
.report-block {
  margin: var(--space-md) 0;
}
.cm-table {
  border-collapse: collapse;
  font-size: var(--font-size-sm);
}
.cm-table th,
.cm-table td {
  border: 1px solid var(--color-border-light);
  padding: 4px 10px;
  text-align: center;
}
.paper-detail {
  margin-top: var(--space-md);
}
.meta {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
.err {
  color: var(--color-danger, #c0392b);
  font-size: var(--font-size-sm);
}
.paper-result {
  margin-top: var(--space-lg);
  padding: var(--space-md);
  background: var(--color-bg-panel);
  border-radius: var(--radius-sm);
}
.lead {
  font-size: var(--font-size-md);
  line-height: 1.5;
}
.sub {
  font-size: var(--font-size-md);
  margin: var(--space-md) 0 var(--space-sm);
}
.section-card {
  margin-bottom: var(--space-md);
}
.section-card h4 {
  margin: 0 0 var(--space-xs);
}
.section-card p {
  font-size: var(--font-size-sm);
  line-height: 1.5;
  margin: 0;
}
.note {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  margin: 0 0 var(--space-md);
}
</style>
