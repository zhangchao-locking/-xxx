<script setup lang="ts">
/** Reserved for Bearer / SSO: user label + switch/logout slot */
defineProps<{
  label?: string
  portal?: 'clinical' | 'patient' | 'research'
}>()
</script>

<template>
  <div class="identity-slot" :data-portal="portal">
    <span v-if="label" class="label">{{ label }}</span>
    <slot />
  </div>
</template>

<style scoped>
.identity-slot {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
}
.label {
  padding: 4px 10px;
  background: var(--color-border-light);
  border-radius: var(--radius-sm);
}
</style>