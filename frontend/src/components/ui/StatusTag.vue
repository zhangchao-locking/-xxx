<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'default' | 'success' | 'warning' | 'error' | 'info'
  }>(),
  { variant: 'default' },
)
</script>

<template>
  <span class="status-tag" :class="variant"><slot /></span>
</template>

<style scoped>
.status-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
}
.default {
  background: var(--color-border-light);
  color: var(--color-text-secondary);
}
.success {
  background: var(--color-msg-success-bg);
  color: var(--color-success);
}
.warning {
  background: var(--color-msg-warning-bg);
  color: var(--color-warning);
}
.error {
  background: var(--color-msg-error-bg);
  color: var(--color-error);
}
.info {
  background: var(--color-clinical-accent-soft);
  color: var(--color-clinical-accent);
}
</style>