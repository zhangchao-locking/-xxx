<script setup lang="ts">
import { ref, watch } from 'vue'
import type { WorkbenchPanelId } from '@/clinical/specialtyModules'
import { useClinicalWorkbench } from '@/composables/useClinicalWorkbench'
import StudySidebar from '@/views/clinical/workbench/StudySidebar.vue'
import SeriesContextBar from '@/views/clinical/workbench/SeriesContextBar.vue'
import ViewerPanel from '@/views/clinical/workbench/ViewerPanel.vue'
import AnnotationPanel from '@/views/clinical/workbench/AnnotationPanel.vue'
import SegmentationPanel from '@/views/clinical/workbench/SegmentationPanel.vue'
import QuantificationPanel from '@/views/clinical/workbench/QuantificationPanel.vue'
import ReportPanel from '@/views/clinical/workbench/ReportPanel.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import Us2dOverlayPreview from '@/components/clinical/Us2dOverlayPreview.vue'

const {
  studies,
  listLoading,
  syncLoading,
  seriesList,
  seriesLoading,
  studyUID,
  seriesUID,
  viewerUrl,
  viewerLoading,
  annotationSets,
  selectedSetId,
  versions,
  annotationJson,
  annotationMsg,
  externalSessionSummary,
  lastLaunchPrelabel,
  lastLaunchTask,
  aiTaskId,
  aiStatus,
  aiProgress,
  reports,
  activeReport,
  activeReportId,
  reportHtmlEdit,
  reportGenerateHint,
  reportRegenerationHint,
  annotationReportHint,
  segmentationAlgorithms,
  selectedModelType,
  activeAnnotationVersion,
  clinicalMsg,
  clinicalMsgLevel,
  aiErrorKind,
  aiUserMessage,
  quantResult,
  quantLoading,
  bundleSummary,
  viewerOverlay,
  us2dOverlayPayload,
  us2dOverlayMetrics,
  viewerMode,
  usNativeImageUrl,
  showSegHud,
  lastDicomSegUploaded,
  displayHintsBanner,
  reloadViewer,
  currentStudy,
  loadStudies,
  syncOrthancAndRefresh,
  selectStudy,
  selectSeries,
  reloadClinical,
  loadAnnotations,
  createAnnotationSetIfNeeded,
  selectAnnotationVersion,
  launchLabelStudio,
  ensureSetAndSave,
  runAiSegmentation,
  doGenerateReport,
  saveReportDraft,
  submitReview,
  activeSpecialty,
  specialtyPanelTabs,
  refreshExternalSessionContext,
  doQueuePatientSync,
} = useClinicalWorkbench()

const activePanel = ref<WorkbenchPanelId>('ai')

watch(
  activeSpecialty,
  (m) => {
    if (!m.panels.includes(activePanel.value)) {
      activePanel.value = m.defaultPanel
    }
    if (m.defaultAlgorithm && segmentationAlgorithms.value.length) {
      const alg = segmentationAlgorithms.value.find((a) => a.model_type === m.defaultAlgorithm)
      if (alg) selectedModelType.value = alg.model_type
    }
  },
  { immediate: true },
)
</script>

