<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AnnotationSet, AnnotationVersion } from '@/api/clinicalApi'
import type {
  AnnotationExternalSessionSummary,
  LabelStudioTaskInfo,
  PrelabelSummary,
} from '@/api/annotationExternalApi'
import { buildLabelStudioEntryHint, isLabelStudioConfigured } from '@/clinical/labelStudioConfig'
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import Us2dOverlayPreview from '@/components/clinical/Us2dOverlayPreview.vue'
import { isUs2dPayload } from '@/clinical/us2dOverlay'

const selectedSetId = defineModel<number | null>('selectedSetId', { required: true })
const annotationJson = defineModel<string>('annotationJson', { required: true })

const props = defineProps<{
  studyUid: string
  seriesUid?: string | null
  annotationSets: AnnotationSet[]
  versions: AnnotationVersion[]
  bundleSummary: string
  annotationMsg: string
  externalSession?: AnnotationExternalSessionSummary | null
  lastLaunchPrelabel?: PrelabelSummary | null
  lastLaunchTask?: LabelStudioTaskInfo | null
  activeVersionId?: number | null
  annotationReportHint?: string
}>()

const emit = defineEmits<{
  save: []
  reload: []
  createSet: []
  selectVersion: [version: AnnotationVersion]
  launchLabelStudio: []
  refreshExternalSession: []
}>()

const showRawJson = ref(false)

const selectedSet = computed(() =>
  props.annotationSets.find((s) => s.id === selectedSetId.value) ?? null,
)

const activeVersion = computed(() => {
  if (props.activeVersionId != null) {
    return props.versions.find((v) => v.id === props.activeVersionId) ?? null
  }
  if (!props.versions.length) return null
  return [...props.versions].sort((a, b) => b.version_number - a.version_number)[0]
})

function parsePayloadSummary(): Record<string, string | number> {
  let payload: Record<string, unknown> = {}
  try {
    payload = JSON.parse(annotationJson.value) as Record<string, unknown>
  } catch {
    if (activeVersion.value?.payload) payload = activeVersion.value.payload
  }
  const regions = payload.regions
  const segments = payload.segments
  const regionCount = Array.isArray(regions) ? regions.length : '—'
  const segmentCount = Array.isArray(segments)
    ? segments.length
    : typeof payload.segment_count === 'number'
      ? payload.segment_count
      : '—'
  return {
    schema: String(payload.schema ?? activeVersion.value?.payload?.schema ?? '—'),
    type: String(payload.type ?? payload.kind ?? '—'),
    regions: regionCount,
    segments: segmentCount,
    source: String(activeVersion.value?.source ?? payload.source ?? '—'),
    status: String(activeVersion.value?.status ?? payload.status ?? '—'),
  }
}

const summary = computed(() => parsePayloadSummary())

const statusTone = computed(() => {
  const m = props.annotationMsg
  if (!m) return ''
  if (m.includes('无效') || m.includes('失败')) return 'status--err'
  if (m.includes('已保存') || m.includes('成功')) return 'status--ok'
  return 'status--info'
})

function onSelectVersion(v: AnnotationVersion) {
  emit('selectVersion', v)
}

function onLaunchLabelStudio() {
  emit('launchLabelStudio')
}

const prelabelHint = computed(() => {
  const p = props.lastLaunchPrelabel
  if (p?.available) {
    const hasPayload = Boolean(p.payload && Object.keys(p.payload).length)
    return `最近 launch：${p.kind === 'ai' ? 'AI 预标注' : '当前版本'} · v${p.version_number ?? '—'}${hasPayload ? ' · 已生成 LS prelabel_payload' : ''}`
  }
  if (p && !p.available) return '最近 launch：无可用预标注（prelabel_payload=null）'
  const s = props.externalSession
  if (s?.prelabel_available) {
    return `当前检查会话预标注：${s.prelabel_kind === 'ai' ? 'AI' : s.prelabel_kind} · v#${s.prelabel_version_id ?? '—'}`
  }
  return ''
})

