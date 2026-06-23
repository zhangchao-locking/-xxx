import http from '@/utils/http'

export type AnnotationSource = 'manual' | 'ai' | 'ai_corrected' | 'imported'

export interface AnnotationSet {
  id: number
  study_instance_uid: string
  series_instance_uid: string | null
  name: string | null
  status: string
  latest_version_number: number | null
}

export interface AnnotationVersion {
  id: number
  annotation_set_id: number
  version_number: number
  source: AnnotationSource | string
  status: string
  payload: Record<string, unknown>
  metrics: Record<string, unknown> | null
  change_note: string | null
}

export interface AnnotationBundle {
  schema: string
  study_instance_uid: string
  series_instance_uid: string | null
  sets: Array<{
    annotation_set_id: number
    name: string | null
    series_instance_uid: string | null
    version: AnnotationVersion
  }>
}

export interface SegmentationTask {
  id: number
  status: string | null
  progress: number | null
  error_message: string | null
  error_kind?: string | null
  user_message?: string | null
  result: Record<string, unknown> | null
}

export interface QuantificationResult {
  id: number
  task_id: number | null
  annotation_version_id: number | null
  study_instance_uid: string
  series_instance_uid: string | null
  model_type: string | null
  profile: string | null
  metrics: Record<string, unknown>
  regions: Array<Record<string, unknown>>
  created_at: string | null
}

export interface PlatformStatus {
  backend: { status: string }
  ready: boolean
  status: string
  checks: Record<string, { status: string; detail?: string; mode?: string; cli_resolved?: string }>
  config: Record<string, unknown>
}

export interface ReportAnnotationRecommend {
  recommended_annotation_version_ids: number[]
  selection_mode: string
  priority_rule: string
  annotation_sources: string[]
  primary_annotation_source: string | null
  is_revision_based: boolean
  annotation_versions: Array<Record<string, unknown>>
}

export interface ReportDocument {
  id: number
  study_instance_uid: string
  status: string
  version_number?: number
  title: string | null
  content_html: string | null
  structured_input: Record<string, unknown> | null
  annotation_version_ids: number[]
  ai_result_ids: number[]
  annotation_sources?: string[]
  primary_annotation_source?: string | null
  is_revision_based?: boolean
  annotation_selection_mode?: string | null
  patient_sync_status: string
}

export async function fetchReportAnnotationRecommendation(studyUID: string, seriesUID?: string) {
  const { data } = await http.get<ReportAnnotationRecommend>(
    '/api/clinical/reports/annotation-recommendation',
    { params: { studyUID, seriesUID: seriesUID || undefined } },
  )
  return data
}

export async function fetchActiveAnnotationBundle(studyUID: string, seriesUID?: string) {
  const { data } = await http.get<AnnotationBundle>('/api/clinical/annotations/active-bundle', {
    params: { studyUID, seriesUID },
  })
  return data
}

export async function listAnnotationSets(studyUID: string, seriesUID?: string) {
  const { data } = await http.get<AnnotationSet[]>('/api/clinical/annotation-sets', {
    params: { studyUID, seriesUID },
  })
  return data
}

export async function createAnnotationSet(body: {
  study_instance_uid: string
  series_instance_uid?: string
  name?: string
}) {
  const { data } = await http.post<AnnotationSet>('/api/clinical/annotation-sets', body)
  return data
}

export async function listAnnotationVersions(setId: number) {
  const { data } = await http.get<AnnotationVersion[]>(
    `/api/clinical/annotation-sets/${setId}/versions`,
  )
  return data
}

export async function saveAnnotationVersion(
  setId: number,
  body: {
    payload: Record<string, unknown>
    source?: AnnotationSource
    status?: string
    metrics?: Record<string, unknown>
    change_note?: string
  },
) {
  const { data } = await http.post<AnnotationVersion>(
    `/api/clinical/annotation-sets/${setId}/versions`,
    body,
  )
  return data
}

export async function startSegmentation(body: {
  study_instance_uid: string
  series_instance_uid?: string
  model_type?: string
}) {
  const { data } = await http.post<SegmentationTask>('/api/clinical/segmentation/jobs', body)
  return data
}

export async function fetchPlatformStatus() {
  const { data } = await http.get<PlatformStatus>('/api/platform/status')
  return data
}

export interface SegmentationAlgorithm {
  model_type: string
  modality: string
  engine: string
  adapter: string
  enabled: boolean
  description: string
}

export interface ReportRegenerationHint {
  should_regenerate: boolean
  reason: string
  message: string | null
  recommended_annotation_version_ids: number[]
  used_annotation_version_ids: number[]
}

export async function listSegmentationAlgorithms() {
  const { data } = await http.get<{ source: string; algorithms: SegmentationAlgorithm[] }>(
    '/api/clinical/segmentation/algorithms',
  )
  return data
}

export async function fetchReportRegenerationHint(reportId: number, seriesUID?: string) {
  const { data } = await http.get<ReportRegenerationHint>(
    `/api/clinical/reports/${reportId}/regeneration-hint`,
    { params: { seriesUID: seriesUID || undefined } },
  )
  return data
}

export async function getSegmentationJob(taskId: number) {
  const { data } = await http.get<SegmentationTask>(`/api/clinical/segmentation/jobs/${taskId}`)
  return data
}

export async function fetchLatestQuantification(studyUID: string, seriesUID?: string) {
  const { data } = await http.get<QuantificationResult>('/api/clinical/quantification/latest', {
    params: { studyUID, seriesUID: seriesUID || undefined },
  })
  return data
}

export async function fetchQuantificationByTask(taskId: number) {
  const { data } = await http.get<QuantificationResult>(
    `/api/clinical/quantification/by-task/${taskId}`,
  )
  return data
}

export async function listReports(studyUID: string) {
  const { data } = await http.get<ReportDocument[]>('/api/clinical/reports', {
    params: { studyUID },
  })
  return data
}

export async function generateReport(
  studyUID: string,
  options?: {
    annotationVersionIds?: number[]
    seriesInstanceUid?: string
  },
) {
  const body: Record<string, unknown> = {
    study_instance_uid: studyUID,
  }
  if (options?.annotationVersionIds?.length) {
    body.annotation_version_ids = options.annotationVersionIds
  }
  if (options?.seriesInstanceUid) {
    body.extra_context = { series_instance_uid: options.seriesInstanceUid }
  }
  const { data } = await http.post<ReportDocument>('/api/clinical/reports/generate', body)
  return data
}

export async function updateReport(
  reportId: number,
  body: { content_html?: string; title?: string; status?: string },
) {
  const { data } = await http.patch<ReportDocument>(`/api/clinical/reports/${reportId}`, body)
  return data
}

export async function reviewReport(
  reportId: number,
  action: 'submit' | 'approve' | 'reject' | 'archive',
) {
  const { data } = await http.post<ReportDocument>(`/api/clinical/reports/${reportId}/review`, {
    action,
  })
  return data
}

export async function queuePatientSync(reportId: number) {
  const { data } = await http.post<{ report_id: number; sync_log_id: number; status: string }>(
    `/api/clinical/reports/${reportId}/patient-sync/queue`,
    {},
  )
  return data
}

export function reportPdfUrl(reportId: number) {
  return `/api/clinical/reports/${reportId}/pdf`
}

export async function downloadClinicalReportPdf(reportId: number, filename?: string) {
  const { downloadBlob } = await import('@/utils/http')
  await downloadBlob(reportPdfUrl(reportId), filename || `report-${reportId}.pdf`, 'clinical')
}