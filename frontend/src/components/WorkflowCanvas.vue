<template>
  <div class="workflow-canvas" ref="canvasRef">
    <!-- 工具栏 -->
    <div class="canvas-toolbar">
      <div class="toolbar-left">
        <el-button-group>
          <el-button size="small" :disabled="!canUndo" @click="undo">
            <el-icon><RefreshLeft /></el-icon>
          </el-button>
          <el-button size="small" :disabled="!canRedo" @click="redo">
            <el-icon><RefreshRight /></el-icon>
          </el-button>
        </el-button-group>
        <el-divider direction="vertical" />
        <el-button-group>
          <el-button size="small" @click="zoomIn">
            <el-icon><ZoomIn /></el-icon>
          </el-button>
          <el-button size="small" @click="zoomOut">
            <el-icon><ZoomOut /></el-icon>
          </el-button>
          <el-button size="small" @click="fitView">
            <el-icon><FullScreen /></el-icon>
          </el-button>
        </el-button-group>
        <el-divider direction="vertical" />
        <span class="zoom-level">{{ Math.round(scale * 100) }}%</span>
      </div>
      <div class="toolbar-right">
        <el-button size="small" @click="autoLayout">
          <el-icon><Grid /></el-icon>
          自动布局
        </el-button>
        <el-button size="small" type="primary" @click="validateWorkflow">
          <el-icon><Check /></el-icon>
          验证
        </el-button>
      </div>
    </div>

    <!-- 画布区域 -->
    <div
      class="canvas-area"
      ref="canvasAreaRef"
      @dragover.prevent
      @drop="handleDrop"
      @mousedown="handleCanvasMouseDown"
      @mousemove="handleMouseMove"
      @mouseup="handleMouseUp"
      @wheel="handleWheel"
    >
      <!-- 网格背景 -->
      <div
        class="grid-background"
        :style="gridStyle"
      ></div>

      <!-- 节点容器 -->
      <div
        class="nodes-container"
        :style="containerStyle"
      >
        <!-- 连接线 -->
        <svg class="connections-layer" :style="svgStyle">
          <!-- 已有连接 -->
          <g v-for="connection in connections" :key="connection.id">
            <path
              :d="getConnectionPath(connection)"
              :class="['connection-line', { selected: connection.id === selectedConnectionId }]"
              @click="selectConnection(connection)"
            />
            <!-- 删除按钮 -->
            <g
              v-if="connection.id === selectedConnectionId"
              :transform="getDeleteButtonTransform(connection)"
              class="delete-button"
              @click.stop="deleteConnection(connection)"
            >
              <circle r="10" />
              <text dy="4">×</text>
            </g>
          </g>
          
          <!-- 正在绘制的连接线 -->
          <path
            v-if="drawingConnection"
            :d="drawingPath"
            class="connection-line drawing"
          />
        </svg>

        <!-- 节点 -->
        <div
          v-for="node in nodes"
          :key="node.id"
          :class="[
            'workflow-node',
            `node-${node.type}`,
            { selected: node.id === selectedNodeId, dragging: node.id === draggingNodeId }
          ]"
          :style="getNodeStyle(node)"
          @mousedown.stop="handleNodeMouseDown($event, node)"
          @click.stop="selectNode(node)"
          @dblclick="editNode(node)"
        >
          <!-- 节点头部 -->
          <div class="node-header" :style="{ backgroundColor: getNodeColor(node.type) }">
            <el-icon class="node-icon"><component :is="getNodeIcon(node.type)" /></el-icon>
            <span class="node-title">{{ node.name || getNodeTypeLabel(node.type) }}</span>
            <el-dropdown v-if="node.id === selectedNodeId" trigger="click" @command="handleNodeCommand">
              <el-button size="small" text class="node-menu">
                <el-icon><MoreFilled /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item :command="{ action: 'copy', node }">复制</el-dropdown-item>
                  <el-dropdown-item :command="{ action: 'delete', node }">删除</el-dropdown-item>
                  <el-dropdown-item :command="{ action: 'disable', node }">
                    {{ node.disabled ? '启用' : '禁用' }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>

          <!-- 节点内容 -->
          <div class="node-body">
            <div class="node-description" v-if="node.description">
              {{ node.description }}
            </div>
            <div class="node-preview" v-else>
              {{ getNodePreview(node) }}
            </div>
          </div>

          <!-- 连接点 -->
          <div
            v-if="hasInputPort(node.type)"
            class="port input-port"
            @mouseup.stop="handlePortMouseUp(node, 'input')"
          ></div>
          <div
            v-if="hasOutputPort(node.type)"
            class="port output-port"
            @mousedown.stop="handlePortMouseDown($event, node, 'output')"
          ></div>

          <!-- 条件分支的多输出口 -->
          <template v-if="node.type === 'condition' && node.config?.branches">
            <div
              v-for="(branch, index) in node.config.branches"
              :key="branch.id"
              class="port output-port branch-port"
              :style="{ top: `${40 + index * 30}px` }"
              @mousedown.stop="handlePortMouseDown($event, node, 'output', branch.id)"
            >
              <span class="branch-label">{{ branch.name }}</span>
            </div>
          </template>

          <!-- 节点状态 -->
          <div v-if="nodeStatuses[node.id]" class="node-status" :class="nodeStatuses[node.id]">
            <el-icon v-if="nodeStatuses[node.id] === 'running'"><Loading /></el-icon>
            <el-icon v-else-if="nodeStatuses[node.id] === 'success'"><Check /></el-icon>
            <el-icon v-else-if="nodeStatuses[node.id] === 'error'"><Close /></el-icon>
          </div>
        </div>
      </div>

      <!-- 选择框 -->
      <div
        v-if="selectionBox"
        class="selection-box"
        :style="selectionBoxStyle"
      ></div>
    </div>

    <!-- 小地图 -->
    <div class="minimap" v-if="showMinimap">
      <div class="minimap-content" :style="minimapContentStyle">
        <div
          v-for="node in nodes"
          :key="node.id"
          class="minimap-node"
          :style="getMinimapNodeStyle(node)"
        ></div>
        <div class="minimap-viewport" :style="minimapViewportStyle"></div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import {
  RefreshLeft, RefreshRight, ZoomIn, ZoomOut, FullScreen, Grid, Check,
  MoreFilled, Loading, Close,
  // Node icons
  Flag, Avatar, Document, ChatDotRound, QuestionFilled, DataLine,
  Connection, Setting, SwitchButton, Refresh, Histogram, Operation,
  Folder, Coin, Warning
} from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  modelValue: {
    nodes: any[]
    connections: any[]
  }
  readonly?: boolean
}>()

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: any): void
  (e: 'node-select', node: any): void
  (e: 'node-edit', node: any): void
  (e: 'validate', result: any): void
}>()