<template>
  <div class="workbench">
    <!-- 顶部：检查 / 任务信息栏 -->
    <header class="wb-topbar">
      <div class="wb-topbar__primary">
        <h1 class="wb-topbar__title">临床工作台</h1>
        <span v-if="activeSpecialty" class="wb-topbar__module" :title="activeSpecialty.description">
          {{ activeSpecialty.display_name }}
        </span>
        <template v-if="currentStudy">
          <span class="wb-topbar__patient">
            {{ currentStudy.patient_name || currentStudy.patient_id || '—' }}
          </span>
          <span v-if="currentStudy.patient_sex_display" class="wb-topbar__meta">{{
            currentStudy.patient_sex_display
          }}</span>
          <span class="wb-topbar__sep">|</span>
          <span class="wb-topbar__desc" :title="currentStudy.study_description || ''">
            {{ currentStudy.study_description || '无检查描述' }}
          </span>
          <span class="wb-topbar__sep">|</span>
          <span class="wb-topbar__meta">{{
            currentStudy.primary_modality || currentStudy.modalities || '—'
          }}</span>
          <span class="wb-topbar__meta">{{ currentStudy.exam_time || currentStudy.study_date || '—' }}</span>
        </template>
        <span v-else class="wb-topbar__meta">请选择检查</span>
      </div>
      <div class="wb-topbar__status">
        <span v-if="aiTaskId" class="wb-topbar__ai">
          AI #{{ aiTaskId }}
          <StatusTag variant="info">{{ aiStatus || '—' }}</StatusTag>
          {{ aiProgress }}%
        </span>
        <span v-if="lastDicomSegUploaded" class="wb-topbar__seg">SEG 已归档</span>
      </div>
      <div class="wb-topbar__actions">
        <button type="button" class="ui-btn ui-btn--secondary btn-sm" @click="reloadClinical">
          重新加载
        </button>
        <button
          type="button"
          class="ui-btn ui-btn--primary btn-sm"
          :disabled="!studyUID"
          @click="runAiSegmentation"
        >
          发起 AI
        </button>
      </div>
    </header>

    <p
      v-if="clinicalMsg"
      class="wb-banner"
      :class="{
        'wb-banner--ok': clinicalMsgLevel === 'success',
        'wb-banner--err': clinicalMsgLevel === 'error',
        'wb-banner--hint': clinicalMsgLevel === 'info',
      }"
    >
      <StatusTag
        :variant="clinicalMsgLevel === 'error' ? 'error' : clinicalMsgLevel === 'success' ? 'success' : 'info'"
      >
        {{ clinicalMsg }}
      </StatusTag>
    </p>
    <p v-if="displayHintsBanner" class="wb-banner wb-banner--hint">{{ displayHintsBanner }}</p>

    <!-- 主体：左信息区 + 右 OHIF -->
    <div class="wb-body">
      <aside class="wb-left">
        <StudySidebar
          class="wb-study-list"
          :studies="studies"
          :study-uid="studyUID"
          :list-loading="listLoading"
          :sync-loading="syncLoading"
          @refresh="loadStudies"
          @sync="syncOrthancAndRefresh"
          @select="selectStudy"
        />

        <SeriesContextBar
          v-model:seriesUID="seriesUID"
          :studyUID="studyUID"
          :series-list="seriesList"
          :series-loading="seriesLoading"
          @select="selectSeries"
        />

        <div class="wb-module-wrap">
          <nav class="wb-module-tabs" role="tablist" aria-label="工作区模块">
            <button
              v-for="t in specialtyPanelTabs"
              :key="t.id"
              type="button"
              role="tab"
              class="wb-module-tab"
              :class="{ active: activePanel === t.id }"
              :aria-selected="activePanel === t.id"
              @click="activePanel = t.id"
            >
              {{ t.label }}
            </button>
          </nav>
          <div class="wb-module-body">
            <div v-show="activePanel === 'ai'" class="wb-module-pane">
              <SegmentationPanel
                v-model:show-seg-hud="showSegHud"
                v-model:selected-model-type="selectedModelType"
                :study-uid="studyUID"
                :ai-task-id="aiTaskId"
                :ai-status="aiStatus"
                :ai-progress="aiProgress"
                :ai-error-kind="aiErrorKind"
                :ai-user-message="aiUserMessage"
                :last-dicom-seg-uploaded="lastDicomSegUploaded"
                :display-hints-banner="displayHintsBanner"
                :algorithms="segmentationAlgorithms"
                @run="runAiSegmentation"
              />
              <QuantificationPanel
                :study-uid="studyUID"
                :series-uid="seriesUID"
                :quant="quantResult"
                :loading="quantLoading"
              />
              <Us2dOverlayPreview
                v-if="us2dOverlayPayload && activeAnnotationVersion?.payload"
                :payload="activeAnnotationVersion!.payload"
                :background-src="usNativeImageUrl || null"
                :metrics="us2dOverlayMetrics"
              />
            </div>
            <div v-show="activePanel === 'annotation'" class="wb-module-pane">
              <AnnotationPanel
                v-model:selected-set-id="selectedSetId"
                v-model:annotation-json="annotationJson"
                :study-uid="studyUID"
                :series-uid="seriesUID"
                :annotation-sets="annotationSets"
                :versions="versions"
                :bundle-summary="bundleSummary"
                :annotation-msg="annotationMsg"
                :external-session="externalSessionSummary"
                :last-launch-prelabel="lastLaunchPrelabel"
                :last-launch-task="lastLaunchTask"
                :active-version-id="activeAnnotationVersion?.id ?? null"
                :annotation-report-hint="annotationReportHint"
                @save="ensureSetAndSave"
                @reload="loadAnnotations"
                @create-set="createAnnotationSetIfNeeded"
                @select-version="selectAnnotationVersion"
                @launch-label-studio="launchLabelStudio"
                @refresh-external-session="refreshExternalSessionContext"
              />
            </div>
            <div v-show="activePanel === 'report'" class="wb-module-pane">
              <ReportPanel
                v-model:report-html-edit="reportHtmlEdit"
                v-model:active-report-id="activeReportId"
                :study-uid="studyUID"
                :reports="reports"
                :active-report="activeReport"
                :report-generate-hint="reportGenerateHint"
                :selected-annotation-version="activeAnnotationVersion"
                :report-regeneration-hint="reportRegenerationHint"
                @generate="doGenerateReport"
                @save-draft="saveReportDraft"
                @submit="submitReview"
                @queue-sync="doQueuePatientSync"
              />
            </div>
          </div>
        </div>
      </aside>

      <section class="wb-right">
        <ViewerPanel
          class="wb-viewer"
          fill-height
          :viewer-mode="viewerMode"
          :viewer-url="viewerUrl"
          :viewer-loading="viewerLoading"
          :studyUID="studyUID"
          :seriesUID="seriesUID"
          :us-native-image-url="usNativeImageUrl"
          :us-overlay-payload="activeAnnotationVersion?.payload"
          :us-overlay-metrics="us2dOverlayMetrics"
          :viewer-overlay="viewerOverlay"
          :show-seg-hud="showSegHud"
          :last-dicom-seg-uploaded="lastDicomSegUploaded"
          @reload-viewer="reloadViewer"
        />
      </section>
    </div>
  </div>
