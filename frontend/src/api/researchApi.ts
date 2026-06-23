import http from '@/utils/http'

export interface LiteratureHit {
  title: string
  authors?: string[]
  year?: number | null
  source: string
  abstract?: string | null
  doi?: string | null
  pmid?: string | null
  openalex_id?: string | null
  url?: string | null
  is_open_access?: boolean
  fulltext_available?: boolean
  local_indexed?: boolean
  document_id?: string | null
  snippets?: string[]
}

export interface LiteratureSearchResult {
  schema: string
  query: string
  hits: LiteratureHit[]
  source?: string
  note?: string
  error?: string
}

export interface IndexedDocument {
  document_id: string
  title: string
  authors?: string[]
  year?: number | null
  doi?: string | null
  pmid?: string | null
  file_name: string
  indexed_at: string
  char_count?: number
}

export interface PaperJob {
  schema?: string
  job_id: string
  status: string
  progress?: number
  dataset_id?: number
  error?: string
  runner?: string
  note?: string
}

export interface PaperResult {
  schema?: string
  job_id: string
  status: string
  outline?: string[]
  sections?: Array<{ key: string; title: string; content: string }>
  references?: LiteratureHit[]
  note?: string
  error?: string
}

export async function fetchResearchMe() {
  const { data } = await http.get('/api/research/me')
  return data
}

export async function searchCases(params?: { modality?: string; hasAi?: boolean; hasAnnotation?: boolean }) {
  const { data } = await http.get('/api/research/cases/search', { params })
  return data
}

export async function fetchStudyArtifacts(studyUID: string) {
  const { data } = await http.get(`/api/research/studies/${encodeURIComponent(studyUID)}/artifacts`)
  return data
}

export async function listDatasets() {
  const { data } = await http.get('/api/research/datasets')
  return data
}

export async function createDataset(body: { name: string; description?: string; source?: string }) {
  const { data } = await http.post('/api/research/datasets', body)
  return data
}

export async function getDataset(id: number) {
  const { data } = await http.get(`/api/research/datasets/${id}`)
  return data
}

export async function listDatasetMembers(id: number) {
  const { data } = await http.get(`/api/research/datasets/${id}/members`)
  return data
}

export async function addDatasetMembers(id: number, study_instance_uids: string[]) {
  const { data } = await http.post(`/api/research/datasets/${id}/members`, { study_instance_uids })
  return data
}

export async function listExperiments(datasetId?: number) {
  const { data } = await http.get('/api/research/experiments', {
    params: datasetId ? { datasetId } : {},
  })
  return data
}

export async function createExperiment(body: {
  dataset_id?: number
  experiment_type?: string
  name: string
  input_params?: Record<string, unknown>
}) {
  const { data } = await http.post('/api/research/experiments', body)
  return data
}

export async function getExperiment(id: number) {
  const { data } = await http.get(`/api/research/experiments/${id}`)
  return data
}

/** @deprecated use searchLiterature */
export async function literatureSearch(query_text: string) {
  const { data } = await http.post('/api/research/literature/jobs', { query_text, job_type: 'search' })
  return data
}

export async function searchLiterature(query: string, max_results = 20): Promise<LiteratureSearchResult> {
  const { data } = await http.post('/api/research/literature/search', { query, max_results })
  return data
}