// Refs
const canvasRef = ref<HTMLElement>()
const canvasAreaRef = ref<HTMLElement>()

// State
const nodes = ref<any[]>([])
const connections = ref<any[]>([])

const scale = ref(1)
const panX = ref(0)
const panY = ref(0)

const selectedNodeId = ref<string | null>(null)
const selectedConnectionId = ref<string | null>(null)
const draggingNodeId = ref<string | null>(null)

const dragOffset = reactive({ x: 0, y: 0 })
const isPanning = ref(false)
const panStart = reactive({ x: 0, y: 0 })

// Drawing connection
const drawingConnection = ref(false)
const connectionStart = reactive({ nodeId: '', portType: '', branchId: '', x: 0, y: 0 })
const connectionEnd = reactive({ x: 0, y: 0 })

// Selection box
const selectionBox = ref<{ start: { x: number; y: number }; end: { x: number; y: number } } | null>(null)

// History
const history = ref<any[]>([])
const historyIndex = ref(-1)

// Node statuses (for debug)
const nodeStatuses = reactive<Record<string, string>>({})

const showMinimap = ref(true)

// Computed
const canUndo = computed(() => historyIndex.value > 0)
const canRedo = computed(() => historyIndex.value < history.value.length - 1)

const gridStyle = computed(() => ({
  backgroundSize: `${20 * scale.value}px ${20 * scale.value}px`,
  backgroundPosition: `${panX.value}px ${panY.value}px`
}))

