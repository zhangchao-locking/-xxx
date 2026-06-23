<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { parseUs2dOverlay, type Us2dOverlayModel } from '@/clinical/us2dOverlay'

const props = defineProps<{
  imageUrl?: string
  overlayPayload?: unknown
  metrics?: Record<string, unknown> | null
}>()

const imageRef = ref<HTMLImageElement | null>(null)
const containerRef = ref<HTMLDivElement | null>(null)
const overlayCanvasRef = ref<HTMLCanvasElement | null>(null)
const scale = ref(1)
const panX = ref(0)
const panY = ref(0)
const isDragging = ref(false)
const dragStartX = ref(0)
const dragStartY = ref(0)
const viewStartX = ref(0)
const viewStartY = ref(0)
const naturalSize = ref({ width: 512, height: 384 })
const loadError = ref('')

const overlayModel = computed((): Us2dOverlayModel | null => {
  if (!props.overlayPayload) return null
  return parseUs2dOverlay(props.overlayPayload)
})

const displayMetrics = computed(() => {
  const m = props.metrics
  if (!m || typeof m !== 'object') return null
  return {
    area_mm2: m.area_mm2 as number | undefined,
    max_diameter_mm: m.max_diameter_mm as number | undefined,
    circularity: m.circularity as number | undefined,
  }
})

function regionScale(): { sx: number; sy: number } {
  const m = overlayModel.value
  if (!m) return { sx: 1, sy: 1 }
  const [fw, fh] = m.frameSize
  const nw = naturalSize.value.width || fw
  const nh = naturalSize.value.height || fh
  return { sx: nw / fw, sy: nh / fh }
}

function fitToScreen() {
  if (!imageRef.value || !containerRef.value) return
  const img = imageRef.value
  const container = containerRef.value
  const scaleX = container.clientWidth / img.naturalWidth
  const scaleY = container.clientHeight / img.naturalHeight
  scale.value = Math.min(scaleX, scaleY, 2)
  panX.value = 0
  panY.value = 0
  renderOverlay()
}

function zoomIn() {
  scale.value = Math.min(scale.value * 1.2, 8)
  renderOverlay()
}

function zoomOut() {
  scale.value = Math.max(scale.value / 1.2, 0.15)
  renderOverlay()
}

function resetView() {
  fitToScreen()
}

function onImageLoad() {
  if (imageRef.value) {
    naturalSize.value = {
      width: imageRef.value.naturalWidth,
      height: imageRef.value.naturalHeight,
    }
    loadError.value = ''
    fitToScreen()
  }
}

function onImageError() {
  loadError.value = '超声图像加载失败'
}

function handleMouseDown(e: MouseEvent) {
  isDragging.value = true
  dragStartX.value = e.clientX
  dragStartY.value = e.clientY
  viewStartX.value = panX.value
  viewStartY.value = panY.value
}

function handleMouseMove(e: MouseEvent) {
  if (!isDragging.value) return
  panX.value = viewStartX.value + (e.clientX - dragStartX.value) / scale.value
  panY.value = viewStartY.value + (e.clientY - dragStartY.value) / scale.value
}

function handleMouseUp() {
  isDragging.value = false
}

function handleWheel(e: WheelEvent) {
  e.preventDefault()
  const delta = e.deltaY > 0 ? 0.9 : 1.1
  scale.value = Math.max(0.15, Math.min(8, scale.value * delta))
}

function renderOverlay() {
  const canvas = overlayCanvasRef.value
  const m = overlayModel.value
  if (!canvas || !m) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  canvas.width = naturalSize.value.width
  canvas.height = naturalSize.value.height
  ctx.clearRect(0, 0, canvas.width, canvas.height)

  const { sx, sy } = regionScale()
  const seg0 = m.segments[0]
  const stroke = seg0
    ? `rgba(${seg0.color[0]},${seg0.color[1]},${seg0.color[2]},0.95)`
    : 'rgba(255,80,80,0.95)'
  const fill = seg0
    ? `rgba(${seg0.color[0]},${seg0.color[1]},${seg0.color[2]},0.35)`
    : 'rgba(255,80,80,0.35)'

  for (const r of m.regions) {
    if (r.points.length < 3) continue
    ctx.beginPath()
    ctx.moveTo(r.points[0][0] * sx, r.points[0][1] * sy)
    for (let i = 1; i < r.points.length; i++) {
      ctx.lineTo(r.points[i][0] * sx, r.points[i][1] * sy)
    }
    ctx.closePath()
    ctx.fillStyle = fill
    ctx.fill()
    ctx.strokeStyle = stroke
    ctx.lineWidth = 2
    ctx.stroke()
  }
}

