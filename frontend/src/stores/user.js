import { defineStore } from 'pinia'
import { authApi } from '../api'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    username: localStorage.getItem('username') || '',
    isAdmin: localStorage.getItem('is_admin') === 'true',
  }),
  getters: {
    isLoggedIn: (state) => !!state.token,
  },
  actions: {
    async login(username, password) {
      const data = await authApi.login(username, password)
      this.token = data.token
      this.username = data.username
      this.isAdmin = data.is_admin || false
      localStorage.setItem('token', data.token)
      localStorage.setItem('username', data.username)
      localStorage.setItem('is_admin', data.is_admin ? 'true' : 'false')
      return data
    },
    async register(username, password) {
      const data = await authApi.register(username, password)
      this.token = data.token
      this.username = data.username
      this.isAdmin = data.is_admin || false
      localStorage.setItem('token', data.token)
      localStorage.setItem('username', data.username)
      localStorage.setItem('is_admin', data.is_admin ? 'true' : 'false')
      return data
    },
    logout() {
      this.token = ''
      this.username = ''
      this.isAdmin = false
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      localStorage.removeItem('is_admin')
    },
  },
})
