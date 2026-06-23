<script setup lang="ts">
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import OhifIframeShell from '@/components/clinical/OhifIframeShell.vue'
import Us2dNativeViewer from '@/components/clinical/Us2dNativeViewer.vue'

import type { MedimgViewerOverlayV1 } from '@/clinical/segmentationOverlayAdapter'

const props = defineProps<{
  viewerMode?: 'ohif' | 'us_native'
  viewerUrl: string
  viewerLoading: boolean
  studyUID: string
  seriesUID?: string | null
  usNativeImageUrl?: string | null
  usOverlayPayload?: unknown
  usOverlayMetrics?: Record<string, unknown> | null
  viewerOverlay?: MedimgViewerOverlayV1 | null
  showSegHud?: boolean
  lastDicomSegUploaded?: boolean
  fillHeight?: boolean
}>()

const emit = defineEmits<{ reloadViewer: [] }>()
</script>

<template>
  <PageCard class="viewer-wrap" :class="{ 'viewer-wrap--fill': props.fillHeight }">
    <div class="viewer-head">
      <SectionTitle>
        {{ viewerMode === 'us_native' ? '阅片区（US 原生 2D）' : '阅片区（OHIF）' }}
      </SectionTitle>
      <div v-if="studyUID" class="viewer-actions">
        <span v-if="viewerMode === 'us_native'" class="seg-badge seg-badge--us">原生 JPG/PNG</span>
        <template v-else-if="viewerUrl">
          <span v-if="lastDicomSegUploaded" class="seg-badge">DICOM SEG 已归档</span>
          <button type="button" class="ui-btn ui-btn--ghost btn-xs" @click="emit('reloadViewer')">
            刷新阅片器
          </button>
        </template>
      </div>
    </div>
    <div class="viewer-body">
      <template v-if="viewerMode === 'us_native'">
        <LoadingState v-if="viewerLoading" />
        <Us2dNativeViewer
          v-else-if="usNativeImageUrl && studyUID"
          :image-url="usNativeImageUrl"
          :overlay-payload="usOverlayPayload"
          :metrics="usOverlayMetrics"
        />
        <EmptyState v-else>请选择 US 原生检查</EmptyState>
      </template>
      <template v-else>
        <LoadingState v-if="viewerLoading" />
        <OhifIframeShell
          v-else-if="viewerUrl && studyUID"
          :variant="fillHeight ? 'fullscreen' : 'embed'"
          :viewer-url="viewerUrl"
          :studyUID="studyUID"
          :seriesUID="seriesUID ?? null"
          :viewer-overlay="viewerOverlay ?? null"
          :show-seg-hud="showSegHud !== false"
        />
        <EmptyState v-else>请选择检查</EmptyState>
      </template>
    </div>
  </PageCard>
</template>

<style scoped>
.viewer-wrap {
  margin-bottom: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.viewer-wrap--fill {
  flex: 1;
  min-height: 0;
  height: 100%;
}
.viewer-wrap--fill :deep(.page-card) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: var(--space-sm) var(--space-md);
  background: #121820;
  border-color: #2e3a4a;
}
.viewer-wrap--fill :deep(.section-title) {
  color: #e8edf4;
}
.viewer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-sm);
  flex-wrap: wrap;
  flex-shrink: 0;
  margin-bottom: var(--space-xs);
}
.viewer-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.viewer-wrap--fill .viewer-body {
  min-height: 320px;
}
.viewer-actions {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
}
.seg-badge {
  font-size: var(--font-size-xs);
  color: #6dd4a8;
  font-weight: 600;
}
.seg-badge--us {
  color: #5aa8e8;
}
.btn-xs {
  font-size: var(--font-size-xs);
  padding: 4px 8px;
}
</style>
