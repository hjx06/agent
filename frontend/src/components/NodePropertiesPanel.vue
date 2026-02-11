<template>
  <div class="node-properties-panel" v-if="node">
    <div class="panel-header">
      <div class="node-type-indicator" :style="{ backgroundColor: nodeColor }">
        <el-icon><component :is="nodeIcon" /></el-icon>
      </div>
      <div class="header-info">
        <el-input
          v-model="node.name"
          class="node-name-input"
          placeholder="节点名称"
          @change="emitChange"
        />
        <span class="node-type">{{ nodeTypeLabel }}</span>
      </div>
      <el-button text size="small" @click="$emit('close')">
        <el-icon><Close /></el-icon>
      </el-button>
    </div>

    <el-scrollbar class="panel-content">
      <el-form label-width="100px" size="small">
        <!-- 通用配置 -->
        <div class="config-section">
          <h4>基础配置</h4>
          <el-form-item label="描述">
            <el-input
              v-model="node.description"
              type="textarea"
              :rows="2"
              placeholder="节点描述"
              @change="emitChange"
            />
          </el-form-item>
        </div>

        <!-- LLM节点配置 -->
        <template v-if="node.type === 'llm'">
          <div class="config-section">
            <h4>LLM配置</h4>
            <el-form-item label="模型">
              <el-select v-model="node.config.model" @change="emitChange">
                <el-option-group label="OpenAI">
                  <el-option label="GPT-4" value="gpt-4" />
                  <el-option label="GPT-4o" value="gpt-4o" />
                  <el-option label="GPT-3.5-Turbo" value="gpt-3.5-turbo" />
                </el-option-group>
                <el-option-group label="Anthropic">
                  <el-option label="Claude 3.5 Sonnet" value="claude-3-5-sonnet" />
                  <el-option label="Claude 3 Opus" value="claude-3-opus" />
                </el-option-group>
                <el-option-group label="通义千问">
                  <el-option label="Qwen-Max" value="qwen-max" />
                  <el-option label="Qwen-Plus" value="qwen-plus" />
                </el-option-group>
              </el-select>
            </el-form-item>
            <el-form-item label="系统提示词">
              <el-input
                v-model="node.config.system_prompt"
                type="textarea"
                :rows="4"
                placeholder="系统提示词"
                @change="emitChange"
              />
            </el-form-item>
            <el-form-item label="温度">
              <el-slider
                v-model="node.config.temperature"
                :min="0"
                :max="2"
                :step="0.1"
                show-input
                @change="emitChange"
              />
            </el-form-item>
            <el-form-item label="最大Token">
              <el-input-number
                v-model="node.config.max_tokens"
                :min="100"
                :max="32000"
                @change="emitChange"
              />
            </el-form-item>
          </div>
        </template>

        <!-- 意图识别节点 -->
        <template v-if="node.type === 'intent'">
          <div class="config-section">
            <h4>意图配置</h4>
            <el-form-item label="识别方式">
              <el-radio-group v-model="node.config.method" @change="emitChange">
                <el-radio label="llm">LLM识别</el-radio>
                <el-radio label="rule">规则匹配</el-radio>
                <el-radio label="classifier">分类模型</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="意图列表">
              <div class="intents-list">
                <div
                  v-for="(intent, index) in node.config.intents || []"
                  :key="index"
                  class="intent-item"
                >
                  <el-input v-model="intent.name" placeholder="意图名称" />
                  <el-input v-model="intent.description" placeholder="意图描述" />
                  <el-button text type="danger" @click="removeIntent(index)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-button text type="primary" @click="addIntent">
                  <el-icon><Plus /></el-icon> 添加意图
                </el-button>
              </div>
            </el-form-item>
          </div>
        </template>

        <!-- 知识检索节点 -->
        <template v-if="node.type === 'knowledge'">
          <KnowledgeNodeConfig
            :node-id="node.id"
            v-model="node.config"
            @update:model-value="emitChange"
          />
        </template>

        <!-- 条件分支节点 -->
        <template v-if="node.type === 'condition'">
          <div class="config-section">
            <h4>分支配置</h4>
            <el-form-item label="条件类型">
              <el-radio-group v-model="node.config.condition_type" @change="emitChange">
                <el-radio label="expression">表达式</el-radio>
                <el-radio label="llm">LLM判断</el-radio>
              </el-radio-group>
            </el-form-item>
            <div class="branches-editor">
              <div
                v-for="(branch, index) in node.config.branches || []"
                :key="branch.id"
                class="branch-item"
              >
                <el-input v-model="branch.name" placeholder="分支名称" class="branch-name" />
                <el-input
                  v-model="branch.condition"
                  placeholder="条件表达式"
                  class="branch-condition"
                />
                <el-checkbox v-model="branch.is_default">默认</el-checkbox>
                <el-button
                  text
                  type="danger"
                  @click="removeBranch(index)"
                  :disabled="(node.config.branches?.length || 0) <= 2"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
              <el-button text type="primary" @click="addBranch">
                <el-icon><Plus /></el-icon> 添加分支
              </el-button>
            </div>
          </div>
        </template>

        <!-- 循环节点 -->
        <template v-if="node.type === 'loop'">
          <div class="config-section">
            <h4>循环配置</h4>
            <el-form-item label="循环类型">
              <el-radio-group v-model="node.config.loop_type" @change="emitChange">
                <el-radio label="count">固定次数</el-radio>
                <el-radio label="foreach">遍历列表</el-radio>
                <el-radio label="while">条件循环</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item v-if="node.config.loop_type === 'count'" label="循环次数">
              <el-input-number v-model="node.config.count" :min="1" :max="100" @change="emitChange" />
            </el-form-item>
            <el-form-item v-if="node.config.loop_type === 'foreach'" label="遍历变量">
              <el-input v-model="node.config.foreach_variable" placeholder="state.items" @change="emitChange" />
            </el-form-item>
            <el-form-item v-if="node.config.loop_type === 'while'" label="循环条件">
              <el-input v-model="node.config.while_condition" placeholder="state.continue == true" @change="emitChange" />
            </el-form-item>
            <el-form-item label="最大迭代">
              <el-input-number v-model="node.config.max_iterations" :min="1" :max="1000" @change="emitChange" />
            </el-form-item>
          </div>
        </template>

        <!-- 并行节点 -->
        <template v-if="node.type === 'parallel'">
          <ParallelNodeConfig
            :node-id="node.id"
            :available-nodes="availableNodes"
            v-model="node.config"
            @update:model-value="emitChange"
          />
        </template>

        <!-- 记忆节点 -->
        <template v-if="node.type === 'memory'">
          <MemoryNodeConfig
            :node-id="node.id"
            v-model="node.config"
            @update:model-value="emitChange"
          />
        </template>

        <!-- 代码执行节点 -->
        <template v-if="node.type === 'code'">
          <div class="config-section">
            <h4>代码配置</h4>
            <el-form-item label="执行语言">
              <el-select v-model="node.config.language" @change="emitChange">
                <el-option label="Python" value="python" />
                <el-option label="JavaScript" value="javascript" />
              </el-select>
            </el-form-item>
            <el-form-item label="代码">
              <el-input
                v-model="node.config.code"
                type="textarea"
                :rows="10"
                class="code-input"
                placeholder="输入代码..."
                @change="emitChange"
              />
            </el-form-item>
            <el-form-item label="超时时间">
              <el-input-number v-model="node.config.timeout" :min="1" :max="300" @change="emitChange" />
              <span class="hint">秒</span>
            </el-form-item>
          </div>
        </template>

        <!-- 插件调用节点 -->
        <template v-if="node.type === 'plugin'">
          <div class="config-section">
            <h4>插件配置</h4>
            <el-form-item label="选择插件">
              <el-select v-model="node.config.plugin_id" filterable @change="handlePluginChange">
                <el-option
                  v-for="plugin in plugins"
                  :key="plugin.id"
                  :label="plugin.name"
                  :value="plugin.id"
                />
              </el-select>
            </el-form-item>
            <template v-if="selectedPlugin">
              <el-form-item
                v-for="param in selectedPlugin.input_schema"
                :key="param.name"
                :label="param.name"
              >
                <el-input
                  v-model="node.config.params[param.name]"
                  :placeholder="param.description"
                  @change="emitChange"
                />
              </el-form-item>
            </template>
          </div>
        </template>

        <!-- MCP工具节点 -->
        <template v-if="node.type === 'mcp'">
          <div class="config-section">
            <h4>MCP工具配置</h4>
            <el-form-item label="MCP服务器">
              <el-select v-model="node.config.server_id" @change="handleMcpServerChange">
                <el-option
                  v-for="server in mcpServers"
                  :key="server.id"
                  :label="server.name"
                  :value="server.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="工具">
              <el-select v-model="node.config.tool_name" @change="emitChange">
                <el-option
                  v-for="tool in mcpTools"
                  :key="tool.name"
                  :label="tool.name"
                  :value="tool.name"
                />
              </el-select>
            </el-form-item>
          </div>
        </template>

        <!-- 安全护栏节点 -->
        <template v-if="node.type === 'guardrail'">
          <div class="config-section">
            <h4>安全配置</h4>
            <el-form-item label="检查类型">
              <el-checkbox-group v-model="node.config.check_types" @change="emitChange">
                <el-checkbox label="sensitive">敏感词过滤</el-checkbox>
                <el-checkbox label="pii">隐私信息</el-checkbox>
                <el-checkbox label="toxicity">有害内容</el-checkbox>
                <el-checkbox label="injection">注入攻击</el-checkbox>
              </el-checkbox-group>
            </el-form-item>
            <el-form-item label="检查位置">
              <el-radio-group v-model="node.config.check_position" @change="emitChange">
                <el-radio label="input">输入检查</el-radio>
                <el-radio label="output">输出检查</el-radio>
                <el-radio label="both">双向检查</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="失败处理">
              <el-select v-model="node.config.failure_action" @change="emitChange">
                <el-option label="阻断并返回错误" value="block" />
                <el-option label="过滤敏感内容" value="filter" />
                <el-option label="仅记录日志" value="log" />
              </el-select>
            </el-form-item>
          </div>
        </template>

        <!-- 输入输出映射 -->
        <div class="config-section">
          <h4>输入输出</h4>
          <el-form-item label="输入变量">
            <el-select
              v-model="node.config.input_variables"
              multiple
              filterable
              allow-create
              placeholder="选择或创建变量"
              @change="emitChange"
            >
              <el-option
                v-for="v in availableVariables"
                :key="v"
                :label="v"
                :value="v"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="输出变量">
            <el-input
              v-model="node.config.output_variable"
              placeholder="输出存储到的变量名"
              @change="emitChange"
            />
          </el-form-item>
        </div>
      </el-form>
    </el-scrollbar>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { Close, Delete, Plus, Setting, Avatar, Document, ChatDotRound } from '@element-plus/icons-vue'
