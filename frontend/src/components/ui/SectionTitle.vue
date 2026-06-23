<template>
  <h3 class="section-title"><slot /></h3>
</template>

<style scoped>
.section-title {
  margin: 0 0 var(--space-sm);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
</style>