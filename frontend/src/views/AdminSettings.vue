<template>
  <div class="layout">
    <div class="dashboard-container">
      <!-- Header Card -->
      <div class="header-card">
        <div class="title-section">
          <h1>系统设置</h1>
          <p>管理系统参数配置（仅管理员可访问）</p>
        </div>
        <button class="btn btn-outline" @click="$router.push('/')">
          返回列表
        </button>
      </div>

      <!-- Settings Card -->
      <div class="form-card">
        <div v-if="loading" class="loading-state">
          加载中...
        </div>

        <div v-else>
          <div v-for="setting in settings" :key="setting.key" class="setting-item">
            <div class="setting-info">
              <label class="setting-label">{{ setting.description }}</label>
              <span class="setting-key">{{ setting.key }}</span>
            </div>
            <div class="setting-control">
              <input
                v-model="editValues[setting.key]"
                type="text"
                class="form-input"
                :class="{ changed: editValues[setting.key] !== setting.value }"
                :style="setting.key === 'external_access_key' ? { width: '200px' } : {}"
                :placeholder="setting.key === 'external_access_key' ? '留空则不启用' : ''"
              />
              <button
                v-if="editValues[setting.key] !== setting.value"
                class="btn btn-primary btn-sm"
                :disabled="saving[setting.key]"
                @click="saveSetting(setting.key)"
              >
                保存
              </button>
            </div>
          </div>

          <div v-if="settings.length === 0" class="empty-state">
            暂无可配置项
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { settingsApi } from '../api'

const settings = ref([])
const editValues = reactive({})
const saving = reactive({})
const loading = ref(true)

onMounted(async () => {
  try {
    const data = await settingsApi.list()
    settings.value = data
    for (const s of data) {
      editValues[s.key] = s.value
    }
  } catch (e) {
    ElMessage.error(e.detail || '加载设置失败')
  } finally {
    loading.value = false
  }
})

async function saveSetting(key) {
  saving[key] = true
  try {
    const updated = await settingsApi.update(key, editValues[key])
    // 更新本地数据
    const idx = settings.value.findIndex(s => s.key === key)
    if (idx >= 0) settings.value[idx].value = updated.value
    ElMessage.success('已保存')
  } catch (e) {
    ElMessage.error(e.detail || '保存失败')
  } finally {
    saving[key] = false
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
  max-width: 800px;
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
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: #1f6392; color: white; }
.btn-primary:hover:not(:disabled) { background: #0e4a70; }
.btn-outline { background: white; border: 1px solid #cbd5e1; color: #2c3e50; }
.btn-outline:hover { background: #f8fafc; }
.btn-sm { padding: 6px 14px; font-size: 0.8rem; }

.form-card {
  background: white;
  border-radius: 24px;
  padding: 32px;
  box-shadow: 0 8px 20px rgba(0,0,0,0.05);
  border: 1px solid #eef2f6;
}

.setting-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 18px 0;
  border-bottom: 1px solid #f0f2f6;
}

.setting-item:last-child {
  border-bottom: none;
}

.setting-info {
  flex: 1;
}

.setting-label {
  display: block;
  font-size: 0.95rem;
  font-weight: 600;
  color: #2c3e50;
}

.setting-key {
  font-size: 0.8rem;
  color: #8896a8;
  font-family: monospace;
}

.setting-control {
  display: flex;
  gap: 10px;
  align-items: center;
}

.form-input {
  width: 120px;
  padding: 8px 12px;
  border: 1px solid #d0d7e2;
  border-radius: 10px;
  font-size: 0.9rem;
  color: #2c3e50;
  background: #fafbfc;
  transition: border-color 0.2s;
}

.form-input:focus {
  outline: none;
  border-color: #1f6392;
  background: white;
}

.form-input.changed {
  border-color: #f59e0b;
  background: #fffbeb;
}

.loading-state {
  text-align: center;
  padding: 40px;
  color: #8896a8;
  font-size: 0.95rem;
}

.loading-state i {
  margin-right: 8px;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #8896a8;
}
</style>
