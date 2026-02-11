<template>
  <div class="llm-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 模型选择 -->
      <el-form-item label="模型配置">
        <el-select 
          v-model="config.modelConfigId" 
          placeholder="选择模型配置"
          @change="handleModelChange"
        >
          <el-option-group 
            v-for="provider in modelProviders" 
            :key="provider.name"
            :label="provider.name"
          >
            <el-option 
              v-for="model in provider.models" 
              :key="model.id"
              :label="model.name"
              :value="model.id"
            >
              <div class="model-option">
                <span>{{ model.name }}</span>
                <el-tag v-if="model.isDefault" size="small" type="success">默认</el-tag>
              </div>
            </el-option>
          </el-option-group>
        </el-select>
      </el-form-item>

      <!-- 系统提示词 -->
      <el-form-item label="系统提示词">
        <div class="prompt-editor">
          <div class="prompt-toolbar">
            <el-button-group size="small">
              <el-button @click="insertVariable">
                <el-icon><Link /></el-icon>
                插入变量
              </el-button>
              <el-button @click="openPromptLibrary">
                <el-icon><Collection /></el-icon>
                提示词库
              </el-button>
              <el-button @click="optimizePrompt">
                <el-icon><MagicStick /></el-icon>
                智能优化
              </el-button>
            </el-button-group>
          </div>
          <el-input
            v-model="config.systemPrompt"
            type="textarea"
            :rows="6"
            placeholder="你是一个专业的助手..."
            @change="emitChange"
          />
          <div class="prompt-stats">
            <span>字符数: {{ config.systemPrompt?.length || 0 }}</span>
            <span>预估Token: {{ estimatedTokens }}</span>
          </div>
        </div>
      </el-form-item>

      <!-- 用户提示词模板 -->
      <el-form-item label="用户提示词模板">
        <el-input
          v-model="config.userPromptTemplate"
          type="textarea"
          :rows="4"
          placeholder="用户问题: {{user_input}}"
          @change="emitChange"
        />
        <div class="form-tip">
          使用 {{变量名}} 引用工作流变量
        </div>
      </el-form-item>

      <el-divider />

      <!-- 参数配置 -->
      <el-collapse v-model="activeCollapse">
        <el-collapse-item title="模型参数" name="params">
          <el-form-item label="Temperature (创造性)">
            <div class="slider-with-value">
              <el-slider 
                v-model="config.temperature" 
                :min="0" 
                :max="2" 
                :step="0.1"
                @change="emitChange"
              />
              <span class="slider-value">{{ config.temperature }}</span>
            </div>
            <div class="param-hint">
              较低值更确定，较高值更创造
            </div>
          </el-form-item>

          <el-form-item label="Top P (多样性)">
            <div class="slider-with-value">
              <el-slider 
                v-model="config.topP" 
                :min="0" 
                :max="1" 
                :step="0.05"
                @change="emitChange"
              />
              <span class="slider-value">{{ config.topP }}</span>
            </div>
          </el-form-item>

          <el-form-item label="最大输出Token">
            <el-input-number 
              v-model="config.maxTokens" 
              :min="1" 
              :max="128000"
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="停止词">
            <el-select
              v-model="config.stopSequences"
              multiple
              filterable
              allow-create
              default-first-option
              placeholder="输入停止词并回车"
              @change="emitChange"
            />
          </el-form-item>
        </el-collapse-item>

        <el-collapse-item title="输入输出配置" name="io">
          <el-form-item label="输入变量">
            <el-select
              v-model="config.inputVariables"
              multiple
              placeholder="选择要传入的变量"
              @change="emitChange"
            >
              <el-option 
                v-for="variable in availableVariables" 
                :key="variable.name"
                :label="variable.name"
                :value="variable.name"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="输出变量名">
            <el-input
              v-model="config.outputVariable"
              placeholder="llm_response"
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="输出格式">
            <el-select v-model="config.outputFormat" @change="emitChange">
              <el-option label="纯文本" value="text" />
              <el-option label="JSON" value="json" />
              <el-option label="Markdown" value="markdown" />
              <el-option label="结构化输出" value="structured" />
            </el-select>
          </el-form-item>

          <!-- 结构化输出定义 -->
          <template v-if="config.outputFormat === 'structured'">
            <el-form-item label="输出结构定义">
              <el-input
                v-model="config.outputSchema"
                type="textarea"
                :rows="6"
                placeholder='{"type": "object", "properties": {...}}'
                @change="emitChange"
              />
            </el-form-item>
          </template>
        </el-collapse-item>

        <el-collapse-item title="高级选项" name="advanced">
          <el-form-item label="流式输出">
            <el-switch v-model="config.streaming" @change="emitChange" />
          </el-form-item>

          <el-form-item label="重试配置">
            <div class="retry-config">
              <el-input-number 
                v-model="config.retryCount" 
                :min="0" 
                :max="5"
                placeholder="重试次数"
                @change="emitChange"
              />
              <el-input-number 
                v-model="config.retryDelay" 
                :min="100" 
                :max="10000"
                :step="100"
                placeholder="重试间隔(ms)"
                @change="emitChange"
              />
            </div>
          </el-form-item>

          <el-form-item label="超时设置(秒)">
            <el-input-number 
              v-model="config.timeout" 
              :min="10" 
              :max="600"
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="缓存响应">
            <el-switch v-model="config.cacheEnabled" @change="emitChange" />
            <template v-if="config.cacheEnabled">
              <el-input-number 
                v-model="config.cacheTTL" 
                :min="60" 
                :max="86400"
                placeholder="缓存时间(秒)"
                style="margin-left: 12px;"
                @change="emitChange"
              />
            </template>
          </el-form-item>

          <el-form-item label="回调配置">
            <el-checkbox v-model="config.logEnabled" @change="emitChange">
              记录日志
            </el-checkbox>
            <el-checkbox v-model="config.metricsEnabled" @change="emitChange">
              收集指标
            </el-checkbox>
          </el-form-item>

          <!-- MCP支持 -->
          <el-form-item label="MCP工具集成">
            <el-switch v-model="config.mcpEnabled" @change="handleMcpToggle" />
            <div class="form-tip">启用模型上下文协议(MCP)以增强模型能力</div>
          </el-form-item>

          <!-- MCP配置 -->
          <template v-if="config.mcpEnabled">
            <el-form-item label="MCP服务器">
              <el-select
                v-model="config.mcpServers"
                multiple
                placeholder="选择MCP服务器"
                @change="emitChange"
              >
                <el-option-group 
                  v-for="category in mcpCategories" 
                  :key="category.name"
                  :label="category.name"
                >
                  <el-option 
                    v-for="server in category.servers" 
                    :key="server.id"
                    :label="server.name"
                    :value="server.id"
                  >
                    <div class="mcp-option">
                      <span>{{ server.name }}</span>
                      <el-tag size="small" type="info">{{ server.protocol }}</el-tag>
                    </div>
                  </el-option>
                </el-option-group>
              </el-select>
            </el-form-item>

            <el-form-item label="启用的工具" v-if="config.mcpServers && config.mcpServers.length > 0">
              <el-select
                v-model="config.mcpTools"
                multiple
                placeholder="选择要使用的MCP工具"
                @change="emitChange"
              >
                <el-option 
                  v-for="tool in availableMcpTools" 
                  :key="tool.id"
                  :label="tool.name"
                  :value="tool.id"
                >
                  <div class="tool-option">
                    <span>{{ tool.name }}</span>
                    <span class="tool-desc">{{ tool.description }}</span>
                  </div>
                </el-option>
              </el-select>
            </el-form-item>

            <el-form-item label="工具超时(秒)" v-if="config.mcpTools && config.mcpTools.length > 0">
              <el-input-number 
                v-model="config.mcpTimeout" 
                :min="5" 
                :max="300"
                @change="emitChange"
              />
            </el-form-item>
          </template>
        </el-collapse-item>
      </el-collapse>

      <el-divider />

      <!-- 预览测试 -->
      <div class="test-section">
        <div class="test-header">
          <span>快速测试</span>
          <el-button 
            type="primary" 
            size="small"
            :loading="testing"
            @click="runTest"
          >
            <el-icon><CaretRight /></el-icon>
            运行测试
          </el-button>
        </div>
        
        <el-input
          v-model="testInput"
          type="textarea"
          :rows="2"
          placeholder="输入测试内容..."
        />

        <div v-if="testResult" class="test-result">
          <div class="result-header">
            <span>输出结果</span>
            <span class="result-meta">
              用时: {{ testResult.duration }}ms | 
              Token: {{ testResult.tokens }}
            </span>
          </div>
          <div class="result-content">
            {{ testResult.content }}
          </div>
        </div>
      </div>
    </el-form>

    <!-- 变量选择对话框 -->
    <el-dialog v-model="variableDialogVisible" title="插入变量" width="400px">
      <el-table :data="availableVariables" size="small" @row-click="handleSelectVariable">
        <el-table-column prop="name" label="变量名" />
        <el-table-column prop="type" label="类型" width="100" />
      </el-table>
    </el-dialog>

    <!-- 提示词库对话框 -->
    <el-dialog v-model="promptLibraryVisible" title="提示词库" width="600px">
      <div class="prompt-library">
        <el-input 
          v-model="promptSearch" 
          placeholder="搜索提示词..."
          prefix-icon="Search"
        />
        <div class="prompt-list">
          <div 
            v-for="prompt in filteredPrompts" 
            :key="prompt.id"
            class="prompt-item"
            @click="selectPrompt(prompt)"
          >
            <div class="prompt-title">{{ prompt.title }}</div>
            <div class="prompt-preview">{{ prompt.content.substring(0, 100) }}...</div>
            <el-tag size="small">{{ prompt.category }}</el-tag>
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Link, Collection, MagicStick, CaretRight } from '@element-plus/icons-vue'

