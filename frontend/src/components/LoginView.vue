<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../api'

const emit = defineEmits(['login-success'])

const mode = ref('login') // login / register
const loading = ref(false)

const form = reactive({
  username: '',
  password: '',
  nickname: '',
})

// ---- 记住账号：本地记录最近登录过的账号，下次可直接点选 ----
const ACCOUNTS_KEY = 'litreader_accounts'
const LAST_USER_KEY = 'litreader_last_user'
const REMEMBER_KEY = 'litreader_remember'
const MAX_ACCOUNTS = 4

const accounts = ref([])          // [{ username, nickname, lastLogin }]
const rememberMe = ref(true)      // 记住账号（下次自动填入用户名，不保存密码）
const pwdRef = ref(null)

function readJSON(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback
  } catch {
    return fallback
  }
}

function loadAccounts() {
  const saved = readJSON(ACCOUNTS_KEY, [])
  accounts.value = Array.isArray(saved) ? saved : []
  rememberMe.value = readJSON(REMEMBER_KEY, true)
}

function persistAccounts() {
  localStorage.setItem(ACCOUNTS_KEY, JSON.stringify(accounts.value.slice(0, MAX_ACCOUNTS)))
}

/** 登录/注册成功后把账号记入"最近登录"（只记用户名与昵称，绝不存密码） */
function rememberAccount(user) {
  const item = {
    username: user.username,
    nickname: user.nickname || '',
    lastLogin: Date.now(),
  }
  accounts.value = [item, ...accounts.value.filter((a) => a.username !== item.username)]
    .slice(0, MAX_ACCOUNTS)
  persistAccounts()
  localStorage.setItem(REMEMBER_KEY, JSON.stringify(rememberMe.value))
  if (rememberMe.value) {
    localStorage.setItem(LAST_USER_KEY, item.username)
  } else {
    localStorage.removeItem(LAST_USER_KEY)
  }
}

/** 点击历史账号：填入用户名，光标直接跳到密码框 */
function pickAccount(item) {
  mode.value = 'login'
  form.username = item.username
  form.password = ''
  nextTick(() => pwdRef.value?.focus())
}

function removeAccount(item, event) {
  event?.stopPropagation()
  accounts.value = accounts.value.filter((a) => a.username !== item.username)
  persistAccounts()
  if (localStorage.getItem(LAST_USER_KEY) === item.username) {
    localStorage.removeItem(LAST_USER_KEY)
  }
  if (!accounts.value.length) {
    localStorage.removeItem(ACCOUNTS_KEY)
  }
}

function clearAccounts() {
  accounts.value = []
  localStorage.removeItem(ACCOUNTS_KEY)
  localStorage.removeItem(LAST_USER_KEY)
  form.username = ''
  form.password = ''
  ElMessage.success('已清除账号记录')
}

function onRememberChange(val) {
  localStorage.setItem(REMEMBER_KEY, JSON.stringify(val))
  if (val && accounts.value.length) {
    localStorage.setItem(LAST_USER_KEY, accounts.value[0].username)
  } else if (!val) {
    localStorage.removeItem(LAST_USER_KEY)
  }
}

