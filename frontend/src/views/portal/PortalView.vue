<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()

function goPatient() {
  router.push('/patient/login')
}
function goClinical() {
  router.push('/clinical/login')
}
function goResearch() {
  router.push('/research/login')
}
</script>

<template>
  <div class="portal">
    <header class="hero">
      <div class="hero-inner">
        <p class="eyebrow">Medical Imaging Platform</p>
        <h1 class="logo">医学影像智能平台</h1>
        <p class="tagline">面向患者、临床与科研的一体化影像服务入口</p>
      </div>
    </header>

    <section class="cards" aria-label="工作空间入口">
      <article class="card card-patient" @click="goPatient">
        <div class="card-head">
          <span class="card-icon" aria-hidden="true">患</span>
          <h2>患者服务</h2>
        </div>
        <p class="card-desc">查看检查与正式报告，安全浏览影像，简洁易用。</p>
        <button type="button" class="cta" @click.stop="goPatient">进入患者端</button>
      </article>
      <article class="card card-clinical" @click="goClinical">
        <div class="card-head">
          <span class="card-icon" aria-hidden="true">临</span>
          <h2>临床工作</h2>
        </div>
        <p class="card-desc">工作列表、阅片、标注与报告，高信息密度工作台。</p>
        <button type="button" class="cta" @click.stop="goClinical">进入临床端</button>
      </article>
      <article class="card card-research" @click="goResearch">
        <div class="card-head">
          <span class="card-icon" aria-hidden="true">研</span>
          <h2>科研平台</h2>
        </div>
        <p class="card-desc">数据集、病例入组、实验与文献，数据管理后台。</p>
        <button type="button" class="cta" @click.stop="goResearch">进入科研端</button>
      </article>
    </section>

    <section class="capabilities">
      <p>DICOM 归档 · OHIF 阅片 · 结构化报告 · 患者同步 · 科研数据集</p>
    </section>

    <footer class="foot">
      <span>内网演示环境 · v0.1</span>
    </footer>
  </div>
</template>

<style scoped>
.portal {
  min-height: 100vh;
  background: linear-gradient(180deg, #141c2b 0%, var(--color-bg-page) 42%, #0a101c 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: var(--space-4xl) var(--space-xl) var(--space-3xl);
}
.hero {
  width: 100%;
  max-width: 720px;
  text-align: center;
  margin-bottom: var(--space-4xl);
}
.eyebrow {
  margin: 0 0 var(--space-md);
  font-size: var(--font-size-xs);
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-text-muted);
}
.logo {
  margin: 0;
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
  line-height: var(--line-height-tight);
}
.tagline {
  margin: var(--space-lg) 0 0;
  font-size: var(--font-size-md);
  color: var(--color-text-secondary);
  line-height: var(--line-height-relaxed);
}
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: var(--space-xl);
  max-width: 1040px;
  width: 100%;
}
.card {
  background: var(--color-bg-elevated);
  border-radius: var(--radius-lg);
  padding: var(--space-2xl);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-card);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  transition: box-shadow 0.2s, transform 0.15s, border-color 0.2s;
}
.card:hover {
  box-shadow: var(--shadow-elevated);
  transform: translateY(-3px);
}
.card-head {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}
.card-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-md);
  font-weight: var(--font-weight-semibold);
  color: #fff;
}
.card-patient .card-icon {
  background: var(--color-portal-patient);
}
.card-clinical .card-icon {
  background: var(--color-portal-clinical);
}
.card-research .card-icon {
  background: var(--color-portal-research);
}
.card h2 {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
.card-desc {
  margin: 0;
  flex: 1;
  font-size: var(--font-size-base);
  color: var(--color-text-muted);
  line-height: var(--line-height-relaxed);
}
.card-patient {
  border-top: 4px solid var(--color-portal-patient);
}
.card-clinical {
  border-top: 4px solid var(--color-portal-clinical);
}
.card-research {
  border-top: 4px solid var(--color-portal-research);
}
.cta {
  width: 100%;
  padding: 12px var(--space-lg);
  border: none;
  border-radius: var(--radius-md);
  color: #fff;
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  margin-top: var(--space-sm);
}
.card-patient .cta {
  background: var(--color-portal-patient);
}
.card-clinical .cta {
  background: var(--color-portal-clinical);
}
.card-research .cta {
  background: var(--color-portal-research);
}
.capabilities {
  margin-top: var(--space-4xl);
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}
.foot {
  margin-top: auto;
  padding-top: var(--space-3xl);
  font-size: var(--font-size-xs);
  color: var(--color-text-disabled);
}
</style>