const taskHint = computed(() => {
  const t = props.lastLaunchTask
  const s = props.externalSession
  if (t?.task_payload_prepared) {
    if (t.task_created) {
      return `最近 launch：task payload ✓ · 外部 task #${t.external_task_id ?? '—'} · api`
    }
    const err = t.task_error ? ` · ${t.task_error.slice(0, 72)}` : ''
    return `最近 launch：task payload ✓ · 未创建外部 task（degraded）${err}`
  }
  if (s?.task_payload_prepared) {
    const mode = s.launch_mode === 'api' ? 'api' : 'degraded'
    const tid = s.external_task_id ? ` · task #${s.external_task_id}` : ''
    if (s.task_created) {
      return `当前会话：已创建 LS 任务${tid} · ${mode}`
    }
    return `当前会话：仅准备 task payload · ${mode}${tid}`
  }
  return ''
})

const webhookHint = computed(() => {
  const s = props.externalSession
  if (!s) return ''
  if (s.webhook_received_count > 0) {
    return `Webhook 回调 ${s.webhook_received_count} 次${s.last_webhook_at ? ` · 最近 ${s.last_webhook_at.slice(0, 19)}` : ''}`
  }
  return '自动回传：配置 LS Webhook → POST /api/clinical/annotation-external/webhook/labelstudio'
})

const sessionStatusLabel = computed(() => {
  const s = props.externalSession
  if (!s) return ''
  const st = s.status
  if (st === 'imported' && s.imported_version_id) {
    return `会话 #${s.session_id} · 已回传 · version #${s.imported_version_id}`
  }
  if (st === 'failed') return `会话 #${s.session_id} · 导入失败`
  if (st === 'callback_received') return `会话 #${s.session_id} · 已收到回调（处理中/待完成）`
  if (st === 'launched') return `会话 #${s.session_id} · 已打开 LabelStudio`
  return `会话 #${s.session_id} · ${st}`
})
</script>

