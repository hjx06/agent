<template>
  <div class="asset-migration">
    <el-tabs v-model="activeTab">
      <!-- 导出标签页 -->
      <el-tab-pane label="导出资产" name="export">
        <div class="export-section">
          <h4>选择要导出的资产</h4>
          
          <!-- 资产类型选择 -->
          <div class="asset-type-selector">
            <el-checkbox-group v-model="selectedTypes">
              <el-checkbox 
                v-for="type in assetTypes" 
                :key="type.value"
                :label="type.value"
              >
                <el-icon><component :is="type.icon" /></el-icon>
                {{ type.label }}
              </el-checkbox>
            </el-checkbox-group>
          </div>

          <!-- 资产列表 -->
          <div class="asset-lists">
            <div v-for="type in selectedTypes" :key="type" class="asset-list">
              <div class="list-header">
                <h5>{{ getAssetTypeLabel(type) }}</h5>
                <el-checkbox
                  :model-value="isAllSelected(type)"
                  :indeterminate="isIndeterminate(type)"
                  @change="toggleSelectAll(type)"
                >
                  全选
                </el-checkbox>
              </div>
              
              <el-checkbox-group v-model="selectedAssets[type]">
                <el-checkbox
                  v-for="asset in assets[type]"
                  :key="asset.id"
                  :label="asset.id"
                  class="asset-checkbox"
                >
                  <div class="asset-item-info">
                    <span class="asset-name">{{ asset.name }}</span>
                    <span class="asset-meta">{{ asset.description || asset.updated_at }}</span>
                  </div>
                </el-checkbox>
              </el-checkbox-group>
              
              <el-empty v-if="!assets[type]?.length" description="暂无资产" :image-size="40" />
            </div>
          </div>

          <!-- 导出配置 -->
          <div class="export-config">
            <el-form label-width="120px" size="small">
              <el-form-item label="导出名称">
                <el-input v-model="exportName" placeholder="输入导出包名称" />
              </el-form-item>
              <el-form-item label="包含依赖">
                <el-switch v-model="includeDependencies" />
                <span class="hint">自动包含知识库等关联资源</span>
              </el-form-item>
            </el-form>
          </div>

          <!-- 导出按钮 -->
          <div class="action-buttons">
            <el-button 
              type="primary" 
              @click="exportAssets"
              :loading="exporting"
              :disabled="totalSelected === 0"
            >
              <el-icon><Download /></el-icon>
              导出 {{ totalSelected }} 个资产
            </el-button>
          </div>
        </div>
      </el-tab-pane>

      <!-- 导入标签页 -->
      <el-tab-pane label="导入资产" name="import">
        <div class="import-section">
          <!-- 上传区域 -->
          <el-upload
            ref="uploadRef"
            class="upload-area"
            drag
            :auto-upload="false"
            :show-file-list="false"
            accept=".zip"
            @change="handleFileChange"
          >
            <template v-if="!importFile">
              <el-icon class="upload-icon"><Upload /></el-icon>
              <div class="upload-text">
                拖拽迁移包到此处，或 <em>点击上传</em>
              </div>
              <div class="upload-hint">仅支持 .zip 格式的迁移包</div>
            </template>
            <template v-else>
              <el-icon class="success-icon"><Document /></el-icon>
              <div class="file-info">
                <span class="file-name">{{ importFile.name }}</span>
                <span class="file-size">{{ formatSize(importFile.size) }}</span>
              </div>
              <el-button size="small" text @click.stop="clearFile">更换文件</el-button>
            </template>
          </el-upload>

          <!-- 导入预览 -->
          <div v-if="importPreview" class="import-preview">
            <h4>导入预览</h4>
            <el-descriptions :column="2" border size="small">
              <el-descriptions-item label="包名称">{{ importPreview.name }}</el-descriptions-item>
              <el-descriptions-item label="创建时间">{{ importPreview.created_at }}</el-descriptions-item>
              <el-descriptions-item label="来源环境">{{ importPreview.source_env }}</el-descriptions-item>
              <el-descriptions-item label="资产数量">{{ importPreview.total_assets }}</el-descriptions-item>
            </el-descriptions>

            <!-- 资产清单 -->
            <div class="asset-manifest">
              <h5>包含资产</h5>
              <el-table :data="importPreview.assets" size="small">
                <el-table-column prop="type" label="类型" width="100">
                  <template #default="{ row }">
                    {{ getAssetTypeLabel(row.type) }}
                  </template>
                </el-table-column>
                <el-table-column prop="name" label="名称" />
                <el-table-column prop="status" label="状态" width="120">
                  <template #default="{ row }">
                    <el-tag 
                      :type="getStatusType(row.status)"
                      size="small"
                    >
                      {{ getStatusText(row.status) }}
                    </el-tag>
                  </template>
                </el-table-column>
              </el-table>
            </div>

            <!-- 冲突处理 -->
            <div class="conflict-strategy">
              <h5>冲突处理策略</h5>
              <el-radio-group v-model="conflictStrategy">
                <el-radio label="skip">跳过已存在的资产</el-radio>
                <el-radio label="replace">替换已存在的资产</el-radio>
                <el-radio label="rename">重命名后导入</el-radio>
              </el-radio-group>
            </div>
          </div>

          <!-- 导入按钮 -->
          <div class="action-buttons">
            <el-button @click="validateImport" :loading="validating" :disabled="!importFile">
              验证
            </el-button>
            <el-button 
              type="primary" 
              @click="executeImport"
              :loading="importing"
              :disabled="!importPreview"
            >
              <el-icon><Upload /></el-icon>
              执行导入
            </el-button>
          </div>
        </div>
      </el-tab-pane>

      <!-- 迁移历史 -->
      <el-tab-pane label="迁移历史" name="history">
        <el-table :data="migrationHistory" v-loading="loadingHistory">
          <el-table-column prop="name" label="名称" min-width="150" />
          <el-table-column prop="migration_type" label="类型" width="80">
            <template #default="{ row }">
              <el-tag :type="row.migration_type === 'export' ? 'success' : 'primary'" size="small">
                {{ row.migration_type === 'export' ? '导出' : '导入' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getMigrationStatusType(row.status)" size="small">
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="result.exported_count" label="资产数" width="80" />
          <el-table-column prop="created_at" label="时间" width="160">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button 
                v-if="row.migration_type === 'export' && row.package_path"
                size="small" 
                text 
                type="primary"
                @click="downloadPackage(row)"
              >
                <el-icon><Download /></el-icon>
              </el-button>
              <el-button size="small" text @click="viewMigrationDetail(row)">
                <el-icon><View /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="迁移详情" width="700px">
      <template v-if="selectedMigration">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="名称">{{ selectedMigration.name }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ selectedMigration.migration_type }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ selectedMigration.status }}</el-descriptions-item>
          <el-descriptions-item label="时间">{{ formatDate(selectedMigration.created_at) }}</el-descriptions-item>
        </el-descriptions>
        
        <div v-if="selectedMigration.result" style="margin-top: 16px;">
          <h4>结果详情</h4>
          <pre>{{ JSON.stringify(selectedMigration.result, null, 2) }}</pre>
        </div>
        
        <div v-if="selectedMigration.error_message" style="margin-top: 16px;">
          <el-alert type="error" :title="selectedMigration.error_message" :closable="false" />
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { 
  Download, Upload, Document, View,
  Avatar, Setting, Document as DocIcon, ChatDotRound, List
} from '@element-plus/icons-vue'

