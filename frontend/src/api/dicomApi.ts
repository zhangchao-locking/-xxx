import http from '@/utils/http'

export interface UploadResponse {
  uploaded: number
  failed: number
  results: unknown[]
  errors: { filename?: string; error: string }[]
}

export interface SyncResponse {
  orthanc_studies: number
  synced_studies: number
  synced_series: number
}

export async function uploadDicomFiles(files: File[]): Promise<UploadResponse> {
  const form = new FormData()
  for (const f of files) {
    form.append('files', f)
  }
  const { data } = await http.post<UploadResponse>('/api/orthanc/upload', form)
  return data
}

export async function syncOrthanc(): Promise<SyncResponse> {
  const { data } = await http.post<SyncResponse>('/api/orthanc/sync')
  return data
}