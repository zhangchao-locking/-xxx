import http from '@/utils/http'
import type { Portal } from '@/stores/auth'

export interface TokenResponse {
  access_token: string
  token_type: string
  portal: string
  role?: string
}

export async function loginClinical(username: string, role?: string) {
  const { data } = await http.post<TokenResponse>('/api/auth/clinical/token', {
    username,
    role: role || undefined,
  })
  return data
}

export async function loginPatient(patientId: string) {
  const { data } = await http.post<TokenResponse>('/api/auth/patient/token', {
    patient_id: patientId.trim(),
  })
  return data
}

export async function loginResearch(username: string, role?: string) {
  const { data } = await http.post<TokenResponse>('/api/auth/research/token', {
    username,
    role: role || undefined,
  })
  return data
}

export function loginPath(portal: Portal): string {
  if (portal === 'patient') return '/patient/login'
  if (portal === 'research') return '/research/login'
  return '/clinical/login'
}