import KnowledgeNodeConfig from './KnowledgeNodeConfig.vue'
import MemoryNodeConfig from './MemoryNodeConfig.vue'
import ParallelNodeConfig from './ParallelNodeConfig.vue'

// Props
const props = defineProps<{
  node: any
  availableNodes?: any[]
  availableVariables?: string[]
}>()

// Emits
const emit = defineEmits<{
  (e: 'update', node: any): void
  (e: 'close'): void
}>()

// Node type config
const nodeTypeConfig: Record<string, { label: string; color: string; icon: any }> = {
  start: { label: '开始节点', color: '#67C23A', icon: Setting },
  end: { label: '结束节点', color: '#909399', icon: Setting },
  llm: { label: 'LLM节点', color: '#409EFF', icon: Avatar },
  intent: { label: '意图识别', color: '#E6A23C', icon: ChatDotRound },
  knowledge: { label: '知识检索', color: '#9B59B6', icon: Document },
  questioner: { label: '追问节点', color: '#00BCD4', icon: ChatDotRound },
  code: { label: '代码执行', color: '#2C3E50', icon: Setting },
  plugin: { label: '插件调用', color: '#3498DB', icon: Setting },
  mcp: { label: 'MCP工具', color: '#1ABC9C', icon: Setting },
  condition: { label: '条件分支', color: '#F39C12', icon: Setting },
  loop: { label: '循环节点', color: '#E74C3C', icon: Setting },
  parallel: { label: '并行节点', color: '#9B59B6', icon: Setting },
  aggregator: { label: '聚合节点', color: '#34495E', icon: Setting },
  subworkflow: { label: '子工作流', color: '#16A085', icon: Setting },
  memory: { label: '记忆节点', color: '#8E44AD', icon: Setting },
  guardrail: { label: '安全护栏', color: '#C0392B', icon: Setting }
}

