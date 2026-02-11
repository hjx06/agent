<template>
  <div class="node-types-panel">
    <div class="panel-header">
      <h3>节点类型</h3>
      <el-input
        v-model="searchQuery"
        placeholder="搜索节点..."
        size="small"
        clearable
        prefix-icon="Search"
      />
    </div>

    <div class="node-categories">
      <el-collapse v-model="activeCategories">
        <el-collapse-item 
          v-for="category in filteredCategories" 
          :key="category.name"
          :name="category.name"
        >
          <template #title>
            <div class="category-header">
              <el-icon><component :is="category.icon" /></el-icon>
              <span>{{ category.label }}</span>
              <el-badge :value="category.nodes.length" type="info" />
            </div>
          </template>
          
          <div class="node-list">
            <div
              v-for="node in category.nodes"
              :key="node.type"
              class="node-item"
              draggable="true"
              @dragstart="onDragStart($event, node)"
              @click="onNodeClick(node)"
            >
              <div class="node-icon" :style="{ backgroundColor: node.color }">
                <el-icon><component :is="node.icon" /></el-icon>
              </div>
              <div class="node-info">
                <span class="node-name">{{ node.name }}</span>
                <span class="node-description">{{ node.description }}</span>
              </div>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>

    <!-- 快速添加面板 -->
    <div class="quick-add" v-if="recentNodes.length > 0">
      <h4>最近使用</h4>
      <div class="recent-nodes">
        <el-tooltip
          v-for="node in recentNodes"
          :key="node.type"
          :content="node.name"
          placement="top"
        >
          <div
            class="recent-node"
            draggable="true"
            @dragstart="onDragStart($event, node)"
          >
            <el-icon><component :is="node.icon" /></el-icon>
          </div>
        </el-tooltip>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  ChatLineRound, Aim, Reading, QuestionFilled, 
  Connection, Switch, Refresh, DataAnalysis, 
  Share, DocumentCopy, DataBoard, Tickets,
  Timer, Setting, Cpu, Document, Upload,
  Search, List, WarningFilled, Grid
} from '@element-plus/icons-vue'

// Node type definitions
const nodeCategories = [
  {
    name: 'basic',
    label: '基础节点',
    icon: Grid,
    nodes: [
      {
        type: 'start',
        name: '开始',
        description: '工作流入口',
        icon: 'VideoPlay',
        color: '#67C23A'
      },
      {
        type: 'end',
        name: '结束',
        description: '工作流出口',
        icon: 'CircleCheck',
        color: '#909399'
      }
    ]
  },
  {
    name: 'llm',
    label: 'LLM节点',
    icon: ChatLineRound,
    nodes: [
      {
        type: 'llm',
        name: 'LLM调用',
        description: '调用大语言模型',
        icon: 'ChatDotRound',
        color: '#409EFF'
      },
      {
        type: 'intent',
        name: '意图识别',
        description: '识别用户意图',
        icon: 'Aim',
        color: '#E6A23C'
      },
      {
        type: 'questioner',
        name: '追问节点',
        description: '向用户追问',
        icon: 'QuestionFilled',
        color: '#F56C6C'
      }
    ]
  },
  {
    name: 'data',
    label: '数据节点',
    icon: DataAnalysis,
    nodes: [
      {
        type: 'knowledge',
        name: '知识库检索',
        description: 'RAG知识检索',
        icon: 'Reading',
        color: '#67C23A'
      },
      {
        type: 'code',
        name: '代码执行',
        description: '执行Python代码',
        icon: 'Cpu',
        color: '#909399'
      },
      {
        type: 'aggregator',
        name: '变量聚合',
        description: '聚合多个变量',
        icon: 'DataBoard',
        color: '#B88230'
      },
      {
        type: 'memory',
        name: '记忆节点',
        description: '管理对话记忆',
        icon: 'Document',
        color: '#9B59B6'
      }
    ]
  },
  {
    name: 'control',
    label: '控制节点',
    icon: Switch,
    nodes: [
      {
        type: 'condition',
        name: '条件分支',
        description: '条件判断路由',
        icon: 'Switch',
        color: '#E6A23C'
      },
      {
        type: 'loop',
        name: '循环节点',
        description: '循环执行',
        icon: 'Refresh',
        color: '#409EFF'
      },
      {
        type: 'parallel',
        name: '并行节点',
        description: '并行执行分支',
        icon: 'Share',
        color: '#67C23A'
      },
      {
        type: 'subworkflow',
        name: '子工作流',
        description: '调用其他工作流',
        icon: 'DocumentCopy',
        color: '#909399'
      }
    ]
  },
  {
    name: 'integration',
    label: '集成节点',
    icon: Connection,
    nodes: [
      {
        type: 'plugin',
        name: '插件调用',
        description: '调用第三方API',
        icon: 'Connection',
        color: '#409EFF'
      },
      {
        type: 'mcp',
        name: 'MCP服务',
        description: '调用MCP工具',
        icon: 'Setting',
        color: '#E6A23C'
      }
    ]
  },
  {
    name: 'safety',
    label: '安全节点',
    icon: WarningFilled,
    nodes: [
      {
        type: 'guardrail',
        name: '护栏节点',
        description: '输入输出安全检查',
        icon: 'WarningFilled',
        color: '#F56C6C'
      }
    ]
  }
]

