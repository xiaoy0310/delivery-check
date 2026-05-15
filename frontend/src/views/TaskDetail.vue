<template>
  <div class="layout">
    <div class="dashboard-container">
      <!-- Header Card -->
      <div class="header-card">
        <div class="title-section">
          <h1>发货单智能比对 · 任务 #{{ taskStore.currentTask?.id }}</h1>
          <p v-if="isExternalAccess">对比结果预览</p>
          <p v-else>仅展示异常数据 | 勾选差异行后点击"核实无误"修正 | 导出Excel报告</p>
        </div>
        <div class="action-buttons">
          <template v-if="!isExternalAccess">
            <button class="btn btn-success" @click="batchMarkVerified" :disabled="!selectedRows.length">
              核实无误 ({{ selectedRows.length }})
            </button>
            <button class="btn btn-primary" @click="handleExport" :disabled="exporting">
              {{ exporting ? '导出中...' : '导出Excel' }}
            </button>
            <button class="btn btn-outline" @click="$router.push('/')">
              返回列表
            </button>
          </template>
          <button class="btn btn-info" @click="toggleShowAll">
            {{ showAll ? '仅展示异常' : '展示全部明细' }}
          </button>
        </div>
      </div>

      <!-- Progress Info -->
      <div class="progress-card" v-if="taskStore.currentTask">
        <div class="progress-info">
          <div class="progress-item">
            <span class="p-label">类型</span>
            <span :class="['type-tag', taskStore.currentTask.task_type === 'batch' ? 'type-batch' : 'type-single']">
              {{ taskStore.currentTask.task_type === 'batch' ? '批量' : '单号' }}
            </span>
          </div>
          <div class="progress-item">
            <span class="p-label">状态</span>
            <span :class="['status-tag', `status-${taskStore.currentTask.status}`]">
              {{ statusLabel(taskStore.currentTask.status) }}
            </span>
          </div>
          <div class="progress-item">
            <span class="p-label">进度</span>
            <div class="progress-bar-bg" style="width: 160px">
              <div
                class="progress-bar-fill"
                :class="{
                  'fill-success': taskStore.currentTask.status === 'completed',
                  'fill-error': taskStore.currentTask.status === 'failed'
                }"
                :style="{ width: progressPercent + '%' }"
              />
            </div>
            <span class="progress-text">{{ taskStore.currentTask.processed_files }} / {{ taskStore.currentTask.total_files }}</span>
          </div>
          <div class="progress-item" v-if="taskStore.currentTask.error_message">
            <span class="p-label">错误</span>
            <span class="error-msg">{{ taskStore.currentTask.error_message }}</span>
          </div>
        </div>
      </div>

      <!-- Tabs -->
      <div class="tabs-container">
        <div class="tabs">
          <button :class="['tab-btn', { active: activeTab === 'detail' }]" @click="activeTab = 'detail'">
            明细对比
          </button>
          <button :class="['tab-btn', { active: activeTab === 'summary' }]" @click="activeTab = 'summary'">
            汇总统计
          </button>
          <button :class="['tab-btn', { active: activeTab === 'totals' }]" @click="activeTab = 'totals'">
            单据总数对比
          </button>
        </div>

        <!-- Detail Tab -->
        <div v-show="activeTab === 'detail'" class="tab-content">
          <!-- Delivery Number Selector -->
          <div class="dn-selector" v-if="taskStore.results.length > 1">
            <div class="dn-label">选择单号（共 {{ taskStore.results.length }} 个）</div>
            <div class="dn-tabs">
              <button
                v-for="(r, idx) in taskStore.results"
                :key="r.id"
                :class="['dn-tab', dnTabClass(r), { active: idx === currentDeliveryIndex }]"
                @click="currentDeliveryIndex = idx; currentPage = 0"
              >
                {{ isAllResultMatched(r) ? '✓' : '⚠' }} {{ r.delivery_no || r.file_name }}
                <span class="dn-count">({{ (r.detail_data || []).length }}项)</span>
              </button>
            </div>
          </div>

          <!-- Status Banner -->
          <div v-if="currentResult" :class="isAllMatched ? 'all-clear-banner' : 'has-diff-banner'">
            <div :class="isAllMatched ? 'all-clear-icon' : 'has-diff-icon'">
              {{ isAllMatched ? '✓' : '!' }}
            </div>
            <div :class="isAllMatched ? 'all-clear-text' : 'has-diff-text'">
              <h4>{{ isAllMatched ? '全部一致 — 识别无误' : '发现差异 — 请核对' }}</h4>
              <p v-if="isAllMatched">
                该单号共 {{ currentDetails.length }} 项明细，AI识别数据与接口数据完全匹配
              </p>
              <p v-else>
                该单号共 {{ currentDetails.length }} 项明细，其中 {{ currentDiffCount }} 项存在差异
              </p>
            </div>
            <div :class="isAllMatched ? 'all-clear-stats' : 'has-diff-stats'">
              <div :class="isAllMatched ? 'all-clear-stat' : 'has-diff-stat'">
                <div :class="['num', isAllMatched ? '' : 'green']">{{ currentMatchCount }}</div>
                <div class="lbl">一致</div>
              </div>
              <div :class="isAllMatched ? 'all-clear-stat' : 'has-diff-stat'">
                <div :class="['num', isAllMatched ? '' : 'red']">{{ currentDiffCount }}</div>
                <div class="lbl">差异</div>
              </div>
            </div>
          </div>

          <!-- Split: Image Left, Table Right -->
          <div class="split-area" v-if="currentResult">
            <!-- Left: Image Panel -->
            <div class="img-panel">
              <div class="img-card">
                <div class="img-header">
                  <span class="img-title">原始单据</span>
                  <div class="page-nav" v-if="currentImages.length > 0">
                    <button class="page-btn" :disabled="currentPage <= 0" @click="currentPage--">◀</button>
                    <span class="page-info">{{ currentPage + 1 }} / {{ currentImages.length }}</span>
                    <button class="page-btn" :disabled="currentPage >= currentImages.length - 1" @click="currentPage++">▶</button>
                  </div>
                </div>
                <div v-if="currentImages.length > 0" class="img-container" @click="openLightbox">
                  <img
                    :src="currentImageUrl"
                    :alt="currentResult.delivery_no"
                    class="doc-image"
                  />
                  <div class="img-zoom-hint">点击放大查看</div>
                </div>
                <div v-else class="img-placeholder">
                  <div class="placeholder-icon">📄</div>
                  <div>暂无图片</div>
                </div>
              </div>
            </div>

            <!-- Right: Data Table -->
            <div class="data-panel">
              <!-- Filter Bar -->
              <div class="filter-bar-inline">
                <el-input v-model="searchText" placeholder="搜索品号/品名" clearable style="width: 180px" size="small" />
                <el-select v-model="statusFilter" placeholder="匹配状态" clearable style="width: 140px" size="small">
                  <el-option label="一致" value="一致" />
                  <el-option label="不一致" value="不一致" />
                  <el-option label="请核对" value="请核对" />
                  <el-option label="待核对" value="待核对" />
                  <el-option label="核实无误" value="核实无误" />
                </el-select>
              </div>

              <!-- Detail Table -->
              <div class="table-wrapper">
                <table class="data-table" id="detailTable">
                  <thead>
                    <tr>
                      <th class="checkbox-col" v-if="!isExternalAccess">
                        <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" />
                      </th>
                      <th>品号</th>
                      <th>AI识别品名</th>
                      <th>接口品名</th>
                      <th style="text-align:center">AI数量</th>
                      <th style="text-align:center">接口数量</th>
                      <th style="text-align:center">差异</th>
                      <th>匹配状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-if="!displayDetails.length">
                      <td :colspan="isExternalAccess ? 7 : 8" style="text-align:center; padding:40px; color:#94a3b8;">
                        {{ currentDetails.length ? '当前筛选条件下无数据' : '暂无对比结果' }}
                      </td>
                    </tr>
                    <tr
                      v-for="(row, idx) in displayDetails"
                      :key="idx"
                      :class="{ 'diff-row': isDiffRow(row) }"
                    >
                      <td class="checkbox-col" v-if="!isExternalAccess">
                        <input
                          type="checkbox"
                          :checked="selectedSet.has(idx)"
                          @change="toggleRowSelect(idx)"
                        />
                      </td>
                      <td><strong>{{ row.品号 || '-' }}</strong></td>
                      <td>{{ row.AI识别品名 || '-' }}</td>
                      <td>{{ row.接口品名 || '-' }}</td>
                      <td style="text-align:center">{{ row.AI数量 ?? 0 }}</td>
                      <td style="text-align:center">{{ row.接口数量 ?? 0 }}</td>
                      <td style="text-align:center">
                        <span :class="{ 'diff-value': row.差异 !== 0 }">{{ row.差异 ?? 0 }}</span>
                      </td>
                      <td>
                        <span :class="['match-tag', matchClass(row.匹配状态)]">{{ row.匹配状态 || '-' }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <!-- No results -->
          <div v-if="!currentResult" class="empty-state">暂无对比结果</div>
        </div>

        <!-- Summary Tab -->
        <div v-show="activeTab === 'summary'" class="tab-content">
          <div class="table-wrapper" v-if="allSummary">
            <table class="data-table" style="min-width: 400px">
              <thead>
                <tr><th>指标</th><th>数值</th></tr>
              </thead>
              <tbody>
                <tr v-for="(val, key) in allSummary" :key="key">
                  <td>{{ key }}</td>
                  <td><strong>{{ val }}</strong></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="empty-state">暂无汇总数据</div>
        </div>

        <!-- Totals Tab -->
        <div v-show="activeTab === 'totals'" class="tab-content">
          <div class="table-wrapper">
            <table class="data-table">
              <thead>
                <tr>
                  <th>单据号</th>
                  <th style="text-align:center">AI总数</th>
                  <th style="text-align:center">接口总数</th>
                  <th style="text-align:center">差异</th>
                  <th>是否一致</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!allTotals.length">
                  <td colspan="5" style="text-align:center; padding:40px; color:#94a3b8;">暂无数据</td>
                </tr>
                <tr
                  v-for="(item, idx) in allTotals"
                  :key="idx"
                  :class="{ 'diff-row': (item.接口总数 - item.AI总数) !== 0 }"
                >
                  <td>{{ item.单据号 }}</td>
                  <td style="text-align:center">{{ item.AI总数 }}</td>
                  <td style="text-align:center">{{ item.接口总数 }}</td>
                  <td style="text-align:center">
                    <span :class="{ 'diff-value': (item.接口总数 - item.AI总数) !== 0 }">
                      {{ item.接口总数 - item.AI总数 }}
                    </span>
                  </td>
                  <td>
                    <span :class="['match-tag', (item.接口总数 - item.AI总数) === 0 ? 'match-ok' : 'match-diff']">
                      {{ (item.接口总数 - item.AI总数) === 0 ? '一致' : '不一致' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <footer class="app-footer">
        勾选异常行 → 点击"核实无误" → 导出Excel报告
      </footer>
    </div>

    <!-- 图片灯箱 -->
    <teleport to="body">
      <div v-if="lightboxVisible" class="lightbox-overlay" @click.self="closeLightbox">
        <div class="lightbox-toolbar">
          <span class="lightbox-title">{{ currentResult?.delivery_no }} — 第 {{ lightboxPage + 1 }} 页 / 共 {{ currentImages.length }} 页</span>
          <div class="lightbox-controls">
            <button class="lb-btn" :disabled="lightboxPage <= 0" @click="lightboxPrev">◀ 上一页</button>
            <button class="lb-btn" :disabled="lightboxPage >= currentImages.length - 1" @click="lightboxNext">下一页 ▶</button>
            <span class="lb-sep">|</span>
            <button class="lb-btn" @click="zoomIn">放大 +</button>
            <button class="lb-btn" @click="zoomOut">缩小 −</button>
            <button class="lb-btn" @click="zoomReset">1:1</button>
            <button class="lb-btn" @click="zoomFit">适应</button>
            <span class="lb-sep">|</span>
            <span class="lb-zoom-label">{{ Math.round(lightboxZoom * 100) }}%</span>
            <span class="lb-sep">|</span>
            <button class="lb-btn lb-close" @click="closeLightbox">✕ 关闭</button>
          </div>
        </div>
        <div
          class="lightbox-viewport"
          ref="lightboxViewport"
          @wheel.prevent="onWheelZoom"
          @mousedown="onPanStart"
          @mousemove="onPanMove"
          @mouseup="onPanEnd"
          @mouseleave="onPanEnd"
        >
          <img
            :src="lightboxImageUrl"
            :style="lightboxImgStyle"
            class="lightbox-img"
            draggable="false"
          />
        </div>
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useTaskStore } from '../stores/task'
import { exportApi } from '../api'
import { statusLabel } from '../utils/status'

const route = useRoute()
const taskStore = useTaskStore()

const externalKey = ref('')

function initExternalKey() {
  externalKey.value = sessionStorage.getItem('external_key') || route.query.key || ''
}

function getImageApiUrl(taskId, deliveryNo, filename) {
  const base = `/api/v1/tasks/${taskId}/images/${deliveryNo}/${filename}`
  if (externalKey.value) return `${base}?key=${externalKey.value}`
  return base
}

const activeTab = ref('detail')
const searchText = ref('')
const statusFilter = ref('')
const exporting = ref(false)
const showAll = ref(false)
const selectedSet = reactive(new Set())
const currentDeliveryIndex = ref(0)
const currentPage = ref(0)
let pollTimer = null

// 灯箱状态
const lightboxVisible = ref(false)
const lightboxPage = ref(0)
const lightboxZoom = ref(1)
const lightboxPanX = ref(0)
const lightboxPanY = ref(0)
const lightboxViewport = ref(null)
let isPanning = false
let panStartX = 0
let panStartY = 0
let panStartPanX = 0
let panStartPanY = 0

// 第三方通过 key 访问时，无 token，隐藏操作按钮
const isExternalAccess = computed(() => !localStorage.getItem('token') && !!externalKey.value)

// 当前选中的 result
const currentResult = computed(() => {
  return taskStore.results[currentDeliveryIndex.value] || null
})

// 当前单号的图片路径
const currentImages = computed(() => {
  return currentResult.value?.image_paths || []
})

// 用 fetch + Authorization 头加载图片，生成 blob URL
const currentImageUrl = ref('')
const lightboxImageUrl = ref('')
let currentBlobUrl = ''
let lightboxBlobUrl = ''

async function loadImage(taskId, deliveryNo, filename, target) {
  const url = getImageApiUrl(taskId, deliveryNo, filename)
  const headers = {}
  const jwt = localStorage.getItem('token')
  if (jwt && !externalKey.value) headers['Authorization'] = `Bearer ${jwt}`
  try {
    const resp = await fetch(url, { headers })
    if (!resp.ok) return ''
    const blob = await resp.blob()
    const blobUrl = URL.createObjectURL(blob)
    if (target === 'main' && currentBlobUrl) URL.revokeObjectURL(currentBlobUrl)
    if (target === 'lightbox' && lightboxBlobUrl) URL.revokeObjectURL(lightboxBlobUrl)
    if (target === 'main') { currentBlobUrl = blobUrl } else { lightboxBlobUrl = blobUrl }
    return blobUrl
  } catch {
    return ''
  }
}

watch([currentResult, currentPage], async () => {
  if (!currentResult.value || !currentImages.value.length || !taskStore.currentTask) {
    currentImageUrl.value = ''
    return
  }
  currentImageUrl.value = await loadImage(
    taskStore.currentTask.id, currentResult.value.delivery_no,
    currentImages.value[currentPage.value], 'main'
  )
}, { immediate: true })

// 灯箱图片也用 fetch 加载
watch([lightboxVisible, lightboxPage], async () => {
  if (!lightboxVisible.value || !currentResult.value || !currentImages.value.length || !taskStore.currentTask) {
    lightboxImageUrl.value = ''
    return
  }
  lightboxImageUrl.value = await loadImage(
    taskStore.currentTask.id, currentResult.value.delivery_no,
    currentImages.value[lightboxPage.value], 'lightbox'
  )
})

// 当前单号的明细数据
const currentDetails = computed(() => {
  if (!currentResult.value?.detail_data) return []
  return currentResult.value.detail_data.map(d => ({
    ...d,
    单据号: d.单据号 || currentResult.value.delivery_no,
  }))
})

// 当前单号是否全部一致
const isAllMatched = computed(() => {
  if (!currentDetails.value.length) return true
  return currentDetails.value.every(r => (r.差异 ?? 0) === 0 && r.匹配状态 === '一致')
})

const currentDiffCount = computed(() => currentDetails.value.filter(r => isDiffRow(r)).length)
const currentMatchCount = computed(() => currentDetails.value.filter(r => (r.差异 ?? 0) === 0 && r.匹配状态 === '一致').length)

// 单号标签颜色
function isAllResultMatched(r) {
  if (!r.detail_data || !r.detail_data.length) return true
  return r.detail_data.every(d => (d.差异 ?? 0) === 0 && d.匹配状态 === '一致')
}

function dnTabClass(r) {
  return isAllResultMatched(r) ? 'dn-pass' : 'dn-warn'
}

// 切换单号时重置筛选和选择
watch(currentDeliveryIndex, () => {
  searchText.value = ''
  statusFilter.value = ''
  selectedSet.clear()
  showAll.value = false
})

const isDiffRow = (row) => (row.差异 ?? 0) !== 0 || (row.匹配状态 || '') !== '一致'

const matchClass = (status) => {
  if (!status) return 'match-info'
  if (status === '一致') return 'match-ok'
  if (status.includes('不一致') || status.includes('差异')) return 'match-diff'
  if (status === '核实无误') return 'match-verified'
  return 'match-info'
}

const progressPercent = computed(() => {
  const t = taskStore.currentTask
  if (!t || !t.total_files) return 0
  return Math.round(t.processed_files / t.total_files * 100)
})

// 全局数据（汇总统计和单据总数对比 Tab 使用）
const allDetails = computed(() => {
  const details = []
  for (const r of taskStore.results) {
    if (r.detail_data) {
      for (const d of r.detail_data) {
        details.push({ ...d, 单据号: d.单据号 || r.delivery_no })
      }
    }
  }
  return details
})

const aiTotal = computed(() => allDetails.value.reduce((s, r) => s + (r.AI数量 || 0), 0))
const apiTotal = computed(() => allDetails.value.reduce((s, r) => s + (r.接口数量 || 0), 0))
const totalDiff = computed(() => apiTotal.value - aiTotal.value)
const diffCount = computed(() => allDetails.value.filter(r => isDiffRow(r)).length)
const matchedCount = computed(() => allDetails.value.filter(r => (r.差异 ?? 0) === 0 && r.匹配状态 === '一致').length)

const displayDetails = computed(() => {
  let rows = showAll.value ? currentDetails.value : currentDetails.value.filter(r => isDiffRow(r))
  if (searchText.value) {
    const s = searchText.value.toLowerCase()
    rows = rows.filter(r =>
      (r.品号 || '').toLowerCase().includes(s) ||
      (r.AI识别品名 || '').toLowerCase().includes(s) ||
      (r.接口品名 || '').toLowerCase().includes(s)
    )
  }
  if (statusFilter.value) {
    rows = rows.filter(r => (r.匹配状态 || '').includes(statusFilter.value))
  }
  return rows
})

const selectedRows = computed(() => {
  return Array.from(selectedSet).map(idx => displayDetails.value[idx]).filter(Boolean)
})

const allSelected = computed(() => {
  if (!displayDetails.value.length) return false
  return displayDetails.value.every((_, idx) => selectedSet.has(idx))
})

const toggleSelectAll = () => {
  if (allSelected.value) {
    selectedSet.clear()
  } else {
    displayDetails.value.forEach((_, idx) => selectedSet.add(idx))
  }
}

const toggleRowSelect = (idx) => {
  if (selectedSet.has(idx)) {
    selectedSet.delete(idx)
  } else {
    selectedSet.add(idx)
  }
}

const toggleShowAll = () => {
  showAll.value = !showAll.value
  selectedSet.clear()
}

const batchMarkVerified = () => {
  const rows = selectedRows.value
  if (!rows.length) {
    ElMessage.warning('请先勾选需要修正的异常行')
    return
  }
  let count = 0
  for (const row of rows) {
    if (isDiffRow(row)) {
      if ((row.AI数量 || 0) === 0 && (row.接口数量 || 0) > 0) {
        row.AI数量 = row.接口数量
        if (!row.AI识别品名 && row.接口品名) row.AI识别品名 = row.接口品名
      }
      if ((row.接口数量 || 0) === 0 && (row.AI数量 || 0) > 0) {
        row.接口数量 = row.AI数量
        if (!row.接口品名 && row.AI识别品名) row.接口品名 = row.AI识别品名
      }
      if ((row.AI数量 || 0) !== (row.接口数量 || 0) && row.AI数量 > 0 && row.接口数量 > 0) {
        const maxVal = Math.max(row.AI数量, row.接口数量)
        row.AI数量 = maxVal
        row.接口数量 = maxVal
      }
      row.差异 = 0
      row.匹配状态 = '核实无误'
      if (!row.AI识别品名 && row.接口品名) row.AI识别品名 = row.接口品名
      if (!row.接口品名 && row.AI识别品名) row.接口品名 = row.AI识别品名
      count++
    }
  }
  selectedSet.clear()
  ElMessage.success(`已修正 ${count} 条异常数据`)
}

// Summary
const allSummary = computed(() => {
  if (!taskStore.results.length) return null
  const merged = {}
  for (const r of taskStore.results) {
    if (r.summary_data) {
      for (const [k, v] of Object.entries(r.summary_data)) {
        if (typeof v === 'number') {
          merged[k] = (merged[k] || 0) + v
        } else if (!merged[k]) {
          merged[k] = v
        }
      }
    }
  }
  return merged
})

// Totals
const allTotals = computed(() => {
  return taskStore.results
    .filter(r => r.total_data)
    .map(r => r.total_data)
})

const handleExport = async () => {
  exporting.value = true
  try {
    const blob = await exportApi.byTask(taskStore.currentTask.id)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `发货单比对报告_任务${taskStore.currentTask.id}.xlsx`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('导出失败')
  } finally {
    exporting.value = false
  }
}

// 灯箱逻辑
const lightboxImgStyle = computed(() => ({
  transform: `translate(${lightboxPanX.value}px, ${lightboxPanY.value}px) scale(${lightboxZoom.value})`,
  transformOrigin: 'center center',
}))

function openLightbox() {
  lightboxPage.value = currentPage.value
  lightboxZoom.value = 1
  lightboxPanX.value = 0
  lightboxPanY.value = 0
  lightboxVisible.value = true
}

function closeLightbox() {
  lightboxVisible.value = false
  currentPage.value = lightboxPage.value
}

function lightboxPrev() {
  if (lightboxPage.value > 0) {
    lightboxPage.value--
    resetPan()
  }
}

function lightboxNext() {
  if (lightboxPage.value < currentImages.value.length - 1) {
    lightboxPage.value++
    resetPan()
  }
}

function zoomIn() {
  lightboxZoom.value = Math.min(lightboxZoom.value * 1.25, 10)
}

function zoomOut() {
  lightboxZoom.value = Math.max(lightboxZoom.value / 1.25, 0.1)
}

function zoomReset() {
  lightboxZoom.value = 1
  lightboxPanX.value = 0
  lightboxPanY.value = 0
}

function zoomFit() {
  lightboxZoom.value = 1
  lightboxPanX.value = 0
  lightboxPanY.value = 0
}

function resetPan() {
  lightboxPanX.value = 0
  lightboxPanY.value = 0
  lightboxZoom.value = 1
}

function onWheelZoom(e) {
  const delta = e.deltaY > 0 ? 0.9 : 1.1
  lightboxZoom.value = Math.min(Math.max(lightboxZoom.value * delta, 0.1), 10)
}

function onPanStart(e) {
  if (e.button !== 0) return
  isPanning = true
  panStartX = e.clientX
  panStartY = e.clientY
  panStartPanX = lightboxPanX.value
  panStartPanY = lightboxPanY.value
}

function onPanMove(e) {
  if (!isPanning) return
  lightboxPanX.value = panStartPanX + (e.clientX - panStartX)
  lightboxPanY.value = panStartPanY + (e.clientY - panStartY)
}

function onPanEnd() {
  isPanning = false
}

// 键盘事件
function onKeydown(e) {
  if (!lightboxVisible.value) return
  if (e.key === 'Escape') closeLightbox()
  if (e.key === 'ArrowLeft') lightboxPrev()
  if (e.key === 'ArrowRight') lightboxNext()
  if (e.key === '+' || e.key === '=') zoomIn()
  if (e.key === '-') zoomOut()
  if (e.key === '0') zoomReset()
}

const loadData = async () => {
  const taskId = route.params.id
  await taskStore.fetchTask(taskId)
  await taskStore.fetchResults(taskId)
}

const startPolling = () => {
  pollTimer = setInterval(async () => {
    if (taskStore.currentTask?.status === 'processing' || taskStore.currentTask?.status === 'pending') {
      await loadData()
    }
  }, 3000)
}

onMounted(() => {
  initExternalKey()
  loadData()
  startPolling()
  document.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  document.removeEventListener('keydown', onKeydown)
  if (currentBlobUrl) URL.revokeObjectURL(currentBlobUrl)
  if (lightboxBlobUrl) URL.revokeObjectURL(lightboxBlobUrl)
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
  gap: 16px;
}

.title-section h1 {
  font-size: 1.5rem;
  font-weight: 700;
  background: linear-gradient(135deg, #1e2b3c, #2c4c6e);
  background-clip: text;
  -webkit-background-clip: text;
  color: transparent;
}

.title-section p {
  color: #5b6e8c;
  font-size: 0.85rem;
  margin-top: 4px;
}

.action-buttons {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

/* Buttons */
.btn {
  border: none;
  padding: 10px 22px;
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
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-primary { background: #1f6392; color: white; }
.btn-primary:hover:not(:disabled) { background: #0e4a70; transform: translateY(-1px); }
.btn-success { background: #2c6e3c; color: white; }
.btn-success:hover:not(:disabled) { background: #1f562d; }
.btn-info { background: #3b82f6; color: white; }
.btn-info:hover:not(:disabled) { background: #2563eb; }
.btn-outline { background: white; border: 1px solid #cbd5e1; color: #2c3e50; }
.btn-outline:hover { background: #f8fafc; }

/* Progress Card */
.progress-card {
  background: white;
  border-radius: 20px;
  padding: 16px 24px;
  margin-bottom: 24px;
  box-shadow: 0 2px 6px rgba(0,0,0,0.04);
  border: 1px solid #eef2f6;
}

.progress-info {
  display: flex;
  gap: 28px;
  flex-wrap: wrap;
  align-items: center;
}

.progress-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.p-label {
  color: #5f7f9e;
  font-size: 0.85rem;
  font-weight: 500;
}

.progress-bar-bg {
  height: 8px;
  background: #e2e8f0;
  border-radius: 20px;
  overflow: hidden;
}

.progress-bar-fill {
  height: 100%;
  background: #1f6392;
  border-radius: 20px;
  transition: width 0.4s ease;
}
.fill-success { background: #2c6e3c; }
.fill-error { background: #dc2626; }

.progress-text {
  font-size: 0.8rem;
  color: #94a3b8;
}

.error-msg {
  color: #dc2626;
  font-size: 0.85rem;
}

/* Type & Status Tags */
.type-tag, .status-tag {
  display: inline-block;
  padding: 2px 12px;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 500;
}
.type-batch { background: #e0f2fe; color: #0369a1; }
.type-single { background: #dcfce7; color: #15803d; }
.status-pending { background: #fef3c7; color: #92400e; }
.status-processing { background: #dbeafe; color: #1e40af; }
.status-completed { background: #dcfce7; color: #166534; }
.status-failed { background: #fee2e2; color: #991b1b; }

/* Tabs */
.tabs-container {
  background: white;
  border-radius: 24px;
  box-shadow: 0 8px 20px rgba(0,0,0,0.05);
  overflow: hidden;
  margin-bottom: 24px;
}

.tabs {
  display: flex;
  gap: 0;
  border-bottom: 1px solid #e2e8f0;
  padding: 0 24px;
}

.tab-btn {
  padding: 14px 20px;
  font-size: 0.9rem;
  font-weight: 600;
  background: transparent;
  border: none;
  cursor: pointer;
  color: #5b6e8c;
  border-bottom: 3px solid transparent;
  font-family: 'Inter', sans-serif;
  transition: all 0.2s;
}

.tab-btn:hover {
  color: #1f6392;
}

.tab-btn.active {
  color: #1f6392;
  border-bottom-color: #1f6392;
}

.tab-content {
  padding: 20px 0 24px 0;
  overflow-x: auto;
}

/* Delivery Number Selector */
.dn-selector {
  margin: 0 20px 16px;
  background: white;
  border-radius: 16px;
  padding: 14px 18px;
  border: 1px solid #eef2f6;
  box-shadow: 0 2px 6px rgba(0,0,0,0.03);
}

.dn-label {
  font-size: 0.85rem;
  font-weight: 600;
  color: #1e3a5f;
  margin-bottom: 10px;
}

.dn-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.dn-tab {
  padding: 6px 14px;
  border-radius: 20px;
  border: 1px solid #d0d7e2;
  background: white;
  font-size: 0.82rem;
  cursor: pointer;
  color: #5b6e8c;
  font-weight: 500;
  transition: all 0.2s;
  font-family: 'Inter', sans-serif;
}

.dn-tab:hover {
  border-color: #1f6392;
  color: #1f6392;
}

.dn-tab.active {
  background: #1f6392;
  color: white;
  border-color: #1f6392;
}

.dn-tab.dn-pass {
  background: #dcfce7;
  color: #166534;
  border-color: #86efac;
}

.dn-tab.dn-pass.active {
  background: #166534;
  color: white;
  border-color: #166534;
}

.dn-tab.dn-warn {
  background: #fff7ed;
  color: #b45309;
  border-color: #fdba74;
}

.dn-tab.dn-warn.active {
  background: #b45309;
  color: white;
  border-color: #b45309;
}

.dn-count {
  font-size: 0.7rem;
  opacity: 0.7;
  margin-left: 4px;
}

/* Status Banners */
.all-clear-banner {
  background: linear-gradient(135deg, #dcfce7, #bbf7d0);
  border: 2px solid #4ade80;
  border-radius: 16px;
  padding: 20px 24px;
  margin: 0 20px 16px;
  display: flex;
  align-items: center;
  gap: 16px;
  animation: fadeInScale 0.4s ease-out;
}

.all-clear-icon {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: linear-gradient(135deg, #22c55e, #16a34a);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  color: white;
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(34,197,94,0.3);
}

.all-clear-text { flex: 1; }
.all-clear-text h4 { font-size: 1.05rem; color: #166534; margin: 0 0 4px 0; }
.all-clear-text p { font-size: 0.82rem; color: #15803d; margin: 0; }

.all-clear-stats {
  display: flex;
  gap: 20px;
}

.all-clear-stat { text-align: center; }
.all-clear-stat .num { font-size: 1.5rem; font-weight: 800; color: #166534; }
.all-clear-stat .lbl { font-size: 0.7rem; color: #15803d; }

.has-diff-banner {
  background: linear-gradient(135deg, #fff7ed, #fef3c7);
  border: 2px solid #f59e0b;
  border-radius: 16px;
  padding: 20px 24px;
  margin: 0 20px 16px;
  display: flex;
  align-items: center;
  gap: 16px;
}

.has-diff-icon {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: linear-gradient(135deg, #f59e0b, #d97706);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  color: white;
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(245,158,11,0.3);
}

.has-diff-text { flex: 1; }
.has-diff-text h4 { font-size: 1.05rem; color: #92400e; margin: 0 0 4px 0; }
.has-diff-text p { font-size: 0.82rem; color: #b45309; margin: 0; }

.has-diff-stats {
  display: flex;
  gap: 20px;
}

.has-diff-stat { text-align: center; }
.has-diff-stat .num { font-size: 1.5rem; font-weight: 800; }
.has-diff-stat .num.red { color: #dc2626; }
.has-diff-stat .num.green { color: #16a34a; }
.has-diff-stat .lbl { font-size: 0.7rem; color: #92400e; }

@keyframes fadeInScale {
  from { opacity: 0; transform: scale(0.95); }
  to { opacity: 1; transform: scale(1); }
}

/* Split Area */
.split-area {
  display: flex;
  gap: 16px;
  padding: 0 20px;
}

.img-panel {
  flex: 0 0 45%;
  min-width: 0;
}

.data-panel {
  flex: 1;
  min-width: 0;
}

/* Image Card */
.img-card {
  background: white;
  border-radius: 16px;
  padding: 14px;
  border: 1px solid #eef2f6;
  box-shadow: 0 2px 6px rgba(0,0,0,0.03);
}

.img-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.img-title {
  font-size: 0.85rem;
  font-weight: 600;
  color: #1e2b3c;
}

.page-nav {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-btn {
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid #d0d7e2;
  background: white;
  font-size: 0.8rem;
  cursor: pointer;
  color: #5b6e8c;
  transition: all 0.15s;
}

.page-btn:hover:not(:disabled) {
  border-color: #1f6392;
  color: #1f6392;
}

.page-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.page-info {
  font-size: 0.8rem;
  color: #5b6e8c;
  font-weight: 500;
  min-width: 40px;
  text-align: center;
}

.img-container {
  border-radius: 10px;
  overflow: hidden;
  background: #f8fafc;
  border: 1px solid #eef2f6;
  cursor: zoom-in;
  position: relative;
}

.img-container:hover .img-zoom-hint {
  opacity: 1;
}

.img-zoom-hint {
  position: absolute;
  bottom: 10px;
  right: 10px;
  background: rgba(0,0,0,0.6);
  color: white;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 0.75rem;
  opacity: 0;
  transition: opacity 0.2s;
  pointer-events: none;
}

.doc-image {
  width: 100%;
  height: auto;
  display: block;
  max-height: 600px;
  object-fit: contain;
}

.img-placeholder {
  height: 300px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  font-size: 0.9rem;
  background: #f8fafc;
  border-radius: 10px;
  border: 2px dashed #d0d7e2;
}

.placeholder-icon {
  font-size: 2.5rem;
  margin-bottom: 8px;
  opacity: 0.5;
}

/* Filter Bar Inline */
.filter-bar-inline {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

/* Table */
.table-wrapper {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
  min-width: 600px;
}

.data-table th {
  background: #f8fafd;
  color: #1e3a5f;
  font-weight: 600;
  padding: 14px 12px;
  border-bottom: 1px solid #e2edf2;
  text-align: left;
}

.data-table td {
  padding: 12px 12px;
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
  font-weight: 500;
  color: #b4530b;
}

.checkbox-col {
  width: 40px;
  text-align: center;
}

.checkbox-col input {
  width: 16px;
  height: 16px;
  cursor: pointer;
  accent-color: #1f6392;
}

.diff-value {
  color: #dc2626;
  font-weight: 700;
}

/* Match Tags */
.match-tag {
  display: inline-block;
  padding: 2px 12px;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 500;
}
.match-ok { background: #dcfce7; color: #166534; }
.match-diff { background: #fee2e2; color: #991b1b; }
.match-verified { background: #dbeafe; color: #1e40af; }
.match-info { background: #fef3c7; color: #92400e; }

/* Empty State */
.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #94a3b8;
  font-size: 0.9rem;
}

/* Lightbox */
.lightbox-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  background: rgba(0, 0, 0, 0.92);
  display: flex;
  flex-direction: column;
}

.lightbox-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 20px;
  background: rgba(0, 0, 0, 0.7);
  border-bottom: 1px solid rgba(255,255,255,0.1);
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: 8px;
}

.lightbox-title {
  color: #e2e8f0;
  font-size: 0.9rem;
  font-weight: 600;
}

.lightbox-controls {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.lb-btn {
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid rgba(255,255,255,0.2);
  background: rgba(255,255,255,0.08);
  color: #e2e8f0;
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.15s;
  font-family: 'Inter', sans-serif;
}

.lb-btn:hover:not(:disabled) {
  background: rgba(255,255,255,0.2);
  border-color: rgba(255,255,255,0.4);
}

.lb-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.lb-close {
  background: rgba(220, 38, 38, 0.3);
  border-color: rgba(220, 38, 38, 0.5);
}

.lb-close:hover {
  background: rgba(220, 38, 38, 0.6) !important;
}

.lb-sep {
  color: rgba(255,255,255,0.2);
  margin: 0 4px;
}

.lb-zoom-label {
  color: #94a3b8;
  font-size: 0.8rem;
  min-width: 40px;
  text-align: center;
}

.lightbox-viewport {
  flex: 1;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: grab;
  position: relative;
}

.lightbox-viewport:active {
  cursor: grabbing;
}

.lightbox-img {
  max-width: 90vw;
  max-height: 85vh;
  object-fit: contain;
  user-select: none;
  transition: transform 0.05s ease-out;
}

/* Footer */
.app-footer {
  text-align: center;
  margin-top: 16px;
  font-size: 0.75rem;
  color: #7c8ea0;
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
    padding: 8px 14px;
    font-size: 0.75rem;
  }
  .split-area {
    flex-direction: column;
  }
  .img-panel {
    flex: none;
  }
}
</style>
