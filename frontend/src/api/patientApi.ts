import http, { downloadBlob } from '@/utils/http'

export interface PatientMe {
  patient_id: string
  patient_name: string | null
}

export interface PatientExam {
  study_instance_uid: string
  study_date: string | null
  study_description: string | null
  modalities: string | null
  accession_number: string | null
  report_status: string | null
  report_id: number | null
  has_synced_report: boolean
  patient_sync_status: string | null
}

export interface PatientExamDetail extends PatientExam {
  patient_id: string
  patient_name: string | null
  viewer_url: string
}

export interface PatientReport {
  report_id: number
  study_instance_uid: string
  title: string | null
  status: string
  content_html: string | null
  pdf_uri: string | null
  structured_input?: Record<string, unknown> | null
  content?: Record<string, unknown> | null
}

export async function fetchPatientMe() {
  const { data } = await http.get<PatientMe>('/api/patient/me')
  return data
}

export async function fetchPatientExams() {
  const { data } = await http.get<PatientExam[]>('/api/patient/exams')
  return data
}

export async function fetchPatientExamDetail(studyUID: string) {
  const { data } = await http.get<PatientExamDetail>(
    `/api/patient/exams/${encodeURIComponent(studyUID)}`,
  )
  return data
}

export async function fetchPatientReports() {
  const { data } = await http.get<PatientReport[]>('/api/patient/reports')
  return data
}

export async function fetchPatientReport(reportId: number) {
  const { data } = await http.get<PatientReport>(`/api/patient/reports/${reportId}`)
  return data
}

export function patientReportPdfUrl(reportId: number) {
  return `/api/patient/reports/${reportId}/pdf`
}

export async function downloadPatientReportPdf(reportId: number, filename = 'report.pdf') {
  await downloadBlob(patientReportPdfUrl(reportId), filename, 'patient')
}