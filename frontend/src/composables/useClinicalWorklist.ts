import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  fetchActiveAnnotationBundle,
  listReports,
  startSegmentation,
  type AnnotationBundle,
  type ReportDocument,
} from '@/api/clinicalApi'
import {
  fetchStudies,
  fetchStudySeries,
  syncOrthancToDb,
  type SeriesItem,
  type StudyWorklistItem,
} from '@/api/studiesApi'
import http from '@/utils/http'

export const CT_SAMPLE_STUDY_UID =
  '1.2.840.113619.186.808616724094.20260406135426958.249'
export const MRI_SAMPLE_STUDY_UID =
  '1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081'
export const US_NATIVE_SAMPLE_STUDY_UID =
  '1.2.826.0.1.3680043.8.US.NATIVE.20260406100001'

export type ModalityFilter = 'all' | 'CT' | 'MR' | 'US'
export type QuickTab = 'all' | 'CT' | 'MR' | 'US' | 'pending' | 'ai_done' | 'has_report'

export interface WorklistRow extends StudyWorklistItem {
  primaryModality: string
  seriesCountHint: number | null
  isCtSample: boolean
  isMriSample: boolean
  isUsNativeSample: boolean
}

function pickDefaultSeries(list: SeriesItem[]): SeriesItem | undefined {
  if (!list.length) return undefined
  const us = list.find((s) => s.modality === 'US' && s.source_type === 'us_native_image')
  if (us) return us
  const flair = list.find(
    (s) => s.modality === 'MR' && /flair/i.test(String(s.series_description || '')),
  )
  if (flair) return flair
  const mr = list
    .filter((s) => s.modality === 'MR')
    .sort((a, b) => b.instance_count - a.instance_count)[0]
  if (mr && mr.instance_count >= 10) return mr
  const ct = list
    .filter((s) => s.modality === 'CT')
    .sort((a, b) => b.instance_count - a.instance_count)[0]
  return ct || list[0]
}

