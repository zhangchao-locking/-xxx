<script setup lang="ts">
import IdentitySlot from '@/components/ui/IdentitySlot.vue'
import { usePortalAuth } from '@/composables/usePortalAuth'

const { label, logout } = usePortalAuth('patient')
</script>

<template>
  <div class="patient-layout">
    <header class="header">
      <router-link to="/patient/exams" class="brand">患者服务</router-link>
      <nav>
        <router-link to="/patient/exams">我的检查</router-link>
        <router-link to="/patient/reports">我的报告</router-link>
        <router-link to="/patient/login">切换身份</router-link>
      </nav>
      <div class="header-right">
        <router-link to="/" class="portal">门户</router-link>
        <IdentitySlot portal="patient" :label="label">
          <button type="button" class="auth-btn" @click="logout">退出</button>
        </IdentitySlot>
      </div>
    </header>
    <main class="main">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.patient-layout {
  min-height: 100vh;
  background: var(--color-patient-accent-soft);
  display: flex;
  flex-direction: column;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 var(--space-xl);
  height: 56px;
  background: var(--color-bg-elevated);
  border-bottom: 2px solid var(--color-patient-accent);
  gap: var(--space-md);
  box-shadow: var(--shadow-sm);
}
.brand {
  font-weight: var(--font-weight-semibold);
  color: var(--color-patient-accent);
  text-decoration: none;
  font-size: var(--font-size-md);
}
nav {
  display: flex;
  gap: var(--space-xl);
  flex: 1;
  justify-content: center;
}
nav a {
  color: var(--color-text-secondary);
  text-decoration: none;
  font-size: var(--font-size-base);
  padding: 8px 4px;
}
nav a.router-link-active {
  color: var(--color-patient-accent);
  font-weight: var(--font-weight-semibold);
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
.main {
  flex: 1;
  padding: var(--space-2xl) var(--space-xl);
  max-width: var(--content-max-patient);
  margin: 0 auto;
  width: 100%;
  box-sizing: border-box;
}
.auth-btn {
  font-size: var(--font-size-xs);
  color: var(--color-patient-accent);
  background: none;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 5px 12px;
  cursor: pointer;
}
</style>