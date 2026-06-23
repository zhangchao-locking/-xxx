import { computed, ref, shallowRef } from 'vue'
import type { AnnotationSet, AnnotationVersion, ReportDocument, SegmentationTask } from '@/api/clinicalApi'

/** 单例临床工作台上下文（工作台与独立 viewer 页可只读同步 study/series） */
const currentStudyUID = ref('')
const currentSeriesUID = ref<string | null>(null)
const viewerUrl = ref('')
const viewerLoading = ref(false)

const activeAnnotationSet = shallowRef<AnnotationSet | null>(null)
const activeAnnotationVersion = shallowRef<AnnotationVersion | null>(null)
const activeSegmentationTask = shallowRef<SegmentationTask | null>(null)
const latestAiResult = shallowRef<Record<string, unknown> | null>(null)
const activeReport = shallowRef<ReportDocument | null>(null)

export function useClinicalContext() {
  const ctx = computed(() => ({
    currentStudyUID: currentStudyUID.value,
    currentSeriesUID: currentSeriesUID.value,
    viewerUrl: viewerUrl.value,
    viewerLoading: viewerLoading.value,
    activeAnnotationSet: activeAnnotationSet.value,
    activeAnnotationVersion: activeAnnotationVersion.value,
    activeSegmentationTask: activeSegmentationTask.value,
    latestAiResult: latestAiResult.value,
    activeReport: activeReport.value,
  }))

  function setStudyUID(uid: string) {
    currentStudyUID.value = uid
    if (!uid) {
      currentSeriesUID.value = null
      viewerUrl.value = ''
    }
  }

  function setSeriesUID(uid: string | null) {
    currentSeriesUID.value = uid
  }

  function setViewerState(url: string, loading: boolean) {
    viewerUrl.value = url
    viewerLoading.value = loading
  }

  function setActiveAnnotationSet(set: AnnotationSet | null) {
    activeAnnotationSet.value = set
  }

  function setActiveAnnotationVersion(ver: AnnotationVersion | null) {
    activeAnnotationVersion.value = ver
  }

  function setActiveSegmentationTask(task: SegmentationTask | null) {
    activeSegmentationTask.value = task
    if (task?.status === 'completed' && task.result) {
      latestAiResult.value = task.result
    }
  }

  function setLatestAiResult(result: Record<string, unknown> | null) {
    latestAiResult.value = result
  }

  function setActiveReport(report: ReportDocument | null) {
    activeReport.value = report
  }

  function syncFromRoute(studyUID: string, seriesUID?: string | null) {
    setStudyUID(studyUID)
    if (seriesUID !== undefined) setSeriesUID(seriesUID)
  }

  return {
    ctx,
    currentStudyUID,
    currentSeriesUID,
    viewerUrl,
    viewerLoading,
    activeAnnotationSet,
    activeAnnotationVersion,
    activeSegmentationTask,
    latestAiResult,
    activeReport,
    setStudyUID,
    setSeriesUID,
    setViewerState,
    setActiveAnnotationSet,
    setActiveAnnotationVersion,
    setActiveSegmentationTask,
    setLatestAiResult,
    setActiveReport,
    syncFromRoute,
  }
}