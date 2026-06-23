/**
 * medimg.viewer.overlay.v1 — 将平台 annotation/AI overlay 转为阅片器可消费的最小结构。
 * 非 DICOM SEG；为 segments 摘要 + 颜色图例，供 postMessage / 父页面 HUD。
 */

export type ViewerSegment = {
  id: number
  label: string
  color: [number, number, number, number]
  statistics?: { volume_mm3?: number; max_diameter_mm?: number; area_mm2?: number }
}

export type MedimgViewerOverlayV1 = {
  schema: 'medimg.viewer.overlay.v1'
  study_instance_uid: string
  series_instance_uid?: string | null
  annotation_version_id?: number
  task_id?: number
  source?: string
  highlight?: boolean
  segments: ViewerSegment[]
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null
}

/** 从 annotation version payload（常为 inference overlay）提取 segments */
export function overlayFromAnnotationPayload(
  payload: unknown,
  ctx: {
    studyUID: string
    seriesUID?: string | null
    annotationVersionId?: number
    taskId?: number
    highlight?: boolean
  },
): MedimgViewerOverlayV1 | null {
  if (!isRecord(payload)) return null
  const segmentsRaw = payload.segments
  if (!Array.isArray(segmentsRaw) || segmentsRaw.length === 0) return null

  const segments: ViewerSegment[] = []
  for (const item of segmentsRaw) {
    if (!isRecord(item)) continue
    const id = typeof item.id === 'number' ? item.id : segments.length + 1
    const label = String(item.label ?? `seg-${id}`)
    const color = Array.isArray(item.color) && item.color.length >= 3
      ? ([
          Number(item.color[0]) || 128,
          Number(item.color[1]) || 128,
          Number(item.color[2]) || 128,
          Number(item.color[3] ?? 128),
        ] as [number, number, number, number])
      : ([255, 0, 0, 128] as [number, number, number, number])
    const stats = isRecord(item.statistics) ? item.statistics : undefined
    segments.push({
      id,
      label,
      color,
      statistics: stats
        ? {
            volume_mm3: typeof stats.volume_mm3 === 'number' ? stats.volume_mm3 : undefined,
            max_diameter_mm:
              typeof stats.max_diameter_mm === 'number' ? stats.max_diameter_mm : undefined,
            area_mm2: typeof stats.area_mm2 === 'number' ? stats.area_mm2 : undefined,
          }
        : undefined,
    })
  }
  if (!segments.length) return null

  const metrics = isRecord(payload.metrics) ? payload.metrics : undefined
  const source =
    typeof metrics?.source === 'string'
      ? metrics.source
      : payload.schema === 'medimg.annotation.v1'
        ? 'annotation'
        : undefined

  return {
    schema: 'medimg.viewer.overlay.v1',
    study_instance_uid: ctx.studyUID,
    series_instance_uid: ctx.seriesUID ?? null,
    annotation_version_id: ctx.annotationVersionId,
    task_id: ctx.taskId,
    source,
    highlight: ctx.highlight ?? false,
    segments,
  }
}

export function topSegmentsForHud(overlay: MedimgViewerOverlayV1, limit = 12): ViewerSegment[] {
  return [...overlay.segments]
    .sort((a, b) => (b.statistics?.volume_mm3 ?? 0) - (a.statistics?.volume_mm3 ?? 0))
    .slice(0, limit)
}