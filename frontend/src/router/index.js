import { createRouter, createWebHistory } from 'vue-router'
import axios from 'axios'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
  },
  {
    path: '/',
    name: 'TaskList',
    component: () => import('../views/TaskList.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/tasks/new',
    name: 'NewTask',
    component: () => import('../views/NewTask.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/tasks/:id',
    name: 'TaskDetail',
    component: () => import('../views/TaskDetail.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/admin/settings',
    name: 'AdminSettings',
    component: () => import('../views/AdminSettings.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to, from, next) => {
  const token = localStorage.getItem('token')
  const extKey = to.query.key

  // 详情页带 key 参数时，清除旧 JWT，走免登录流程
  if (to.name === 'TaskDetail' && extKey) {
    localStorage.removeItem('token')
    localStorage.removeItem('username')
    localStorage.removeItem('is_admin')
    try {
      await axios.get(`/api/v1/tasks/${to.params.id}`, { params: { key: extKey } })
      sessionStorage.setItem('external_key', extKey)
      return next()
    } catch {
      sessionStorage.removeItem('external_key')
      return next('/login')
    }
  }

  if (to.meta.requiresAuth && !token) {
    next('/login')
  } else if (to.meta.requiresAdmin && localStorage.getItem('is_admin') !== 'true') {
    next('/')
  } else if (to.path === '/login' && token) {
    next('/')
  } else {
    next()
  }
})

export default router