const containerStyle = computed(() => ({
  transform: `translate(${panX.value}px, ${panY.value}px) scale(${scale.value})`,
  transformOrigin: '0 0'
}))

const svgStyle = computed(() => ({
  width: '5000px',
  height: '5000px'
}))

const selectionBoxStyle = computed(() => {
  if (!selectionBox.value) return {}
  const { start, end } = selectionBox.value
  return {
    left: `${Math.min(start.x, end.x)}px`,
    top: `${Math.min(start.y, end.y)}px`,
    width: `${Math.abs(end.x - start.x)}px`,
    height: `${Math.abs(end.y - start.y)}px`
  }
})

const minimapContentStyle = computed(() => {
  const bounds = getNodesBounds()
  return {
    width: '100%',
    height: '100%'
  }
})

const minimapViewportStyle = computed(() => {
  if (!canvasAreaRef.value) return {}
  const { clientWidth, clientHeight } = canvasAreaRef.value
  return {
    left: `${(-panX.value / 5000) * 100}%`,
    top: `${(-panY.value / 5000) * 100}%`,
    width: `${(clientWidth / scale.value / 5000) * 100}%`,
    height: `${(clientHeight / scale.value / 5000) * 100}%`
  }
})

const drawingPath = computed(() => {
  const startX = connectionStart.x
  const startY = connectionStart.y
  const endX = connectionEnd.x
  const endY = connectionEnd.y
  return `M ${startX} ${startY} C ${startX + 100} ${startY}, ${endX - 100} ${endY}, ${endX} ${endY}`
})

// Initialize from props
watch(() => props.modelValue, (value) => {
  if (value) {
    nodes.value = value.nodes || []
    connections.value = value.connections || []
  }
}, { immediate: true, deep: true })

// Node type helpers
const nodeTypeConfig: Record<string, { label: string; color: string; icon: any }> = {
  start: { label: '开始', color: '#67C23A', icon: Flag },
  end: { label: '结束', color: '#909399', icon: Flag },
  llm: { label: 'LLM节点', color: '#409EFF', icon: Avatar },
  intent: { label: '意图识别', color: '#E6A23C', icon: ChatDotRound },
  knowledge: { label: '知识检索', color: '#9B59B6', icon: Document },
  questioner: { label: '追问节点', color: '#00BCD4', icon: QuestionFilled },
  code: { label: '代码执行', color: '#2C3E50', icon: DataLine },
  plugin: { label: '插件调用', color: '#3498DB', icon: Connection },
  mcp: { label: 'MCP工具', color: '#1ABC9C', icon: Setting },
  condition: { label: '条件分支', color: '#F39C12', icon: SwitchButton },
  loop: { label: '循环节点', color: '#E74C3C', icon: Refresh },
  parallel: { label: '并行节点', color: '#9B59B6', icon: Operation },
  aggregator: { label: '聚合节点', color: '#34495E', icon: Histogram },
  subworkflow: { label: '子工作流', color: '#16A085', icon: Folder },
  memory: { label: '记忆节点', color: '#8E44AD', icon: Coin },
  guardrail: { label: '安全护栏', color: '#C0392B', icon: Warning }
}

const getNodeColor = (type: string) => nodeTypeConfig[type]?.color || '#409EFF'
const getNodeIcon = (type: string) => nodeTypeConfig[type]?.icon || Setting
const getNodeTypeLabel = (type: string) => nodeTypeConfig[type]?.label || type

const hasInputPort = (type: string) => type !== 'start'
const hasOutputPort = (type: string) => type !== 'end'

// Node styles
const getNodeStyle = (node: any) => ({
  left: `${node.position?.x || 0}px`,
  top: `${node.position?.y || 0}px`,
  opacity: node.disabled ? 0.5 : 1
})

const getNodePreview = (node: any) => {
  switch (node.type) {
    case 'llm':
      return node.config?.model || '未配置模型'
    case 'knowledge':
      return `${node.config?.knowledge_base_ids?.length || 0} 个知识库`
    case 'condition':
      return `${node.config?.branches?.length || 0} 个分支`
    default:
      return ''
  }
}

