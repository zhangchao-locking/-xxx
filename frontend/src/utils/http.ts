import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import {
  authHeadersForPortal,
  clearPortalAuth,
  portalFromPath,
  setActivePortal,
  type Portal,
} from '@/stores/auth'
import { loginPath } from '@/api/authApi'

const http = axios.create({
  baseURL: '',
  timeout: 300000,
})

function portalForRequest(config: InternalAxiosRequestConfig): Portal | null {
  const url = config.url || ''
  if (url.includes('/api/clinical') || url.includes('/api/auth/clinical')) return 'clinical'
  if (url.includes('/api/patient') || url.includes('/api/auth/patient')) return 'patient'
  if (url.includes('/api/research') || url.includes('/api/auth/research')) return 'research'
  if (url.includes('/api/platform')) return 'research'
  if (url.includes('/api/studies')) return 'clinical'
  return portalFromPath(window.location.pathname)
}

http.interceptors.request.use((config) => {
  const portal = portalForRequest(config)
  if (portal) {
    setActivePortal(portal)
    const auth = authHeadersForPortal(portal)
    config.headers = config.headers || {}
    Object.assign(config.headers, auth)
  }
  return config
})

let handling401 = false

function redirectToLogin(portal: Portal) {
  const login = loginPath(portal)
  const here = window.location.pathname + window.location.search
  if (window.location.pathname.startsWith(login)) return
  window.location.assign(`${login}?redirect=${encodeURIComponent(here)}`)
}

http.interceptors.response.use(
  (res) => res,
  (error: AxiosError) => {
    const status = error.response?.status
    const url = error.config?.url || ''
    const portal =
      (error.config ? portalForRequest(error.config) : null) ||
      portalFromPath(window.location.pathname)

    if ((status === 401 || status === 403) && portal && !url.includes('/api/auth/') && !handling401) {
      if (status === 401) {
        handling401 = true
        clearPortalAuth(portal)
        redirectToLogin(portal)
        setTimeout(() => {
          handling401 = false
        }, 1000)
      }
    }

    const msg =
      (error.response?.data as { detail?: string })?.detail ||
      error.message ||
      '请求失败'
    return Promise.reject(new Error(typeof msg === 'string' ? msg : JSON.stringify(msg)))
  },
)

export async function downloadBlob(url: string, filename: string, portal?: Portal) {
  const p = portal || portalFromPath(window.location.pathname) || 'patient'
  const res = await http.get(url, {
    responseType: 'blob',
    headers: authHeadersForPortal(p),
  })
  const blobUrl = URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = blobUrl
  a.download = filename
  a.click()
  URL.revokeObjectURL(blobUrl)
}

export default http