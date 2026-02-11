<template>
  <div class="version-manager">
    <!-- 版本列表头部 -->
    <div class="version-header">
      <h3>版本管理</h3>
      <div class="header-actions">
        <el-button type="primary" size="small" @click="createVersion">
          <el-icon><Plus /></el-icon>
          创建版本
        </el-button>
        <el-button size="small" @click="refreshVersions">
          <el-icon><Refresh /></el-icon>
        </el-button>
      </div>
    </div>

    <!-- 版本时间线 -->
    <div class="version-timeline" v-loading="loading">
      <el-timeline>
        <el-timeline-item
          v-for="version in versions"
          :key="version.id"
          :timestamp="formatDate(version.created_at)"
          :type="getVersionType(version)"
          :hollow="version.id !== currentVersionId"
        >
          <div class="version-card" :class="{ current: version.id === currentVersionId }">
            <div class="version-info">
              <div class="version-title">
                <span class="version-number">v{{ version.version_number }}</span>
                <el-tag v-if="version.is_published" type="success" size="small">已发布</el-tag>
                <el-tag v-if="version.id === currentVersionId" size="small">当前</el-tag>
              </div>
              <div class="version-meta">
                <span v-if="version.created_by_name">
                  <el-icon><User /></el-icon>
                  {{ version.created_by_name }}
                </span>
                <span v-if="version.description">{{ version.description }}</span>
              </div>
            </div>
            
            <div class="version-actions">
              <el-button-group>
                <el-button size="small" @click="previewVersion(version)">
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button size="small" @click="compareVersion(version)">
                  <el-icon><Histogram /></el-icon>
                </el-button>
                <el-button 
                  size="small" 
                  @click="rollbackToVersion(version)"
                  :disabled="version.id === currentVersionId"
                >
                  <el-icon><RefreshLeft /></el-icon>
                </el-button>
                <el-button 
                  size="small" 
                  type="primary"
                  @click="publishVersion(version)"
                  :disabled="version.is_published"
                  v-if="!version.is_published"
                >
                  <el-icon><Upload /></el-icon>
                </el-button>
              </el-button-group>
            </div>
          </div>
        </el-timeline-item>
      </el-timeline>
      
      <el-empty v-if="versions.length === 0 && !loading" description="暂无版本记录" />
    </div>

    <!-- 创建版本对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建新版本" width="500px">
      <el-form :model="newVersionForm" label-width="80px">
        <el-form-item label="版本描述">
          <el-input
            v-model="newVersionForm.description"
            type="textarea"
            rows="3"
            placeholder="描述这个版本的变更内容..."
          />
        </el-form-item>
        <el-form-item label="变更类型">
          <el-radio-group v-model="newVersionForm.change_type">
            <el-radio label="patch">补丁 (Patch)</el-radio>
            <el-radio label="minor">次要 (Minor)</el-radio>
            <el-radio label="major">主要 (Major)</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmCreateVersion" :loading="creating">
          创建
        </el-button>
      </template>
    </el-dialog>

    <!-- 版本对比对话框 -->
    <el-dialog v-model="compareDialogVisible" title="版本对比" width="900px">
      <div class="compare-container">
        <div class="compare-selector">
          <el-select v-model="compareFrom" placeholder="选择基准版本" style="width: 200px;">
            <el-option
              v-for="v in versions"
              :key="v.id"
              :label="`v${v.version_number}`"
              :value="v.version_number"
            />
          </el-select>
          <span class="compare-arrow">→</span>
          <el-select v-model="compareTo" placeholder="选择对比版本" style="width: 200px;">
            <el-option
              v-for="v in versions"
              :key="v.id"
              :label="`v${v.version_number}`"
              :value="v.version_number"
            />
          </el-select>
          <el-button type="primary" @click="executeCompare" :loading="comparing">对比</el-button>
        </div>
        
        <div v-if="compareResult" class="compare-result">
          <div class="compare-stats">
            <el-statistic title="新增" :value="compareResult.added?.length || 0" />
            <el-statistic title="删除" :value="compareResult.removed?.length || 0" />
            <el-statistic title="修改" :value="compareResult.modified?.length || 0" />
          </div>
          
          <el-tabs>
            <el-tab-pane label="配置变更">
              <div class="diff-content">
                <pre v-if="compareResult.config_diff">{{ compareResult.config_diff }}</pre>
                <el-empty v-else description="无配置变更" />
              </div>
            </el-tab-pane>
            <el-tab-pane label="提示词变更">
              <div class="diff-content">
                <div v-for="change in compareResult.prompt_changes" :key="change.field" class="diff-item">
                  <span class="diff-field">{{ change.field }}</span>
                  <div class="diff-old">{{ change.old }}</div>
                  <div class="diff-new">{{ change.new }}</div>
                </div>
                <el-empty v-if="!compareResult.prompt_changes?.length" description="无提示词变更" />
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </div>
    </el-dialog>

    <!-- 回滚确认对话框 -->
    <el-dialog v-model="rollbackDialogVisible" title="版本回滚" width="450px">
      <el-alert type="warning" :closable="false" style="margin-bottom: 16px;">
        <template #title>
          确定要回滚到版本 <strong>v{{ rollbackTarget?.version_number }}</strong> 吗？
        </template>
        这将恢复到该版本时的配置状态。
      </el-alert>
      <el-form>
        <el-form-item label="回滚原因">
          <el-input
            v-model="rollbackReason"
            type="textarea"
            rows="2"
            placeholder="请输入回滚原因..."
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="createBackup">回滚前创建备份</el-checkbox>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rollbackDialogVisible = false">取消</el-button>
        <el-button type="danger" @click="confirmRollback" :loading="rollingBack">
          确认回滚
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, View, Histogram, RefreshLeft, Upload, User } from '@element-plus/icons-vue'

