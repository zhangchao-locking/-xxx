<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import IdentitySlot from '@/components/ui/IdentitySlot.vue'
import { usePortalAuth } from '@/composables/usePortalAuth'

const route = useRoute()
const { label, logout } = usePortalAuth('clinical')

const isFullscreen = computed(() => Boolean(route.meta.fullscreen))
const isWorklistDark = computed(
  () => route.name === 'clinicalWorklist' || route.name === 'clinicalWorkbench',
)
const pageTitle = computed(() => String(route.meta.title || '临床'))
const studyUid = computed(() => String(route.query.studyUID || ''))
</script>

<template>
  <div
    class="clinical-layout"
    :class="{ fullscreen: isFullscreen, 'clinical-layout--worklist-dark': isWorklistDark }"
  >
    <aside v-if="!isFullscreen" class="sidebar">
      <div class="sidebar-brand">
        <span class="brand-mark">临床工作台</span>
        <span class="brand-sub">影像云服务</span>
      </div>
      <nav class="sidebar-nav">
        <router-link to="/clinical/worklist">工作列表</router-link>
        <router-link to="/clinical/import">DICOM 导入</router-link>
        <router-link to="/clinical/viewer">影像浏览</router-link>
        <router-link to="/clinical/workbench">临床工作台</router-link>
      </nav>
      <router-link to="/" class="back-portal">← 返回门户</router-link>
    </aside>
    <div class="main-col">
      <header v-if="!isFullscreen" class="topbar">
        <div class="topbar-left">
          <router-link to="/" class="portal-link">门户</router-link>
          <span class="sep">/</span>
          <span class="ctx">{{ pageTitle }}</span>
          <span v-if="studyUid" class="study-ctx" :title="studyUid">
            Study {{ studyUid.slice(0, 28) }}…
          </span>
        </div>
        <IdentitySlot portal="clinical" :label="label">
          <button type="button" class="auth-btn" @click="logout">退出</button>
        </IdentitySlot>
      </header>
      <main
        class="content"
        :class="{
          'content--flush': isFullscreen,
          'content--workbench': route.name === 'clinicalWorkbench',
        }"
      >
        <router-view />
      </main>
    </div>
  </div>
</template>

<style scoped>
.clinical-layout {
  min-height: 100vh;
  display: flex;
  background: var(--color-bg-page);
}
.clinical-layout.fullscreen .main-col {
  width: 100%;
}
.sidebar {
  width: var(--sidebar-width-clinical);
  flex-shrink: 0;
  background: var(--color-bg-sidebar-clinical);
  color: #fff;
  display: flex;
  flex-direction: column;
  padding: var(--space-lg) 0;
  box-shadow: 2px 0 8px rgba(15, 23, 42, 0.12);
}
.sidebar-brand {
  padding: 0 var(--space-lg) var(--space-lg);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  margin-bottom: var(--space-md);
}
.brand-mark {
  display: block;
  font-weight: var(--font-weight-semibold);
  font-size: var(--font-size-md);
  color: #f8fafc;
}
.brand-sub {
  display: block;
  margin-top: var(--space-xs);
  font-size: var(--font-size-xs);
  color: rgba(255, 255, 255, 0.45);
}
.sidebar-nav {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 2px;
}
.sidebar-nav a {
  padding: 11px var(--space-lg);
  color: rgba(255, 255, 255, 0.72);
  text-decoration: none;
  font-size: var(--font-size-base);
  border-left: 3px solid transparent;
  transition: background 0.15s, color 0.15s;
}
.sidebar-nav a.router-link-active {
  color: #fff;
  background: var(--color-bg-sidebar-clinical-active);
  border-left-color: var(--color-clinical-accent);
}
.sidebar-nav a:hover:not(.router-link-active) {
  color: #fff;
  background: var(--color-bg-sidebar-clinical-hover);
}
.back-portal {
  padding: var(--space-md) var(--space-lg);
  font-size: var(--font-size-xs);
  color: rgba(255, 255, 255, 0.45);
  text-decoration: none;
}
.back-portal:hover {
  color: #fff;
}
.main-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.topbar {
  height: var(--topbar-height);
  background: var(--color-bg-elevated);
  border-bottom: 1px solid var(--color-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 var(--space-xl);
  box-shadow: var(--shadow-sm);
}
.topbar-left {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  min-width: 0;
}
.portal-link {
  color: var(--color-clinical-accent);
  text-decoration: none;
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
}
.portal-link:hover {
  color: var(--color-clinical-accent-hover);
}
.sep {
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}
.ctx {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  font-weight: var(--font-weight-semibold);
}
.study-ctx {
  margin-left: var(--space-md);
  padding: 4px 10px;
  font-size: var(--font-size-xs);
  font-family: ui-monospace, monospace;
  color: var(--color-text-secondary);
  background: var(--color-clinical-accent-soft);
  border-radius: var(--radius-sm);
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.auth-btn {
  font-size: var(--font-size-xs);
  color: var(--color-clinical-accent);
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 5px 12px;
  cursor: pointer;
}
.auth-btn:hover {
  background: var(--color-bg-hover);
}
.content {
  flex: 1;
  padding: var(--space-xl);
  overflow: auto;
  background: var(--color-bg-page);
}
.content--flush {
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* 工作列表全页深色：与 OHIF 阅片区统一，避免浅顶栏割裂 */
.clinical-layout--worklist-dark {
  background: #0f1419;
}
.clinical-layout--worklist-dark .topbar {
  background: #161c24;
  border-bottom-color: #2e3a4a;
  box-shadow: none;
}
.clinical-layout--worklist-dark .ctx {
  color: #e8edf4;
}
.clinical-layout--worklist-dark .sep,
.clinical-layout--worklist-dark .study-ctx {
  color: #9eb0c4;
  background: #1a222d;
}
.clinical-layout--worklist-dark .content {
  padding: 0;
  overflow: hidden;
  background: #0f1419;
}
.clinical-layout--worklist-dark .content--workbench {
  padding: var(--space-sm) var(--space-md);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
</style>