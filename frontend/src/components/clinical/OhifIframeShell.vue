<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import {
  attachOhifMessageListener,
  onClinicalBus,
  onOhifMessage,
  sendToOhif,
} from '@/clinical/ohifBridge'
import type { MedimgViewerOverlayV1 } from '@/clinical/segmentationOverlayAdapter'
import { useClinicalContext } from '@/clinical/clinicalContext'
import ViewerOverlayHud from '@/components/clinical/ViewerOverlayHud.vue'

const props = defineProps<{
  viewerUrl: string
  studyUID?: string
  seriesUID?: string | null
  title?: string
  variant?: 'embed' | 'fullscreen'
  /** 当前推送到阅片器的叠加（父页面 HUD + postMessage） */
  viewerOverlay?: MedimgViewerOverlayV1 | null
  showSegHud?: boolean
}>()

const iframeRef = ref<HTMLIFrameElement | null>(null)
const ctx = useClinicalContext()
const viewerReady = ref(false)

let detachWindow: (() => void) | null = null
let detachBridge: (() => void) | null = null
let detachBus: (() => void) | null = null

defineExpose({ iframeRef })

function pushContext() {
  if (!props.viewerUrl || !props.studyUID) return
  sendToOhif(iframeRef.value, {
    type: 'medimg.ohif.v1.SET_CONTEXT',
    studyUID: props.studyUID,
    seriesUID: props.seriesUID ?? null,
  })
}

function pushOverlay(overlay: MedimgViewerOverlayV1 | null | undefined) {
  if (!overlay) return
  sendToOhif(iframeRef.value, { type: 'medimg.ohif.v1.SET_OVERLAY', overlay })
}

onMounted(() => {
  detachWindow = attachOhifMessageListener()
  detachBridge = onOhifMessage((ev) => {
    if (ev.type === 'medimg.ohif.v1.VIEWER_READY') {
      viewerReady.value = true
      pushContext()
      pushOverlay(props.viewerOverlay)
    }
    if (ev.type === 'medimg.ohif.v1.SERIES_CHANGED') {
      ctx.setSeriesUID(ev.seriesUID)
    }
    if (ev.type === 'medimg.ohif.v1.STUDY_CHANGED') {
      ctx.setStudyUID(ev.studyUID)
    }
  })
  detachBus = onClinicalBus((ev) => {
    if (ev.type === 'clinical.AI_COMPLETED') {
      if (props.viewerOverlay) {
        pushOverlay(props.viewerOverlay)
        sendToOhif(iframeRef.value, {
          type: 'medimg.ohif.v1.HIGHLIGHT_AI_RESULT',
          taskId: ev.taskId,
          annotationVersionId: ev.annotationVersionId,
          overlay: props.viewerOverlay,
        })
      }
      if (ev.dicomSegUploaded && props.studyUID) {
        sendToOhif(iframeRef.value, {
          type: 'medimg.ohif.v1.RELOAD_VIEWER',
          studyUID: props.studyUID,
          reason: 'dicom_seg_uploaded',
        })
      }
    }
    if (ev.type === 'clinical.ANNOTATIONS_RELOADED') {
      pushOverlay(props.viewerOverlay)
    }
  })
})

onUnmounted(() => {
  detachWindow?.()
  detachBridge?.()
  detachBus?.()
})

watch(
  () => [props.viewerUrl, props.studyUID, props.seriesUID] as const,
  () => {
    viewerReady.value = false
    pushContext()
  },
)

watch(
  () => props.viewerOverlay,
  (ov) => {
    pushOverlay(ov ?? null)
  },
  { deep: true },
)

function onIframeLoad() {
  window.setTimeout(() => {
    pushContext()
    pushOverlay(props.viewerOverlay)
  }, 800)
}
</script>

<template>
  <div class="ohif-shell" :class="variant === 'fullscreen' ? 'ohif-shell--full' : 'ohif-shell--embed'">
    <iframe
      ref="iframeRef"
      :class="['ohif-frame', variant === 'fullscreen' ? 'ohif-frame--full' : 'ohif-frame--embed']"
      :src="viewerUrl"
      :title="title || 'OHIF Viewer'"
      allow="fullscreen"
      @load="onIframeLoad"
    />
    <ViewerOverlayHud v-if="showSegHud !== false" :overlay="viewerOverlay ?? null" />
  </div>
</template>

<style scoped>
.ohif-shell {
  position: relative;
  width: 100%;
}
.ohif-shell--embed {
  min-height: 420px;
}
.ohif-shell--full {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.ohif-frame {
  width: 100%;
  border: none;
  background: #000;
  border-radius: var(--radius-sm);
}
.ohif-frame--embed {
  height: 420px;
}
.ohif-frame--full {
  flex: 1;
  min-height: 0;
  border-radius: 0;
}
</style>