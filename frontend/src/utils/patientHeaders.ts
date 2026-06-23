const KEY = 'medimg_patient_id'

export function getPatientId(): string {
  return localStorage.getItem(KEY) || ''
}

export function setPatientId(id: string) {
  localStorage.setItem(KEY, id.trim())
}

export function clearPatientId() {
  localStorage.removeItem(KEY)
}

export function patientHeaders(): Record<string, string> {
  const id = getPatientId()
  return id ? { 'X-Patient-Id': id } : {}
}