interface LLMConfig {
  modelConfigId: number | null
  systemPrompt: string
  userPromptTemplate: string
  temperature: number
  topP: number
  maxTokens: number
  stopSequences: string[]
  inputVariables: string[]
  outputVariable: string
  outputFormat: 'text' | 'json' | 'markdown' | 'structured'
  outputSchema: string
  streaming: boolean
  retryCount: number
  retryDelay: number
  timeout: number
  cacheEnabled: boolean
  cacheTTL: number
  logEnabled: boolean
  metricsEnabled: boolean
  mcpEnabled: boolean
  mcpServers: string[]
  mcpTools: string[]
  mcpTimeout: number
}

const props = defineProps<{
  modelValue: Partial<LLMConfig>
  availableVariables: Array<{ name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: LLMConfig]
}>()

const config = reactive<LLMConfig>({
  modelConfigId: null,
  systemPrompt: '',
  userPromptTemplate: '',
  temperature: 0.7,
  topP: 1,
  maxTokens: 4096,
  stopSequences: [],
  inputVariables: [],
  outputVariable: 'llm_response',
  outputFormat: 'text',
  outputSchema: '',
  streaming: false,
  retryCount: 3,
  retryDelay: 1000,
  timeout: 60,
  cacheEnabled: false,
  cacheTTL: 3600,
  logEnabled: true,
  metricsEnabled: true,
  mcpEnabled: false,
  mcpServers: [],
  mcpTools: [],
  mcpTimeout: 30,
  ...props.modelValue
})

