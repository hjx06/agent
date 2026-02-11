<template>
  <div class="workflow-editor-enhanced">
    <!-- 顶部工具栏 -->
    <div class="editor-header">
      <div class="header-left">
        <el-button text @click="goBack">
          <el-icon><ArrowLeft /></el-icon>
        </el-button>
        <el-input
          v-model="workflow.name"
          class="workflow-name"
          placeholder="工作流名称"
        />
        <el-tag v-if="workflow.is_published" type="success" size="small">已发布</el-tag>
        <el-tag v-else type="info" size="small">草稿</el-tag>
      </div>
      <div class="header-right">
        <el-button @click="showDebugPanel = true">
          <el-icon><VideoPlay /></el-icon>
          调试
        </el-button>
        <el-button @click="saveWorkflow" :loading="saving">
          <el-icon><DocumentCopy /></el-icon>
          保存
        </el-button>
        <el-button type="primary" @click="publishWorkflow" :loading="publishing">
          <el-icon><Upload /></el-icon>
          发布
        </el-button>
        <el-dropdown @command="handleMoreCommand">
          <el-button>
            <el-icon><More /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="version">版本管理</el-dropdown-item>
              <el-dropdown-item command="export">导出</el-dropdown-item>
              <el-dropdown-item command="import">导入</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <!-- 主编辑区 -->
    <div class="editor-main">
      <!-- 左侧节点面板 -->
      <div class="left-panel" :class="{ collapsed: leftPanelCollapsed }">
        <div class="panel-toggle" @click="leftPanelCollapsed = !leftPanelCollapsed">
          <el-icon><component :is="leftPanelCollapsed ? 'ArrowRight' : 'ArrowLeft'" /></el-icon>
        </div>
        <div v-show="!leftPanelCollapsed" class="panel-content">
          <NodeTypesPanel @add-node="handleAddNode" />
        </div>
      </div>

      <!-- 画布区域 -->
      <div class="canvas-container">
        <WorkflowCanvas
          v-model="workflowData"
          @node-select="handleNodeSelect"
          @node-edit="handleNodeEdit"
          @validate="handleValidate"
        />
      </div>

      <!-- 右侧属性面板 -->
      <div class="right-panel" :class="{ visible: !!selectedNode }">
        <NodePropertiesPanel
          v-if="selectedNode"
          :node="selectedNode"
          :available-nodes="workflowData.nodes"
          :available-variables="availableVariables"
          @update="handleNodeUpdate"
          @close="selectedNode = null"
        />
      </div>
    </div>

    <!-- 底部状态栏 -->
    <div class="editor-footer">
      <div class="status-left">
        <span class="status-item">
          <el-icon><Connection /></el-icon>
          {{ workflowData.nodes.length }} 个节点
        </span>
        <span class="status-item">
          <el-icon><Link /></el-icon>
          {{ workflowData.connections.length }} 条连接
        </span>
      </div>
      <div class="status-right">
        <el-tag v-if="validationResult?.valid" type="success" size="small">
          <el-icon><Check /></el-icon> 验证通过
        </el-tag>
        <el-tag v-else-if="validationResult?.errors?.length" type="danger" size="small">
          <el-icon><Warning /></el-icon> {{ validationResult.errors.length }} 个错误
        </el-tag>
        <span class="save-status" v-if="lastSaved">
          上次保存: {{ formatTime(lastSaved) }}
        </span>
      </div>
    </div>

    <!-- 调试面板抽屉 -->
    <el-drawer
      v-model="showDebugPanel"
      title="工作流调试"
      direction="rtl"
      size="50%"
    >
      <WorkflowDebugPanel
        :workflow-id="workflow.id"
        :workflow-data="workflowData"
        @node-highlight="highlightNode"
      />
    </el-drawer>

    <!-- 版本管理对话框 -->
    <el-dialog
      v-model="showVersionDialog"
      title="版本管理"
      width="800px"
    >
      <VersionManager
        :entity-type="'workflow'"
        :entity-id="workflow.id"
        @rollback="handleVersionRollback"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft, ArrowRight, VideoPlay, DocumentCopy, Upload, More,
  Connection, Link, Check, Warning
} from '@element-plus/icons-vue'
import WorkflowCanvas from './WorkflowCanvas.vue'
import NodeTypesPanel from './NodeTypesPanel.vue'
import NodePropertiesPanel from './NodePropertiesPanel.vue'
import WorkflowDebugPanel from './WorkflowDebugPanel.vue'
import VersionManager from './VersionManager.vue'

// Router
const route = useRoute()
const router = useRouter()

// State
const workflow = reactive({
  id: null as number | null,
  name: '未命名工作流',
  description: '',
  is_published: false
})

const workflowData = reactive({
  nodes: [] as any[],
  connections: [] as any[]
})

const selectedNode = ref<any>(null)
const leftPanelCollapsed = ref(false)

const saving = ref(false)
const publishing = ref(false)
const lastSaved = ref<Date | null>(null)

const validationResult = ref<any>(null)

// Panels
const showDebugPanel = ref(false)
const showVersionDialog = ref(false)

// Computed
const availableVariables = computed(() => {
  const vars = ['user_input', 'context']
  workflowData.nodes.forEach(node => {
    if (node.config?.output_variable) {
      vars.push(node.config.output_variable)
    }
  })
  return vars
})

// Methods
const goBack = () => {
  router.back()
}

const fetchWorkflow = async () => {
  const id = route.params.id
  if (!id || id === 'new') return

  try {
    const response = await fetch(`/api/workflows/${id}`)
    const data = await response.json()
    
    workflow.id = data.id
    workflow.name = data.name
    workflow.description = data.description
    workflow.is_published = data.is_published
    
    workflowData.nodes = data.definition?.nodes || []
    workflowData.connections = data.definition?.connections || []
  } catch (error) {
    ElMessage.error('加载工作流失败')
  }
}