// Asset types
const assetTypes = [
  { value: 'agent', label: '智能体', icon: Avatar },
  { value: 'workflow', label: '工作流', icon: Setting },
  { value: 'prompt', label: '提示词', icon: DocIcon },
  { value: 'plugin', label: '插件', icon: ChatDotRound },
  { value: 'knowledge_base', label: '知识库', icon: List }
]

// State
const activeTab = ref('export')
const selectedTypes = ref(['agent', 'workflow'])
const selectedAssets = reactive<Record<string, number[]>>({
  agent: [],
  workflow: [],
  prompt: [],
  plugin: [],
  knowledge_base: []
})
const assets = reactive<Record<string, any[]>>({
  agent: [],
  workflow: [],
  prompt: [],
  plugin: [],
  knowledge_base: []
})

// Export
const exportName = ref('')
const includeDependencies = ref(true)
const exporting = ref(false)

// Import
const importFile = ref<File | null>(null)
const importPreview = ref<any>(null)
const conflictStrategy = ref('skip')
const validating = ref(false)
const importing = ref(false)

// History
const migrationHistory = ref<any[]>([])
const loadingHistory = ref(false)
const detailDialogVisible = ref(false)
const selectedMigration = ref<any>(null)

// Computed
const totalSelected = computed(() => {
  return Object.values(selectedAssets).reduce((sum, arr) => sum + arr.length, 0)
})

