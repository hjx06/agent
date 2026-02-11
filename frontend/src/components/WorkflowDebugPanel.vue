<template>
  <div class="workflow-debug-panel">
    <!-- 调试工具栏 -->
    <div class="debug-toolbar">
      <div class="toolbar-left">
        <el-button-group>
          <el-button 
            :type="session && !isPaused ? 'primary' : 'default'"
            @click="startOrContinue"
            :disabled="isRunning && !isPaused"
          >
            <el-icon><VideoPlay /></el-icon>
            {{ session ? (isPaused ? '继续' : '运行中') : '开始调试' }}
          </el-button>
          <el-button @click="stepInto" :disabled="!isPaused">
            <el-icon><Right /></el-icon>
            单步
          </el-button>
          <el-button @click="pause" :disabled="!isRunning || isPaused">
            <el-icon><VideoPause /></el-icon>
            暂停
          </el-button>
          <el-button type="danger" @click="stopDebug" :disabled="!session">
            <el-icon><SwitchButton /></el-icon>
            停止
          </el-button>
        </el-button-group>
      </div>
      
      <div class="toolbar-right">
        <el-tag :type="connectionType" size="small">
          {{ connectionStatus }}
        </el-tag>
      </div>
    </div>

    <!-- 调试主区域 -->
    <div class="debug-main">
      <!-- 断点列表 -->
      <div class="debug-section breakpoints-section">
        <div class="section-header">
          <h4>断点</h4>
          <el-button size="small" text @click="clearAllBreakpoints">清除全部</el-button>
        </div>
        <div class="breakpoints-list">
          <div
            v-for="bp in breakpoints"
            :key="bp.id"
            class="breakpoint-item"
            :class="{ disabled: !bp.enabled }"
          >
            <el-checkbox 
              :model-value="bp.enabled" 
              @change="toggleBreakpoint(bp.id)"
            />
            <span class="bp-node">{{ getNodeName(bp.node_id) }}</span>
            <el-tag size="small" type="info">{{ bp.type }}</el-tag>
            <span class="bp-hits">{{ bp.hit_count }}次</span>
            <el-button size="small" text type="danger" @click="removeBreakpoint(bp.id)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <el-empty v-if="breakpoints.length === 0" description="无断点" :image-size="60" />
        </div>
      </div>

      <!-- 调用栈 -->
      <div class="debug-section callstack-section">
        <div class="section-header">
          <h4>调用栈</h4>
        </div>
        <div class="callstack-list">
          <div
            v-for="(frame, index) in callStack"
            :key="index"
            class="callstack-item"
            :class="{ current: index === 0 }"
            @click="selectFrame(frame)"
          >
            <el-icon><Right /></el-icon>
            <span class="frame-name">{{ frame.node_name }}</span>
            <span class="frame-time">{{ formatTime(frame.timestamp) }}</span>
          </div>
          <el-empty v-if="callStack.length === 0" description="未执行" :image-size="60" />
        </div>
      </div>

      <!-- 变量监视 -->
      <div class="debug-section variables-section">
        <div class="section-header">
          <h4>变量</h4>
          <el-button size="small" text @click="addWatch">
            <el-icon><Plus /></el-icon>
            添加监视
          </el-button>
        </div>
        <div class="variables-list">
          <el-tree
            :data="variablesTree"
            :props="{ label: 'name', children: 'children' }"
            default-expand-all
          >
            <template #default="{ node, data }">
              <div class="variable-item">
                <span class="var-name">{{ data.name }}</span>
                <span class="var-type">{{ data.type }}</span>
                <span class="var-value">{{ formatValue(data.value) }}</span>
                <el-button
                  v-if="isPaused && data.editable"
                  size="small"
                  text
                  @click.stop="editVariable(data)"
                >
                  <el-icon><Edit /></el-icon>
                </el-button>
              </div>
            </template>
          </el-tree>
        </div>
      </div>

      <!-- 执行日志 -->
      <div class="debug-section logs-section">
        <div class="section-header">
          <h4>执行日志</h4>
          <el-button size="small" text @click="clearLogs">清除</el-button>
        </div>
        <div class="logs-list" ref="logsContainer">
          <div
            v-for="(log, index) in logs"
            :key="index"
            :class="['log-item', `log-${log.type}`]"
          >
            <span class="log-time">{{ formatLogTime(log.timestamp) }}</span>
            <el-tag :type="getLogTagType(log.type)" size="small">{{ log.type }}</el-tag>
            <span class="log-message">{{ log.message }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 变量编辑对话框 -->
    <el-dialog v-model="editDialogVisible" title="编辑变量" width="400px">
      <el-form>
        <el-form-item :label="editingVariable?.name">
          <el-input
            v-if="editingVariable?.type === 'string'"
            v-model="editValue"
            type="textarea"
            rows="3"
          />
          <el-input-number
            v-else-if="editingVariable?.type === 'number'"
            v-model="editValue"
          />
          <el-input
            v-else
            v-model="editValue"
            type="textarea"
            rows="5"
            placeholder="JSON格式"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveVariable">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { 
  VideoPlay, VideoPause, Right, SwitchButton, Delete, Plus, Edit 
} from '@element-plus/icons-vue'
import { 
  DebugWebSocket, 
  createDebugSession, 
  endDebugSession,
  addBreakpoint as apiAddBreakpoint,
  removeBreakpoint as apiRemoveBreakpoint,
  toggleBreakpoint as apiToggleBreakpoint,
  sendDebugAction,
  setVariable as apiSetVariable,
  type DebugSession,
  type Breakpoint,
  type CallStackFrame,
  type DebugEvent
} from '@/api/workflow-debug'

