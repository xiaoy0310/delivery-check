<template>
  <div class="layout">
    <div class="dashboard-container">
      <!-- Header Card -->
      <div class="header-card">
        <div class="title-section">
          <h1>创建批量任务</h1>
          <p>上传发货单文件或指定服务器文件夹路径，系统将自动识别并比对</p>
        </div>
        <button class="btn btn-outline" @click="$router.push('/')">
          返回列表
        </button>
      </div>

      <!-- Form Card -->
      <div class="form-card">
        <!-- Mode Tabs -->
        <div class="mode-tabs">
          <button
            :class="['tab-btn', { active: mode === 'upload' }]"
            @click="mode = 'upload'"
          >
            上传文件
          </button>
          <button
            :class="['tab-btn', { active: mode === 'server' }]"
            @click="mode = 'server'"
          >
            服务器路径
          </button>
        </div>

        <!-- Upload Mode -->
        <div v-if="mode === 'upload'" class="mode-content">
          <div
            class="drop-zone"
            :class="{ dragging: isDragging }"
            @dragover.prevent="isDragging = true"
            @dragleave.prevent="isDragging = false"
            @drop.prevent="handleDrop"
            @click="triggerFileInput"
          >
            <input
              ref="fileInput"
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.pdf"
              style="display: none"
              @change="handleFileSelect"
            />
            <div class="drop-icon">
              <span style="font-size: 2rem;">⬆</span>
            </div>
            <p class="drop-text">拖拽文件到此处，或点击选择文件</p>
            <p class="drop-hint">支持 JPG、PNG、PDF 格式</p>
          </div>

          <!-- File List -->
          <div v-if="selectedFiles.length > 0" class="file-list">
            <div class="file-list-header">
              <span>已选择 {{ selectedFiles.length }} 个文件</span>
              <button class="btn-link" @click="clearFiles">清空全部</button>
            </div>
            <div class="file-items">
              <div v-for="(file, index) in selectedFiles" :key="index" class="file-item">
                <span class="file-name">{{ file.name }}</span>
                <span class="file-size">{{ formatSize(file.size) }}</span>
                <button class="btn-remove" @click="removeFile(index)">
                  ×
                </button>
              </div>
            </div>
          </div>

          <!-- Upload Progress -->
          <div v-if="uploading" class="progress-section">
            <div class="progress-bar-container">
              <div class="progress-bar" :style="{ width: uploadProgress + '%' }"></div>
            </div>
            <span class="progress-text">{{ uploadProgress }}%</span>
          </div>

          <button
            class="btn btn-primary btn-large"
            :disabled="selectedFiles.length === 0 || uploading"
            @click="handleUpload"
          >
            {{ uploading ? '上传中...' : '创建任务' }}
          </button>
        </div>

        <!-- Server Path Mode -->
        <div v-if="mode === 'server'" class="mode-content">
          <div class="form-group">
            <label class="form-label">文件夹路径</label>
            <input
              v-model="folderPath"
              type="text"
              class="form-input"
              placeholder="请输入服务器上的文件夹绝对路径，如 D:\delivery-files\三林01月回单"
            />
          </div>
          <button
            class="btn btn-primary btn-large"
            :disabled="!folderPath.trim() || loading"
            @click="handleServerSubmit"
          >
            {{ loading ? '创建中...' : '创建任务' }}
          </button>

          <div class="help-section">
            <h3>使用说明</h3>
            <ul>
              <li>文件夹路径必须是服务器上的绝对路径</li>
              <li>支持的文件格式：JPG、PNG、PDF</li>
              <li>系统会自动从文件名中提取发货单号</li>
              <li>处理完成后可在任务详情页查看对比结果</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useTaskStore } from '../stores/task'

const router = useRouter()
const taskStore = useTaskStore()

const mode = ref('upload')
const folderPath = ref('')
const loading = ref(false)
const uploading = ref(false)
const uploadProgress = ref(0)
const selectedFiles = ref([])
const isDragging = ref(false)
const fileInput = ref(null)

const SUPPORTED_EXTS = ['.jpg', '.jpeg', '.png', '.pdf']

function triggerFileInput() {
  fileInput.value.click()
}

function handleFileSelect(e) {
  addFiles(Array.from(e.target.files))
  e.target.value = ''
}

function handleDrop(e) {
  isDragging.value = false
  addFiles(Array.from(e.dataTransfer.files))
}

function addFiles(files) {
  for (const file of files) {
    const ext = '.' + file.name.split('.').pop().toLowerCase()
    if (!SUPPORTED_EXTS.includes(ext)) {
      ElMessage.warning(`不支持的文件格式: ${file.name}`)
      continue
    }
    selectedFiles.value.push(file)
  }
}

function removeFile(index) {
  selectedFiles.value.splice(index, 1)
}

