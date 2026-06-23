import { computed, ref } from 'vue'

export type Portal = 'clinical' | 'patient' | 'research'

const TOKEN_KEYS: Record<Portal, string> = {
  clinical: 'medimg.auth.clinical.token',
  patient: 'medimg.auth.patient.token',
  research: 'medimg.auth.research.token',
}

const META_KEYS: Record<Portal, string> = {
  clinical: 'medimg.auth.clinical.meta',
  patient: 'medimg.auth.patient.meta',
  research: 'medimg.auth.research.meta',
}

/** dev_headers fallback when no Bearer token (default false = Bearer first) */
const DEV_MODE_KEY = 'medimg.auth.use_dev_headers'

export interface PortalMeta {
  subject?: string
  role?: string
  patient_id?: string
  portal?: Portal
}

const activePortal = ref<Portal | null>(null)

export function setActivePortal(p: Portal | null) {
  activePortal.value = p
}

export function getActivePortal(): Portal | null {
  return activePortal.value
}

export function useDevHeaders(): boolean {
  return localStorage.getItem(DEV_MODE_KEY) === 'true'
}

export function setUseDevHeaders(v: boolean) {
  localStorage.setItem(DEV_MODE_KEY, v ? 'true' : 'false')
}

export function getToken(portal: Portal): string | null {
  return localStorage.getItem(TOKEN_KEYS[portal])
}

function parseJwtPayload(token: string): Record<string, unknown> | null {
  try {
    const part = token.split('.')[1]
    if (!part) return null
    const json = atob(part.replace(/-/g, '+').replace(/_/g, '/'))
    return JSON.parse(json) as Record<string, unknown>
  } catch {
    return null
  }
}

export function tokenPortal(token: string): Portal | null {
  const p = parseJwtPayload(token)
  const portal = p?.portal
  if (portal === 'clinical' || portal === 'patient' || portal === 'research') {
    return portal
  }
  return null
}

export function setToken(portal: Portal, token: string, meta?: PortalMeta) {
  const claimPortal = tokenPortal(token)
  if (claimPortal && claimPortal !== portal) {
    throw new Error('token portal mismatch')
  }
  localStorage.setItem(TOKEN_KEYS[portal], token)
  const payload = parseJwtPayload(token)
  const merged: PortalMeta = {
    portal,
    subject: meta?.subject ?? String(payload?.sub ?? ''),
    role: meta?.role ?? (payload?.role as string | undefined),
    patient_id: meta?.patient_id ?? (payload?.patient_id as string | undefined),
  }
  localStorage.setItem(META_KEYS[portal], JSON.stringify(merged))
  if (portal === 'patient' && merged.patient_id) {
    localStorage.setItem('medimg_patient_id', merged.patient_id)
  }
  if (portal === 'clinical' && merged.subject) {
    localStorage.setItem('medimg.clinical.user', merged.subject)
    if (merged.role) localStorage.setItem('medimg.clinical.role', merged.role)
  }
  if (portal === 'research' && merged.subject) {
    localStorage.setItem('medimg_research_user', merged.subject)
    if (merged.role) localStorage.setItem('medimg_research_role', merged.role)
  }
}

export function clearPortalAuth(portal: Portal) {
  localStorage.removeItem(TOKEN_KEYS[portal])
  localStorage.removeItem(META_KEYS[portal])
  if (portal === 'patient') localStorage.removeItem('medimg_patient_id')
}

export function getPortalMeta(portal: Portal): PortalMeta {
  const raw = localStorage.getItem(META_KEYS[portal])
  if (!raw) return {}
  try {
    return JSON.parse(raw) as PortalMeta
  } catch {
    return {}
  }
}

export function isPortalLoggedIn(portal: Portal): boolean {
  if (getToken(portal)) return true
  if (useDevHeaders()) {
    if (portal === 'patient') {
      return !!localStorage.getItem('medimg_patient_id')
    }
    return true
  }
  return false
}

export function authHeadersForPortal(portal: Portal): Record<string, string> {
  const token = getToken(portal)
  if (token) {
    return { Authorization: `Bearer ${token}` }
  }
  if (!useDevHeaders()) {
    return {}
  }
  if (portal === 'clinical') {
    return {
      'X-Clinical-User': localStorage.getItem('medimg.clinical.user') || 'demo',
      'X-Clinical-Role': localStorage.getItem('medimg.clinical.role') || 'radiologist',
    }
  }
  if (portal === 'patient') {
    const id = localStorage.getItem('medimg_patient_id')
    return id ? { 'X-Patient-Id': id } : {}
  }
  return {
    'X-Research-User': localStorage.getItem('medimg_research_user') || 'researcher',
    'X-Research-Role': localStorage.getItem('medimg_research_role') || 'researcher',
  }
}

export function portalFromPath(path: string): Portal | null {
  if (path.startsWith('/patient')) return 'patient'
  if (path.startsWith('/research')) return 'research'
  if (path.startsWith('/clinical')) return 'clinical'
  return null
}

export function portalSessionLabel(portal: Portal): string {
  const meta = getPortalMeta(portal)
  const token = getToken(portal)
  if (token) {
    if (portal === 'patient') return meta.patient_id || meta.subject || '患者'
    return [meta.subject || '用户', meta.role].filter(Boolean).join(' · ')
  }
  if (useDevHeaders()) {
    if (portal === 'patient') return localStorage.getItem('medimg_patient_id') || '未登录'
    if (portal === 'clinical') {
      return `${localStorage.getItem('medimg.clinical.user') || 'demo'} · ${localStorage.getItem('medimg.clinical.role') || 'radiologist'} (dev)`
    }
    return `${localStorage.getItem('medimg_research_user') || 'researcher'} · ${localStorage.getItem('medimg_research_role') || 'researcher'} (dev)`
  }
  return '未登录'
}

export function logoutPortal(portal: Portal) {
  clearPortalAuth(portal)
}

export const hasClinicalSession = computed(() => isPortalLoggedIn('clinical'))