interface Props {
  workflowId: number
  nodes: any[]
}

const props = defineProps<Props>()
const emit = defineEmits(['node-highlight', 'breakpoint-hit', 'execution-complete'])

// State
const session = ref<DebugSession | null>(null)
const wsConnection = ref<DebugWebSocket | null>(null)
const isConnected = ref(false)
const isRunning = ref(false)
const isPaused = ref(false)
const breakpoints = ref<Breakpoint[]>([])
const callStack = ref<CallStackFrame[]>([])
const variables = ref<Record<string, any>>({})
const logs = ref<Array<{ type: string; message: string; timestamp: Date }>>([])

// Edit variable
const editDialogVisible = ref(false)
const editingVariable = ref<any>(null)
const editValue = ref<any>(null)

// Refs
const logsContainer = ref<HTMLElement | null>(null)

// Computed
const connectionStatus = computed(() => {
  if (!session.value) return '未连接'
  if (isConnected.value) return '已连接'
  return '连接中...'
})

const connectionType = computed(() => {
  if (!session.value) return 'info'
  if (isConnected.value) return 'success'
  return 'warning'
})

const variablesTree = computed(() => {
  return Object.entries(variables.value).map(([key, value]) => ({
    name: key,
    value: value,
    type: typeof value,
    editable: true,
    children: typeof value === 'object' && value !== null
      ? Object.entries(value).map(([k, v]) => ({
          name: k,
          value: v,
          type: typeof v,
          editable: false
        }))
      : undefined
  }))
})

// Methods
const getNodeName = (nodeId: string) => {
  const node = props.nodes.find(n => n.id === nodeId)
  return node?.name || nodeId
}

const formatTime = (timestamp: string) => {
  return new Date(timestamp).toLocaleTimeString()
}

const formatLogTime = (date: Date) => {
  return date.toLocaleTimeString('zh-CN', { 
    hour: '2-digit', 
    minute: '2-digit', 
    second: '2-digit',
    fractionalSecondDigits: 3
  })
}

const formatValue = (value: any) => {
  if (typeof value === 'object') {
    return JSON.stringify(value).slice(0, 50) + '...'
  }
  return String(value).slice(0, 50)
}

const getLogTagType = (type: string) => {
  const map: Record<string, string> = {
    'node_enter': 'info',
    'node_complete': 'success',
    'node_error': 'danger',
    'breakpoint_hit': 'warning',
    'info': 'info'
  }
  return map[type] || 'info'
}