interface Version {
  id: number
  version_number: string
  description?: string
  created_at: string
  created_by?: number
  created_by_name?: string
  is_published: boolean
  changes?: Record<string, any>
}

interface Props {
  entityType: 'agent' | 'workflow' | 'prompt'
  entityId: number
}

const props = defineProps<Props>()
const emit = defineEmits(['version-changed', 'version-rollback'])

// State
const loading = ref(false)
const versions = ref<Version[]>([])
const currentVersionId = ref<number | null>(null)

// Create Version
const createDialogVisible = ref(false)
const creating = ref(false)
const newVersionForm = ref({
  description: '',
  change_type: 'patch'
})

// Compare
const compareDialogVisible = ref(false)
const comparing = ref(false)
const compareFrom = ref('')
const compareTo = ref('')
const compareResult = ref<any>(null)

// Rollback
const rollbackDialogVisible = ref(false)
const rollingBack = ref(false)
const rollbackTarget = ref<Version | null>(null)
const rollbackReason = ref('')
const createBackup = ref(true)

// Methods
const formatDate = (dateStr: string) => {
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

const getVersionType = (version: Version) => {
  if (version.is_published) return 'success'
  if (version.id === currentVersionId.value) return 'primary'
  return 'info'
}

const fetchVersions = async () => {
  loading.value = true
  try {
    // API call to fetch versions
    const response = await fetch(
      `/api/v2/${props.entityType}s/${props.entityId}/versions`
    )
    const data = await response.json()
    versions.value = data.versions || []
    
    // Find current version
    const current = versions.value.find(v => !v.is_published && v.id === Math.max(...versions.value.map(v => v.id)))
    if (current) {
      currentVersionId.value = current.id
    }
  } catch (error) {
    console.error('Failed to fetch versions:', error)
    ElMessage.error('获取版本列表失败')
  } finally {
    loading.value = false
  }
}

const refreshVersions = () => {
  fetchVersions()
}

const createVersion = () => {
  newVersionForm.value = {
    description: '',
    change_type: 'patch'
  }
  createDialogVisible.value = true
}

const confirmCreateVersion = async () => {
  creating.value = true
  try {
    const response = await fetch(
      `/api/v2/${props.entityType}s/${props.entityId}/versions`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newVersionForm.value)
      }
    )
    
    if (response.ok) {
      ElMessage.success('版本创建成功')
      createDialogVisible.value = false
      await fetchVersions()
      emit('version-changed')
    } else {
      throw new Error('创建失败')
    }
  } catch (error) {
    ElMessage.error('创建版本失败')
  } finally {
    creating.value = false
  }
}

const previewVersion = (version: Version) => {
  emit('version-changed', version.version_number)
}