<template>
  <PageCard class="ann-panel">
    <SectionTitle>标注管理</SectionTitle>

    <p class="ann-arch">
      <strong>职责划分：</strong>右侧 OHIF 负责阅片与 DICOM SEG 叠加；本面板管理标注集/版本并与 AI、报告联动；精细勾画后续经
      LabelStudio 完成（非本页绘图器）。
    </p>

    <p v-if="bundleSummary" class="ann-bundle">{{ bundleSummary }}</p>
    <p v-if="annotationReportHint" class="ann-report-hint">{{ annotationReportHint }}</p>

    <section v-if="externalSession || prelabelHint || taskHint" class="ann-block ann-ext">
      <h3 class="ann-block__title">外部标注（LabelStudio）</h3>
      <p v-if="sessionStatusLabel" class="ann-ext-line">{{ sessionStatusLabel }}</p>
      <p v-if="externalSession?.error_message" class="ann-ext-err">{{ externalSession.error_message }}</p>
      <p v-if="prelabelHint" class="ann-ext-line">{{ prelabelHint }}</p>
      <p v-if="taskHint" class="ann-ext-line">{{ taskHint }}</p>
      <p v-if="webhookHint" class="ann-tip">{{ webhookHint }}</p>
      <button type="button" class="ann-btn-sm" @click="emit('refreshExternalSession')">刷新外部会话状态</button>
      <p class="ann-tip">手动回传：POST /annotation-external/import · 自动：webhook/labelstudio（medimg_session）</p>
    </section>

    <!-- 标注集 -->
    <section class="ann-block">
      <h3 class="ann-block__title">标注集</h3>
      <select v-model="selectedSetId" class="ann-select">
        <option :value="null">— 选择标注集 —</option>
        <option v-for="a in annotationSets" :key="a.id" :value="a.id">
          #{{ a.id }} · {{ a.name || '未命名' }} · 最新 v{{ a.latest_version_number ?? 0 }} · {{ a.status }}
        </option>
      </select>
      <p v-if="selectedSet" class="ann-meta">
        Set #{{ selectedSet.id }} · {{ selectedSet.status }} ·
        {{ selectedSet.series_instance_uid ? '序列级' : '检查级' }}
      </p>
    </section>

    <!-- 版本列表 -->
    <section class="ann-block">
      <h3 class="ann-block__title">版本</h3>
      <ul v-if="versions.length" class="ann-ver-list">
        <li
          v-for="v in versions"
          :key="v.id"
          class="ann-ver"
          :class="{ 'ann-ver--active': activeVersion?.id === v.id }"
          @click="onSelectVersion(v)"
        >
          <span class="ann-ver__num">v{{ v.version_number }}</span>
          <span class="ann-ver__src">{{ v.source }}</span>
          <span class="ann-ver__st">{{ v.status }}</span>
          <span v-if="v.change_note" class="ann-ver__note" :title="v.change_note">{{ v.change_note }}</span>
        </li>
      </ul>
      <p v-else class="ann-empty">当前标注集暂无版本</p>
    </section>

    <!-- 摘要 -->
    <section class="ann-block">
      <h3 class="ann-block__title">当前版本摘要</h3>
      <dl class="ann-summary">
        <dt>schema</dt>
        <dd>{{ summary.schema }}</dd>
        <dt>type</dt>
        <dd>{{ summary.type }}</dd>
        <dt>regions</dt>
        <dd>{{ summary.regions }}</dd>
        <dt>segments</dt>
        <dd>{{ summary.segments }}</dd>
        <dt>source</dt>
        <dd>{{ summary.source }}</dd>
        <dt>status</dt>
        <dd>{{ summary.status }}</dd>
      </dl>
      <p class="ann-tip">
        CT/MR：优先 OHIF DICOM SEG；US 2D：见下方轮廓预览（regions 坐标回放）。
      </p>
      <Us2dOverlayPreview
        v-if="activeVersion?.payload && isUs2dPayload(activeVersion.payload)"
        :payload="activeVersion.payload"
        :metrics="(activeVersion.metrics as Record<string, unknown>) ?? null"
      />
    </section>

    <!-- 内容查看（非 JSON 主界面） -->
    <section class="ann-block">
      <h3 class="ann-block__title">内容</h3>
      <p class="ann-content-hint">
        当前版本 payload 已解析为上方摘要。如需协议级编辑或调试，请展开下方原始 JSON（高级）。
      </p>
      <details
        class="ann-json-details"
        @toggle="showRawJson = ($event.target as HTMLDetailsElement).open"
      >
        <summary>展开原始 JSON（高级 / 调试）</summary>
        <textarea v-model="annotationJson" rows="10" class="ann-json mono" spellcheck="false" />
      </details>
    </section>

    <!-- 操作 -->
    <section class="ann-block ann-actions">
      <button type="button" class="ann-btn ann-btn--primary" :disabled="!studyUid" @click="emit('save')">
        保存为新版本
      </button>
      <button type="button" class="ann-btn" :disabled="!studyUid" @click="emit('createSet')">
        新建标注集
      </button>
      <button type="button" class="ann-btn" :disabled="!studyUid" @click="emit('reload')">
        重新加载
      </button>
      <button
        type="button"
        class="ann-btn ann-btn--ls"
        :disabled="!studyUid || !isLabelStudioConfigured()"
        :title="buildLabelStudioEntryHint(studyUid, seriesUid)"
        @click="onLaunchLabelStudio"
      >
        打开 LabelStudio（精标注）
      </button>
      <p v-if="!isLabelStudioConfigured()" class="ann-ls-hint">
        配置 <code>VITE_LABELSTUDIO_URL</code> 与后端 <code>LABEL_STUDIO_URL</code> 后，将创建可追踪会话并带 study/series/标注集上下文跳转。
      </p>
      <p v-else class="ann-ls-hint">
        点击后平台创建 <code>annotation_external_session</code>，并打开带 medimg_session 参数的 LabelStudio。
      </p>
    </section>

    <p v-if="annotationMsg" class="ann-status" :class="statusTone">{{ annotationMsg }}</p>
  </PageCard>
</template>