const addLog = (type: string, message: string) => {
  logs.value.push({ type, message, timestamp: new Date() })
  nextTick(() => {
    if (logsContainer.value) {
      logsContainer.value.scrollTop = logsContainer.value.scrollHeight
    }
  })
}

const clearLogs = () => {
  logs.value = []
}

// Debug control
const startOrContinue = async () => {
  if (!session.value) {
    await startDebug()
  } else if (isPaused.value) {
    continueExecution()
  }
}

const startDebug = async () => {
  try {
    const result = await createDebugSession(props.workflowId)
    session.value = result
    
    // Connect WebSocket
    wsConnection.value = new DebugWebSocket(result.session_id)
    
    wsConnection.value.on('all', handleDebugEvent)
    
    await wsConnection.value.connect()
    isConnected.value = true
    isRunning.value = true
    
    addLog('info', '调试会话已启动')
    ElMessage.success('调试会话已启动')
  } catch (error) {
    ElMessage.error('启动调试失败')
    console.error(error)
  }
}

const continueExecution = () => {
  if (wsConnection.value) {
    wsConnection.value.sendAction('continue')
    isPaused.value = false
    addLog('info', '继续执行')
  }
}

const stepInto = () => {
  if (wsConnection.value) {
    wsConnection.value.sendAction('step_into')
    addLog('info', '单步执行')
  }
}

const pause = () => {
  if (wsConnection.value) {
    wsConnection.value.sendAction('pause')
    isPaused.value = true
    addLog('info', '已暂停')
  }
}

const stopDebug = async () => {
  try {
    if (wsConnection.value) {
      wsConnection.value.sendAction('stop')
      wsConnection.value.close()
      wsConnection.value = null
    }
    
    if (session.value) {
      await endDebugSession(session.value.session_id)
    }
    
    session.value = null
    isConnected.value = false
    isRunning.value = false
    isPaused.value = false
    
    addLog('info', '调试已停止')
    ElMessage.info('调试已停止')
  } catch (error) {
    console.error(error)
  }
}

// Breakpoint management
const addBreakpointToNode = async (nodeId: string, type: Breakpoint['type'] = 'before_node') => {
  if (!session.value) return
  
  try {
    const result = await apiAddBreakpoint(session.value.session_id, nodeId, type)
    breakpoints.value.push({
      id: result.breakpoint_id,
      node_id: nodeId,
      type: type,
      hit_count: 0,
      enabled: true
    })
    addLog('info', `断点已添加: ${getNodeName(nodeId)}`)
  } catch (error) {
    ElMessage.error('添加断点失败')
  }
}

const removeBreakpoint = async (breakpointId: string) => {
  if (!session.value) return
  
  try {
    await apiRemoveBreakpoint(session.value.session_id, breakpointId)
    const index = breakpoints.value.findIndex(bp => bp.id === breakpointId)
    if (index > -1) {
      breakpoints.value.splice(index, 1)
    }
  } catch (error) {
    ElMessage.error('删除断点失败')
  }
}

const toggleBreakpoint = async (breakpointId: string) => {
  if (!session.value) return
  
  try {
    await apiToggleBreakpoint(session.value.session_id, breakpointId)
    const bp = breakpoints.value.find(b => b.id === breakpointId)
    if (bp) {
      bp.enabled = !bp.enabled
    }
  } catch (error) {
    ElMessage.error('切换断点失败')
  }
}

const clearAllBreakpoints = () => {
  breakpoints.value.forEach(bp => {
    removeBreakpoint(bp.id)
  })
}

// Variable management
const addWatch = () => {
  // TODO: Implement watch expression
  ElMessage.info('添加监视表达式功能开发中')
}

const editVariable = (variable: any) => {
  editingVariable.value = variable
  editValue.value = variable.value
  editDialogVisible.value = true
}

const saveVariable = async () => {
  if (!session.value || !editingVariable.value) return
  
  try {
    await apiSetVariable(
      session.value.session_id, 
      editingVariable.value.name, 
      editValue.value
    )
    
    variables.value[editingVariable.value.name] = editValue.value
    editDialogVisible.value = false
    
    ElMessage.success('变量已更新')
  } catch (error) {
    ElMessage.error('更新变量失败')
  }
}