// 模型提供商列表
const modelProviders = ref([
  {
    name: 'OpenAI',
    models: [
      { id: 1, name: 'GPT-4o', isDefault: true },
      { id: 2, name: 'GPT-4o-mini', isDefault: false },
      { id: 3, name: 'GPT-4-turbo', isDefault: false }
    ]
  },
  {
    name: 'Anthropic',
    models: [
      { id: 4, name: 'Claude-3.5-Sonnet', isDefault: false },
      { id: 5, name: 'Claude-3-Opus', isDefault: false }
    ]
  },
  {
    name: '智谱AI',
    models: [
      { id: 6, name: 'GLM-4', isDefault: false },
      { id: 7, name: 'GLM-4-Flash', isDefault: false }
    ]
  }
])

// MCP服务器分类
const mcpCategories = ref([
  {
    name: '数据库工具',
    servers: [
      { id: 'sqlite', name: 'SQLite MCP', protocol: 'stdio' },
      { id: 'postgres', name: 'PostgreSQL MCP', protocol: 'stdio' },
      { id: 'mysql', name: 'MySQL MCP', protocol: 'stdio' }
    ]
  },
  {
    name: '搜索工具',
    servers: [
      { id: 'search', name: '网络搜索MCP', protocol: 'stdio' },
      { id: 'semantic', name: '语义搜索MCP', protocol: 'stdio' }
    ]
  },
  {
    name: '系统工具',
    servers: [
      { id: 'filesystem', name: '文件系统MCP', protocol: 'stdio' },
      { id: 'weather', name: '天气数据MCP', protocol: 'stdio' }
    ]
  }
])