// Methods
const getAssetTypeLabel = (type: string) => {
  return assetTypes.find(t => t.value === type)?.label || type
}

const isAllSelected = (type: string) => {
  return assets[type]?.length > 0 && 
    selectedAssets[type]?.length === assets[type]?.length
}

const isIndeterminate = (type: string) => {
  const selected = selectedAssets[type]?.length || 0
  const total = assets[type]?.length || 0
  return selected > 0 && selected < total
}

const toggleSelectAll = (type: string) => {
  if (isAllSelected(type)) {
    selectedAssets[type] = []
  } else {
    selectedAssets[type] = assets[type]?.map(a => a.id) || []
  }
}

const fetchAssets = async () => {
  try {
    // Fetch all asset types
    for (const type of assetTypes.map(t => t.value)) {
      const response = await fetch(`/api/${type}s`)
      const data = await response.json()
      assets[type] = data[`${type}s`] || data.items || data || []
    }
  } catch (error) {
    console.error('Failed to fetch assets:', error)
  }
}

const exportAssets = async () => {
  if (totalSelected.value === 0) {
    ElMessage.warning('请选择要导出的资产')
    return
  }

  exporting.value = true
  try {
    const response = await fetch('/api/assets/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        asset_ids: selectedAssets,
        export_name: exportName.value || `export_${Date.now()}`,
        include_dependencies: includeDependencies.value
      })
    })

    const result = await response.json()
    
    if (result.success) {
      ElMessage.success(`成功导出 ${result.exported_count} 个资产`)
      // Trigger download
      if (result.package_path) {
        window.open(`/api/assets/download?path=${encodeURIComponent(result.package_path)}`)
      }
      fetchHistory()
    } else {
      throw new Error(result.error || '导出失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '导出失败')
  } finally {
    exporting.value = false
  }
}

// Import methods
const handleFileChange = (uploadFile: any) => {
  importFile.value = uploadFile.raw
  importPreview.value = null
}

const clearFile = () => {
  importFile.value = null
  importPreview.value = null
}

