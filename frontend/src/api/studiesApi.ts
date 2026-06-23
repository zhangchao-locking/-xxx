import http from '@/utils/http'

export interface StudyWorklistItem {
  id: number
  study_instance_uid: string
  patient_db_id: number
  patient_id: string
  patient_name: string | null
  sex: string | null
  birth_date: string | null
  accession_number: string | null
  study_date: string | null
  study_description: string | null
  modalities: string | null
  exam_time?: string | null
  patient_sex_display?: string | null
  age_display?: string | null
  primary_modality?: string | null
  series_count?: number
  ai_status?: string
  report_status?: string
  archive_status?: string
  has_seg?: boolean
  has_annotation?: boolean
  latest_model_type?: string | null
  check_status?: string
}

export interface SeriesItem {
  id: number
  series_instance_uid: string
  series_description: string | null
  modality: string | null
  instance_count: number
  source_type?: string | null
  image_url?: string | null
  image_width?: number | null
  image_height?: number | null
}

export async function fetchStudies(): Promise<StudyWorklistItem[]> {
  const { data } = await http.get<StudyWorklistItem[]>('/api/studies')
  return data
}

export async function fetchStudySeries(studyUid: string): Promise<SeriesItem[]> {
  const { data } = await http.get<SeriesItem[]>(
    `/api/studies/${encodeURIComponent(studyUid)}/series`,
  )
  return data
}

export async function syncOrthancToDb(): Promise<unknown> {
  const { data } = await http.post('/api/orthanc/sync')
  return data
}

export interface PatientUpdateRequest {
  patient_id?: string
  patient_name?: string | null
  sex?: string | null
  birth_date?: string | null
}

export async function getPatient(patientDbId: number): Promise<{
  id: number
  patient_id: string
  patient_name: string | null
  sex: string | null
  birth_date: string | null
}> {
  const { data } = await http.get(`/api/studies/patients/${patientDbId}`)
  return data
}

export async function updatePatient(patientDbId: number, request: PatientUpdateRequest): Promise<unknown> {
  const { data } = await http.put(`/api/studies/patients/${patientDbId}`, request)
  return data
}

export async function deletePatient(patientDbId: number): Promise<{
  message: string
  deleted_studies_count: number
}> {
  const { data } = await http.delete(`/api/studies/patients/${patientDbId}`)
  return data
}

export async function getPatientStudies(patientDbId: number): Promise<Array<{
  id: number
  study_instance_uid: string
  study_date: string | null
  study_description: string | null
  modalities: string | null
}>> {
  const { data } = await http.get(`/api/studies/patients/${patientDbId}/studies`)
  return data
}

export function getSeriesPreviewUrl(seriesDbId: number): string {
  return `/api/studies/series/${seriesDbId}/preview`
}