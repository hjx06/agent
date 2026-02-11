<template>
  <div class="mcp-tools-panel">
    <div class="panel-header">
      <h3>MCP 工具库</h3>
      <div class="header-actions">
        <el-input
          v-model="searchQuery"
          placeholder="搜索工具..."
          size="small"
          style="width: 200px"
          clearable
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-button size="small" @click="refreshTools">
          <el-icon><Refresh /></el-icon>
        </el-button>
      </div>
    </div>

    <div class="category-filter">
      <el-tag
        v-for="cat in categories"
        :key="cat.name"
        :effect="activeCategory === cat.name ? 'dark' : 'plain'"
        class="cat-tag"
        @click="activeCategory = cat.name"
      >
        <el-icon><component :is="cat.icon" /></el-icon>
        {{ cat.label }} ({{ cat.count }})
      </el-tag>
    </div>

    <div class="tools-grid">
      <div
        v-for="tool in filteredTools"
        :key="tool.name"
        class="tool-card"
        :class="{ selected: selectedTool?.name === tool.name }"
        @click="selectTool(tool)"
      >
        <div class="tool-header">
          <el-icon :class="`icon-${tool.category}`">
            <component :is="getCategoryIcon(tool.category)" />
          </el-icon>
          <span class="tool-name">{{ tool.name }}</span>
          <el-tag v-if="tool.is_builtin" size="small" type="success">内置</el-tag>
        </div>
        <p class="tool-desc">{{ tool.description }}</p>
        <div class="tool-meta">
          <el-tag size="small" effect="plain">{{ tool.category }}</el-tag>
          <span class="param-count">{{ Object.keys(tool.parameters?.properties || {}).length }} 参数</span>
        </div>
      </div>
    </div>

    <!-- 工具详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="selectedTool?.name || '工具详情'" size="450px">
      <div v-if="selectedTool" class="tool-detail">
        <div class="detail-section">
          <h4>描述</h4>
          <p>{{ selectedTool.description }}</p>
        </div>

        <div class="detail-section">
          <h4>参数配置</h4>
          <el-form :model="toolParams" label-position="top" size="small">
            <el-form-item
              v-for="(param, key) in selectedTool.parameters?.properties"
              :key="key"
              :label="`${key} ${isRequired(key) ? '*' : ''}`"
            >
              <template #label>
                <span>{{ key }}</span>
                <el-tooltip :content="param.description" placement="top">
                  <el-icon style="margin-left: 5px; cursor: help;"><InfoFilled /></el-icon>
                </el-tooltip>
              </template>
              
              <el-select
                v-if="param.enum"
                v-model="toolParams[key]"
                placeholder="请选择"
                style="width: 100%"
              >
                <el-option
                  v-for="opt in param.enum"
                  :key="opt"
                  :label="opt"
                  :value="opt"
                />
              </el-select>
              
              <el-switch
                v-else-if="param.type === 'boolean'"
                v-model="toolParams[key]"
              />
              
              <el-input-number
                v-else-if="param.type === 'integer' || param.type === 'number'"
                v-model="toolParams[key]"
                style="width: 100%"
              />
              
              <el-input
                v-else-if="param.type === 'array'"
                v-model="toolParams[key]"
                type="textarea"
                :rows="2"
                placeholder='["item1", "item2"]'
              />
              
              <el-input
                v-else-if="param.type === 'object'"
                v-model="toolParams[key]"
                type="textarea"
                :rows="3"
                placeholder='{"key": "value"}'
              />
              
              <el-input
                v-else
                v-model="toolParams[key]"
                :placeholder="param.default !== undefined ? `默认: ${param.default}` : '请输入'"
              />
            </el-form-item>
          </el-form>
        </div>

        <div class="detail-actions">
          <el-button type="primary" @click="executeTool" :loading="executing">
            <el-icon><VideoPlay /></el-icon>
            执行工具
          </el-button>
          <el-button @click="copyToolCode">
            <el-icon><CopyDocument /></el-icon>
            复制调用代码
          </el-button>
        </div>

        <div v-if="executionResult" class="execution-result">
          <h4>执行结果</h4>
          <el-alert
            :type="executionResult.success ? 'success' : 'error'"
            :closable="false"
            show-icon
          >
            <template #title>
              {{ executionResult.success ? '执行成功' : '执行失败' }}
              <span class="exec-time">({{ executionResult.execution_time_ms }}ms)</span>
            </template>
          </el-alert>
          <pre class="result-content">{{ JSON.stringify(executionResult.result || executionResult.error, null, 2) }}</pre>
        </div>
      </div>
    </el-drawer>

    <!-- 添加MCP服务弹窗 -->
    <el-dialog v-model="addServiceVisible" title="添加 MCP 服务" width="500px">
      <el-form :model="newService" label-width="100px">
        <el-form-item label="服务名称" required>
          <el-input v-model="newService.name" placeholder="如: my-mcp-server" />
        </el-form-item>
        <el-form-item label="服务地址" required>
          <el-input v-model="newService.endpoint" placeholder="http://localhost:3000" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="newService.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addServiceVisible = false">取消</el-button>
        <el-button type="primary" @click="registerService" :loading="registering">
          注册服务
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { 
  Search, Refresh, VideoPlay, CopyDocument, InfoFilled,
  Message, Calendar, DataLine, Document, Connection, 
  Operation, Timer, Cpu, Files
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { mcpApi, type MCPTool, type ToolExecutionResult } from '@/api/mcp'

// State
const searchQuery = ref('')
const activeCategory = ref('all')
const selectedTool = ref<MCPTool | null>(null)
const drawerVisible = ref(false)
const toolParams = ref<Record<string, any>>({})
const executing = ref(false)
const executionResult = ref<ToolExecutionResult | null>(null)
const addServiceVisible = ref(false)
const registering = ref(false)
const newService = ref({ name: '', endpoint: '', description: '' })

// Mock data - will be replaced with API calls
const tools = ref<MCPTool[]>([
  { 
    name: 'email_send', 
    description: '发送电子邮件给指定收件人',
    category: 'communication',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        to: { type: 'array', description: '收件人邮箱列表' },
        subject: { type: 'string', description: '邮件主题' },
        body: { type: 'string', description: '邮件正文' },
        cc: { type: 'array', description: '抄送列表' }
      },
      required: ['to', 'subject', 'body']
    }
  },
  { 
    name: 'calendar_create_event', 
    description: '在日历中创建新事件',
    category: 'productivity',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        title: { type: 'string', description: '事件标题' },
        start_time: { type: 'string', description: '开始时间 (ISO格式)' },
        end_time: { type: 'string', description: '结束时间 (ISO格式)' },
        description: { type: 'string', description: '事件描述' }
      },
      required: ['title', 'start_time', 'end_time']
    }
  },
  { 
    name: 'database_query', 
    description: '执行SQL查询语句',
    category: 'data',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        sql: { type: 'string', description: 'SQL查询语句' },
        database: { type: 'string', description: '数据库名称' }
      },
      required: ['sql']
    }
  },
  { 
    name: 'file_read', 
    description: '读取文件内容',
    category: 'file',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '文件路径' },
        encoding: { type: 'string', description: '编码格式', default: 'utf-8' }
      },
      required: ['path']
    }
  },
  { 
    name: 'web_search', 
    description: '进行网络搜索',
    category: 'search',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        query: { type: 'string', description: '搜索关键词' },
        num_results: { type: 'integer', description: '结果数量', default: 10 }
      },
      required: ['query']
    }
  },
  { 
    name: 'http_request', 
    description: '发送HTTP请求',
    category: 'integration',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', description: '请求URL' },
        method: { type: 'string', description: 'HTTP方法', enum: ['GET', 'POST', 'PUT', 'DELETE'] },
        headers: { type: 'object', description: '请求头' },
        body: { type: 'object', description: '请求体' }
      },
      required: ['url']
    }
  },
  { 
    name: 'calculator', 
    description: '执行数学计算',
    category: 'utility',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        expression: { type: 'string', description: '数学表达式' }
      },
      required: ['expression']
    }
  },
  { 
    name: 'datetime', 
    description: '日期时间操作',
    category: 'utility',
    is_builtin: true,
    parameters: {
      type: 'object',
      properties: {
        operation: { type: 'string', description: '操作类型', enum: ['now', 'format', 'parse', 'add', 'diff'] },
        datetime: { type: 'string', description: '日期时间字符串' },
        format: { type: 'string', description: '格式化模板' }
      },
      required: ['operation']
    }
  }
])