const validateImport = async () => {
  if (!importFile.value) return

  validating.value = true
  try {
    const formData = new FormData()
    formData.append('file', importFile.value)
    formData.append('validate_only', 'true')

    const response = await fetch('/api/assets/import', {
      method: 'POST',
      body: formData
    })

    const result = await response.json()
    
    if (result.success) {
      importPreview.value = result.validation_results
      ElMessage.success('验证通过')
    } else {
      throw new Error(result.error || '验证失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '验证失败')
  } finally {
    validating.value = false
  }
}

const executeImport = async () => {
  if (!importFile.value) return

  importing.value = true
  try {
    const formData = new FormData()
    formData.append('file', importFile.value)
    formData.append('conflict_strategy', conflictStrategy.value)

    const response = await fetch('/api/assets/import', {
      method: 'POST',
      body: formData
    })

    const result = await response.json()
    
    if (result.success) {
      ElMessage.success(`成功导入 ${result.imported_count} 个资产`)
      clearFile()
      fetchHistory()
    } else {
      throw new Error(result.error || '导入失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '导入失败')
  } finally {
    importing.value = false
  }
}

// History methods
const fetchHistory = async () => {
  loadingHistory.value = true
  try {
    const response = await fetch('/api/assets/migrations')
    const data = await response.json()
    migrationHistory.value = data.migrations || []
  } catch (error) {
    console.error('Failed to fetch migration history:', error)
  } finally {
    loadingHistory.value = false
  }
}

const downloadPackage = (migration: any) => {
  window.open(`/api/assets/download?path=${encodeURIComponent(migration.package_path)}`)
}

const viewMigrationDetail = (migration: any) => {
  selectedMigration.value = migration
  detailDialogVisible.value = true
}

// Helpers
const formatSize = (bytes: number) => {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

const formatDate = (dateStr: string) => {
  return new Date(dateStr).toLocaleString('zh-CN')
}

const getStatusType = (status: string) => {
  const map: Record<string, string> = {
    ok: 'success',
    warning: 'warning',
    error: 'danger',
    conflict: 'warning'
  }
  return map[status] || 'info'
}

const getStatusText = (status: string) => {
  const map: Record<string, string> = {
    ok: '正常',
    warning: '警告',
    error: '错误',
    conflict: '冲突'
  }
  return map[status] || status
}

const getMigrationStatusType = (status: string) => {
  const map: Record<string, string> = {
    completed: 'success',
    exported: 'success',
    failed: 'danger',
    exporting: 'warning',
    importing: 'warning'
  }
  return map[status] || 'info'
}

// Lifecycle
onMounted(() => {
  fetchAssets()
  fetchHistory()
})
</script>

<style scoped lang="scss">
.asset-migration {
  padding: 20px;
  
  h4, h5 {
    margin: 0 0 12px;
    font-size: 14px;
  }
  
  .export-section,
  .import-section {
    .asset-type-selector {
      margin-bottom: 20px;
      padding: 12px;
      background: var(--el-fill-color-light);
      border-radius: 6px;
      
      .el-checkbox {
        margin-right: 24px;
        
        .el-icon {
          margin-right: 4px;
        }
      }
    }
    
    .asset-lists {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 16px;
      margin-bottom: 20px;
      
      .asset-list {
        padding: 12px;
        background: var(--el-bg-color-page);
        border-radius: 6px;
        max-height: 300px;
        overflow-y: auto;
        
        .list-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 12px;
          
          h5 {
            margin: 0;
          }
        }
        
        .asset-checkbox {
          display: flex;
          margin-bottom: 8px;
          
          .asset-item-info {
            display: flex;
            flex-direction: column;
            
            .asset-name {
              font-weight: 500;
            }
            
            .asset-meta {
              font-size: 12px;
              color: var(--el-text-color-secondary);
            }
          }
        }
      }
    }
    
    .export-config {
      padding: 16px;
      background: var(--el-fill-color-light);
      border-radius: 6px;
      margin-bottom: 20px;
      
      .hint {
        margin-left: 12px;
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }
    }
  }
  
  .import-section {
    .upload-area {
      margin-bottom: 20px;
      
      :deep(.el-upload-dragger) {
        padding: 40px;
        
        .upload-icon {
          font-size: 48px;
          color: var(--el-text-color-secondary);
        }
        
        .success-icon {
          font-size: 48px;
          color: var(--el-color-success);
        }
        
        .upload-text {
          margin: 16px 0 8px;
          font-size: 14px;
          
          em {
            color: var(--el-color-primary);
            font-style: normal;
          }
        }
        
        .upload-hint {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
        
        .file-info {
          margin: 12px 0;
          
          .file-name {
            display: block;
            font-weight: 500;
          }
          
          .file-size {
            font-size: 12px;
            color: var(--el-text-color-secondary);
          }
        }
      }
    }
    
    .import-preview {
      padding: 16px;
      background: var(--el-bg-color-page);
      border-radius: 6px;
      margin-bottom: 20px;
      
      .asset-manifest {
        margin-top: 16px;
      }
      
      .conflict-strategy {
        margin-top: 16px;
        
        .el-radio {
          display: block;
          margin-bottom: 8px;
        }
      }
    }
  }
  
  .action-buttons {
    display: flex;
    justify-content: flex-end;
    gap: 12px;
  }
}
</style>
