import { ref, watch, type Ref } from 'vue'
import { launchViewer } from '@/api/viewerApi'
import { useClinicalContext } from '@/clinical/clinicalContext'
import { emitClinicalBus, sendToOhif } from '@/clinical/ohifBridge'

export function useClinicalViewer(studyUID: Ref<string>, seriesUID?: Ref<string | null>) {
  const ctx = useClinicalContext()
  const viewerUrl = ref('')
  const viewerLoading = ref(false)
  const error = ref('')
  const iframeRef = ref<HTMLIFrameElement | null>(null)

  async function loadViewer() {
    if (!studyUID.value) {
      viewerUrl.value = ''
      ctx.setViewerState('', false)
      error.value = ''
      return
    }
    viewerLoading.value = true
    ctx.setViewerState(viewerUrl.value, true)
    error.value = ''
    try {
      const res = await launchViewer(studyUID.value)
      viewerUrl.value = res.viewer_url
      ctx.setViewerState(res.viewer_url, false)
      ctx.syncFromRoute(studyUID.value, seriesUID?.value ?? ctx.currentSeriesUID.value)
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取阅片地址失败'
      viewerUrl.value = ''
      ctx.setViewerState('', false)
    } finally {
      viewerLoading.value = false
      ctx.setViewerState(viewerUrl.value, false)
    }
  }

  function reloadIframe() {
    const url = viewerUrl.value
    viewerUrl.value = ''
    requestAnimationFrame(() => {
      viewerUrl.value = url
    })
  }

  function notifyOhifContext() {
    sendToOhif(iframeRef.value, {
      type: 'medimg.ohif.v1.SET_CONTEXT',
      studyUID: studyUID.value,
      seriesUID: seriesUID?.value ?? ctx.currentSeriesUID.value,
    })
  }

  function refreshAnnotationsInViewer() {
    sendToOhif(iframeRef.value, {
      type: 'medimg.ohif.v1.REFRESH_ANNOTATIONS',
      studyUID: studyUID.value,
      seriesUID: seriesUID?.value ?? ctx.currentSeriesUID.value,
    })
    emitClinicalBus({
      type: 'clinical.ANNOTATIONS_RELOADED',
      studyUID: studyUID.value,
    })
  }

  watch(
    studyUID,
    () => {
      void loadViewer()
    },
    { immediate: true },
  )

  return {
    viewerUrl,
    viewerLoading,
    error,
    iframeRef,
    loadViewer,
    reloadIframe,
    notifyOhifContext,
    refreshAnnotationsInViewer,
  }
}