// Connection path
const getConnectionPath = (connection: any) => {
  const sourceNode = nodes.value.find(n => n.id === connection.source)
  const targetNode = nodes.value.find(n => n.id === connection.target)
  
  if (!sourceNode || !targetNode) return ''
  
  const startX = (sourceNode.position?.x || 0) + 200 // node width
  const startY = (sourceNode.position?.y || 0) + 40 // half height
  const endX = targetNode.position?.x || 0
  const endY = (targetNode.position?.y || 0) + 40
  
  const controlPointOffset = Math.min(100, Math.abs(endX - startX) / 2)
  
  return `M ${startX} ${startY} C ${startX + controlPointOffset} ${startY}, ${endX - controlPointOffset} ${endY}, ${endX} ${endY}`
}

const getDeleteButtonTransform = (connection: any) => {
  const sourceNode = nodes.value.find(n => n.id === connection.source)
  const targetNode = nodes.value.find(n => n.id === connection.target)
  
  if (!sourceNode || !targetNode) return ''
  
  const midX = ((sourceNode.position?.x || 0) + 200 + (targetNode.position?.x || 0)) / 2
  const midY = ((sourceNode.position?.y || 0) + (targetNode.position?.y || 0) + 80) / 2
  
  return `translate(${midX}, ${midY})`
}

// Event handlers
const handleDrop = (e: DragEvent) => {
  if (props.readonly) return
  
  const nodeType = e.dataTransfer?.getData('node-type')
  if (!nodeType) return
  
  const rect = canvasAreaRef.value?.getBoundingClientRect()
  if (!rect) return
  
  const x = (e.clientX - rect.left - panX.value) / scale.value
  const y = (e.clientY - rect.top - panY.value) / scale.value
  
  addNode(nodeType, x, y)
}

const addNode = (type: string, x: number, y: number) => {
  const newNode = {
    id: `node_${Date.now()}`,
    type,
    name: getNodeTypeLabel(type),
    position: { x, y },
    config: {}
  }
  
  nodes.value.push(newNode)
  saveHistory()
  emitChange()
}

const handleNodeMouseDown = (e: MouseEvent, node: any) => {
  if (props.readonly) return
  
  draggingNodeId.value = node.id
  dragOffset.x = e.clientX - (node.position?.x || 0) * scale.value - panX.value
  dragOffset.y = e.clientY - (node.position?.y || 0) * scale.value - panY.value
}

const handleCanvasMouseDown = (e: MouseEvent) => {
  if (e.target === canvasAreaRef.value) {
    if (e.button === 0 && !e.ctrlKey) {
      // Deselect
      selectedNodeId.value = null
      selectedConnectionId.value = null
    }
    
    if (e.button === 1 || (e.button === 0 && e.ctrlKey)) {
      // Start panning
      isPanning.value = true
      panStart.x = e.clientX - panX.value
      panStart.y = e.clientY - panY.value
    }
  }
}

const handleMouseMove = (e: MouseEvent) => {
  if (draggingNodeId.value) {
    const node = nodes.value.find(n => n.id === draggingNodeId.value)
    if (node) {
      node.position = {
        x: (e.clientX - dragOffset.x - panX.value) / scale.value,
        y: (e.clientY - dragOffset.y - panY.value) / scale.value
      }
    }
  }
  
  if (isPanning.value) {
    panX.value = e.clientX - panStart.x
    panY.value = e.clientY - panStart.y
  }
  
  if (drawingConnection.value) {
    const rect = canvasAreaRef.value?.getBoundingClientRect()
    if (rect) {
      connectionEnd.x = (e.clientX - rect.left - panX.value) / scale.value
      connectionEnd.y = (e.clientY - rect.top - panY.value) / scale.value
    }
  }
}

const handleMouseUp = () => {
  if (draggingNodeId.value) {
    saveHistory()
    emitChange()
  }
  
  draggingNodeId.value = null
  isPanning.value = false
  drawingConnection.value = false
}

