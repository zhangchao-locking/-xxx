import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  fetchStudies,
  fetchStudySeries,
  syncOrthancToDb,
  type SeriesItem,
  type StudyWorklistItem,
} from '@/api/studiesApi'
import { launchViewer } from '@/api/viewerApi'
import { useClinicalContext } from '@/clinical/clinicalContext'
import { emitClinicalBus, onOhifMessage } from '@/clinical/ohifBridge'
import {
  overlayFromAnnotationPayload,
  type MedimgViewerOverlayV1,
} from '@/clinical/segmentationOverlayAdapter'
import { isUs2dPayload, parseUs2dOverlay } from '@/clinical/us2dOverlay'
import {
  createAnnotationSet,
  fetchActiveAnnotationBundle,
  fetchLatestQuantification,
  fetchQuantificationByTask,
  fetchReportAnnotationRecommendation,
  fetchReportRegenerationHint,
  generateReport,
  getSegmentationJob,
  listSegmentationAlgorithms,
  listAnnotationSets,
  listAnnotationVersions,
  listReports,
  queuePatientSync,
  reviewReport,
  saveAnnotationVersion,
  startSegmentation,
  updateReport,
  type AnnotationSet,
  type AnnotationVersion,
  type ReportAnnotationRecommend,
  type ReportDocument,
  type ReportRegenerationHint,
  type SegmentationAlgorithm,
  type QuantificationResult,
} from '@/api/clinicalApi'
import {
  CLINICAL_SPECIALTY_MODULES,
  resolveSpecialtyModule,
  type WorkbenchPanelId,
} from '@/clinical/specialtyModules'
import { useOhifAnnotationDraft } from '@/composables/useOhifAnnotationDraft'
import {
  fetchLatestExternalSession,
  launchExternalAnnotation,
  type AnnotationExternalSessionSummary,
  type LabelStudioTaskInfo,
  type PrelabelSummary,
} from '@/api/annotationExternalApi'