// 可用的MCP工具列表
const availableMcpTools = computed(() => {
  if (!config.mcpServers || config.mcpServers.length === 0) return []
  
  const toolsMap: { [key: string]: any } = {
    'sqlite': [
      { id: 'sqlite_query', name: 'SQL查询', description: '执行SQLite查询' },
      { id: 'sqlite_schema', name: '获取表结构', description: '获取SQLite表结构' }
    ],
    'postgres': [
      { id: 'postgres_query', name: 'SQL查询', description: '执行PostgreSQL查询' },
      { id: 'postgres_schema', name: '获取表结构', description: '获取数据库表结构' }
    ],
    'mysql': [
      { id: 'mysql_query', name: 'SQL查询', description: '执行MySQL查询' },
      { id: 'mysql_schema', name: '获取表结构', description: '获取数据库表结构' }
    ],
    'search': [
      { id: 'search_web', name: '网络搜索', description: '在网络上搜索信息' },
      { id: 'search_news', name: '新闻搜索', description: '搜索最新新闻' }
    ],
    'semantic': [
      { id: 'semantic_search', name: '语义搜索', description: '进行语义相似度搜索' },
      { id: 'semantic_rank', name: '相关性排序', description: '按相关性排序结果' }
    ],
    'filesystem': [
      { id: 'fs_read', name: '读取文件', description: '读取本地文件内容' },
      { id: 'fs_write', name: '写入文件', description: '写入内容到文件' },
      { id: 'fs_list', name: '列出目录', description: '列出目录中的文件' }
    ],
    'weather': [
      { id: 'weather_current', name: '当前天气', description: '获取当前天气信息' },
      { id: 'weather_forecast', name: '天气预报', description: '获取天气预报' }
    ]
  }
  
  const tools: any[] = []
  config.mcpServers.forEach(serverId => {
    if (toolsMap[serverId]) {
      tools.push(...toolsMap[serverId])
    }
  })
  return tools
})

const activeCollapse = ref(['params'])
const variableDialogVisible = ref(false)
const promptLibraryVisible = ref(false)
const promptSearch = ref('')
const testing = ref(false)
const testInput = ref('')
const testResult = ref<{ content: string; duration: number; tokens: number } | null>(null)

// 预设提示词
const presetPrompts = ref([
  { id: 1, title: '通用助手', content: '你是一个专业、友好的AI助手...', category: '通用' },
  { id: 2, title: '代码专家', content: '你是一个精通多种编程语言的代码专家...', category: '开发' },
  { id: 3, title: '文档撰写', content: '你是一个专业的技术文档撰写专家...', category: '写作' },
  { id: 4, title: '数据分析', content: '你是一个数据分析专家...', category: '分析' }
])

const filteredPrompts = computed(() => {
  if (!promptSearch.value) return presetPrompts.value
  const query = promptSearch.value.toLowerCase()
  return presetPrompts.value.filter(p => 
    p.title.toLowerCase().includes(query) ||
    p.content.toLowerCase().includes(query)
  )
})

