import axios from 'axios'

// 后端 API 地址，可在此统一修改
const BASE_URL = 'http://127.0.0.1:8000/api'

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
}

export default api