<style scoped>
.ann-panel :deep(.page-card.padded) {
  padding: var(--space-md);
  background: transparent;
  border: none;
  box-shadow: none;
}
.ann-panel :deep(.section-title) {
  color: #eef2f8;
  font-size: 14px;
  margin-bottom: 8px;
}
.ann-arch {
  margin: 0 0 10px;
  padding: 8px 10px;
  font-size: 11px;
  line-height: 1.45;
  color: #9eb0c4;
  background: rgba(61, 143, 212, 0.08);
  border: 1px solid #2e3a4a;
  border-radius: 2px;
}
.ann-arch strong {
  color: #b4c4d8;
}
.ann-report-hint {
  font-size: var(--font-size-xs);
  color: var(--color-clinical-accent);
  margin: 0 0 var(--space-sm);
}
.ann-bundle {
  margin: 0 0 10px;
  font-size: 12px;
  color: #5aa8e8;
}
.ann-ext-line {
  margin: 0 0 4px;
  font-size: 11px;
  color: #b4c4d8;
}
.ann-ext-err {
  margin: 0 0 4px;
  font-size: 11px;
  color: #c97070;
}
.ann-block {
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid #243040;
}
.ann-block:last-of-type {
  border-bottom: none;
}
.ann-block__title {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 700;
  color: #b4c4d8;
  letter-spacing: 0.02em;
}
.ann-select {
  width: 100%;
  padding: 6px 8px;
  font-size: 12px;
  color: #eef2f8;
  background: #121820;
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  box-sizing: border-box;
}
.ann-meta {
  margin: 6px 0 0;
  font-size: 11px;
  color: #8a9bb0;
}
.ann-ver-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 140px;
  overflow-y: auto;
}
.ann-ver {
  display: grid;
  grid-template-columns: 48px 1fr auto;
  gap: 4px 8px;
  padding: 6px 8px;
  margin-bottom: 4px;
  font-size: 11px;
  color: #b4c4d8;
  background: #1a222d;
  border: 1px solid #243040;
  border-radius: 2px;
  cursor: pointer;
}
.ann-ver:hover {
  border-color: #3d8fd4;
}
.ann-ver--active {
  background: rgba(61, 143, 212, 0.18);
  border-color: #3d8fd4;
  box-shadow: inset 3px 0 0 #3d8fd4;
}
.ann-ver__num {
  font-weight: 700;
  color: #eef2f8;
}
.ann-ver__src {
  text-transform: lowercase;
}
.ann-ver__st {
  color: #6dd4a8;
  text-align: right;
}
.ann-ver__note {
  grid-column: 1 / -1;
  color: #8a9bb0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ann-empty {
  margin: 0;
  font-size: 12px;
  color: #8a9bb0;
}
.ann-summary {
  display: grid;
  grid-template-columns: 72px 1fr;
  gap: 4px 8px;
  margin: 0;
  font-size: 12px;
}
.ann-summary dt {
  color: #8a9bb0;
}
.ann-summary dd {
  margin: 0;
  color: #eef2f8;
}
.ann-tip {
  margin: 8px 0 0;
  font-size: 11px;
  color: #8a9bb0;
  line-height: 1.4;
}
.ann-content-hint {
  margin: 0 0 8px;
  font-size: 11px;
  color: #9eb0c4;
}
.ann-json-details summary {
  cursor: pointer;
  font-size: 11px;
  color: #5aa8e8;
  margin-bottom: 6px;
}
.ann-json {
  width: 100%;
  box-sizing: border-box;
  padding: 8px;
  font-size: 11px;
  color: #eef2f8;
  background: #121820;
  border: 1px dashed #2e3a4a;
  border-radius: 2px;
  resize: vertical;
}
.mono {
  font-family: ui-monospace, monospace;
}
.ann-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ann-btn {
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: #eef2f8;
  background: #232d3b;
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  cursor: pointer;
}
.ann-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.ann-btn--primary {
  background: #2a6a9e;
  border-color: #3d8fd4;
}
.ann-btn--primary:hover:not(:disabled) {
  background: #3d8fd4;
}
.ann-btn--ls {
  background: #1e3a52;
  border-color: #3d8fd4;
}
.ann-btn-sm {
  font-size: var(--font-size-xs);
  padding: 4px 10px;
  margin: var(--space-xs) 0;
  border: 1px solid var(--color-border);
  background: var(--color-bg-elevated);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.ann-btn--ls:hover:not(:disabled) {
  background: rgba(61, 143, 212, 0.25);
}
.ann-ls-hint {
  margin: 4px 0 0;
  font-size: 10px;
  color: #8a9bb0;
  line-height: 1.4;
}
.ann-ls-hint code {
  font-size: 10px;
  color: #9eb0c4;
}
.ann-status {
  margin: 10px 0 0;
  padding: 6px 8px;
  font-size: 12px;
  border-radius: 2px;
  border: 1px solid #2e3a4a;
}
.ann-status.status--ok {
  color: #6dd4a8;
  background: rgba(76, 175, 130, 0.12);
}
.ann-status.status--err {
  color: #c97070;
  background: rgba(201, 112, 112, 0.12);
}
.ann-status.status--info {
  color: #b4c4d8;
  background: #1a222d;
}
</style>