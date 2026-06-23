<template>
  <div class="page-card" :class="{ padded: !noPadding }">
    <slot />
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ noPadding?: boolean }>(), { noPadding: false })
</script>

<style scoped>
.page-card {
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
}
.page-card.padded {
  padding: var(--space-lg);
}
</style>