const handleWheel = (e: WheelEvent) => {
  e.preventDefault()
  
  const delta = e.deltaY > 0 ? -0.1 : 0.1
  const newScale = Math.min(Math.max(scale.value + delta, 0.2), 2)
  
  // Zoom towards cursor
  const rect = canvasAreaRef.value?.getBoundingClientRect()
  if (rect) {
    const mouseX = e.clientX - rect.left
    const mouseY = e.clientY - rect.top
    
    panX.value = mouseX - (mouseX - panX.value) * (newScale / scale.value)
    panY.value = mouseY - (mouseY - panY.value) * (newScale / scale.value)
  }
  
  scale.value = newScale
}

// Port handlers
const handlePortMouseDown = (e: MouseEvent, node: any, portType: string, branchId?: string) => {
  if (props.readonly) return
  
  drawingConnection.value = true
  connectionStart.nodeId = node.id
  connectionStart.portType = portType
  connectionStart.branchId = branchId || ''
  
  const rect = canvasAreaRef.value?.getBoundingClientRect()
  if (rect) {
    connectionStart.x = (node.position?.x || 0) + 200
    connectionStart.y = (node.position?.y || 0) + 40
    connectionEnd.x = connectionStart.x
    connectionEnd.y = connectionStart.y
  }
}

const handlePortMouseUp = (node: any, portType: string) => {
  if (drawingConnection.value && connectionStart.nodeId !== node.id) {
    // Create connection
    const newConnection = {
      id: `conn_${Date.now()}`,
      source: connectionStart.nodeId,
      target: node.id,
      sourceBranch: connectionStart.branchId
    }
    
    connections.value.push(newConnection)
    saveHistory()
    emitChange()
  }
  
  drawingConnection.value = false
}

// Selection
const selectNode = (node: any) => {
  selectedNodeId.value = node.id
  selectedConnectionId.value = null
  emit('node-select', node)
}

const editNode = (node: any) => {
  emit('node-edit', node)
}

const selectConnection = (connection: any) => {
  selectedConnectionId.value = connection.id
  selectedNodeId.value = null
}

const deleteConnection = (connection: any) => {
  const index = connections.value.findIndex(c => c.id === connection.id)
  if (index !== -1) {
    connections.value.splice(index, 1)
    selectedConnectionId.value = null
    saveHistory()
    emitChange()
  }
}

// Node commands
const handleNodeCommand = (command: { action: string; node: any }) => {
  switch (command.action) {
    case 'copy':
      copyNode(command.node)
      break
    case 'delete':
      deleteNode(command.node)
      break
    case 'disable':
      command.node.disabled = !command.node.disabled
      emitChange()
      break
  }
}

const copyNode = (node: any) => {
  const newNode = {
    ...JSON.parse(JSON.stringify(node)),
    id: `node_${Date.now()}`,
    position: {
      x: (node.position?.x || 0) + 50,
      y: (node.position?.y || 0) + 50
    }
  }
  nodes.value.push(newNode)
  saveHistory()
  emitChange()
}

const deleteNode = (node: any) => {
  const nodeIndex = nodes.value.findIndex(n => n.id === node.id)
  if (nodeIndex !== -1) {
    nodes.value.splice(nodeIndex, 1)
    // Remove related connections
    connections.value = connections.value.filter(
      c => c.source !== node.id && c.target !== node.id
    )
    selectedNodeId.value = null
    saveHistory()
    emitChange()
  }
}

// Toolbar actions
const undo = () => {
  if (historyIndex.value > 0) {
    historyIndex.value--
    restoreHistory()
  }
}

const redo = () => {
  if (historyIndex.value < history.value.length - 1) {
    historyIndex.value++
    restoreHistory()
  }
}

const zoomIn = () => {
  scale.value = Math.min(scale.value + 0.1, 2)
}

const zoomOut = () => {
  scale.value = Math.max(scale.value - 0.1, 0.2)
}

const fitView = () => {
  const bounds = getNodesBounds()
  if (!bounds || !canvasAreaRef.value) return
  
  const { clientWidth, clientHeight } = canvasAreaRef.value
  const padding = 50
  
  const scaleX = (clientWidth - padding * 2) / bounds.width
  const scaleY = (clientHeight - padding * 2) / bounds.height
  scale.value = Math.min(scaleX, scaleY, 1)
  
  panX.value = -bounds.minX * scale.value + padding
  panY.value = -bounds.minY * scale.value + padding
}