// Computed
const nodeColor = computed(() => nodeTypeConfig[props.node?.type]?.color || '#409EFF')
const nodeIcon = computed(() => nodeTypeConfig[props.node?.type]?.icon || Setting)
const nodeTypeLabel = computed(() => nodeTypeConfig[props.node?.type]?.label || props.node?.type)

// Plugin/MCP state
const plugins = ref<any[]>([])
const selectedPlugin = ref<any>(null)
const mcpServers = ref<any[]>([])
const mcpTools = ref<any[]>([])

// Initialize config
watch(() => props.node, (node) => {
  if (node && !node.config) {
    node.config = {}
  }
  if (node?.type === 'condition' && !node.config?.branches) {
    node.config.branches = [
      { id: 'branch_1', name: '是', condition: '', is_default: false },
      { id: 'branch_2', name: '否', condition: '', is_default: true }
    ]
  }
  if (node?.type === 'plugin' && !node.config?.params) {
    node.config.params = {}
  }
}, { immediate: true })

// Methods
const emitChange = () => {
  emit('update', props.node)
}

// Intent methods
const addIntent = () => {
  if (!props.node.config.intents) {
    props.node.config.intents = []
  }
  props.node.config.intents.push({ name: '', description: '' })
  emitChange()
}

const removeIntent = (index: number) => {
  props.node.config.intents.splice(index, 1)
  emitChange()
}

