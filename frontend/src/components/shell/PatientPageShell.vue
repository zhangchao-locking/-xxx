<script setup lang="ts">
import PageCard from '@/components/ui/PageCard.vue'

defineProps<{
  title: string
  subtitle?: string
}>()
</script>

<template>
  <PageCard class="patient-shell">
    <h1 class="title">{{ title }}</h1>
    <p v-if="subtitle" class="subtitle">{{ subtitle }}</p>
    <div v-if="$slots.toolbar" class="toolbar">
      <slot name="toolbar" />
    </div>
    <div v-if="$slots.alert" class="alert">
      <slot name="alert" />
    </div>
    <div class="body">
      <slot />
    </div>
  </PageCard>
</template>

<style scoped>
.patient-shell :deep(.page-card.padded) {
  padding: var(--space-2xl);
}
.title {
  margin: 0 0 var(--space-sm);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
.subtitle {
  margin: 0 0 var(--space-lg);
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  line-height: var(--line-height-relaxed);
}
.toolbar {
  margin-bottom: var(--space-lg);
}
.alert {
  margin-bottom: var(--space-md);
}
.body {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}
</style>