const compareVersion = (version: Version) => {
  compareTo.value = version.version_number
  
  // Set compare from to previous version
  const idx = versions.value.findIndex(v => v.id === version.id)
  if (idx < versions.value.length - 1) {
    compareFrom.value = versions.value[idx + 1].version_number
  }
  
  compareDialogVisible.value = true
}

const executeCompare = async () => {
  if (!compareFrom.value || !compareTo.value) {
    ElMessage.warning('请选择要对比的版本')
    return
  }
  
  comparing.value = true
  try {
    const response = await fetch(
      `/api/v2/${props.entityType}s/${props.entityId}/versions/compare?version1=${compareFrom.value}&version2=${compareTo.value}`
    )
    compareResult.value = await response.json()
  } catch (error) {
    ElMessage.error('对比失败')
  } finally {
    comparing.value = false
  }
}

const rollbackToVersion = (version: Version) => {
  rollbackTarget.value = version
  rollbackReason.value = ''
  createBackup.value = true
  rollbackDialogVisible.value = true
}

const confirmRollback = async () => {
  if (!rollbackTarget.value) return
  
  rollingBack.value = true
  try {
    const response = await fetch(
      `/api/v2/${props.entityType}s/${props.entityId}/versions/rollback`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_version: rollbackTarget.value.version_number,
          reason: rollbackReason.value,
          create_backup: createBackup.value
        })
      }
    )
    
    if (response.ok) {
      ElMessage.success('回滚成功')
      rollbackDialogVisible.value = false
      await fetchVersions()
      emit('version-rollback', rollbackTarget.value.version_number)
    } else {
      throw new Error('回滚失败')
    }
  } catch (error) {
    ElMessage.error('回滚失败')
  } finally {
    rollingBack.value = false
  }
}

const publishVersion = async (version: Version) => {
  try {
    await ElMessageBox.confirm(
      `确定要发布版本 v${version.version_number} 吗？`,
      '发布确认',
      { type: 'info' }
    )
    
    const response = await fetch(
      `/api/v2/${props.entityType}s/${props.entityId}/versions/${version.id}/publish`,
      { method: 'POST' }
    )
    
    if (response.ok) {
      ElMessage.success('发布成功')
      await fetchVersions()
    } else {
      throw new Error('发布失败')
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('发布失败')
    }
  }
}

// Lifecycle
onMounted(() => {
  fetchVersions()
})

watch(() => props.entityId, () => {
  fetchVersions()
})
</script>

<style scoped lang="scss">
.version-manager {
  padding: 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  
  .version-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    
    h3 {
      margin: 0;
      font-size: 16px;
    }
    
    .header-actions {
      display: flex;
      gap: 8px;
    }
  }
  
  .version-timeline {
    flex: 1;
    overflow-y: auto;
    
    .version-card {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      padding: 12px;
      background: var(--el-bg-color);
      border: 1px solid var(--el-border-color-lighter);
      border-radius: 6px;
      transition: all 0.2s;
      
      &:hover {
        box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
      }
      
      &.current {
        border-color: var(--el-color-primary);
        background: var(--el-color-primary-light-9);
      }
      
      .version-info {
        .version-title {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 4px;
          
          .version-number {
            font-weight: 600;
            font-size: 14px;
          }
        }
        
        .version-meta {
          font-size: 12px;
          color: var(--el-text-color-secondary);
          display: flex;
          gap: 12px;
          
          span {
            display: flex;
            align-items: center;
            gap: 4px;
          }
        }
      }
    }
  }
  
  .compare-container {
    .compare-selector {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 20px;
      
      .compare-arrow {
        font-size: 20px;
        color: var(--el-text-color-secondary);
      }
    }
    
    .compare-stats {
      display: flex;
      gap: 40px;
      margin-bottom: 20px;
    }
    
    .diff-content {
      max-height: 400px;
      overflow-y: auto;
      
      pre {
        background: var(--el-bg-color-page);
        padding: 12px;
        border-radius: 4px;
        font-size: 12px;
        overflow-x: auto;
      }
      
      .diff-item {
        margin-bottom: 16px;
        
        .diff-field {
          font-weight: 600;
          margin-bottom: 8px;
          display: block;
        }
        
        .diff-old {
          background: #ffeef0;
          padding: 8px;
          border-radius: 4px;
          margin-bottom: 4px;
        }
        
        .diff-new {
          background: #e6ffec;
          padding: 8px;
          border-radius: 4px;
        }
      }
    }
  }
}
</style>