</template>

<style scoped>
.workbench {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  height: 100%;
  box-sizing: border-box;
  gap: var(--space-sm);
  min-width: 0;
  color: #eef2f8;
}

.wb-topbar {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-sm) var(--space-md);
  background: #161c24;
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  flex-wrap: wrap;
}
.wb-topbar__primary {
  flex: 1;
  min-width: 200px;
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 8px;
}
.wb-topbar__module {
  font-size: var(--font-size-xs);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  background: var(--color-bg-muted, #eef);
  color: var(--color-clinical-accent);
  margin-right: var(--space-sm);
}
.wb-topbar__title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: #eef2f8;
}
.wb-topbar__patient {
  font-weight: 600;
  font-size: 14px;
  color: #eef2f8;
}
.wb-topbar__desc {
  font-size: 13px;
  color: #b4c4d8;
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.wb-topbar__meta {
  font-size: 12px;
  color: #9eb0c4;
}
.wb-topbar__sep {
  color: #2e3a4a;
  font-size: 12px;
}
.wb-topbar__status {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-xs);
}
.wb-topbar__ai {
  display: flex;
  align-items: center;
  gap: 6px;
}
.wb-topbar__seg {
  color: var(--color-success);
  font-weight: 600;
}
.wb-topbar__actions {
  display: flex;
  gap: var(--space-xs);
  flex-shrink: 0;
}

.wb-banner {
  margin: 0;
  padding: 4px var(--space-md);
  font-size: var(--font-size-sm);
  flex-shrink: 0;
}
.wb-banner--hint {
  color: #b4c4d8;
  background: rgba(61, 143, 212, 0.14);
  border-radius: 2px;
  border: 1px solid #2e3a4a;
}
.wb-banner--ok {
  color: #c8e6c9;
  background: rgba(76, 175, 80, 0.18);
  border: 1px solid #3d5c42;
}
.wb-banner--err {
  color: #ffcdd2;
  background: rgba(229, 57, 53, 0.18);
  border: 1px solid #6b3a3a;
}

.wb-left :deep(.page-card) {
  background: #1e2733;
  border-color: #2e3a4a;
  color: #eef2f8;
}
.wb-left :deep(.section-title) {
  color: #eef2f8;
}
.wb-left :deep(.study-list) {
  background: #1a222d;
  border-color: #2e3a4a;
}
.wb-left :deep(.study-list li) {
  color: #b4c4d8;
}
.wb-left :deep(.study-list li.active) {
  background: rgba(61, 143, 212, 0.18);
  border-color: #3d8fd4;
  color: #eef2f8;
}

.wb-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(300px, 38%) minmax(0, 1fr);
  gap: var(--space-md);
  align-items: stretch;
}

.wb-left {
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  padding-right: 2px;
}

.wb-left :deep(.study-list) {
  width: 100%;
  max-height: 200px;
  flex-shrink: 0;
}

.wb-module-wrap {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  border: 1px solid #2e3a4a;
  border-radius: 2px;
  background: #1a222d;
  overflow: hidden;
}
.wb-module-tabs {
  flex-shrink: 0;
  display: flex;
  gap: 0;
  padding: 0;
  background: #161c24;
  border-bottom: 1px solid #2e3a4a;
}
.wb-module-tab {
  flex: 1;
  padding: 10px 12px;
  margin: 0;
  border: none;
  border-right: 1px solid #243040;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: #9eb0c4;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: color 0.12s, background 0.12s, border-color 0.12s;
}
.wb-module-tab:last-child {
  border-right: none;
}
.wb-module-tab:hover:not(.active) {
  color: #eef2f8;
  background: rgba(61, 143, 212, 0.06);
}
.wb-module-tab.active {
  color: #5aa8e8;
  background: #1e2733;
  border-bottom-color: #3d8fd4;
}
.wb-module-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: var(--space-sm);
}
.wb-module-pane {
  min-width: 0;
}
.wb-module-pane :deep(.page-card) {
  margin: 0;
}

.wb-right {
  min-height: 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.wb-viewer {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.btn-sm {
  padding: 4px 10px;
  font-size: var(--font-size-xs);
}

@media (max-width: 1024px) {
  .wb-body {
    grid-template-columns: 1fr;
    grid-template-rows: minmax(200px, 38vh) 1fr;
  }
  .wb-right {
    order: -1;
    min-height: 50vh;
  }
}
</style>