const autoLayout = () => {
  // Simple auto layout - arrange nodes in a grid
  let x = 100
  let y = 100
  const gap = 250
  const rowHeight = 150
  let col = 0
  const maxCols = 4
  
  nodes.value.forEach((node, i) => {
    node.position = { x, y }
    col++
    if (col >= maxCols) {
      col = 0
      x = 100
      y += rowHeight
    } else {
      x += gap
    }
  })
  
  saveHistory()
  emitChange()
}

const validateWorkflow = () => {
  const errors: string[] = []
  const warnings: string[] = []
  
  // Check for start node
  const startNodes = nodes.value.filter(n => n.type === 'start')
  if (startNodes.length === 0) {
    errors.push('工作流缺少开始节点')
  } else if (startNodes.length > 1) {
    errors.push('工作流只能有一个开始节点')
  }
  
  // Check for end node
  const endNodes = nodes.value.filter(n => n.type === 'end')
  if (endNodes.length === 0) {
    warnings.push('工作流没有结束节点')
  }
  
  // Check for unconnected nodes
  nodes.value.forEach(node => {
    if (node.type !== 'start' && node.type !== 'end') {
      const hasInput = connections.value.some(c => c.target === node.id)
      const hasOutput = connections.value.some(c => c.source === node.id)
      
      if (!hasInput && !hasOutput) {
        warnings.push(`节点 "${node.name}" 未连接任何其他节点`)
      }
    }
  })
  
  emit('validate', { errors, warnings, valid: errors.length === 0 })
}

// History
const saveHistory = () => {
  const state = JSON.stringify({ nodes: nodes.value, connections: connections.value })
  history.value = history.value.slice(0, historyIndex.value + 1)
  history.value.push(state)
  historyIndex.value = history.value.length - 1
}

const restoreHistory = () => {
  const state = JSON.parse(history.value[historyIndex.value])
  nodes.value = state.nodes
  connections.value = state.connections
  emitChange()
}

// Helpers
const getNodesBounds = () => {
  if (nodes.value.length === 0) return null
  
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
  
  nodes.value.forEach(node => {
    const x = node.position?.x || 0
    const y = node.position?.y || 0
    minX = Math.min(minX, x)
    minY = Math.min(minY, y)
    maxX = Math.max(maxX, x + 200)
    maxY = Math.max(maxY, y + 80)
  })
  
  return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY }
}

const getMinimapNodeStyle = (node: any) => ({
  left: `${((node.position?.x || 0) / 5000) * 100}%`,
  top: `${((node.position?.y || 0) / 5000) * 100}%`,
  backgroundColor: getNodeColor(node.type)
})

const emitChange = () => {
  emit('update:modelValue', {
    nodes: nodes.value,
    connections: connections.value
  })
}

// Keyboard shortcuts
const handleKeyDown = (e: KeyboardEvent) => {
  if (props.readonly) return
  
  if (e.key === 'Delete' || e.key === 'Backspace') {
    if (selectedNodeId.value) {
      const node = nodes.value.find(n => n.id === selectedNodeId.value)
      if (node) deleteNode(node)
    } else if (selectedConnectionId.value) {
      const conn = connections.value.find(c => c.id === selectedConnectionId.value)
      if (conn) deleteConnection(conn)
    }
  }
  
  if (e.ctrlKey || e.metaKey) {
    if (e.key === 'z') {
      e.preventDefault()
      if (e.shiftKey) {
        redo()
      } else {
        undo()
      }
    }
    
    if (e.key === 'c' && selectedNodeId.value) {
      const node = nodes.value.find(n => n.id === selectedNodeId.value)
      if (node) copyNode(node)
    }
  }
}

// Lifecycle
onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
  saveHistory()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
})
</script>

