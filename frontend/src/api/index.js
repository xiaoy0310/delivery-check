import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
})

// 请求拦截：自动添加token或外部访问key
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  const extKey = sessionStorage.getItem('external_key')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  } else if (extKey) {
    config.params = { ...config.params, key: extKey }
  }
  return config
})

// 响应拦截：统一错误处理
api.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    if (error.response?.status === 401) {
      const extKey = sessionStorage.getItem('external_key')
      if (extKey) {
        // 外部访问 key 失效，清除并跳转登录
        sessionStorage.removeItem('external_key')
      }
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      const { default: router } = await import('../router')
      router.push('/login')
    }
    // blob响应需要解析为JSON
    if (error.response?.data instanceof Blob) {
      try {
        const text = await error.response.data.text()
        const data = JSON.parse(text)
        return Promise.reject(data)
      } catch {
        return Promise.reject({ detail: '请求失败' })
      }
    }
    return Promise.reject(error.response?.data || error)
  }
)

// 认证
export const authApi = {
  login: (username, password) => api.post('/auth/login', { username, password }),
  register: (username, password) => api.post('/auth/register', { username, password }),
}

// 任务
export const taskApi = {
  list: (params) => api.get('/tasks', { params }),
  get: (id) => api.get(`/tasks/${id}`),
  createBatch: (folderPath) => api.post('/tasks/batch', { folder_path: folderPath }),
  uploadFiles: (formData, onProgress) => api.post('/tasks/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 600000,
    onUploadProgress: onProgress,
  }),
  checkDelivery: (deliveryNo) => api.post('/tasks/check-delivery', { delivery_no: deliveryNo }),
  getResults: (id) => api.get(`/tasks/${id}/results`),
  stop: (id) => api.post(`/tasks/${id}/stop`),
}

// 外部系统
export const deliveryApi = {
  check: (deliveryNos, apiKey) =>
    api.post('/delivery/check', { delivery_nos: deliveryNos }, {
      headers: { 'X-API-Key': apiKey },
    }),
}

// 管理设置
export const settingsApi = {
  list: () => api.get('/settings'),
  update: (key, value) => api.put(`/settings/${key}`, { value }),
}

// 图片URL（用于需要直接 URL 的场景，如下载链接）
export const getImageUrl = (taskId, deliveryNo, filename) => {
  const extKey = sessionStorage.getItem('external_key')
  const base = `/api/v1/tasks/${taskId}/images/${deliveryNo}/${filename}`
  return extKey ? `${base}?key=${extKey}` : base
}

// 导出
export const exportApi = {
  byResult: (id) => api.get(`/results/${id}/export`, { responseType: 'blob' }),
  byTask: (taskId) => api.get(`/results/task/${taskId}/export`, { responseType: 'blob' }),
}

export default api