function clearFiles() {
  selectedFiles.value = []
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function getFileIcon(name) {
  const ext = name.split('.').pop().toLowerCase()
  if (ext === 'pdf') return 'fas fa-file-pdf file-icon-pdf'
  return 'fas fa-file-image file-icon-img'
}

async function handleUpload() {
  if (selectedFiles.value.length === 0) return
  uploading.value = true
  uploadProgress.value = 0

  try {
    const formData = new FormData()
    for (const file of selectedFiles.value) {
      formData.append('files', file)
    }
    const task = await taskStore.uploadFiles(formData, (e) => {
      if (e.total) uploadProgress.value = Math.round((e.loaded / e.total) * 100)
    })
    ElMessage.success(`任务已创建，共${task.total_files}个文件`)
    router.push(`/tasks/${task.id}`)
  } catch (e) {
    ElMessage.error(e.detail || '上传失败')
  } finally {
    uploading.value = false
  }
}

async function handleServerSubmit() {
  if (!folderPath.value.trim()) return
  loading.value = true
  try {
    const task = await taskStore.createBatch(folderPath.value)
    ElMessage.success(`任务已创建，共${task.total_files}个文件`)
    router.push(`/tasks/${task.id}`)
  } catch (e) {
    ElMessage.error(e.detail || '创建失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.layout {
  min-height: 100vh;
  background: #f0f2f8;
  padding: 32px 24px;
}

.dashboard-container {
  max-width: 900px;
  margin: 0 auto;
}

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
.btn-primary:hover:not(:disabled) { background: #0e4a70; }
.btn-outline { background: white; border: 1px solid #cbd5e1; color: #2c3e50; }
.btn-outline:hover { background: #f8fafc; }

.btn-large {
  padding: 14px 32px;
  font-size: 0.95rem;
  margin-top: 20px;
}

.form-card {
  background: white;
  border-radius: 24px;
  padding: 32px;
  box-shadow: 0 8px 20px rgba(0,0,0,0.05);
  border: 1px solid #eef2f6;
}

/* Mode Tabs */
.mode-tabs {
  display: flex;
  gap: 4px;
  background: #f0f2f8;
  border-radius: 16px;
  padding: 4px;
  margin-bottom: 28px;
}

.tab-btn {
  flex: 1;
  padding: 12px 20px;
  border: none;
  border-radius: 12px;
  background: transparent;
  font-size: 0.9rem;
  font-weight: 600;
  color: #5b6e8c;
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.tab-btn.active {
  background: white;
  color: #1f6392;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}

.tab-btn:hover:not(.active) {
  color: #2c3e50;
}

/* Drop Zone */
.drop-zone {
  border: 2px dashed #d0d7e2;
  border-radius: 20px;
  padding: 48px 24px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s ease;
  background: #fafbfc;
}

.drop-zone:hover,
.drop-zone.dragging {
  border-color: #1f6392;
  background: #f0f6fb;
}

.drop-icon {
  font-size: 2.5rem;
  color: #a0b4c8;
  margin-bottom: 16px;
}

.drop-zone:hover .drop-icon,
.drop-zone.dragging .drop-icon {
  color: #1f6392;
}

.drop-text {
  font-size: 1rem;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 8px;
}

.drop-hint {
  font-size: 0.85rem;
  color: #8896a8;
}

/* File List */
.file-list {
  margin-top: 20px;
}

.file-list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-size: 0.85rem;
  font-weight: 600;
  color: #2c3e50;
}

.btn-link {
  background: none;
  border: none;
  color: #e74c3c;
  cursor: pointer;
  font-size: 0.8rem;
  padding: 0;
}

.btn-link:hover {
  text-decoration: underline;
}

.file-items {
  max-height: 240px;
  overflow-y: auto;
  border: 1px solid #eef2f6;
  border-radius: 12px;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid #f5f7fa;
  font-size: 0.85rem;
}

.file-item:last-child {
  border-bottom: none;
}

.file-icon-pdf { color: #e74c3c; }
.file-icon-img { color: #3498db; }

.file-name {
  flex: 1;
  color: #2c3e50;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  color: #8896a8;
  font-size: 0.8rem;
  white-space: nowrap;
}

.btn-remove {
  background: none;
  border: none;
  color: #c0c8d4;
  cursor: pointer;
  padding: 4px;
  font-size: 0.85rem;
  transition: color 0.15s;
}

.btn-remove:hover {
  color: #e74c3c;
}

/* Progress */
.progress-section {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 20px;
}

.progress-bar-container {
  flex: 1;
  height: 8px;
  background: #eef2f6;
  border-radius: 4px;
  overflow: hidden;
}

.progress-bar {
  height: 100%;
  background: linear-gradient(90deg, #1f6392, #2980b9);
  border-radius: 4px;
  transition: width 0.3s ease;
}

.progress-text {
  font-size: 0.85rem;
  font-weight: 600;
  color: #1f6392;
  min-width: 40px;
  text-align: right;
}

/* Form (server mode) */
.form-group {
  margin-bottom: 0;
}

.form-label {
  display: block;
  font-size: 0.85rem;
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 8px;
}

.form-input {
  width: 100%;
  padding: 12px 16px;
  border: 1px solid #d0d7e2;
  border-radius: 12px;
  font-size: 0.9rem;
  color: #2c3e50;
  background: #fafbfc;
  transition: border-color 0.2s;
  box-sizing: border-box;
}

.form-input:focus {
  outline: none;
  border-color: #1f6392;
  background: white;
}

/* Help Section */
.help-section {
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid #ecf3f9;
}

.help-section h3 {
  font-size: 0.95rem;
  color: #1e3a5f;
  margin-bottom: 12px;
}

.help-section h3 i {
  margin-right: 6px;
  color: #1f6392;
}

.help-section ul {
  list-style: none;
  padding: 0;
}

.help-section li {
  padding: 6px 0;
  color: #5b6e8c;
  font-size: 0.85rem;
  position: relative;
  padding-left: 20px;
}

.help-section li::before {
  content: '\2022';
  position: absolute;
  left: 4px;
  color: #1f6392;
  font-weight: bold;
}
</style>