export function useClinicalWorklist() {
  const router = useRouter()
  const loading = ref(false)
  const syncLoading = ref(false)
  const error = ref('')
  const hint = ref('')
  const studies = ref<StudyWorklistItem[]>([])
  const selectedUid = ref<string | null>(null)
  const search = ref('')
  const quickTab = ref<QuickTab>('all')
  const modalityFilter = ref<ModalityFilter>('all')

  const seriesList = ref<SeriesItem[]>([])
  const seriesLoading = ref(false)
  const selectedSeriesUid = ref<string | null>(null)
  const detailTab = ref<'series' | 'ai' | 'report'>('series')

  const bundle = ref<AnnotationBundle | null>(null)
  const reports = ref<ReportDocument[]>([])
  const detailLoading = ref(false)

  const sysBackend = ref<'—' | 'OK' | 'ERR'>('—')
  const sysInference = ref<string>('—')
  const sysOrthanc = ref<'—' | 'Online' | 'ERR'>('—')
  const clock = ref('')
  let clockTimer: ReturnType<typeof setInterval> | null = null

  const rows = computed((): WorklistRow[] =>
    studies.value.map((s) => ({
      ...s,
      primaryModality: s.primary_modality && s.primary_modality !== '—' ? s.primary_modality : '—',
      seriesCountHint: s.series_count ?? null,
      isCtSample: s.study_instance_uid === CT_SAMPLE_STUDY_UID,
      isMriSample: s.study_instance_uid === MRI_SAMPLE_STUDY_UID,
      isUsNativeSample: s.study_instance_uid === US_NATIVE_SAMPLE_STUDY_UID,
    })),
  )

  const filteredRows = computed(() => {
    let list = rows.value
    const q = search.value.trim().toLowerCase()
    if (q) {
      list = list.filter(
        (s) =>
          (s.patient_name || '').toLowerCase().includes(q) ||
          (s.patient_id || '').toLowerCase().includes(q) ||
          s.study_instance_uid.toLowerCase().includes(q) ||
          (s.study_description || '').toLowerCase().includes(q) ||
          (s.accession_number || '').toLowerCase().includes(q),
      )
    }
    if (modalityFilter.value === 'CT') list = list.filter((s) => s.primaryModality === 'CT')
    if (modalityFilter.value === 'MR') list = list.filter((s) => s.primaryModality === 'MR')
    if (modalityFilter.value === 'US') list = list.filter((s) => s.primaryModality === 'US')

    if (quickTab.value === 'CT') list = list.filter((s) => s.primaryModality === 'CT')
    if (quickTab.value === 'MR') list = list.filter((s) => s.primaryModality === 'MR')
    if (quickTab.value === 'US') list = list.filter((s) => s.primaryModality === 'US')
    if (quickTab.value === 'ai_done') {
      list = list.filter(
        (s) =>
          (s.ai_status && !['未发起', '排队中'].includes(s.ai_status)) ||
          s.has_annotation ||
          s.has_seg,
      )
    }
    if (quickTab.value === 'pending') {
      list = list.filter((s) => s.ai_status === '未发起' && !s.has_annotation)
    }
    if (quickTab.value === 'has_report') {
      list = list.filter((s) => s.report_status && s.report_status !== '无报告')
    }
    return list
  })

  const selectedStudy = computed(() =>
    filteredRows.value.find((s) => s.study_instance_uid === selectedUid.value) ?? null,
  )

  const selectedSeries = computed(() =>
    seriesList.value.find((s) => s.series_instance_uid === selectedSeriesUid.value) ?? null,
  )

  const aiMetrics = computed(() => {
    const v = bundle.value?.sets?.[0]?.version?.metrics
    return v && typeof v === 'object' ? (v as Record<string, unknown>) : null
  })

  const aiSummary = computed(() => {
    const m = aiMetrics.value
    if (!m) return null
    return {
      source: String(m.source ?? '—'),
      modelType: String(m.model_type ?? '—'),
      modality: String(m.modality ?? selectedStudy.value?.primaryModality ?? '—'),
      segmentCount: m.segment_count as number | undefined,
      dicomSeg: Boolean(m.dicom_seg_uploaded),
      validationPhase: m.validation_phase as string | undefined,
    }
  })

  const reportStatus = computed(() => {
    const fromList = selectedStudy.value?.report_status
    if (fromList) return fromList
    if (!reports.value.length) return '无报告'
    const r = reports.value[0]
    return r.status || '草稿'
  })

  async function loadStudies() {
    loading.value = true
    error.value = ''
    try {
      studies.value = await fetchStudies()
      if (!selectedUid.value && studies.value.length) {
        selectedUid.value = studies.value[0].study_instance_uid
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '加载失败'
    } finally {
      loading.value = false
    }
  }

  async function syncOrthanc() {
    syncLoading.value = true
    hint.value = ''
    try {
      await syncOrthancToDb()
      await loadStudies()
      hint.value = 'Orthanc 已同步'
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '同步失败'
    } finally {
      syncLoading.value = false
    }
  }

  async function loadDetailForStudy(studyUID: string) {
    detailLoading.value = true
    bundle.value = null
    reports.value = []
    seriesList.value = []
    selectedSeriesUid.value = null
    try {
      seriesLoading.value = true
      seriesList.value = await fetchStudySeries(studyUID)
      const best = pickDefaultSeries(seriesList.value)
      if (best) selectedSeriesUid.value = best.series_instance_uid
      seriesLoading.value = false

      const series = selectedSeriesUid.value || undefined
      try {
        bundle.value = await fetchActiveAnnotationBundle(studyUID, series)
      } catch {
        bundle.value = null
      }
      try {
        reports.value = await listReports(studyUID)
      } catch {
        reports.value = []
      }
    } finally {
      detailLoading.value = false
      seriesLoading.value = false
    }
  }

  watch(selectedUid, (uid) => {
    if (uid) void loadDetailForStudy(uid)
  })

  watch(selectedSeriesUid, async (suid) => {
    const uid = selectedUid.value
    if (!uid || !suid) return
    try {
      bundle.value = await fetchActiveAnnotationBundle(uid, suid)
    } catch {
      /* keep previous */
    }
  })

  function selectRow(studyUID: string) {
    selectedUid.value = studyUID
  }

  function selectSeries(seriesUID: string) {
    selectedSeriesUid.value = seriesUID
  }

  const totalCount = computed(() => studies.value.length)

  function openWorkbench(studyUID?: string, seriesUID?: string | null) {
    const suid = studyUID || selectedUid.value
    if (!suid) return
    const q: Record<string, string> = { studyUID: suid }
    const ser = seriesUID ?? selectedSeriesUid.value
    if (ser) q.seriesUID = ser
    router.push({ path: '/clinical/workbench', query: q })
  }

  function openViewer() {
    const suid = selectedUid.value
    if (!suid) return
    router.push({ path: '/clinical/viewer', query: { studyUID: suid } })
  }

  async function triggerAi() {
    const study = selectedStudy.value
    if (!study) return
    const modelType =
      study.primaryModality === 'US' || study.isUsNativeSample
        ? 'us_thyroid_tn3k_nnunet'
        : study.primaryModality === 'MR' || study.isMriSample
          ? 'mri_brain_flair_3d'
          : 'total_organ'
    hint.value = '已提交 AI 任务…'
    try {
      const task = await startSegmentation({
        study_instance_uid: study.study_instance_uid,
        series_instance_uid: selectedSeriesUid.value || undefined,
        model_type: modelType,
      })
      hint.value = `AI 任务 #${task.id} 已创建，请在工作台查看进度`
    } catch (e: unknown) {
      hint.value = e instanceof Error ? e.message : '发起失败'
    }
  }

  async function pollSystemStatus() {
    try {
      await http.get('/health')
      sysBackend.value = 'OK'
    } catch {
      sysBackend.value = 'ERR'
    }
    try {
      const st = await http.get<{
        ready: boolean
        checks?: { inference?: { status?: string; mode?: string } }
      }>('/api/platform/status', { timeout: 5000 })
      const inf = st.data?.checks?.inference
      if (inf?.status === 'ok') {
        sysInference.value = inf.mode === 'real' ? 'Real' : String(inf.mode || 'OK')
      } else {
        sysInference.value = '—'
      }
    } catch {
      sysInference.value = '—'
    }
    sysOrthanc.value = 'Online'
  }

  function tickClock() {
    clock.value = new Date().toLocaleString('zh-CN', { hour12: false })
  }

  onMounted(() => {
    void loadStudies()
    void pollSystemStatus()
    tickClock()
    clockTimer = setInterval(tickClock, 1000)
  })

  onUnmounted(() => {
    if (clockTimer) clearInterval(clockTimer)
  })

  return {
    loading,
    syncLoading,
    error,
    hint,
    search,
    quickTab,
    modalityFilter,
    filteredRows,
    selectedUid,
    selectedStudy,
    seriesList,
    seriesLoading,
    selectedSeriesUid,
    selectedSeries,
    detailTab,
    bundle,
    reports,
    detailLoading,
    aiSummary,
    reportStatus,
    sysBackend,
    sysInference,
    sysOrthanc,
    clock,
    loadStudies,
    syncOrthanc,
    totalCount,
    selectRow,
    selectSeries,
    openWorkbench,
    openViewer,
    triggerAi,
    pollSystemStatus,
  }
}