const estimatedTokens = computed(() => {
  const text = config.systemPrompt || ''
  // 粗略估算：英文约4字符/token，中文约2字符/token
  return Math.ceil(text.length / 3)
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 处理模型变化
const handleModelChange = () => {
  emitChange()
}

// 处理MCP开关
const handleMcpToggle = () => {
  if (!config.mcpEnabled) {
    // 关闭MCP时清空相关配置
    config.mcpServers = []
    config.mcpTools = []
  }
  emitChange()
}

// 插入变量
const insertVariable = () => {
  variableDialogVisible.value = true
}

// 选择变量
const handleSelectVariable = (row: { name: string; type: string }) => {
  config.systemPrompt += `{{${row.name}}}`
  variableDialogVisible.value = false
  emitChange()
}

// 打开提示词库
const openPromptLibrary = () => {
  promptLibraryVisible.value = true
}

// 选择提示词
const selectPrompt = (prompt: { content: string }) => {
  config.systemPrompt = prompt.content
  promptLibraryVisible.value = false
  emitChange()
}

// 智能优化
const optimizePrompt = async () => {
  if (!config.systemPrompt) {
    ElMessage.warning('请先输入提示词')
    return
  }
  
  ElMessage.info('正在优化提示词...')
  // 这里调用优化API
  await new Promise(resolve => setTimeout(resolve, 1500))
  ElMessage.success('优化完成')
}

// 运行测试
const runTest = async () => {
  if (!testInput.value) {
    ElMessage.warning('请输入测试内容')
    return
  }
  
  testing.value = true
  testResult.value = null
  
  try {
    // 模拟API调用
    await new Promise(resolve => setTimeout(resolve, 1000))
    testResult.value = {
      content: '这是一个测试响应结果。根据您的输入，我给出如下回答...',
      duration: 856,
      tokens: 42
    }
  } catch (error) {
    ElMessage.error('测试失败')
  } finally {
    testing.value = false
  }
}
</script>

<style scoped lang="scss">
.llm-node-config {
  padding: 16px;
}

.model-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.prompt-editor {
  .prompt-toolbar {
    margin-bottom: 8px;
  }

  .prompt-stats {
    display: flex;
    gap: 16px;
    margin-top: 4px;
    font-size: 12px;
    color: #909399;
  }
}

.form-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.slider-with-value {
  display: flex;
  align-items: center;
  gap: 16px;

  .el-slider {
    flex: 1;
  }

  .slider-value {
    min-width: 40px;
    text-align: right;
    font-weight: 500;
  }
}

.param-hint {
  color: #909399;
  font-size: 12px;
  margin-top: -8px;
}

.retry-config {
  display: flex;
  gap: 12px;
}

.test-section {
  background: #f5f7fa;
  padding: 16px;
  border-radius: 8px;

  .test-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    font-weight: 500;
  }

  .test-result {
    margin-top: 12px;
    background: white;
    border-radius: 4px;
    border: 1px solid #e4e7ed;
    overflow: hidden;

    .result-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
      background: #f0f2f5;
      font-size: 12px;

      .result-meta {
        color: #909399;
      }
    }

    .result-content {
      padding: 12px;
      font-size: 14px;
      line-height: 1.6;
    }
  }
}

.prompt-library {
  .prompt-list {
    margin-top: 16px;
    max-height: 400px;
    overflow-y: auto;
  }

  .prompt-item {
    padding: 12px;
    border: 1px solid #e4e7ed;
    border-radius: 4px;
    margin-bottom: 8px;
    cursor: pointer;
    transition: all 0.2s;

    &:hover {
      border-color: #409eff;
      background: #f0f7ff;
    }

    .prompt-title {
      font-weight: 500;
      margin-bottom: 4px;
    }

    .prompt-preview {
      color: #909399;
      font-size: 12px;
      margin-bottom: 8px;
    }
  }
}

// MCP相关样式
.mcp-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;

  .el-tag {
    margin-left: 8px;
  }
}

.tool-option {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;

  .tool-desc {
    font-size: 12px;
    color: #909399;
    margin-left: 0;
  }
}
</style>