const categories = computed(() => {
  const catMap: Record<string, { name: string, label: string, icon: string, count: number }> = {
    all: { name: 'all', label: '全部', icon: 'Cpu', count: tools.value.length },
    communication: { name: 'communication', label: '通信', icon: 'Message', count: 0 },
    productivity: { name: 'productivity', label: '效率', icon: 'Calendar', count: 0 },
    data: { name: 'data', label: '数据', icon: 'DataLine', count: 0 },
    file: { name: 'file', label: '文件', icon: 'Document', count: 0 },
    search: { name: 'search', label: '搜索', icon: 'Search', count: 0 },
    integration: { name: 'integration', label: '集成', icon: 'Connection', count: 0 },
    utility: { name: 'utility', label: '工具', icon: 'Operation', count: 0 }
  }
  
  tools.value.forEach(t => {
    if (catMap[t.category]) catMap[t.category].count++
  })
  
  return Object.values(catMap)
})

const filteredTools = computed(() => {
  return tools.value.filter(t => {
    const matchCategory = activeCategory.value === 'all' || t.category === activeCategory.value
    const matchSearch = !searchQuery.value || 
      t.name.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
      t.description.toLowerCase().includes(searchQuery.value.toLowerCase())
    return matchCategory && matchSearch
  })
})