watch(
  () => [props.overlayPayload, naturalSize.value.width, naturalSize.value.height],
  () => renderOverlay(),
)

onMounted(() => {
  if (props.imageUrl) {
    setTimeout(fitToScreen, 80)
  }
})
</script>

<template>
  <div class="us2d-viewer" ref="containerRef">
    <div class="us2d-viewer__viewport">
      <div
        v-if="imageUrl"
        class="us2d-viewer__image-wrapper"
        :style="{
          transform: `translate(${panX}px, ${panY}px) scale(${scale})`,
          cursor: isDragging ? 'grabbing' : 'grab',
        }"
        @mousedown="handleMouseDown"
        @mousemove="handleMouseMove"
        @mouseup="handleMouseUp"
        @mouseleave="handleMouseUp"
        @wheel.prevent="handleWheel"
      >
        <img
          ref="imageRef"
          :src="imageUrl"
          alt="超声图像"
          @load="onImageLoad"
          @error="onImageError"
          draggable="false"
        />
        <canvas
          v-if="overlayModel"
          ref="overlayCanvasRef"
          class="us2d-viewer__overlay"
          :style="{
            width: `${naturalSize.width}px`,
            height: `${naturalSize.height}px`,
          }"
        />
      </div>
      <p v-else class="us2d-viewer__empty">无 US 原生图像 URL</p>
      <p v-if="loadError" class="us2d-viewer__error">{{ loadError }}</p>
    </div>

    <div class="us2d-viewer__toolbar">
      <button type="button" class="us2d-viewer__tool" title="放大" @click="zoomIn">+</button>
      <button type="button" class="us2d-viewer__tool" title="缩小" @click="zoomOut">−</button>
      <button type="button" class="us2d-viewer__tool" title="适应屏幕" @click="resetView">fit</button>
    </div>

    <div v-if="displayMetrics" class="us2d-viewer__metrics">
      <div v-if="displayMetrics.area_mm2 != null" class="us2d-viewer__metric">
        面积：{{ displayMetrics.area_mm2 }} mm²
      </div>
      <div v-if="displayMetrics.max_diameter_mm != null" class="us2d-viewer__metric">
        最大径：{{ displayMetrics.max_diameter_mm }} mm
      </div>
      <div v-if="displayMetrics.circularity != null" class="us2d-viewer__metric">
        圆度：{{ Number(displayMetrics.circularity).toFixed(2) }}
      </div>
    </div>

    <div class="us2d-viewer__badge">US 原生 2D</div>
  </div>
</template>

<style scoped>
.us2d-viewer {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #0d1117;
  position: relative;
}

.us2d-viewer__viewport {
  flex: 1;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.us2d-viewer__image-wrapper {
  position: relative;
  transform-origin: center center;
  user-select: none;
}

.us2d-viewer__image-wrapper img {
  display: block;
  max-width: none;
  max-height: none;
}

.us2d-viewer__overlay {
  position: absolute;
  top: 0;
  left: 0;
  pointer-events: none;
}

.us2d-viewer__toolbar {
  position: absolute;
  top: 12px;
  left: 12px;
  display: flex;
  gap: 4px;
  background: rgba(22, 28, 36, 0.9);
  padding: 4px;
  border-radius: 4px;
  border: 1px solid #2e3a4a;
}

.us2d-viewer__tool {
  width: 32px;
  height: 32px;
  border: none;
  background: #1e2733;
  color: #eef2f8;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  border-radius: 2px;
}

.us2d-viewer__tool:hover {
  background: #2e3a4a;
  color: #5aa8e8;
}

.us2d-viewer__metrics {
  position: absolute;
  bottom: 12px;
  left: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  background: rgba(22, 28, 36, 0.9);
  padding: 8px 12px;
  border-radius: 4px;
  border: 1px solid #2e3a4a;
}

.us2d-viewer__metric {
  color: #b4c0d4;
  font-size: 12px;
  font-weight: 500;
}

.us2d-viewer__badge {
  position: absolute;
  top: 12px;
  right: 12px;
  font-size: 11px;
  font-weight: 600;
  color: #5aa8e8;
  background: rgba(22, 28, 36, 0.9);
  padding: 4px 8px;
  border-radius: 4px;
  border: 1px solid #2e3a4a;
}

.us2d-viewer__empty,
.us2d-viewer__error {
  color: #9eb0c4;
  font-size: 13px;
  margin: 0;
}

.us2d-viewer__error {
  position: absolute;
  bottom: 48px;
  color: #f0a060;
}
</style>
