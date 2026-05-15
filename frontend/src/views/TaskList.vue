<template>
  <div class="layout">
    <div class="dashboard-container">
      <!-- Header Card -->
      <div class="header-card">
        <div class="title-section">
          <h1>发货单智能比对系统</h1>
          <p>OCR识别发货单明细，与系统数据智能对比，生成差异报告</p>
        </div>
        <div class="header-right">
          <div class="delivery-input-group">
            <el-input
              v-model="deliveryNo"
              placeholder="输入单号快速查询"
              clearable
              style="width: 200px"
              @keyup.enter="handleCheckDelivery"
            />
            <button class="btn btn-primary" @click="handleCheckDelivery" :disabled="!deliveryNo.trim() || checking">
              {{ checking ? '查询中...' : '查询' }}
            </button>
          </div>
          <span class="username">{{ userStore.username }}</span>
          <button class="btn btn-primary" @click="$router.push('/tasks/new')">
            创建批量任务
          </button>
          <button v-if="userStore.isAdmin" class="btn btn-outline" @click="$router.push('/admin/settings')">
            设置
          </button>
          <button class="btn btn-outline" @click="handleLogout">
            退出
          </button>
        </div>
      </div>

      <!-- Stats Bar -->
      <div class="stats-bar">
        <div class="stat-badge">
          <div class="stat-item">
            <span class="stat-label">总任务数</span>
            <span class="stat-number">{{ taskStore.total }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">进行中</span>
            <span class="stat-number">{{ activeCount }}</span>
          </div>
          <div class="stat-item">
            <span class="stat-label">已完成</span>
            <span class="stat-number">{{ completedCount }}</span>
          </div>
        </div>
        <div class="filter-group">
          <el-select v-model="statusFilter" placeholder="全部状态" clearable style="width: 160px" @change="loadTasks">
            <el-option label="待处理" value="pending" />
            <el-option label="处理中" value="processing" />
            <el-option label="已完成" value="completed" />
            <el-option label="失败" value="failed" />
          </el-select>
        </div>
      </div>

      <!-- Task Table -->
      <div class="table-card">
        <div class="table-wrapper">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 70px">ID</th>
                <th style="width: 90px">类型</th>
                <th style="width: 100px">状态</th>
                <th style="width: 220px">进度</th>
                <th>创建时间</th>
                <th style="width: 100px">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="taskStore.loading">
                <td colspan="6" style="text-align: center; padding: 40px; color: #94a3b8;">
                  加载中...
                </td>
              </tr>
              <tr v-else-if="!taskStore.tasks.length">
                <td colspan="6" style="text-align: center; padding: 40px; color: #94a3b8;">
                  暂无任务
                </td>
              </tr>
              <tr v-for="task in taskStore.tasks" :key="task.id" :class="{ 'diff-row': task.status === 'failed' }">
                <td><strong>#{{ task.id }}</strong></td>
                <td>
                  <span :class="['type-tag', task.task_type === 'batch' ? 'type-batch' : 'type-single']">
                    {{ task.task_type === 'batch' ? '批量' : '单号' }}
                  </span>
                </td>
                <td>
                  <span :class="['status-tag', `status-${task.status}`]">
                    {{ statusLabel(task.status) }}
                  </span>
                </td>
                <td>
                  <div class="progress-cell">
                    <div class="progress-bar-bg">
                      <div
                        class="progress-bar-fill"
                        :class="{
                          'fill-success': task.status === 'completed',
                          'fill-error': task.status === 'failed'
                        }"
                        :style="{ width: (task.total_files ? Math.round(task.processed_files / task.total_files * 100) : 0) + '%' }"
                      />
                    </div>
                    <span class="progress-text">{{ task.processed_files }} / {{ task.total_files }}</span>
                  </div>
                </td>
                <td>{{ formatTime(task.created_at) }}</td>
                <td>
                  <div class="action-btns">
                    <button class="btn btn-sm btn-primary" @click="$router.push(`/tasks/${task.id}`)">
                      查看
                    </button>
                    <button
                      v-if="task.status === 'pending' || task.status === 'processing'"
                      class="btn btn-sm btn-danger"
                      @click="handleStop(task.id)"
                    >
                      停止
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div class="pagination-bar">
          <span class="page-info">共 {{ taskStore.total }} 条</span>
          <el-pagination
            v-model:current-page="page"
            :page-size="20"
            :total="taskStore.total"
            layout="prev, pager, next"
            @current-change="loadTasks"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '../stores/user'
import { useTaskStore } from '../stores/task'
import { taskApi } from '../api'
import { statusLabel } from '../utils/status'

const router = useRouter()
const userStore = useUserStore()
const taskStore = useTaskStore()

const statusFilter = ref('')
const page = ref(1)
const deliveryNo = ref('')
const checking = ref(false)
let pollTimer = null

const activeCount = computed(() =>
  taskStore.tasks.filter(t => t.status === 'processing' || t.status === 'pending').length
)
const completedCount = computed(() =>
  taskStore.tasks.filter(t => t.status === 'completed').length
)

const hasActiveTasks = computed(() =>
  taskStore.tasks.some(t => t.status === 'processing' || t.status === 'pending')
)

