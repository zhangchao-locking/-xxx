<script setup lang="ts">
import IdentitySlot from '@/components/ui/IdentitySlot.vue'
import { usePortalAuth } from '@/composables/usePortalAuth'

const { label, logout } = usePortalAuth('research')
</script>

<template>
  <div class="research-layout">
    <header class="header">
      <router-link to="/research" class="brand">科研数据平台</router-link>
      <nav class="nav">
        <router-link to="/research">首页</router-link>
        <router-link to="/research/datasets">数据集</router-link>
        <router-link to="/research/cases">病例筛选</router-link>
        <router-link to="/research/experiments">实验</router-link>
        <router-link to="/research/auto-research">自动科研</router-link>
        <router-link to="/research/literature">论文/文献</router-link>
      </nav>
      <div class="header-right">
        <router-link to="/" class="portal">门户</router-link>
        <IdentitySlot portal="research" :label="label">
          <button type="button" class="auth-btn" @click="logout">退出</button>
        </IdentitySlot>
      </div>
    </header>
    <main class="main"><router-view /></main>
  </div>
</template>

<style scoped>
.research-layout {
  min-height: 100vh;
  background: var(--color-bg-page);
  display: flex;
  flex-direction: column;
}
.header {
  display: flex;
  align-items: center;
  gap: var(--space-lg);
  padding: 0 var(--space-xl);
  height: var(--topbar-height);
  background: var(--color-bg-elevated);
  border-bottom: 1px solid var(--color-border);
  box-shadow: var(--shadow-sm);
}
.brand {
  font-weight: var(--font-weight-semibold);
  color: var(--color-research-accent);
  text-decoration: none;
  font-size: var(--font-size-md);
  white-space: nowrap;
}
.nav {
  display: flex;
  gap: var(--space-md);
  flex: 1;
  justify-content: center;
  flex-wrap: wrap;
}
.nav a {
  color: var(--color-text-secondary);
  text-decoration: none;
  font-size: var(--font-size-sm);
  padding: 6px 10px;
  border-radius: var(--radius-sm);
}
.nav a.router-link-active {
  color: var(--color-research-accent);
  font-weight: var(--font-weight-semibold);
  background: var(--color-research-accent-soft);
}
.nav a:hover:not(.router-link-active) {
  background: var(--color-bg-hover);
}
.header-right {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}
.portal {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
  text-decoration: none;
}
.portal:hover {
  color: var(--color-research-accent);
}
.main {
  flex: 1;
  padding: var(--space-xl);
  max-width: var(--content-max-research);
  margin: 0 auto;
  width: 100%;
  box-sizing: border-box;
}
.auth-btn {
  font-size: var(--font-size-xs);
  color: var(--color-research-accent);
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 5px 12px;
  cursor: pointer;
}
</style>