const getCategoryIcon = (category: string) => {
  const iconMap: Record<string, string> = {
    communication: 'Message',
    productivity: 'Calendar',
    data: 'DataLine',
    file: 'Document',
    search: 'Search',
    integration: 'Connection',
    utility: 'Operation'
  }
  return iconMap[category] || 'Cpu'
}

const isRequired = (key: string): boolean => {
  return selectedTool.value?.parameters?.required?.includes(key) || false
}

const selectTool = (tool: MCPTool) => {
  selectedTool.value = tool
  toolParams.value = {}
  executionResult.value = null
  drawerVisible.value = true
}

const refreshTools = async () => {
  try {
    // const res = await mcpApi.listTools()
    // tools.value = res.data.data
    ElMessage.success('工具列表已刷新')
  } catch (err) {
    ElMessage.error('刷新失败')
  }
}

const executeTool = async () => {
  if (!selectedTool.value) return
  
  executing.value = true
  executionResult.value = null
  
  try {
    // Mock execution
    await new Promise(resolve => setTimeout(resolve, 1000))
    executionResult.value = {
      success: true,
      result: { message: '工具执行成功', data: toolParams.value },
      execution_time_ms: 235
    }
    ElMessage.success('执行成功')
  } catch (err) {
    executionResult.value = {
      success: false,
      error: '执行失败: ' + (err as Error).message,
      execution_time_ms: 0
    }
    ElMessage.error('执行失败')
  } finally {
    executing.value = false
  }
}

const copyToolCode = () => {
  if (!selectedTool.value) return
  
  const code = `await mcpApi.executeTool({
  tool_name: '${selectedTool.value.name}',
  parameters: ${JSON.stringify(toolParams.value, null, 2)}
})`
  
  navigator.clipboard.writeText(code)
  ElMessage.success('代码已复制到剪贴板')
}

const registerService = async () => {
  registering.value = true
  try {
    // await mcpApi.registerService(newService.value)
    ElMessage.success('服务注册成功')
    addServiceVisible.value = false
    newService.value = { name: '', endpoint: '', description: '' }
  } catch (err) {
    ElMessage.error('注册失败')
  } finally {
    registering.value = false
  }
}

onMounted(() => {
  // refreshTools()
})
</script>

<style scoped>
.mcp-tools-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px 20px;
  border-bottom: 1px solid #eee;
}

.panel-header h3 {
  margin: 0;
  font-size: 16px;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.category-filter {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 15px 20px;
  border-bottom: 1px solid #f0f0f0;
}

.cat-tag {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 5px;
}

.tools-grid {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 15px;
  align-content: start;
}

.tool-card {
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 15px;
  cursor: pointer;
  transition: all 0.2s;
}

.tool-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.1);
}

.tool-card.selected {
  border-color: #409eff;
  background: #ecf5ff;
}

.tool-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.tool-header .el-icon {
  font-size: 20px;
  color: #409eff;
}

.tool-name {
  font-weight: 600;
  flex: 1;
}

.tool-desc {
  font-size: 13px;
  color: #666;
  margin: 0 0 12px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.tool-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.param-count {
  font-size: 12px;
  color: #999;
}

/* Drawer styles */
.tool-detail {
  padding: 0 10px;
}

.detail-section {
  margin-bottom: 25px;
}

.detail-section h4 {
  font-size: 14px;
  color: #303133;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #eee;
}

.detail-section p {
  font-size: 14px;
  color: #666;
  line-height: 1.6;
}

.detail-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #eee;
}

.execution-result {
  margin-top: 25px;
  padding-top: 20px;
  border-top: 1px solid #eee;
}

.execution-result h4 {
  font-size: 14px;
  margin-bottom: 12px;
}

.exec-time {
  font-size: 12px;
  color: #999;
  margin-left: 10px;
}

.result-content {
  background: #f5f7fa;
  padding: 15px;
  border-radius: 4px;
  font-size: 12px;
  overflow-x: auto;
  margin-top: 10px;
  max-height: 300px;
  overflow-y: auto;
}

.icon-communication { color: #409eff; }
.icon-productivity { color: #67c23a; }
.icon-data { color: #e6a23c; }
.icon-file { color: #909399; }
.icon-search { color: #f56c6c; }
.icon-integration { color: #9c27b0; }
.icon-utility { color: #00bcd4; }
</style>
