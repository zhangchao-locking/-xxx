<script setup lang="ts">
import { computed } from 'vue'
import type { MedimgViewerOverlayV1 } from '@/clinical/segmentationOverlayAdapter'
import { topSegmentsForHud } from '@/clinical/segmentationOverlayAdapter'

const props = defineProps<{
  overlay: MedimgViewerOverlayV1 | null
}>()

const top = computed(() => (props.overlay ? topSegmentsForHud(props.overlay, 14) : []))

function rgba(c: [number, number, number, number]) {
  return `rgba(${c[0]},${c[1]},${c[2]},${(c[3] ?? 128) / 255})`
}
</script>

<template>
  <div v-if="overlay && top.length" class="hud" :class="{ highlight: overlay.highlight }">
    <header class="hud-head">
      <strong>AI 分割叠加</strong>
      <span class="badge">{{ overlay.source || 'ai' }}</span>
      <span class="count">{{ overlay.segments.length }} 结构</span>
    </header>
    <p class="note">图例叠加（非 DICOM SEG 体素渲染）；阅片以 OHIF 影像为准。</p>
    <ul class="legend">
      <li v-for="s in top" :key="s.id">
        <span class="swatch" :style="{ background: rgba(s.color) }" />
        <span class="lbl">{{ s.label }}</span>
        <span v-if="s.statistics?.volume_mm3" class="vol">
          {{ (s.statistics.volume_mm3 / 1000).toFixed(1) }} mL
        </span>
      </li>
    </ul>
    <p v-if="overlay.segments.length > top.length" class="more">
      另有 {{ overlay.segments.length - top.length }} 项…
    </p>
  </div>
</template>

<style scoped>
.hud {
  position: absolute;
  top: 8px;
  right: 8px;
  z-index: 4;
  max-width: 280px;
  max-height: 55%;
  overflow: auto;
  padding: 10px 12px;
  background: rgba(15, 23, 42, 0.88);
  color: #e2e8f0;
  border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: 8px;
  font-size: 11px;
  pointer-events: auto;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}
.hud.highlight {
  border-color: #38bdf8;
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.4);
}
.hud-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}
.badge {
  background: #0ea5e9;
  color: #0f172a;
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 600;
  text-transform: lowercase;
}
.count {
  color: #94a3b8;
}
.note {
  margin: 0 0 8px;
  color: #94a3b8;
  line-height: 1.35;
}
.legend {
  list-style: none;
  margin: 0;
  padding: 0;
}
.legend li {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}
.swatch {
  width: 10px;
  height: 10px;
  border-radius: 2px;
  flex-shrink: 0;
}
.lbl {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.vol {
  color: #7dd3fc;
  font-variant-numeric: tabular-nums;
}
.more {
  margin: 6px 0 0;
  color: #64748b;
}
</style>