const formatTime = (t) => {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

const loadTasks = async () => {
  const params = { page: page.value, page_size: 20 }
  if (statusFilter.value) params.status = statusFilter.value
  await taskStore.fetchTasks(params)
  if (hasActiveTasks.value && !pollTimer) {
    pollTimer = setInterval(loadTasks, 5000)
  } else if (!hasActiveTasks.value && pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

const handleLogout = () => {
  userStore.logout()
  router.push('/login')
}

const handleStop = async (taskId) => {
  try {
    await ElMessageBox.confirm('确定要停止该任务吗？正在处理的文件将继续完成，但不会再处理新文件。', '停止任务', {
      confirmButtonText: '确定停止',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await taskApi.stop(taskId)
    ElMessage.success('任务已停止')
    loadTasks()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e.detail || '操作失败')
    }
  }
}

const handleCheckDelivery = async () => {
  const no = deliveryNo.value.trim()
  if (!no) return
  checking.value = true
  try {
    const res = await taskApi.checkDelivery(no)
    ElMessage.success('任务已创建，正在跳转...')
    router.push(`/tasks/${res.task_id}`)
  } catch (e) {
    ElMessage.error(e.detail || '查询失败')
  } finally {
    checking.value = false
  }
}

onMounted(loadTasks)

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.layout {
  min-height: 100vh;
  background: #f0f2f8;
  padding: 32px 24px;
}

.dashboard-container {
  max-width: 1600px;
  margin: 0 auto;
}

/* Header Card */
.header-card {
  background: white;
  border-radius: 28px;
  padding: 20px 28px;
  margin-bottom: 24px;
  box-shadow: 0 8px 20px rgba(0,0,0,0.02), 0 2px 6px rgba(0,0,0,0.05);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  border: 1px solid #eef2f6;
}

.title-section h1 {
  font-size: 1.6rem;
  font-weight: 700;
  background: linear-gradient(135deg, #1e2b3c, #2c4c6e);
  background-clip: text;
  -webkit-background-clip: text;
  color: transparent;
}

.title-section p {
  color: #5b6e8c;
  font-size: 0.9rem;
  margin-top: 4px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.username {
  color: #5b6e8c;
  font-size: 0.9rem;
  font-weight: 500;
}

.delivery-input-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* Buttons */
.btn {
  border: none;
  padding: 10px 24px;
  border-radius: 40px;
  font-weight: 600;
  font-size: 0.85rem;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
  font-family: 'Inter', sans-serif;
}
.btn-primary {
  background: #1f6392;
  color: white;
}
.btn-primary:hover {
  background: #0e4a70;
  transform: translateY(-1px);
}
.btn-outline {
  background: white;
  border: 1px solid #cbd5e1;
  color: #2c3e50;
}
.btn-outline:hover {
  background: #f8fafc;
}
.btn-danger {
  background: #e74c3c;
  color: white;
}
.btn-danger:hover {
  background: #c0392b;
  transform: translateY(-1px);
}
.btn-sm {
  padding: 6px 16px;
  font-size: 0.8rem;
}

.action-btns {
  display: flex;
  gap: 6px;
  align-items: center;
}

/* Stats Bar */
.stats-bar {
  background: #f1f5f9;
  border-radius: 20px;
  padding: 16px 24px;
  margin-bottom: 24px;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  justify-content: space-between;
  align-items: center;
}

.stat-badge {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
}

.stat-item {
  background: white;
  border-radius: 32px;
  padding: 6px 18px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
  font-weight: 500;
  font-size: 0.85rem;
}

.stat-label {
  color: #5f7f9e;
  margin-right: 8px;
}

.stat-number {
  color: #1f6392;
  font-weight: 700;
  font-size: 1.05rem;
}

/* Table Card */
.table-card {
  background: white;
  border-radius: 24px;
  box-shadow: 0 8px 20px rgba(0,0,0,0.05);
  overflow: hidden;
}

.table-wrapper {
  overflow-x: auto;
  padding: 0;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}

.data-table th {
  background: #f8fafd;
  color: #1e3a5f;
  font-weight: 600;
  padding: 14px 16px;
  border-bottom: 1px solid #e2edf2;
  text-align: left;
}

.data-table td {
  padding: 14px 16px;
  border-bottom: 1px solid #ecf3f9;
  vertical-align: middle;
  color: #334155;
}

.data-table tr:hover td {
  background: #f8fafc;
}

.data-table tr.diff-row {
  background-color: #fff4e6;
  border-left: 4px solid #f59e0b;
}

.data-table tr.diff-row td {
  background-color: #fff4e6;
  color: #b45b0b;
}

/* Type Tags */
.type-tag {
  display: inline-block;
  padding: 2px 12px;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 500;
}
.type-batch {
  background: #e0f2fe;
  color: #0369a1;
}
.type-single {
  background: #dcfce7;
  color: #15803d;
}

/* Status Tags */
.status-tag {
  display: inline-block;
  padding: 2px 12px;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 500;
}
.status-pending {
  background: #fef3c7;
  color: #92400e;
}
.status-processing {
  background: #dbeafe;
  color: #1e40af;
}
.status-completed {
  background: #dcfce7;
  color: #166534;
}
.status-failed {
  background: #fee2e2;
  color: #991b1b;
}
.status-stopped {
  background: #f1f5f9;
  color: #64748b;
}

/* Progress */
.progress-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.progress-bar-bg {
  flex: 1;
  height: 8px;
  background: #e2e8f0;
  border-radius: 20px;
  overflow: hidden;
  max-width: 120px;
}

.progress-bar-fill {
  height: 100%;
  background: #1f6392;
  border-radius: 20px;
  transition: width 0.4s ease;
}
.fill-success {
  background: #2c6e3c;
}
.fill-error {
  background: #dc2626;
}

.progress-text {
  font-size: 0.8rem;
  color: #94a3b8;
  white-space: nowrap;
}

/* Pagination */
.pagination-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  border-top: 1px solid #ecf3f9;
}

.page-info {
  font-size: 0.85rem;
  color: #94a3b8;
}

@media (max-width: 768px) {
  .layout {
    padding: 16px 12px;
  }
  .header-card {
    padding: 16px 20px;
  }
  .title-section h1 {
    font-size: 1.2rem;
  }
  .btn {
    padding: 8px 16px;
    font-size: 0.8rem;
  }
}
</style>
