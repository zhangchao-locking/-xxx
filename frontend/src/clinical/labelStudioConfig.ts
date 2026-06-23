/**
 * LabelStudio deep-annotation entry (future integration).
 * Set VITE_LABELSTUDIO_URL in .env when ready; never hardcode production URLs.
 */
export const labelStudioBaseUrl = (import.meta.env.VITE_LABELSTUDIO_URL as string | undefined)?.trim() || ''

export function isLabelStudioConfigured(): boolean {
  return Boolean(labelStudioBaseUrl)
}

/** Placeholder: open LS project/task for study (wired when backend sync exists). */
export function buildLabelStudioEntryHint(studyUID: string, seriesUID?: string | null): string {
  if (!isLabelStudioConfigured()) {
    return '未配置 LabelStudio（设置 VITE_LABELSTUDIO_URL）'
  }
  return `精标注入口 · Study ${studyUID.slice(0, 20)}…${seriesUID ? ` · Series ${seriesUID.slice(0, 16)}…` : ''}`
}