// State
const searchQuery = ref('')
const activeCategories = ref(['basic', 'llm', 'data', 'control'])
const recentNodes = ref<any[]>([])

// Computed
const filteredCategories = computed(() => {
  if (!searchQuery.value) return nodeCategories
  
  const query = searchQuery.value.toLowerCase()
  
  return nodeCategories
    .map(category => ({
      ...category,
      nodes: category.nodes.filter(
        node => 
          node.name.toLowerCase().includes(query) ||
          node.description.toLowerCase().includes(query) ||
          node.type.toLowerCase().includes(query)
      )
    }))
    .filter(category => category.nodes.length > 0)
})

// Methods
const onDragStart = (event: DragEvent, node: any) => {
  event.dataTransfer?.setData('node-type', node.type)
  event.dataTransfer?.setData('application/json', JSON.stringify(node))
  event.dataTransfer!.effectAllowed = 'copy'
  
  // Add to recent nodes
  addToRecent(node)
}

const onNodeClick = (node: any) => {
  emit('add-node', node.type)
}

const addToRecent = (node: any) => {
  const index = recentNodes.value.findIndex(n => n.type === node.type)
  if (index > -1) {
    recentNodes.value.splice(index, 1)
  }
  recentNodes.value.unshift(node)
  if (recentNodes.value.length > 5) {
    recentNodes.value.pop()
  }
}

const emit = defineEmits(['add-node', 'node-selected', 'node-drag'])
</script>

<style scoped lang="scss">
.node-types-panel {
  width: 280px;
  height: 100%;
  background: var(--el-bg-color);
  border-right: 1px solid var(--el-border-color);
  display: flex;
  flex-direction: column;
  
  .panel-header {
    padding: 16px;
    border-bottom: 1px solid var(--el-border-color-lighter);
    
    h3 {
      margin: 0 0 12px;
      font-size: 15px;
    }
  }
  
  .node-categories {
    flex: 1;
    overflow-y: auto;
    padding: 8px;
    
    :deep(.el-collapse-item__header) {
      padding: 0 12px;
      height: 40px;
    }
    
    .category-header {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      
      .el-badge {
        margin-left: auto;
      }
    }
    
    .node-list {
      padding: 8px 0;
      
      .node-item {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 10px 12px;
        margin-bottom: 6px;
        background: var(--el-fill-color-light);
        border-radius: 6px;
        cursor: grab;
        transition: all 0.2s;
        
        &:hover {
          background: var(--el-fill-color);
          transform: translateX(4px);
        }
        
        &:active {
          cursor: grabbing;
        }
        
        .node-icon {
          width: 32px;
          height: 32px;
          border-radius: 6px;
          display: flex;
          align-items: center;
          justify-content: center;
          color: white;
          font-size: 16px;
          flex-shrink: 0;
        }
        
        .node-info {
          flex: 1;
          min-width: 0;
          
          .node-name {
            display: block;
            font-size: 13px;
            font-weight: 500;
            color: var(--el-text-color-primary);
          }
          
          .node-description {
            display: block;
            font-size: 11px;
            color: var(--el-text-color-secondary);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
        }
      }
    }
  }
  
  .quick-add {
    padding: 12px 16px;
    border-top: 1px solid var(--el-border-color-lighter);
    
    h4 {
      margin: 0 0 8px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
    
    .recent-nodes {
      display: flex;
      gap: 8px;
      
      .recent-node {
        width: 36px;
        height: 36px;
        border-radius: 6px;
        background: var(--el-fill-color);
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: grab;
        transition: all 0.2s;
        
        &:hover {
          background: var(--el-color-primary-light-9);
          color: var(--el-color-primary);
        }
        
        &:active {
          cursor: grabbing;
        }
      }
    }
  }
}
</style>