export async function indexLocalPaper(file: File, meta?: { title?: string; doi?: string; pmid?: string }) {
  const form = new FormData()
  form.append('file', file)
  if (meta?.title) form.append('title', meta.title)
  if (meta?.doi) form.append('doi', meta.doi)
  if (meta?.pmid) form.append('pmid', meta.pmid)
  const { data } = await http.post('/api/research/literature/index-local', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function listIndexedDocuments(): Promise<{ documents: IndexedDocument[]; total: number }> {
  const { data } = await http.get('/api/research/literature/documents')
  return data
}

export async function createPaperJob(
  dataset_id: number,
  research_topic?: string,
  runner_type: 'outline' | 'camyla' = 'outline',
): Promise<PaperJob> {
  const { data } = await http.post('/api/research/papers/jobs', {
    dataset_id,
    research_topic,
    runner_type,
  })
  return data
}

export async function getPaperJob(job_id: string): Promise<PaperJob> {
  const { data } = await http.get(`/api/research/papers/jobs/${encodeURIComponent(job_id)}`)
  return data
}

export async function getPaperResult(job_id: string): Promise<PaperResult> {
  const { data } = await http.get(`/api/research/papers/jobs/${encodeURIComponent(job_id)}/result`)
  return data
}

/** @deprecated use createPaperJob */
export async function generatePaperStub(datasetId: number) {
  const { data } = await http.post(`/api/research/papers/generate?datasetId=${datasetId}`, null)
  return data
}

export interface LiteratureQaResult {
  schema: string
  question: string
  answer: string
  sources: Array<{
    title: string
    document_id?: string | null
    pmid?: string | null
    doi?: string | null
    source: string
    snippet?: string | null
  }>
  source_count: number
}

export async function literatureQa(question: string, max_sources = 5): Promise<LiteratureQaResult> {
  const { data } = await http.post('/api/research/literature/qa', { question, max_sources })
  return data
}

export interface CamylaJob {
  schema?: string
  job_id: string
  status: string
  progress?: number
  runner_status?: string
  error?: string
}

export interface CamylaResult {
  schema?: string
  job_id: string
  runner_status?: string
  proposal_summary?: string
  baseline_plan?: string
  experiment_stages?: Array<Record<string, unknown>>
  manuscript_outline?: string[]
  note?: string
  plan?: Record<string, unknown>
  run_summary?: Record<string, unknown>
  paper_draft?: Record<string, unknown>
  references?: Array<Record<string, unknown>>
  related_work_summary?: string
  errors?: Array<Record<string, unknown>>
  logs_tail?: string
}

export interface AutoResearchJob {
  schema?: string
  job_id: string
  status: string
  progress?: number
  dataset_id?: number
  runner_status?: string
  error?: string
  platform_job_id?: string
  exported_sample_count?: number
}

export interface AutoResearchResult extends CamylaResult {
  task_type?: string
  artifacts?: Array<Record<string, unknown>>
}

export async function createAutoResearchJob(body: {
  dataset_id: number
  research_topic?: string
  literature_query?: string
  include_literature?: boolean
  camyla_mode?: string
}): Promise<AutoResearchJob> {
  const { data } = await http.post('/api/research/auto-research/jobs', body)
  return data
}

export async function getCamylaPreflight() {
  const { data } = await http.get('/api/research/camyla/preflight')
  return data
}

export async function getAutoResearchAssets(job_id: string) {
  const { data } = await http.get(`/api/research/auto-research/jobs/${encodeURIComponent(job_id)}/assets`)
  return data
}

export interface ResearchAnnotationJob {
  schema?: string
  session_id: number
  status: string
  dataset_id?: number
  study_instance_uid?: string
  launch_url?: string | null
  label_studio_configured?: boolean
  external_task_id?: string | null
  task_created?: boolean
  task_error?: string | null
  sample_count?: number
}

export async function launchResearchAnnotation(dataset_id: number, study_instance_uid?: string): Promise<ResearchAnnotationJob> {
  const { data } = await http.post(`/api/research/datasets/${dataset_id}/annotation/jobs`, {
    study_instance_uid,
  })
  return data
}

export async function getResearchAnnotationJob(session_id: number): Promise<ResearchAnnotationJob> {
  const { data } = await http.get(`/api/research/annotation/jobs/${session_id}`)
  return data
}

export async function listResearchAnnotationJobs(dataset_id: number) {
  const { data } = await http.get(`/api/research/datasets/${dataset_id}/annotation/jobs`)
  return data as ResearchAnnotationJob[]
}

export async function importResearchAnnotation(session_id: number, payload?: Record<string, unknown>) {
  const { data } = await http.post(`/api/research/annotation/jobs/${session_id}/import`, { payload })
  return data
}

export async function getAutoResearchJob(job_id: string): Promise<AutoResearchJob> {
  const { data } = await http.get(`/api/research/auto-research/jobs/${encodeURIComponent(job_id)}`)
  return data
}

export async function getAutoResearchResult(job_id: string): Promise<AutoResearchResult> {
  const { data } = await http.get(`/api/research/auto-research/jobs/${encodeURIComponent(job_id)}/result`)
  return data
}

export async function createCamylaJob(dataset_id: number, research_topic?: string): Promise<CamylaJob> {
  const { data } = await http.post('/api/research/camyla/jobs', { dataset_id, research_topic })
  return data
}

export async function getCamylaJob(job_id: string): Promise<CamylaJob> {
  const { data } = await http.get(`/api/research/camyla/jobs/${encodeURIComponent(job_id)}`)
  return data
}

export async function getCamylaResult(job_id: string): Promise<CamylaResult> {
  const { data } = await http.get(`/api/research/camyla/jobs/${encodeURIComponent(job_id)}/result`)
  return data
}

export async function exportExperimentFeatures(expId: number, format: 'json' | 'csv' = 'csv') {
  const { data } = await http.get(`/api/research/experiments/${expId}/features/export`, {
    params: { format },
    responseType: 'blob',
  })
  return data as Blob
}

export async function exportExperimentMl(expId: number, format: 'json' | 'csv' | 'txt' = 'json') {
  const { data } = await http.get(`/api/research/experiments/${expId}/ml/export`, {
    params: { format },
    responseType: 'blob',
  })
  return data as Blob
}

export interface PngSegEvalAggregate {
  mean?: number | null
  median?: number | null
  min?: number | null
  max?: number | null
  count?: number
}

export interface PngSegEvalResult {
  schema: string
  dataset_id: number
  dataset_code?: string
  prediction_dir?: string
  evaluated_at?: string
  evaluator_version?: string
  prediction_coverage?: {
    expected: number
    found: number
    missing: number
    ratio: number
  }
  summary: {
    total_cases: number
    evaluated_ok: number
    failed: number
    anomaly_count: number
  }
  aggregate: {
    dice?: PngSegEvalAggregate
    iou?: PngSegEvalAggregate
    precision?: PngSegEvalAggregate
    recall?: PngSegEvalAggregate
  }
  cases?: Array<Record<string, unknown>>
  failures?: Array<Record<string, unknown>>
  per_case?: Array<Record<string, unknown>>
  anomalies?: Array<Record<string, unknown>>
}

export async function runPngSegmentationEval(
  dataset_id: number,
  prediction_dir: string,
): Promise<PngSegEvalResult> {
  const { data } = await http.post(`/api/research/datasets/${dataset_id}/segmentation-eval`, {
    prediction_dir,
  })
  return data
}

export async function createSegEvalExperiment(
  dataset_id: number,
  prediction_dir: string,
  name?: string,
) {
  return createExperiment({
    dataset_id,
    experiment_type: 'png_segmentation_eval',
    name: name || `PNG-SegEval-${Date.now()}`,
    input_params: { prediction_dir },
  })
}
