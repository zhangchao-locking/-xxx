<script setup lang="ts">
import PageCard from '@/components/ui/PageCard.vue'
import SectionTitle from '@/components/ui/SectionTitle.vue'

defineProps<{
  title: string
  subtitle?: string
  noPadding?: boolean
}>()
</script>

<template>
  <PageCard class="clinical-shell" :no-padding="noPadding">
    <header class="shell-head">
      <SectionTitle>{{ title }}</SectionTitle>
      <p v-if="subtitle" class="subtitle">{{ subtitle }}</p>
      <div v-if="$slots.toolbar" class="toolbar">
        <slot name="toolbar" />
      </div>
    </header>
    <div v-if="$slots.alert" class="alert">
      <slot name="alert" />
    </div>
    <div class="shell-body">
      <slot />
    </div>
  </PageCard>
</template>

<style scoped>
.clinical-shell :deep(.page-card.padded) {
  padding: var(--space-xl);
}
.shell-head {
  margin-bottom: var(--space-lg);
}
.subtitle {
  margin: var(--space-sm) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
  line-height: var(--line-height-relaxed);
}
.toolbar {
  margin-top: var(--space-md);
}
.alert {
  margin-bottom: var(--space-md);
}
.shell-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}
</style>