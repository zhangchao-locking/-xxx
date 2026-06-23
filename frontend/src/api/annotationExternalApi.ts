import http from '@/utils/http'

export interface AnnotationExternalLaunchRequest {
  study_instance_uid: string
  series_instance_uid?: string | null
  annotation_set_id?: number | null
  annotation_version_id?: number | null
  source_page?: string
}

export interface PrelabelSummary {
  available: boolean
  version_id: number | null
  source: string | null
  kind: 'ai' | 'manual' | 'none'
  version_number: number | null
  summary: Record<string, unknown> | null
  payload: Record<string, unknown> | null
}

export interface LabelStudioTaskInfo {
  task_payload_prepared: boolean
  task_created: boolean
  launch_mode: 'api' | 'degraded'
  external_task_id: string | null
  external_project_id: string | null
  task_error: string | null
}

export interface AnnotationExternalLaunchResponse {
  session_id: number
  status: string
  launch_url: string | null
  label_studio_configured: boolean
  has_prelabel: boolean
  prelabel_available: boolean
  prelabel_version_id: number | null
  prelabel_source: string | null
  prelabel_kind: 'ai' | 'manual' | 'none'
  prelabel_summary: Record<string, unknown> | null
  prelabel_payload: Record<string, unknown> | null
  prelabel: PrelabelSummary | null
  labelstudio_task: LabelStudioTaskInfo | null
  external_system: string
}

export interface AnnotationExternalImportRequest {
  session_id: number
  payload: Record<string, unknown>
  annotation_set_id?: number | null
  source?: 'manual' | 'ai' | 'ai_corrected' | 'imported'
  change_note?: string | null
  external_task_id?: string | null
  external_project_id?: string | null
}

export interface AnnotationExternalImportResponse {
  session_id: number
  status: string
  annotation_set_id: number
  annotation_version_id: number
  version_number: number
  source: string
}

export interface AnnotationExternalSessionSummary {
  session_id: number
  status: string
  prelabel_version_id: number | null
  imported_version_id: number | null
  prelabel_available: boolean
  prelabel_kind: 'ai' | 'manual' | 'none'
  task_payload_prepared: boolean
  task_created: boolean
  launch_mode: 'api' | 'degraded'
  external_task_id: string | null
  external_project_id: string | null
  webhook_received_count: number
  last_webhook_at: string | null
  error_message: string | null
  created_at: string | null
  updated_at: string | null
}

export async function launchExternalAnnotation(
  body: AnnotationExternalLaunchRequest,
): Promise<AnnotationExternalLaunchResponse> {
  const { data } = await http.post<AnnotationExternalLaunchResponse>(
    '/api/clinical/annotation-external/launch',
    {
      study_instance_uid: body.study_instance_uid,
      series_instance_uid: body.series_instance_uid ?? undefined,
      annotation_set_id: body.annotation_set_id ?? undefined,
      annotation_version_id: body.annotation_version_id ?? undefined,
      source_page: body.source_page ?? 'clinical_workbench',
    },
  )
  return data
}

export async function importExternalAnnotation(
  body: AnnotationExternalImportRequest,
): Promise<AnnotationExternalImportResponse> {
  const { data } = await http.post<AnnotationExternalImportResponse>(
    '/api/clinical/annotation-external/import',
    body,
  )
  return data
}

export async function fetchLatestExternalSession(
  studyUID: string,
  seriesUID?: string | null,
): Promise<AnnotationExternalSessionSummary | null> {
  const { data } = await http.get<AnnotationExternalSessionSummary | null>(
    '/api/clinical/annotation-external/latest-session',
    { params: { studyUID, seriesUID: seriesUID || undefined } },
  )
  return data
}