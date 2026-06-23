<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { parseUs2dOverlay, type Us2dOverlayModel } from '@/clinical/us2dOverlay'

const props = defineProps<{
  payload: unknown
  /** Optional base64 data URL or http URL for background frame */
  backgroundSrc?: string | null
  metrics?: Record<string, unknown> | null
}>()

const canvasRef = ref<HTMLCanvasElement | null>(null)
const loadError = ref('')

const model = computed((): Us2dOverlayModel | null => parseUs2dOverlay(props.payload))

function draw() {
  const canvas = canvasRef.value
  const m = model.value
  if (!canvas || !m) return

  const [fw, fh] = m.frameSize
  const maxW = 420
  const scale = Math.min(maxW / fw, 1)
  canvas.width = Math.round(fw * scale)
  canvas.height = Math.round(fh * scale)

  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.clearRect(0, 0, canvas.width, canvas.height)

  const drawRegions = () => {
    ctx.save()
    ctx.scale(scale, scale)
    const seg0 = m.segments[0]
    const stroke = seg0 ? `rgba(${seg0.color[0]},${seg0.color[1]},${seg0.color[2]},0.95)` : 'rgba(255,80,80,0.95)'
    const fill = seg0 ? `rgba(${seg0.color[0]},${seg0.color[1]},${seg0.color[2]},0.35)` : 'rgba(255,80,80,0.35)'

    for (const r of m.regions) {
      if (r.points.length < 3) continue
      ctx.beginPath()
      ctx.moveTo(r.points[0][0], r.points[0][1])
      for (let i = 1; i < r.points.length; i++) {
        ctx.lineTo(r.points[i][0], r.points[i][1])
      }
      ctx.closePath()
      ctx.fillStyle = fill
      ctx.fill()
      ctx.strokeStyle = stroke
      ctx.lineWidth = 2
      ctx.stroke()
    }
    ctx.restore()
  }

  if (props.backgroundSrc) {
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.onload = () => {
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
      drawRegions()
    }
    img.onerror = () => {
      loadError.value = '底图加载失败，仅绘制轮廓坐标'
      ctx.fillStyle = '#1a2332'
      ctx.fillRect(0, 0, canvas.width, canvas.height)
      drawRegions()
    }
    img.src = props.backgroundSrc
  } else {
    ctx.fillStyle = '#1a2332'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.fillStyle = '#6b7a8f'
    ctx.font = '12px sans-serif'
    ctx.fillText('US 2D 轮廓预览（无底图）', 8, 20)
    drawRegions()
  }
}

onMounted(() => draw())
watch(() => [props.payload, props.backgroundSrc], () => {
  loadError.value = ''
  draw()
})
</script>

<template>
  <div v-if="model" class="us2d-preview">
    <div class="us2d-preview__head">
      <strong>US 2D 叠加预览</strong>
      <span class="us2d-preview__meta">{{ model.frameSize[0] }}×{{ model.frameSize[1] }} · {{ model.regions.length }} 区域</span>
    </div>
    <canvas ref="canvasRef" class="us2d-preview__canvas" />
    <p v-if="loadError" class="us2d-preview__warn">{{ loadError }}</p>
    <ul v-if="metrics" class="us2d-preview__metrics">
      <li v-if="metrics.area_mm2 != null">面积 {{ metrics.area_mm2 }} mm²</li>
      <li v-if="metrics.max_diameter_mm != null">最大径 {{ metrics.max_diameter_mm }} mm</li>
      <li v-if="metrics.circularity != null">圆度 {{ metrics.circularity }}</li>
    </ul>
    <p class="us2d-preview__note">坐标系与推理 frame_size 一致；US 原生 workflow 在右侧主 viewer 阅片，此处为侧栏摘要预览。</p>
  </div>
</template>

<style scoped>
.us2d-preview {
  margin-top: var(--space-sm);
  padding: var(--space-sm);
  background: var(--color-bg-muted, #f4f6f9);
  border-radius: var(--radius-sm);
  border: 1px solid var(--color-border);
}
.us2d-preview__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: var(--font-size-xs);
  margin-bottom: var(--space-xs);
}
.us2d-preview__meta {
  color: var(--color-text-muted);
}
.us2d-preview__canvas {
  max-width: 100%;
  border-radius: var(--radius-sm);
  display: block;
}
.us2d-preview__warn {
  font-size: var(--font-size-xs);
  color: #b45309;
}
.us2d-preview__metrics {
  font-size: var(--font-size-xs);
  margin: var(--space-xs) 0 0;
  padding-left: 1.2em;
}
.us2d-preview__note {
  font-size: 10px;
  color: var(--color-text-muted);
  margin: var(--space-xs) 0 0;
}
</style>