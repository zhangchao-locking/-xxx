<script setup lang="ts">
import type { SegmentationAlgorithm } from '@/api/clinicalApi'
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import StatusTag from '@/components/ui/StatusTag.vue'

const showSegHud = defineModel<boolean>('showSegHud', { default: true })
const selectedModelType = defineModel<string>('selectedModelType', { default: 'default_organ' })

defineProps<{
  studyUid: string
  aiTaskId: number | null
  aiStatus: string
  aiProgress: number
  aiErrorKind?: string
  aiUserMessage?: string
  lastDicomSegUploaded?: boolean
  displayHintsBanner?: string
  algorithms?: SegmentationAlgorithm[]
}>()

defineEmits<{ run: [] }>()
</script>

<template>
  <PageCard class="panel">
    <SectionTitle>AI 分割</SectionTitle>
    <label v-if="algorithms?.length" class="field">
      <span class="lbl">算法</span>
      <select v-model="selectedModelType" class="sel">
        <option v-for="a in algorithms" :key="a.model_type" :value="a.model_type">
          {{ a.model_type }} · {{ a.modality }} — {{ a.description || a.engine }}
        </option>
      </select>
    </label>
    <p v-else class="muted">算法列表加载中或降级为 default_organ</p>
    <button type="button" class="btn" :disabled="!studyUid" @click="$emit('run')">触发 AI 分割</button>
    <p v-if="aiTaskId" class="status-line">
      任务 #{{ aiTaskId }} ·
      <StatusTag variant="info">{{ aiStatus }}</StatusTag>
      · {{ aiProgress }}%
    </p>
    <p v-if="aiStatus === 'failed' && (aiUserMessage || aiErrorKind)" class="seg-hint seg-err">
      <StatusTag v-if="aiErrorKind" variant="warning">{{ aiErrorKind }}</StatusTag>
      {{ aiUserMessage || aiErrorKind }}
    </p>
    <label v-if="showSegHud !== undefined" class="toggle">
      <input v-model="showSegHud" type="checkbox" />
      显示图例 HUD（兜底）
    </label>
    <p v-if="lastDicomSegUploaded" class="seg-hint seg-ok">
      ✓ DICOM SEG 已上传 Orthanc · 请在 OHIF 左侧序列列表选择 <strong>Modality=SEG</strong> 查看切片叠加。
    </p>
    <p v-else-if="aiStatus === 'completed'" class="seg-hint">
      若未见叠加：检查 SEG 是否写入 Orthanc，或开启 HUD 查看 AI 摘要叠加。
    </p>
    <p v-if="displayHintsBanner" class="seg-hint">{{ displayHintsBanner }}</p>
    <p v-if="selectedModelType.startsWith('us_thyroid')" class="seg-hint">
      US 样板：结果以 2D regions 写入标注；下方「US 2D 叠加预览」显示轮廓，OHIF 阅原图。
    </p>
    <p class="muted">完成后写入标注集（source=ai）；CT/MR 会尝试 DICOM SEG，US 不走 SEG。</p>
  </PageCard>
</template>

<style scoped>
.panel :deep(.page-card.padded) {
  padding: var(--space-md);
}
.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: var(--space-sm);
}
.lbl {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
.sel {
  width: 100%;
  padding: 4px 8px;
  font-size: var(--font-size-sm);
}
.btn {
  padding: 6px 12px;
  background: var(--color-clinical-accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  margin-bottom: var(--space-sm);
}
.btn:disabled {
  opacity: 0.5;
}
.status-line {
  font-size: var(--font-size-sm);
}
.seg-hint {
  font-size: var(--font-size-xs);
  color: var(--color-clinical-accent);
  line-height: 1.4;
  margin: var(--space-xs) 0;
}
.seg-ok {
  color: var(--color-success, #0a7);
}
.muted {
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}
</style>