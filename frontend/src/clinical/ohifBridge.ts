/**
 * OHIF iframe 联动：medimg.ohif.v1
 */

import type { MedimgViewerOverlayV1 } from '@/clinical/segmentationOverlayAdapter'

export const OHIF_BRIDGE_CHANNEL = 'medimg.ohif.v1'

/** 父页面 → iframe */
export type OhifOutboundEvent =
  | { type: 'medimg.ohif.v1.SET_CONTEXT'; studyUID: string; seriesUID?: string | null }
  | { type: 'medimg.ohif.v1.REFRESH_ANNOTATIONS'; studyUID: string; seriesUID?: string | null }
  | {
      type: 'medimg.ohif.v1.SET_OVERLAY'
      overlay: MedimgViewerOverlayV1
    }
  | {
      type: 'medimg.ohif.v1.HIGHLIGHT_AI_RESULT'
      annotationVersionId?: number
      taskId?: number
      overlay?: MedimgViewerOverlayV1
    }
  | { type: 'medimg.ohif.v1.RELOAD_VIEWER'; studyUID: string; reason?: string }

/** iframe → 父页面 */
export type OhifInboundEvent =
  | { type: 'medimg.ohif.v1.STUDY_CHANGED'; studyUID: string }
  | { type: 'medimg.ohif.v1.SERIES_CHANGED'; studyUID: string; seriesUID: string }
  | { type: 'medimg.ohif.v1.VIEWER_READY' }
  | { type: 'medimg.ohif.v1.REQUEST_REFRESH_ANNOTATIONS'; studyUID: string; seriesUID?: string }
  /** 预留：OHIF 内测量/标注回流平台（未实现消费端逻辑） */
  | {
      type: 'medimg.ohif.v1.ANNOTATION_DRAFT'
      studyUID: string
      seriesUID?: string
      payload?: Record<string, unknown>
    }

export type OhifBridgeListener = (event: OhifInboundEvent) => void

const inboundListeners = new Set<OhifBridgeListener>()

function resolveTargetOrigin(iframe: HTMLIFrameElement | null): string {
  if (!iframe?.src) {
    return typeof window !== 'undefined' ? window.location.origin : '*'
  }
  try {
    return new URL(iframe.src).origin
  } catch {
    return '*'
  }
}

/** 向 OHIF iframe postMessage */
export function sendToOhif(iframe: HTMLIFrameElement | null, event: OhifOutboundEvent) {
  if (!iframe?.contentWindow) {
    if (import.meta.env.DEV) {
      console.debug('[ohifBridge] outbound (no iframe)', event.type)
    }
    return
  }
  const origin = resolveTargetOrigin(iframe)
  iframe.contentWindow.postMessage(event, origin === '*' ? '*' : origin)
  if (import.meta.env.DEV) {
    console.debug('[ohifBridge] outbound', event.type, origin)
  }
}

export function onOhifMessage(listener: OhifBridgeListener) {
  inboundListeners.add(listener)
  return () => inboundListeners.delete(listener)
}

export function attachOhifMessageListener() {
  const handler = (ev: MessageEvent) => {
    const data = ev.data
    if (!data || typeof data !== 'object' || typeof data.type !== 'string') return
    if (!String(data.type).startsWith('medimg.ohif.v1.')) return
    const inbound = data as OhifInboundEvent
    inboundListeners.forEach((fn) => fn(inbound))
  }
  window.addEventListener('message', handler)
  return () => window.removeEventListener('message', handler)
}

export type ClinicalWorkbenchBusEvent =
  | { type: 'clinical.STUDY_CHANGED'; studyUID: string }
  | { type: 'clinical.SERIES_CHANGED'; seriesUID: string | null }
  | { type: 'clinical.ANNOTATIONS_RELOADED'; studyUID: string }
  | {
      type: 'clinical.AI_COMPLETED'
      taskId: number
      annotationVersionId?: number
      dicomSegUploaded?: boolean
    }
  | { type: 'clinical.REPORT_CONTEXT_UPDATED'; reportId: number | null }

const busListeners = new Set<(e: ClinicalWorkbenchBusEvent) => void>()

export function emitClinicalBus(event: ClinicalWorkbenchBusEvent) {
  busListeners.forEach((fn) => fn(event))
}

export function onClinicalBus(listener: (e: ClinicalWorkbenchBusEvent) => void) {
  busListeners.add(listener)
  return () => busListeners.delete(listener)
}