<style scoped lang="scss">
.workflow-canvas {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  position: relative;
  
  .canvas-toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 16px;
    background: white;
    border-bottom: 1px solid var(--el-border-color-light);
    
    .toolbar-left,
    .toolbar-right {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    
    .zoom-level {
      font-size: 12px;
      color: var(--el-text-color-secondary);
      min-width: 40px;
    }
  }
  
  .canvas-area {
    flex: 1;
    position: relative;
    overflow: hidden;
    cursor: grab;
    
    &:active {
      cursor: grabbing;
    }
    
    .grid-background {
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      background-image: 
        linear-gradient(to right, #e0e0e0 1px, transparent 1px),
        linear-gradient(to bottom, #e0e0e0 1px, transparent 1px);
      pointer-events: none;
    }
    
    .nodes-container {
      position: absolute;
      top: 0;
      left: 0;
    }
    
    .connections-layer {
      position: absolute;
      top: 0;
      left: 0;
      pointer-events: none;
      
      .connection-line {
        fill: none;
        stroke: #909399;
        stroke-width: 2;
        pointer-events: stroke;
        cursor: pointer;
        
        &.selected {
          stroke: var(--el-color-primary);
          stroke-width: 3;
        }
        
        &.drawing {
          stroke: var(--el-color-primary);
          stroke-dasharray: 5 5;
        }
      }
      
      .delete-button {
        cursor: pointer;
        pointer-events: all;
        
        circle {
          fill: var(--el-color-danger);
        }
        
        text {
          fill: white;
          font-size: 14px;
          text-anchor: middle;
        }
      }
    }
    
    .workflow-node {
      position: absolute;
      width: 200px;
      min-height: 80px;
      background: white;
      border-radius: 8px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
      cursor: move;
      transition: box-shadow 0.2s;
      
      &:hover {
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
      }
      
      &.selected {
        box-shadow: 0 0 0 2px var(--el-color-primary), 0 4px 16px rgba(0, 0, 0, 0.15);
      }
      
      &.dragging {
        z-index: 100;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
      }
      
      .node-header {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 12px;
        color: white;
        border-radius: 8px 8px 0 0;
        
        .node-icon {
          font-size: 16px;
        }
        
        .node-title {
          flex: 1;
          font-size: 13px;
          font-weight: 500;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        
        .node-menu {
          color: white;
          opacity: 0.8;
          
          &:hover {
            opacity: 1;
          }
        }
      }
      
      .node-body {
        padding: 12px;
        
        .node-description,
        .node-preview {
          font-size: 12px;
          color: var(--el-text-color-secondary);
          line-height: 1.4;
        }
      }
      
      .port {
        position: absolute;
        width: 12px;
        height: 12px;
        background: white;
        border: 2px solid #909399;
        border-radius: 50%;
        cursor: crosshair;
        
        &:hover {
          border-color: var(--el-color-primary);
          transform: scale(1.2);
        }
        
        &.input-port {
          left: -6px;
          top: 50%;
          transform: translateY(-50%);
        }
        
        &.output-port {
          right: -6px;
          top: 50%;
          transform: translateY(-50%);
        }
        
        &.branch-port {
          right: -6px;
          
          .branch-label {
            position: absolute;
            right: 16px;
            font-size: 10px;
            white-space: nowrap;
            color: var(--el-text-color-secondary);
          }
        }
      }
      
      .node-status {
        position: absolute;
        top: -8px;
        right: -8px;
        width: 20px;
        height: 20px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 12px;
        
        &.running {
          background: var(--el-color-warning);
          color: white;
          animation: spin 1s linear infinite;
        }
        
        &.success {
          background: var(--el-color-success);
          color: white;
        }
        
        &.error {
          background: var(--el-color-danger);
          color: white;
        }
      }
    }
    
    .selection-box {
      position: absolute;
      background: rgba(64, 158, 255, 0.1);
      border: 1px dashed var(--el-color-primary);
      pointer-events: none;
    }
  }
  
  .minimap {
    position: absolute;
    bottom: 16px;
    right: 16px;
    width: 200px;
    height: 150px;
    background: white;
    border: 1px solid var(--el-border-color-light);
    border-radius: 6px;
    overflow: hidden;
    
    .minimap-content {
      position: relative;
      width: 100%;
      height: 100%;
      background: #f5f7fa;
    }
    
    .minimap-node {
      position: absolute;
      width: 4px;
      height: 3px;
      border-radius: 1px;
    }
    
    .minimap-viewport {
      position: absolute;
      border: 1px solid var(--el-color-primary);
      background: rgba(64, 158, 255, 0.1);
    }
  }
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
</style>
