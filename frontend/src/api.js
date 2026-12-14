import axios from 'axios'

// 后端 API 地址，可在此统一修改
// 智能问答版使用 8001 端口，与原项目（8000）错开，两套可同时运行
const BASE_URL = 'http://127.0.0.1:8001/api'

const http = axios.create({
  baseURL: BASE_URL,
  timeout: 60000,
})

// 请求拦截：自动附带登录 token
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('litreader_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 统一错误处理
http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const msg = err.response?.data?.detail || err.message || '请求失败'
    return Promise.reject(new Error(msg))
  }
)

export const api = {
  // 用户认证
  register(params) {
    return http.post('/auth/register', params)
  },
  login(params) {
    return http.post('/auth/login', params)
  },
  logout() {
    return http.post('/auth/logout')
  },
  me() {
    return http.get('/auth/me')
  },
  // 文献语义检索
  search(params) {
    return http.post('/search', params)
  },
  // 关键词提取
  keywords(params) {
    return http.post('/keywords', params)
  },
  // 摘要生成
  summary(params) {
    return http.post('/summary', params)
  },
  // 文献推荐
  recommend(params) {
    return http.post('/recommend', params)
  },
  // 文献列表
  listDocuments(params) {
    return http.get('/documents', { params })
  },
  // 文献详情（含相似文献）
  getDocument(id, relatedK = 5) {
    return http.get(`/documents/${id}`, { params: { related_k: relatedK } })
  },
  // 智能问答（RAG）
  askQa(params) {
    return http.post('/qa/ask', params)
  },
  qaHistory(limit = 10) {
    return http.get('/qa/history', { params: { limit } })
  },
  // 知识库管理
  listKb(params) {
    return http.get('/kb', { params })
  },
  addKb(params) {
    return http.post('/kb', params)
  },
  deleteKb(id) {
    return http.delete(`/kb/${id}`)
  },
  rebuildKb() {
    return http.post('/kb/rebuild')
  },
  kbStats() {
    return http.get('/kb/stats')
  },
}

export default api
