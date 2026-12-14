<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SearchView from './components/SearchView.vue'
import QaView from './components/QaView.vue'
import KeywordView from './components/KeywordView.vue'
import SummaryView from './components/SummaryView.vue'
import RecommendView from './components/RecommendView.vue'
import LoginView from './components/LoginView.vue'
import { api } from './api'

const activeTab = ref('search')
const loggedIn = ref(false)
const user = ref(null)

onMounted(() => {
  // 恢复登录态
  const token = localStorage.getItem('litreader_token')
  const userStr = localStorage.getItem('litreader_user')
  if (token && userStr) {
    user.value = JSON.parse(userStr)
    loggedIn.value = true
  }
})

function onLoginSuccess(userInfo) {
  user.value = userInfo
  loggedIn.value = true
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      confirmButtonText: '退出',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await api.logout()
  } catch {
    // 忽略登出接口异常，本地清除即可
  }
  localStorage.removeItem('litreader_token')
  localStorage.removeItem('litreader_user')
  loggedIn.value = false
  user.value = null
  activeTab.value = 'search'
  ElMessage.success('已退出登录')
}
</script>

<template>
  <LoginView v-if="!loggedIn" @login-success="onLoginSuccess" />

  <el-container v-else class="app-container">
    <el-header class="app-header">
      <div class="header-left">
        <el-icon class="logo-icon"><Reading /></el-icon>
        <div>
          <div class="app-title">智能文献阅读助手</div>
          <div class="app-subtitle">Academic Literature Reading Assistant</div>
        </div>
      </div>
      <div class="header-right">
        <span class="user-name">
          <el-icon><User /></el-icon>
          {{ user?.nickname || user?.username }}
        </span>
        <el-button size="small" @click="handleLogout">退出登录</el-button>
      </div>
    </el-header>

    <el-main class="app-main">
      <el-tabs v-model="activeTab" type="border-card" class="main-tabs">
        <el-tab-pane name="search">
          <template #label>
            <span class="tab-label"><el-icon><Search /></el-icon> 文献检索</span>
          </template>
          <SearchView />
        </el-tab-pane>

        <el-tab-pane name="qa">
          <template #label>
            <span class="tab-label"><el-icon><ChatDotRound /></el-icon> 智能问答</span>
          </template>
          <QaView />
        </el-tab-pane>

        <el-tab-pane name="keyword">
          <template #label>
            <span class="tab-label"><el-icon><Aim /></el-icon> 关键词提取</span>
          </template>
          <KeywordView />
        </el-tab-pane>

        <el-tab-pane name="summary">
          <template #label>
            <span class="tab-label"><el-icon><Document /></el-icon> 摘要生成</span>
          </template>
          <SummaryView />
        </el-tab-pane>

        <el-tab-pane name="recommend">
          <template #label>
            <span class="tab-label"><el-icon><Connection /></el-icon> 文献推荐</span>
          </template>
          <RecommendView />
        </el-tab-pane>
      </el-tabs>
    </el-main>

    <el-footer class="app-footer">
      《自然语言处理》课程期末项目 · 智能文献阅读助手（智能问答增强版）· 基于 FastAPI + Vue3 + MySQL
    </el-footer>
  </el-container>
</template>

<style scoped>
.app-container {
  height: 100vh;
  background: #f5f7fa;
}
.app-header {
  background: linear-gradient(135deg, #409eff, #337ecc);
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: #fff;
  padding: 0 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.12);
}
.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
}
.logo-icon {
  font-size: 32px;
}
.app-title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 1px;
}
.app-subtitle {
  font-size: 12px;
  opacity: 0.85;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.user-name {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #fff;
  font-size: 14px;
}
.app-main {
  padding: 16px 24px;
  overflow-y: auto;
}
.main-tabs {
  min-height: calc(100vh - 160px);
}
.tab-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.app-footer {
  text-align: center;
  color: #909399;
  font-size: 12px;
  line-height: 40px;
}
</style>