const saveWorkflow = async () => {
  saving.value = true
  try {
    const payload = {
      name: workflow.name,
      description: workflow.description,
      definition: {
        nodes: workflowData.nodes,
        connections: workflowData.connections
      }
    }

    const url = workflow.id ? `/api/workflows/${workflow.id}` : '/api/workflows'
    const method = workflow.id ? 'PUT' : 'POST'

    const response = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })

    const result = await response.json()
    
    if (result.id) {
      workflow.id = result.id
      lastSaved.value = new Date()
      ElMessage.success('保存成功')
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    saving.value = false
  }
}

const publishWorkflow = async () => {
  await ElMessageBox.confirm('确定要发布此工作流吗？', '确认发布')
  
  publishing.value = true
  try {
    await saveWorkflow()
    
    const response = await fetch(`/api/workflows/${workflow.id}/publish`, {
      method: 'POST'
    })
    
    const result = await response.json()
    
    if (result.success) {
      workflow.is_published = true
      ElMessage.success('发布成功')
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '发布失败')
  } finally {
    publishing.value = false
  }
}

const handleMoreCommand = (command: string) => {
  switch (command) {
    case 'version':
      showVersionDialog.value = true
      break
    case 'export':
      exportWorkflow()
      break
    case 'import':
      // Trigger import
      break
  }
}

const exportWorkflow = () => {
  const data = JSON.stringify({
    name: workflow.name,
    description: workflow.description,
    definition: workflowData
  }, null, 2)
  
  const blob = new Blob([data], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${workflow.name || 'workflow'}.json`
  a.click()
  URL.revokeObjectURL(url)
}

const handleAddNode = (nodeType: string) => {
  // Add node at center of canvas
  const newNode = {
    id: `node_${Date.now()}`,
    type: nodeType,
    name: '',
    position: { x: 300, y: 200 },
    config: {}
  }
  workflowData.nodes.push(newNode)
  selectedNode.value = newNode
}

const handleNodeSelect = (node: any) => {
  selectedNode.value = node
}

const handleNodeEdit = (node: any) => {
  selectedNode.value = node
}

const handleNodeUpdate = (node: any) => {
  const index = workflowData.nodes.findIndex(n => n.id === node.id)
  if (index !== -1) {
    workflowData.nodes[index] = node
  }
}

const handleValidate = (result: any) => {
  validationResult.value = result
}

const handleVersionRollback = (version: any) => {
  ElMessageBox.confirm(`确定要回滚到版本 ${version.version} 吗？`, '确认回滚').then(async () => {
    try {
      const response = await fetch(`/api/workflows/${workflow.id}/versions/${version.id}/rollback`, {
        method: 'POST'
      })
      const result = await response.json()
      
      if (result.success) {
        ElMessage.success('回滚成功')
        showVersionDialog.value = false
        fetchWorkflow()
      }
    } catch (error) {
      ElMessage.error('回滚失败')
    }
  })
}

const highlightNode = (nodeId: string) => {
  // Highlight node in canvas during debug
  const node = workflowData.nodes.find(n => n.id === nodeId)
  if (node) {
    selectedNode.value = node
  }
}

const formatTime = (date: Date) => {
  return date.toLocaleTimeString('zh-CN')
}

// Auto-save
let autoSaveTimer: number
watch(workflowData, () => {
  if (autoSaveTimer) clearTimeout(autoSaveTimer)
  autoSaveTimer = window.setTimeout(() => {
    if (workflow.id) {
      saveWorkflow()
    }
  }, 30000) // Auto-save every 30s of inactivity
}, { deep: true })

// Lifecycle
onMounted(() => {
  fetchWorkflow()
})
</script>

<style scoped lang="scss">
.workflow-editor-enhanced {
  width: 100%;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  
  .editor-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 16px;
    background: white;
    border-bottom: 1px solid var(--el-border-color-light);
    
    .header-left {
      display: flex;
      align-items: center;
      gap: 12px;
      
      .workflow-name {
        width: 250px;
        
        :deep(.el-input__inner) {
          font-size: 16px;
          font-weight: 600;
        }
      }
    }
    
    .header-right {
      display: flex;
      align-items: center;
      gap: 8px;
    }
  }
  
  .editor-main {
    flex: 1;
    display: flex;
    overflow: hidden;
    
    .left-panel {
      width: 280px;
      background: white;
      border-right: 1px solid var(--el-border-color-light);
      position: relative;
      transition: width 0.3s;
      
      &.collapsed {
        width: 40px;
      }
      
      .panel-toggle {
        position: absolute;
        top: 50%;
        right: -12px;
        transform: translateY(-50%);
        width: 24px;
        height: 48px;
        background: white;
        border: 1px solid var(--el-border-color-light);
        border-radius: 0 4px 4px 0;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        z-index: 10;
        
        &:hover {
          background: var(--el-fill-color-light);
        }
      }
      
      .panel-content {
        height: 100%;
        overflow: auto;
      }
    }
    
    .canvas-container {
      flex: 1;
      position: relative;
    }
    
    .right-panel {
      width: 0;
      background: white;
      border-left: 1px solid var(--el-border-color-light);
      overflow: hidden;
      transition: width 0.3s;
      
      &.visible {
        width: 350px;
      }
    }
  }
  
  .editor-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 16px;
    background: white;
    border-top: 1px solid var(--el-border-color-light);
    
    .status-left,
    .status-right {
      display: flex;
      align-items: center;
      gap: 16px;
    }
    
    .status-item {
      display: flex;
      align-items: center;
      gap: 4px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
    
    .save-status {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }
}
</style>
