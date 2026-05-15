import { defineStore } from 'pinia'
import { taskApi } from '../api'

export const useTaskStore = defineStore('task', {
  state: () => ({
    tasks: [],
    total: 0,
    currentTask: null,
    results: [],
    loading: false,
  }),
  actions: {
    async fetchTasks(params = {}) {
      this.loading = true
      try {
        const data = await taskApi.list(params)
        this.tasks = data.items
        this.total = data.total
      } finally {
        this.loading = false
      }
    },
    async fetchTask(id) {
      this.loading = true
      try {
        this.currentTask = await taskApi.get(id)
      } finally {
        this.loading = false
      }
    },
    async fetchResults(taskId) {
      this.loading = true
      try {
        this.results = await taskApi.getResults(taskId)
      } finally {
        this.loading = false
      }
    },
    async createBatch(folderPath) {
      const task = await taskApi.createBatch(folderPath)
      return task
    },
    async uploadFiles(formData, onProgress) {
      const task = await taskApi.uploadFiles(formData, onProgress)
      return task
    },
  },
})
