const KEY = 'medimg.clinical.user'
const ROLE_KEY = 'medimg.clinical.role'

export function getClinicalUser(): string {
  return localStorage.getItem(KEY) || 'demo'
}

export function getClinicalRole(): string {
  return localStorage.getItem(ROLE_KEY) || 'radiologist'
}

export function setClinicalIdentity(user: string, role: string) {
  localStorage.setItem(KEY, user)
  localStorage.setItem(ROLE_KEY, role)
}

export function clinicalRequestHeaders(): Record<string, string> {
  return {
    'X-Clinical-User': getClinicalUser(),
    'X-Clinical-Role': getClinicalRole(),
  }
}