function formatLastLogin(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

onMounted(() => {
  loadAccounts()
  // 勾选了"记住账号"时自动填入上次登录的用户名
  const lastUser = localStorage.getItem(LAST_USER_KEY)
  if (rememberMe.value && lastUser) {
    form.username = lastUser
    nextTick(() => pwdRef.value?.focus())
  }
})

function toggleMode() {
  mode.value = mode.value === 'login' ? 'register' : 'login'
  form.password = ''
}

async function submit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请填写用户名和密码')
    return
  }
  if (mode.value === 'register' && form.password.length < 6) {
    ElMessage.warning('密码长度至少 6 位')
    return
  }
  loading.value = true
  try {
    if (mode.value === 'register') {
      await api.register({
        username: form.username,
        password: form.password,
        nickname: form.nickname,
      })
      rememberAccount({ username: form.username, nickname: form.nickname })
      ElMessage.success('注册成功，请登录')
      toggleMode()
    } else {
      const res = await api.login({
        username: form.username,
        password: form.password,
      })
      localStorage.setItem('litreader_token', res.token)
      localStorage.setItem('litreader_user', JSON.stringify(res))
      rememberAccount(res)
      ElMessage.success('登录成功')
      emit('login-success', res)
    }
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>


<template>
  <div class="login-wrapper">
    <el-card class="login-card" shadow="always">
      <div class="login-header">
        <div class="login-logo">
          <el-icon :size="36"><Reading /></el-icon>
        </div>
        <div class="login-title">智能文献阅读助手</div>
        <div class="login-subtitle">Academic Literature Reading Assistant</div>
      </div>

      <el-form @submit.prevent="submit" label-position="top">
        <el-form-item label="用户名">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            :prefix-icon="'User'"
            clearable
            @keyup.enter="submit"
          />
          <!-- 最近登录过的账号：点一下即可填入 -->
          <div v-if="mode === 'login' && accounts.length" class="account-history">
            <span class="history-label">最近登录</span>
            <el-tooltip
              v-for="a in accounts"
              :key="a.username"
              :content="`账号 ${a.username} · 上次登录 ${formatLastLogin(a.lastLogin)}`"
              placement="top"
            >
              <el-tag
                class="account-chip"
                size="small"
                :closable="true"
                @click="pickAccount(a)"
                @close="removeAccount(a, $event)"
              >
                {{ a.nickname || a.username }}
              </el-tag>
            </el-tooltip>
            <el-link type="info" :underline="false" class="clear-link" @click="clearAccounts">
              清除
            </el-link>
          </div>
        </el-form-item>

        <el-form-item v-if="mode === 'register'" label="昵称">
          <el-input
            v-model="form.nickname"
            placeholder="可选，展示用昵称"
            clearable
          />
        </el-form-item>

        <el-form-item label="密码">
          <el-input
            ref="pwdRef"
            v-model="form.password"
            type="password"
            placeholder="请输入密码（至少 6 位）"
            show-password
            @keyup.enter="submit"
          />
        </el-form-item>

        <div v-if="mode === 'login'" class="remember-row">
          <el-checkbox v-model="rememberMe" @change="onRememberChange">
            记住账号
          </el-checkbox>
          <span class="remember-tip">下次自动填入用户名（不保存密码）</span>
        </div>

        <el-button
          type="primary"
          class="login-btn"
          :loading="loading"
          @click="submit"
        >
          {{ mode === 'login' ? '登 录' : '注 册' }}
        </el-button>

        <div class="login-switch">
          {{ mode === 'login' ? '还没有账号？' : '已有账号？' }}
          <el-link type="primary" @click="toggleMode">
            {{ mode === 'login' ? '立即注册' : '去登录' }}
          </el-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.login-wrapper {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1c3d6e 0%, #2b6cb0 50%, #409eff 100%);
}
.login-card {
  width: 400px;
  border-radius: 12px;
  padding: 8px 12px;
}
.login-header {
  text-align: center;
  margin-bottom: 24px;
}
.login-logo {
  color: #409eff;
  margin-bottom: 8px;
}
.login-title {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}
.login-subtitle {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
.login-btn {
  width: 100%;
  margin-top: 8px;
}
.account-history {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
  line-height: 1.2;
}
.history-label {
  font-size: 12px;
  color: #909399;
}
.account-chip {
  cursor: pointer;
  transition: all 0.15s;
}
.account-chip:hover {
  color: #409eff;
  border-color: #409eff;
}
.clear-link {
  font-size: 12px;
}
.remember-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: -4px 0 12px;
}
.remember-tip {
  font-size: 12px;
  color: #909399;
}
.login-switch {
  text-align: center;
  margin-top: 16px;
  font-size: 13px;
  color: #606266;
}
</style>
