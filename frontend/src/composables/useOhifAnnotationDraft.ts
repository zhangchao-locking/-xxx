/**
 * OHIF annotation draft bridge — medimg.ohif.v1.ANNOTATION_DRAFT
 * @see docs/ohif-annotation-draft.md
 */

import { ref, shallowRef } from 'vue'
import type { OhifInboundEvent } from '@/clinical/ohifBridge'

export interface OhifAnnotationDraftV1 {
  format: 'medimg.ohif.annotation_draft.v1'
  study_instance_uid: string
  series_instance_uid?: string | null
  tool?: string
  label?: string
  geometry_summary?: Record<string, unknown>
  raw?: Record<string, unknown>
  captured_at: string
}

const latestDraft = shallowRef<OhifAnnotationDraftV1 | null>(null)
const draftCount = ref(0)
const lastError = ref<string | null>(null)

export function normalizeOhifDraft(event: OhifInboundEvent): OhifAnnotationDraftV1 | null {
  if (event.type !== 'medimg.ohif.v1.ANNOTATION_DRAFT') return null
  const studyUID = event.studyUID
  if (!studyUID) return null
  const payload = event.payload || {}
  return {
    format: 'medimg.ohif.annotation_draft.v1',
    study_instance_uid: studyUID,
    series_instance_uid: event.seriesUID ?? null,
    tool: typeof payload.tool === 'string' ? payload.tool : undefined,
    label: typeof payload.label === 'string' ? payload.label : undefined,
    geometry_summary:
      payload.geometry_summary && typeof payload.geometry_summary === 'object'
        ? (payload.geometry_summary as Record<string, unknown>)
        : undefined,
    raw: payload,
    captured_at: new Date().toISOString(),
  }
}

export function useOhifAnnotationDraft() {
  function ingestInbound(event: OhifInboundEvent) {
    const d = normalizeOhifDraft(event)
    if (!d) return false
    latestDraft.value = d
    draftCount.value += 1
    lastError.value = null
    return true
  }

  function clearDraft() {
    latestDraft.value = null
  }

  /** Minimal payload for future POST annotation version — not wired to API yet */
  function buildSavePayload(annotationSetId: number) {
    const d = latestDraft.value
    if (!d) return null
    return {
      payload: {
        schema: 'medimg.annotation.v1',
        type: 'ohif_draft',
        source_system: 'ohif',
        study_instance_uid: d.study_instance_uid,
        series_instance_uid: d.series_instance_uid,
        regions: d.label
          ? [{ id: 'ohif_0', label: d.label, geometry: d.geometry_summary || {} }]
          : [],
        draft: d.raw,
      },
      source: 'manual' as const,
      change_note: `OHIF draft · ${d.tool || 'tool'} · ${d.captured_at}`,
      annotation_set_id: annotationSetId,
    }
  }

  return {
    latestDraft,
    draftCount,
    lastError,
    ingestInbound,
    clearDraft,
    buildSavePayload,
  }
}