const selectFrame = (frame: CallStackFrame) => {
  emit('node-highlight', frame.node_id)
}

// Event handlers
const handleDebugEvent = (event: DebugEvent) => {
  switch (event.type) {
    case 'breakpoint_hit':
      isPaused.value = true
      addLog('breakpoint_hit', `断点命中: ${getNodeName(event.node_id || '')}`)
      emit('breakpoint-hit', event)
      emit('node-highlight', event.node_id)
      if (event.variables) {
        variables.value = event.variables
      }
      break
      
    case 'node_enter':
      addLog('node_enter', `进入节点: ${event.node_name}`)
      emit('node-highlight', event.node_id)
      if (event.variables) {
        variables.value = event.variables
      }
      break
      
    case 'node_complete':
      addLog('node_complete', `节点完成: ${event.node_name}`)
      if (event.variables) {
        variables.value = event.variables
      }
      break
      
    case 'node_error':
      addLog('node_error', `节点错误: ${event.node_name} - ${event.error}`)
      break
      
    case 'session_state':
      if (event.data) {
        breakpoints.value = event.data.breakpoints || []
        callStack.value = event.data.call_stack || []
        variables.value = event.data.variables || {}
        isPaused.value = event.data.is_paused || false
      }
      break
      
    case 'stopped':
      isRunning.value = false
      isPaused.value = false
      addLog('info', '执行已停止')
      emit('execution-complete')
      break
  }
}

// Expose methods for parent component
defineExpose({
  addBreakpointToNode,
  startDebug,
  stopDebug
})

// Cleanup
onUnmounted(() => {
  if (wsConnection.value) {
    wsConnection.value.close()
  }
})
</script>

<style scoped lang="scss">
.workflow-debug-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--el-bg-color);
  border-left: 1px solid var(--el-border-color);
  
  .debug-toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    border-bottom: 1px solid var(--el-border-color-lighter);
    background: var(--el-bg-color-page);
  }
  
  .debug-main {
    flex: 1;
    overflow-y: auto;
  }
  
  .debug-section {
    border-bottom: 1px solid var(--el-border-color-lighter);
    
    .section-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
      background: var(--el-fill-color-light);
      
      h4 {
        margin: 0;
        font-size: 12px;
        font-weight: 600;
        color: var(--el-text-color-secondary);
        text-transform: uppercase;
      }
    }
  }
  
  .breakpoints-list,
  .callstack-list {
    padding: 8px;
    
    .breakpoint-item,
    .callstack-item {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 8px;
      border-radius: 4px;
      font-size: 12px;
      
      &:hover {
        background: var(--el-fill-color);
      }
      
      &.disabled {
        opacity: 0.5;
      }
      
      &.current {
        background: var(--el-color-primary-light-9);
      }
      
      .bp-node,
      .frame-name {
        flex: 1;
      }
      
      .bp-hits,
      .frame-time {
        color: var(--el-text-color-secondary);
        font-size: 11px;
      }
    }
  }
  
  .variables-list {
    padding: 8px;
    
    .variable-item {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      
      .var-name {
        font-weight: 500;
        color: var(--el-color-primary);
      }
      
      .var-type {
        color: var(--el-text-color-secondary);
        font-size: 11px;
      }
      
      .var-value {
        flex: 1;
        color: var(--el-text-color-regular);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }
  }
  
  .logs-list {
    height: 200px;
    overflow-y: auto;
    padding: 8px;
    font-family: 'Consolas', monospace;
    font-size: 11px;
    background: var(--el-bg-color-page);
    
    .log-item {
      display: flex;
      align-items: flex-start;
      gap: 8px;
      padding: 2px 0;
      
      .log-time {
        color: var(--el-text-color-secondary);
        flex-shrink: 0;
      }
      
      .log-message {
        flex: 1;
        word-break: break-all;
      }
      
      &.log-node_error {
        color: var(--el-color-danger);
      }
      
      &.log-breakpoint_hit {
        color: var(--el-color-warning);
      }
    }
  }
}
</style>