export function useClinicalWorkbench() {
  const route = useRoute()
  const router = useRouter()
  const clinicalCtx = useClinicalContext()

  const studies = ref<StudyWorklistItem[]>([])
  const listLoading = ref(false)
  const syncLoading = ref(false)
  const seriesList = ref<SeriesItem[]>([])
  const seriesLoading = ref(false)
  const studyUID = computed(() => String(route.query.studyUID || ''))
  const seriesUID = clinicalCtx.currentSeriesUID

  const viewerUrl = ref('')
  const viewerLoading = ref(false)

  const annotationSets = ref<AnnotationSet[]>([])
  const selectedSetId = ref<number | null>(null)
  const versions = ref<AnnotationVersion[]>([])
  const annotationJson = ref('{\n  "type": "manual",\n  "regions": []\n}')
  const annotationMsg = ref('')
  const externalSessionSummary = ref<AnnotationExternalSessionSummary | null>(null)
  const lastLaunchPrelabel = ref<PrelabelSummary | null>(null)
  const lastLaunchTask = ref<LabelStudioTaskInfo | null>(null)

  const aiTaskId = ref<number | null>(null)
  const aiStatus = ref('')
  const aiProgress = ref(0)
  const aiPollTimer = ref<ReturnType<typeof setInterval> | null>(null)
  const segmentationAlgorithms = ref<SegmentationAlgorithm[]>([])
  const selectedModelType = ref('default_organ')

  const reportRegenerationHint = ref<ReportRegenerationHint | null>(null)

  const reports = ref<ReportDocument[]>([])
  const activeReport = ref<ReportDocument | null>(null)
  const activeReportId = ref<number | null>(null)
  const reportHtmlEdit = ref('')
  const reportAnnotationRecommend = ref<ReportAnnotationRecommend | null>(null)
  const clinicalMsg = ref('')
  const clinicalMsgLevel = ref<'success' | 'error' | 'info'>('info')
  const aiErrorKind = ref('')
  const aiUserMessage = ref('')
  const quantResult = ref<QuantificationResult | null>(null)
  const quantLoading = ref(false)
  const bundleSummary = ref('')
  const highlightAiOverlay = ref(false)
  const showSegHud = ref(true)
  const viewerReloadNonce = ref(0)
  const lastDicomSegUploaded = ref(false)
  const displayHintsBanner = ref('')

  function pickBestDefaultSeries(list: SeriesItem[]): SeriesItem | undefined {
    if (!list.length) return undefined
    const usNative = list.find(
      (s) => s.modality === 'US' && s.source_type === 'us_native_image',
    )
    if (usNative) return usNative
    const usAny = list.find((s) => s.modality === 'US')
    if (usAny) return usAny
    const flair = list.find(
      (s) =>
        s.modality === 'MR' &&
        /flair/i.test(String(s.series_description || '')),
    )
    if (flair) return flair
    const mrVol = list
      .filter((s) => s.modality === 'MR')
      .sort((a, b) => (b.instance_count || 0) - (a.instance_count || 0))
    if (mrVol[0]?.instance_count && mrVol[0].instance_count >= 10) return mrVol[0]
    const ctVol = list
      .filter((s) => s.modality === 'CT')
      .sort((a, b) => (b.instance_count || 0) - (a.instance_count || 0))
    if (ctVol[0]) return ctVol[0]
    return list[0]
  }

  function applyDisplayHintsFromTask(task: Awaited<ReturnType<typeof getSegmentationJob>>) {
    const res = task.result
    if (!res || typeof res !== 'object') return
    const hints = (res as { display_hints?: Record<string, unknown> }).display_hints
    if (!hints || typeof hints !== 'object') return
    const refUid = hints.reference_series_uid
    if (typeof refUid === 'string' && refUid) {
      clinicalCtx.setSeriesUID(refUid)
    }
    const parts: string[] = []
    if (hints.viewer_note && typeof hints.viewer_note === 'string') {
      parts.push(hints.viewer_note)
    }
    if (hints.dicom_seg_available === true || hints.seg_series_uid) {
      if (!isUsNativeViewer.value) {
        parts.push('Orthanc 中已有 SEG 系列，请在 OHIF 左侧选择 Modality=SEG')
      }
    }
    if (hints.hud_recommended === true) {
      parts.push('工作台 HUD 可查看 AI 分割摘要')
    }
    displayHintsBanner.value = parts.join(' · ')
  }

  const activeAnnotationVersion = computed(() => {
    const ctxVer = clinicalCtx.activeAnnotationVersion.value
    if (ctxVer && versions.value.some((v) => v.id === ctxVer.id)) {
      return ctxVer
    }
    if (!versions.value.length) return null
    return versions.value[0] ?? null
  })

  const annotationReportHint = computed(() => {
    const sel = activeAnnotationVersion.value
    const rec = reportAnnotationRecommend.value
    if (!sel) return ''
    const recIds = rec?.recommended_annotation_version_ids ?? []
    if (recIds.includes(sel.id)) {
      const tier =
        sel.source === 'imported' || sel.source === 'ai_corrected'
          ? '修订级（推荐用于报告）'
          : sel.source === 'manual'
            ? '人工（可用于报告）'
            : 'AI（存在修订版时建议换用修订版）'
      return `当前版本 v${sel.version_number} · ${sel.source} · ${tier}`
    }
    if (recIds.length) {
      return `当前版本 v${sel.version_number} 非自动优选；推荐：#${recIds.join(', ')}`
    }
    return `当前版本 v${sel.version_number} · ${sel.source}`
  })

  const reportGenerateHint = computed(() => {
    const sel = activeAnnotationVersion.value
    if (sel) {
      return `生成时将使用当前选中版本 #${sel.id}（${sel.source} · v${sel.version_number}）`
    }
    const rec = reportAnnotationRecommend.value
    if (rec?.recommended_annotation_version_ids?.length) {
      const src = rec.primary_annotation_source || rec.annotation_sources?.join(', ') || '—'
      return `未选中版本 · 将按优先级自动选用：#${rec.recommended_annotation_version_ids.join(', ')}（${src}）`
    }
    return '无标注时将生成基础草稿（可含 AI metrics）'
  })

  const currentStudy = computed(() =>
    studies.value.find((s) => s.study_instance_uid === studyUID.value),
  )

  const activeSpecialty = computed(() => {
    const st = currentStudy.value
    return resolveSpecialtyModule({
      modalities: st?.modalities ?? null,
      primaryModality: st?.primary_modality ?? null,
      selectedModelType: selectedModelType.value,
    })
  })

  const specialtyPanelTabs = computed(() => {
    const m = activeSpecialty.value
    const labels: Record<WorkbenchPanelId, string> = {
      ai: 'AI 分割',
      annotation: '标注',
      report: '报告',
    }
    return m.panels.map((id) => ({ id, label: labels[id] }))
  })

  const ohifDraft = useOhifAnnotationDraft()

  const viewerOverlay = computed((): MedimgViewerOverlayV1 | null => {
    if (!studyUID.value) return null
    const ver = activeAnnotationVersion.value
    if (!ver?.payload) return null
    const ov = overlayFromAnnotationPayload(ver.payload, {
      studyUID: studyUID.value,
      seriesUID: seriesUID.value,
      annotationVersionId: ver.id,
      taskId: aiTaskId.value ?? undefined,
      highlight: highlightAiOverlay.value,
    })
    if (ov && ver.metrics && typeof ver.metrics.source === 'string') {
      ov.source = ver.metrics.source
    }
    return ov
  })

  const us2dOverlayPayload = computed(() => {
    const ver = activeAnnotationVersion.value
    if (!ver?.payload || !isUs2dPayload(ver.payload)) return null
    return parseUs2dOverlay(ver.payload)
  })

  const us2dOverlayMetrics = computed(() => {
    const m = activeAnnotationVersion.value?.metrics
    return m && typeof m === 'object' ? (m as Record<string, unknown>) : null
  })

  const selectedSeriesItem = computed(() =>
    seriesList.value.find((s) => s.series_instance_uid === seriesUID.value),
  )

  const isUsNativeViewer = computed(() => {
    const st = currentStudy.value
    const ser = selectedSeriesItem.value
    if (ser?.source_type === 'us_native_image') return true
    if (st?.primary_modality === 'US' && ser?.modality === 'US' && ser?.image_url) return true
    return false
  })

  const viewerMode = computed((): 'ohif' | 'us_native' =>
    isUsNativeViewer.value ? 'us_native' : 'ohif',
  )

  const usNativeImageUrl = computed(() => {
    if (!isUsNativeViewer.value) return ''
    return selectedSeriesItem.value?.image_url || ''
  })

  function syncContextFromWorkbench() {
    clinicalCtx.syncFromRoute(studyUID.value, seriesUID.value)
    clinicalCtx.setViewerState(viewerUrl.value, viewerLoading.value)
    const set = annotationSets.value.find((s) => s.id === selectedSetId.value) ?? null
    clinicalCtx.setActiveAnnotationSet(set)
    clinicalCtx.setActiveAnnotationVersion(activeAnnotationVersion.value)
    clinicalCtx.setActiveReport(activeReport.value)
  }

  async function loadStudies() {
    listLoading.value = true
    try {
      studies.value = await fetchStudies()
    } finally {
      listLoading.value = false
    }
  }

  async function loadSeries() {
    if (!studyUID.value) {
      seriesList.value = []
      return
    }
    seriesLoading.value = true
    try {
      seriesList.value = await fetchStudySeries(studyUID.value)
      if (
        seriesUID.value &&
        !seriesList.value.some((s) => s.series_instance_uid === seriesUID.value)
      ) {
        clinicalCtx.setSeriesUID(null)
      }
      if (!seriesUID.value && seriesList.value.length) {
        const best = pickBestDefaultSeries(seriesList.value)
        if (best) clinicalCtx.setSeriesUID(best.series_instance_uid)
      }
    } catch {
      seriesList.value = []
    } finally {
      seriesLoading.value = false
    }
  }

  async function syncOrthancAndRefresh() {
    syncLoading.value = true
    clinicalMsg.value = ''
    try {
      await syncOrthancToDb()
      await loadStudies()
      if (studyUID.value) await loadSeries()
      clinicalMsg.value = 'Orthanc 已同步到工作列表'
    } catch (e) {
      clinicalMsg.value = `同步失败：${e instanceof Error ? e.message : String(e)}`
    } finally {
      syncLoading.value = false
    }
  }

  function selectSeries(uid: string | null) {
    clinicalCtx.setSeriesUID(uid)
  }

  function selectStudy(uid: string) {
    clinicalCtx.setSeriesUID(null)
    router.replace({ path: '/clinical/workbench', query: { studyUID: uid } })
  }

  async function loadViewer() {
    if (!studyUID.value || isUsNativeViewer.value) {
      viewerUrl.value = ''
      viewerLoading.value = false
      clinicalCtx.setViewerState('', false)
      syncContextFromWorkbench()
      return
    }
    viewerLoading.value = true
    clinicalCtx.setViewerState(viewerUrl.value, true)
    try {
      const res = await launchViewer(studyUID.value)
      const base = res.viewer_url
      viewerUrl.value = `${base}${base.includes('?') ? '&' : '?'}_r=${viewerReloadNonce.value}`
    } catch {
      viewerUrl.value = ''
    } finally {
      viewerLoading.value = false
      clinicalCtx.setViewerState(viewerUrl.value, false)
      syncContextFromWorkbench()
    }
  }

  /** Reload OHIF after DICOM SEG upload so QIDO picks up new SEG series */
  async function reloadViewer() {
    viewerReloadNonce.value += 1
    await loadViewer()
  }

  function applyActiveBundleToEditor(bundle: Awaited<ReturnType<typeof fetchActiveAnnotationBundle>>) {
    bundleSummary.value = `${bundle.sets.length} 个标注集已加载（active-bundle）`
    const first = bundle.sets[0]?.version
    if (first?.payload) {
      annotationJson.value = JSON.stringify(first.payload, null, 2)
    }
    if (bundle.sets[0]?.annotation_set_id) {
      selectedSetId.value = bundle.sets[0].annotation_set_id
    }
    if (first) clinicalCtx.setActiveAnnotationVersion(first as AnnotationVersion)
  }

  async function loadAnnotations() {
    if (!studyUID.value) return
    const series = seriesUID.value || undefined
    const bundle = await fetchActiveAnnotationBundle(studyUID.value, series)
    applyActiveBundleToEditor(bundle)
    annotationSets.value = await listAnnotationSets(studyUID.value, series)
    if (!selectedSetId.value && annotationSets.value.length) {
      selectedSetId.value = annotationSets.value[0].id
    }
    if (selectedSetId.value) {
      versions.value = await listAnnotationVersions(selectedSetId.value)
    } else {
      versions.value = []
    }
    if (highlightAiOverlay.value) {
      const aiSet = annotationSets.value.find((s) => s.name?.includes('AI') || s.name?.includes('分割'))
      if (aiSet) {
        selectedSetId.value = aiSet.id
        versions.value = await listAnnotationVersions(aiSet.id)
      }
    }
    syncContextFromWorkbench()
    emitClinicalBus({ type: 'clinical.ANNOTATIONS_RELOADED', studyUID: studyUID.value })
    await refreshExternalSessionContext()
  }

  async function refreshExternalSessionContext() {
    if (!studyUID.value) {
      externalSessionSummary.value = null
      return
    }
    try {
      externalSessionSummary.value = await fetchLatestExternalSession(
        studyUID.value,
        seriesUID.value || undefined,
      )
    } catch {
      externalSessionSummary.value = null
    }
  }

  async function createAnnotationSetIfNeeded() {
    if (!studyUID.value) return
    annotationMsg.value = ''
    const created = await createAnnotationSet({
      study_instance_uid: studyUID.value,
      series_instance_uid: seriesUID.value || undefined,
      name: '手动标注',
    })
    selectedSetId.value = created.id
    annotationMsg.value = `已创建标注集 #${created.id}`
    await loadAnnotations()
  }

  function selectAnnotationVersion(v: AnnotationVersion) {
    annotationJson.value = JSON.stringify(v.payload, null, 2)
    clinicalCtx.setActiveAnnotationVersion(v)
    annotationMsg.value = `已切换至版本 v${v.version_number}（${v.source}）`
    syncContextFromWorkbench()
  }

  async function launchLabelStudio() {
    if (!studyUID.value) {
      annotationMsg.value = '请先选择检查'
      return
    }
    annotationMsg.value = ''
    try {
      const res = await launchExternalAnnotation({
        study_instance_uid: studyUID.value,
        series_instance_uid: seriesUID.value || undefined,
        annotation_set_id: selectedSetId.value ?? undefined,
        annotation_version_id: activeAnnotationVersion.value?.id ?? undefined,
      })
      lastLaunchPrelabel.value = res.prelabel ?? null
      lastLaunchTask.value = res.labelstudio_task ?? null
      await refreshExternalSessionContext()
      if (res.launch_url) {
        window.open(res.launch_url, '_blank', 'noopener,noreferrer')
      }
      const pre = res.prelabel_available
        ? ` · 预标注 ${res.prelabel_kind} v#${res.prelabel_version_id ?? '—'}`
        : ' · 无预标注'
      const task = res.labelstudio_task
      let taskHint = ''
      if (task?.task_payload_prepared) {
        taskHint = task.task_created
          ? ` · LS 任务 #${task.external_task_id ?? '—'}`
          : ' · 已生成任务载荷（降级：未直连 LS API）'
      }
      if (res.launch_url) {
        annotationMsg.value = `外部会话 #${res.session_id}${pre}${taskHint}，已打开 LabelStudio`
      } else if (!res.label_studio_configured) {
        annotationMsg.value = `会话 #${res.session_id}${pre}；请配置 LABEL_STUDIO_URL / VITE_LABELSTUDIO_URL`
      } else {
        annotationMsg.value = `会话 #${res.session_id}${pre}（无跳转 URL）`
      }
    } catch (e) {
      annotationMsg.value = `打开 LabelStudio 失败：${e instanceof Error ? e.message : String(e)}`
    }
  }

  async function ensureSetAndSave() {
    if (!studyUID.value) return
    annotationMsg.value = ''
    let setId = selectedSetId.value
    if (!setId) {
      const created = await createAnnotationSet({
        study_instance_uid: studyUID.value,
        series_instance_uid: seriesUID.value || undefined,
        name: '手动标注',
      })
      setId = created.id
      selectedSetId.value = setId
    }
    let payload: Record<string, unknown>
    try {
      payload = JSON.parse(annotationJson.value)
    } catch {
      annotationMsg.value = 'JSON 格式无效'
      return
    }
    await saveAnnotationVersion(setId, {
      payload,
      source: 'manual',
      status: 'active',
      change_note: '工作台保存',
    })
    annotationMsg.value = '标注已保存为新版本'
    await loadAnnotations()
  }

  async function loadQuantification(taskId?: number | null) {
    if (!studyUID.value) {
      quantResult.value = null
      return
    }
    quantLoading.value = true
    try {
      if (taskId) {
        quantResult.value = await fetchQuantificationByTask(taskId)
      } else {
        quantResult.value = await fetchLatestQuantification(
          studyUID.value,
          seriesUID.value || undefined,
        )
      }
    } catch {
      quantResult.value = null
    } finally {
      quantLoading.value = false
    }
  }

  async function pollAi() {
    if (!aiTaskId.value) return
    try {
      const task = await getSegmentationJob(aiTaskId.value)
      aiStatus.value = task.status || ''
      aiProgress.value = task.progress ?? 0
      aiErrorKind.value = task.error_kind || ''
      aiUserMessage.value = task.user_message || ''
      clinicalCtx.setActiveSegmentationTask(task)
      if (task.status === 'completed' || task.status === 'failed') {
        if (aiPollTimer.value) clearInterval(aiPollTimer.value)
        aiPollTimer.value = null
        const annVerId =
          task.result && typeof task.result.annotation_version_id === 'number'
            ? task.result.annotation_version_id
            : undefined
        if (task.status === 'completed') {
          clinicalMsgLevel.value = 'success'
          clinicalMsg.value = `AI 完成，标注版本 ${String(annVerId ?? '—')}`
          highlightAiOverlay.value = true
          window.setTimeout(() => {
            highlightAiOverlay.value = false
          }, 120_000)
        } else {
          clinicalMsgLevel.value = 'error'
          clinicalMsg.value = task.user_message || `AI 失败：${task.error_message || '未知'}`
          highlightAiOverlay.value = false
        }
        applyDisplayHintsFromTask(task)
        await loadAnnotations()
        if (task.status === 'completed') {
          await loadQuantification(task.id)
          const res = task.result as Record<string, unknown> | null
          const dicomSeg =
            (res?.dicom_seg as { uploaded?: boolean } | undefined)?.uploaded === true ||
            (res?.metrics as { dicom_seg_uploaded?: boolean } | undefined)?.dicom_seg_uploaded === true
          lastDicomSegUploaded.value = Boolean(dicomSeg)
          if (dicomSeg) {
            clinicalMsg.value += ' · DICOM SEG 已入 Orthanc，正在刷新阅片器'
            await reloadViewer()
          }
          emitClinicalBus({
            type: 'clinical.AI_COMPLETED',
            taskId: task.id,
            annotationVersionId: annVerId,
            dicomSegUploaded: Boolean(dicomSeg),
          })
        }
        emitClinicalBus({
          type: 'clinical.REPORT_CONTEXT_UPDATED',
          reportId: activeReportId.value,
        })
      }
    } catch (e) {
      clinicalMsgLevel.value = 'error'
      clinicalMsg.value = e instanceof Error ? e.message : '轮询 AI 任务失败'
    }
  }

  async function loadSegmentationAlgorithms() {
    try {
      const res = await listSegmentationAlgorithms()
      segmentationAlgorithms.value = res.algorithms.filter((a) => a.enabled)
      if (
        segmentationAlgorithms.value.length &&
        !segmentationAlgorithms.value.some((a) => a.model_type === selectedModelType.value)
      ) {
        selectedModelType.value = segmentationAlgorithms.value[0].model_type
      }
    } catch {
      segmentationAlgorithms.value = []
    }
  }

  async function refreshReportRegenerationHint() {
    if (!activeReport.value?.id) {
      reportRegenerationHint.value = null
      return
    }
    try {
      reportRegenerationHint.value = await fetchReportRegenerationHint(
        activeReport.value.id,
        seriesUID.value || undefined,
      )
    } catch {
      reportRegenerationHint.value = null
    }
  }

  async function runAiSegmentation() {
    if (!studyUID.value) return
    clinicalMsg.value = ''
    clinicalMsgLevel.value = 'info'
    aiErrorKind.value = ''
    aiUserMessage.value = ''
    try {
      const task = await startSegmentation({
        study_instance_uid: studyUID.value,
        series_instance_uid: seriesUID.value || undefined,
        model_type: selectedModelType.value || 'default_organ',
      })
      aiTaskId.value = task.id
      aiStatus.value = task.status || 'pending'
      aiProgress.value = task.progress ?? 0
      clinicalCtx.setActiveSegmentationTask(task)
      if (aiPollTimer.value) clearInterval(aiPollTimer.value)
      aiPollTimer.value = setInterval(pollAi, 1500)
    } catch (e) {
      clinicalMsgLevel.value = 'error'
      clinicalMsg.value = e instanceof Error ? e.message : '发起 AI 分割失败'
    }
  }

  async function pickReport(r: ReportDocument) {
    activeReport.value = r
    activeReportId.value = r.id
    reportHtmlEdit.value = r.content_html || ''
    clinicalCtx.setActiveReport(r)
    emitClinicalBus({ type: 'clinical.REPORT_CONTEXT_UPDATED', reportId: r.id })
    await refreshReportRegenerationHint()
  }

  async function refreshReportRecommendation() {
    if (!studyUID.value) {
      reportAnnotationRecommend.value = null
      return
    }
    try {
      reportAnnotationRecommend.value = await fetchReportAnnotationRecommendation(
        studyUID.value,
        seriesUID.value || undefined,
      )
    } catch {
      reportAnnotationRecommend.value = null
    }
  }

  async function loadReports() {
    if (!studyUID.value) return
    await refreshReportRecommendation()
    reports.value = await listReports(studyUID.value)
    if (reports.value.length && !activeReport.value) {
      await pickReport(reports.value[0])
    } else {
      syncContextFromWorkbench()
      await refreshReportRegenerationHint()
    }
  }

  async function doGenerateReport() {
    if (!studyUID.value) return
    const sel = activeAnnotationVersion.value
    const doc = await generateReport(studyUID.value, {
      annotationVersionIds: sel ? [sel.id] : undefined,
      seriesInstanceUid: seriesUID.value || undefined,
    })
    activeReport.value = doc
    activeReportId.value = doc.id
    reportHtmlEdit.value = doc.content_html || ''
    await loadReports()
    const src = doc.primary_annotation_source || doc.annotation_sources?.join(', ') || '—'
    const rev = doc.is_revision_based ? ' · 基于修订标注' : ''
    clinicalMsg.value = `报告初稿已生成（报告 v${doc.version_number ?? 1} · 标注 ${src}${rev}）`
    emitClinicalBus({ type: 'clinical.REPORT_CONTEXT_UPDATED', reportId: doc.id })
  }

  async function saveReportDraft() {
    if (!activeReport.value) return
    const updated = await updateReport(activeReport.value.id, { content_html: reportHtmlEdit.value })
    activeReport.value = updated
    clinicalCtx.setActiveReport(updated)
    clinicalMsg.value = '报告草稿已保存'
    await loadReports()
  }

  async function submitReview(action: 'submit' | 'approve' | 'archive') {
    if (!activeReport.value) return
    activeReport.value = await reviewReport(activeReport.value.id, action)
    clinicalCtx.setActiveReport(activeReport.value)
    clinicalMsg.value = `报告状态：${activeReport.value.status}`
    await loadReports()
  }

  async function doQueuePatientSync() {
    if (!activeReport.value) return
    const res = await queuePatientSync(activeReport.value.id)
    clinicalMsg.value = `患者同步已排队 #${res.sync_log_id}`
    await loadReports()
  }

  async function reloadClinical() {
    if (!studyUID.value) return
    clinicalCtx.syncFromRoute(studyUID.value, seriesUID.value)
    emitClinicalBus({ type: 'clinical.STUDY_CHANGED', studyUID: studyUID.value })
    await loadSeries()
    await Promise.all([loadViewer(), loadAnnotations(), loadReports(), loadQuantification()])
  }

  watch(studyUID, (uid, prev) => {
    if (!uid || uid === prev) return
    if (prev === undefined) return
    void reloadClinical()
  })

  watch(seriesUID, (s, prev) => {
    if (s === prev || !studyUID.value) return
    emitClinicalBus({ type: 'clinical.SERIES_CHANGED', seriesUID: s })
    if (isUsNativeViewer.value) {
      viewerUrl.value = ''
      clinicalCtx.setViewerState('', false)
    } else {
      void loadViewer()
    }
    void loadAnnotations()
    void loadQuantification()
  })

  watch(selectedSetId, async (id) => {
    if (id) versions.value = await listAnnotationVersions(id)
    syncContextFromWorkbench()
  })

  watch(activeReportId, (id) => {
    const r = reports.value.find((x) => x.id === id)
    if (r) void pickReport(r)
  })

  watch([viewerUrl, activeAnnotationVersion], () => syncContextFromWorkbench())

  let detachOhif: (() => void) | null = null

  onMounted(async () => {
    detachOhif = onOhifMessage((ev) => {
      if (ev.type === 'medimg.ohif.v1.ANNOTATION_DRAFT') {
        ohifDraft.ingestInbound(ev)
        return
      }
      if (ev.type === 'medimg.ohif.v1.SERIES_CHANGED' && ev.studyUID === studyUID.value) {
        clinicalCtx.setSeriesUID(ev.seriesUID)
      }
    })

    await loadSegmentationAlgorithms()
    await loadStudies()
    if (!studyUID.value && studies.value.length) {
      selectStudy(studies.value[0].study_instance_uid)
    } else if (studyUID.value) {
      await reloadClinical()
    }
  })

  onUnmounted(() => {
    detachOhif?.()
    if (aiPollTimer.value) clearInterval(aiPollTimer.value)
  })

  return {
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
    reportAnnotationRecommend,
    reportGenerateHint,
    reportRegenerationHint,
    annotationReportHint,
    segmentationAlgorithms,
    selectedModelType,
    activeSpecialty,
    specialtyPanelTabs,
    specialtyModules: CLINICAL_SPECIALTY_MODULES,
    ohifDraft,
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
    isUsNativeViewer,
    usNativeImageUrl,
    selectedSeriesItem,
    showSegHud,
    lastDicomSegUploaded,
    displayHintsBanner,
    reloadViewer,
    currentStudy,
    activeAnnotationVersion,
    clinicalCtx,
    loadStudies,
    loadSeries,
    syncOrthancAndRefresh,
    selectStudy,
    selectSeries,
    reloadClinical,
    loadAnnotations,
    createAnnotationSetIfNeeded,
    selectAnnotationVersion,
    launchLabelStudio,
    refreshExternalSessionContext,
    ensureSetAndSave,
    runAiSegmentation,
    doGenerateReport,
    saveReportDraft,
    submitReview,
    doQueuePatientSync,
  }
}