// Branch methods
const addBranch = () => {
  if (!props.node.config.branches) {
    props.node.config.branches = []
  }
  props.node.config.branches.push({
    id: `branch_${Date.now()}`,
    name: `分支 ${props.node.config.branches.length + 1}`,
    condition: '',
    is_default: false
  })
  emitChange()
}

const removeBranch = (index: number) => {
  props.node.config.branches.splice(index, 1)
  emitChange()
}

// Plugin methods
const handlePluginChange = (pluginId: number) => {
  selectedPlugin.value = plugins.value.find(p => p.id === pluginId)
  props.node.config.params = {}
  emitChange()
}

// MCP methods
const handleMcpServerChange = async (serverId: number) => {
  try {
    const response = await fetch(`/api/mcp/servers/${serverId}/tools`)
    const data = await response.json()
    mcpTools.value = data.tools || []
  } catch (error) {
    console.error('Failed to fetch MCP tools:', error)
  }
  emitChange()
}

// Fetch data
const fetchPlugins = async () => {
  try {
    const response = await fetch('/api/plugins')
    const data = await response.json()
    plugins.value = data.plugins || []
  } catch (error) {
    console.error('Failed to fetch plugins:', error)
  }
}

const fetchMcpServers = async () => {
  try {
    const response = await fetch('/api/mcp/servers')
    const data = await response.json()
    mcpServers.value = data.servers || []
  } catch (error) {
    console.error('Failed to fetch MCP servers:', error)
  }
}

// Lifecycle
onMounted(() => {
  fetchPlugins()
  fetchMcpServers()
})
</script>

<style scoped lang="scss">
.node-properties-panel {
  width: 350px;
  height: 100%;
  background: white;
  border-left: 1px solid var(--el-border-color-light);
  display: flex;
  flex-direction: column;
  
  .panel-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px;
    border-bottom: 1px solid var(--el-border-color-light);
    
    .node-type-indicator {
      width: 40px;
      height: 40px;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
    }
    
    .header-info {
      flex: 1;
      
      .node-name-input {
        :deep(.el-input__inner) {
          font-weight: 600;
          font-size: 14px;
        }
      }
      
      .node-type {
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }
    }
  }
  
  .panel-content {
    flex: 1;
    padding: 16px;
    
    .config-section {
      margin-bottom: 24px;
      
      h4 {
        margin: 0 0 12px;
        font-size: 13px;
        color: var(--el-text-color-secondary);
        font-weight: 500;
      }
    }
    
    .intents-list,
    .branches-editor {
      .intent-item,
      .branch-item {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
        
        .el-input {
          flex: 1;
        }
        
        .branch-name {
          width: 80px;
          flex: none;
        }
        
        .branch-condition {
          flex: 1;
        }
      }
    }
    
    .code-input {
      :deep(textarea) {
        font-family: 'Monaco', 'Consolas', monospace;
        font-size: 12px;
      }
    }
    
    .hint {
      margin-left: 8px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }
}
</style>
