const U = 'medimg_research_user'
const R = 'medimg_research_role'

export function getResearchUser() {
  return localStorage.getItem(U) || 'researcher'
}
export function getResearchRole() {
  return localStorage.getItem(R) || 'researcher'
}
export function setResearchIdentity(user: string, role: string) {
  localStorage.setItem(U, user)
  localStorage.setItem(R, role)
}
export function researchHeaders() {
  return { 'X-Research-User': getResearchUser(), 'X-Research-Role': getResearchRole() }
}