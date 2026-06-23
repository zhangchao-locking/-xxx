<template>
  <p class="empty"><slot /></p>
</template>

<style scoped>
.empty {
  margin: var(--space-lg) 0;
  text-align: center;
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}
</style>