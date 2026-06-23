import http from '@/utils/http'

export interface ViewerLaunchResponse {
  study_instance_uid: string
  viewer_url: string
  bootstrap_url: string
}

export async function launchViewer(studyUID: string): Promise<ViewerLaunchResponse> {
  const { data } = await http.get<ViewerLaunchResponse>('/api/viewer/launch', {
    params: { studyUID },
  })
  return data
}