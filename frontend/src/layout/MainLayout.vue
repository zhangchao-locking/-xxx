<template>
  <div class="layout">
    <header class="header">
      <div class="brand">医学影像平台</div>
      <nav class="nav">
        <router-link to="/data/import">导入</router-link>
        <router-link to="/data/patients">工作列表</router-link>
        <router-link to="/clinical/workbench">临床工作台</router-link>
        <router-link to="/patient/login">患者端</router-link>
        <router-link to="/research">科研端</router-link>
      </nav>
    </header>
    <main class="main">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 52px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
}
.brand {
  font-weight: 600;
  color: #303133;
}
.nav {
  display: flex;
  gap: 16px;
}
.nav a {
  color: #606266;
  text-decoration: none;
  font-size: 14px;
}
.nav a.router-link-active {
  color: #409eff;
  font-weight: 500;
}
.main {
  flex: 1;
  padding: 20px;
}
</style>