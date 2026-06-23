/**
 * medimg.annotation.v2.us2d — parse regions for 2D canvas replay (workbench preview).
 */

export type Us2dRegion = {
  id: number
  label: string
  points: [number, number][]
}

export type Us2dOverlayModel = {
  schema: 'medimg.annotation.v2.us2d'
  frameSize: [number, number]
  regions: Us2dRegion[]
  segments: { id: number; label: string; color: [number, number, number, number] }[]
  studyInstanceUid?: string
  seriesInstanceUid?: string | null
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null
}

export function isUs2dPayload(payload: unknown): boolean {
  if (!isRecord(payload)) return false
  const schema = String(payload.schema || '')
  if (schema.includes('us2d') || payload.modality === 'US') return true
  return Array.isArray(payload.regions) && payload.modality === 'US'
}

export function parseUs2dOverlay(payload: unknown): Us2dOverlayModel | null {
  if (!isRecord(payload)) return null
  const schema = String(payload.schema || '')
  const isUs =
    schema.includes('us2d') ||
    payload.modality === 'US' ||
    (Array.isArray(payload.regions) &&
      ((Array.isArray(payload.segments) && payload.segments.length > 0) || payload.regions.length > 0))
  if (!isUs) return null

  const fs = payload.frame_size
  let frameSize: [number, number] = [448, 384]
  if (Array.isArray(fs) && fs.length >= 2) {
    frameSize = [Number(fs[0]) || 448, Number(fs[1]) || 384]
  }

  const regions: Us2dRegion[] = []
  const rawRegions = payload.regions
  if (Array.isArray(rawRegions)) {
    for (const item of rawRegions) {
      if (!isRecord(item)) continue
      const pts = item.points
      if (!Array.isArray(pts) || pts.length < 3) continue
      const points: [number, number][] = []
      for (const p of pts) {
        if (Array.isArray(p) && p.length >= 2) {
          points.push([Number(p[0]), Number(p[1])])
        }
      }
      if (points.length < 3) continue
      regions.push({
        id: typeof item.id === 'number' ? item.id : regions.length + 1,
        label: String(item.label ?? 'thyroid_nodule'),
        points,
      })
    }
  }

  const segments: Us2dOverlayModel['segments'] = []
  const rawSeg = payload.segments
  if (Array.isArray(rawSeg)) {
    for (const item of rawSeg) {
      if (!isRecord(item)) continue
      const color = Array.isArray(item.color) && item.color.length >= 3
        ? ([
            Number(item.color[0]) || 255,
            Number(item.color[1]) || 80,
            Number(item.color[2]) || 80,
            Number(item.color[3] ?? 160),
          ] as [number, number, number, number])
        : ([255, 80, 80, 160] as [number, number, number, number])
      segments.push({
        id: typeof item.id === 'number' ? item.id : segments.length + 1,
        label: String(item.label ?? 'nodule'),
        color,
      })
    }
  }

  if (!regions.length && !segments.length) return null

  return {
    schema: 'medimg.annotation.v2.us2d',
    frameSize,
    regions,
    segments,
    studyInstanceUid: typeof payload.study_instance_uid === 'string' ? payload.study_instance_uid : undefined,
    seriesInstanceUid:
      typeof payload.series_instance_uid === 'string' ? payload.series_instance_uid : null,
  }
}