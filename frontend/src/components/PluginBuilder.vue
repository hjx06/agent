<template>
  <div class="plugin-builder">
    <el-steps :active="currentStep" finish-status="success" align-center>
      <el-step title="基础信息" />
      <el-step title="接口配置" />
      <el-step title="参数定义" />
      <el-step title="测试验证" />
    </el-steps>

    <div class="step-content">
      <!-- Step 1: 基础信息 -->
      <div v-show="currentStep === 0" class="step-form">
        <el-form
          ref="basicFormRef"
          :model="plugin"
          :rules="basicRules"
          label-width="100px"
        >
          <el-form-item label="插件名称" prop="name">
            <el-input v-model="plugin.name" placeholder="输入插件名称" />
          </el-form-item>
          <el-form-item label="插件标识" prop="identifier">
            <el-input v-model="plugin.identifier" placeholder="唯一标识，如 my-plugin">
              <template #prepend>plugin_</template>
            </el-input>
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input
              v-model="plugin.description"
              type="textarea"
              :rows="3"
              placeholder="描述插件功能"
            />
          </el-form-item>
          <el-form-item label="分类" prop="category">
            <el-select v-model="plugin.category" placeholder="选择分类">
              <el-option label="数据处理" value="data" />
              <el-option label="外部服务" value="service" />
              <el-option label="工具函数" value="utility" />
              <el-option label="AI增强" value="ai" />
              <el-option label="自定义" value="custom" />
            </el-select>
          </el-form-item>
          <el-form-item label="图标">
            <el-radio-group v-model="plugin.icon">
              <el-radio-button v-for="icon in iconOptions" :key="icon" :label="icon">
                <el-icon><component :is="icon" /></el-icon>
              </el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-form>
      </div>

      <!-- Step 2: 接口配置 -->
      <div v-show="currentStep === 1" class="step-form">
        <el-form :model="plugin" label-width="100px">
          <el-form-item label="插件类型">
            <el-radio-group v-model="plugin.type">
              <el-radio label="http">HTTP API</el-radio>
              <el-radio label="python">Python 函数</el-radio>
              <el-radio label="mcp">MCP 工具</el-radio>
            </el-radio-group>
          </el-form-item>

          <!-- HTTP 配置 -->
          <template v-if="plugin.type === 'http'">
            <el-form-item label="请求URL">
              <el-input v-model="plugin.config.url" placeholder="https://api.example.com/endpoint">
                <template #prepend>
                  <el-select v-model="plugin.config.method" style="width: 100px;">
                    <el-option label="GET" value="GET" />
                    <el-option label="POST" value="POST" />
                    <el-option label="PUT" value="PUT" />
                    <el-option label="DELETE" value="DELETE" />
                  </el-select>
                </template>
              </el-input>
            </el-form-item>
            <el-form-item label="请求头">
              <div class="headers-editor">
                <div
                  v-for="(header, index) in plugin.config.headers"
                  :key="index"
                  class="header-row"
                >
                  <el-input v-model="header.key" placeholder="Header Name" />
                  <el-input v-model="header.value" placeholder="Header Value" />
                  <el-button text type="danger" @click="removeHeader(index)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-button text type="primary" @click="addHeader">
                  <el-icon><Plus /></el-icon> 添加请求头
                </el-button>
              </div>
            </el-form-item>
            <el-form-item label="认证方式">
              <el-select v-model="plugin.config.auth_type">
                <el-option label="无" value="none" />
                <el-option label="API Key" value="api_key" />
                <el-option label="Bearer Token" value="bearer" />
                <el-option label="Basic Auth" value="basic" />
                <el-option label="OAuth 2.0" value="oauth2" />
              </el-select>
            </el-form-item>
            <template v-if="plugin.config.auth_type === 'api_key'">
              <el-form-item label="API Key">
                <el-input v-model="plugin.config.api_key" type="password" show-password />
              </el-form-item>
              <el-form-item label="Key位置">
                <el-radio-group v-model="plugin.config.api_key_location">
                  <el-radio label="header">Header</el-radio>
                  <el-radio label="query">Query</el-radio>
                </el-radio-group>
              </el-form-item>
            </template>
          </template>

          <!-- Python 配置 -->
          <template v-if="plugin.type === 'python'">
            <el-form-item label="函数代码">
              <div class="code-editor-wrapper">
                <el-input
                  v-model="plugin.config.code"
                  type="textarea"
                  :rows="15"
                  placeholder="def execute(params):
    # 编写您的插件逻辑
    result = params.get('input', '')
    return {'output': result}"
                  class="code-textarea"
                />
              </div>
            </el-form-item>
            <el-form-item label="依赖包">
              <el-select
                v-model="plugin.config.dependencies"
                multiple
                filterable
                allow-create
                placeholder="添加依赖包"
              >
                <el-option label="requests" value="requests" />
                <el-option label="pandas" value="pandas" />
                <el-option label="numpy" value="numpy" />
                <el-option label="beautifulsoup4" value="beautifulsoup4" />
              </el-select>
            </el-form-item>
          </template>

          <!-- MCP 配置 -->
          <template v-if="plugin.type === 'mcp'">
            <el-form-item label="MCP服务器">
              <el-select v-model="plugin.config.mcp_server" placeholder="选择MCP服务器">
                <el-option
                  v-for="server in mcpServers"
                  :key="server.id"
                  :label="server.name"
                  :value="server.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="工具名称">
              <el-select v-model="plugin.config.mcp_tool" placeholder="选择工具">
                <el-option
                  v-for="tool in mcpTools"
                  :key="tool.name"
                  :label="tool.name"
                  :value="tool.name"
                />
              </el-select>
            </el-form-item>
          </template>
        </el-form>
      </div>

      <!-- Step 3: 参数定义 -->
      <div v-show="currentStep === 2" class="step-form">
        <div class="params-section">
          <h4>输入参数</h4>
          <el-table :data="plugin.input_schema" size="small">
            <el-table-column prop="name" label="参数名" width="150">
              <template #default="{ row }">
                <el-input v-model="row.name" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="type" label="类型" width="120">
              <template #default="{ row }">
                <el-select v-model="row.type" size="small">
                  <el-option label="字符串" value="string" />
                  <el-option label="数字" value="number" />
                  <el-option label="布尔" value="boolean" />
                  <el-option label="数组" value="array" />
                  <el-option label="对象" value="object" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述">
              <template #default="{ row }">
                <el-input v-model="row.description" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="required" label="必填" width="80">
              <template #default="{ row }">
                <el-checkbox v-model="row.required" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="80">
              <template #default="{ $index }">
                <el-button text type="danger" size="small" @click="removeInputParam($index)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-button text type="primary" @click="addInputParam">
            <el-icon><Plus /></el-icon> 添加输入参数
          </el-button>
        </div>

        <div class="params-section">
          <h4>输出格式</h4>
          <el-form label-width="100px" size="small">
            <el-form-item label="输出类型">
              <el-select v-model="plugin.output_type">
                <el-option label="JSON对象" value="object" />
                <el-option label="文本" value="string" />
                <el-option label="数组" value="array" />
              </el-select>
            </el-form-item>
            <el-form-item label="输出示例">
              <el-input
                v-model="plugin.output_example"
                type="textarea"
                :rows="4"
                placeholder='{"result": "success", "data": {}}'
              />
            </el-form-item>
          </el-form>
        </div>
      </div>

      <!-- Step 4: 测试验证 -->
      <div v-show="currentStep === 3" class="step-form">
        <div class="test-section">
          <h4>测试插件</h4>
          <el-form label-width="100px" size="small">
            <el-form-item
              v-for="param in plugin.input_schema"
              :key="param.name"
              :label="param.name"
            >
              <el-input
                v-model="testParams[param.name]"
                :placeholder="param.description"
              />
            </el-form-item>
          </el-form>
          
          <div class="test-actions">
            <el-button type="primary" @click="testPlugin" :loading="testing">
              <el-icon><CaretRight /></el-icon> 运行测试
            </el-button>
          </div>

          <div v-if="testResult" class="test-result">
            <h4>测试结果</h4>
            <el-alert
              :type="testResult.success ? 'success' : 'error'"
              :title="testResult.success ? '测试通过' : '测试失败'"
              :closable="false"
            />
            <div class="result-content">
              <div class="result-section">
                <h5>输出:</h5>
                <pre>{{ JSON.stringify(testResult.output, null, 2) }}</pre>
              </div>
              <div class="result-section" v-if="testResult.logs?.length">
                <h5>日志:</h5>
                <div class="logs">
                  <div v-for="(log, i) in testResult.logs" :key="i" class="log-line">
                    {{ log }}
                  </div>
                </div>
              </div>
              <div class="result-section">
                <h5>执行时间:</h5>
                <span>{{ testResult.duration_ms }}ms</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部操作 -->
    <div class="builder-footer">
      <el-button @click="previousStep" :disabled="currentStep === 0">
        上一步
      </el-button>
      <el-button v-if="currentStep < 3" type="primary" @click="nextStep">
        下一步
      </el-button>
      <el-button v-else type="success" @click="savePlugin" :loading="saving">
        <el-icon><Check /></el-icon> 保存插件
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import {
  Delete, Plus, Check, CaretRight,
  Tools, Connection, DataAnalysis, Cpu, Setting
} from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  pluginId?: number
}>()

// Emits
const emit = defineEmits<{
  (e: 'saved', plugin: any): void
  (e: 'cancel'): void
}>()

// State
const currentStep = ref(0)
const basicFormRef = ref<FormInstance>()
const testing = ref(false)
const saving = ref(false)

const iconOptions = ['Tools', 'Connection', 'DataAnalysis', 'Cpu', 'Setting']

const plugin = reactive({
  name: '',
  identifier: '',
  description: '',
  category: 'utility',
  icon: 'Tools',
  type: 'http',
  config: {
    url: '',
    method: 'POST',
    headers: [] as { key: string; value: string }[],
    auth_type: 'none',
    api_key: '',
    api_key_location: 'header',
    code: '',
    dependencies: [] as string[],
    mcp_server: '',
    mcp_tool: ''
  },
  input_schema: [] as any[],
  output_type: 'object',
  output_example: ''
})

const testParams = reactive<Record<string, string>>({})
const testResult = ref<any>(null)

const mcpServers = ref<any[]>([])
const mcpTools = ref<any[]>([])

// Validation rules
const basicRules: FormRules = {
  name: [{ required: true, message: '请输入插件名称', trigger: 'blur' }],
  identifier: [
    { required: true, message: '请输入插件标识', trigger: 'blur' },
    { pattern: /^[a-z][a-z0-9_-]*$/, message: '只能包含小写字母、数字、下划线和横线', trigger: 'blur' }
  ],
  description: [{ required: true, message: '请输入描述', trigger: 'blur' }],
  category: [{ required: true, message: '请选择分类', trigger: 'change' }]
}

// Methods
const addHeader = () => {
  plugin.config.headers.push({ key: '', value: '' })
}

const removeHeader = (index: number) => {
  plugin.config.headers.splice(index, 1)
}

const addInputParam = () => {
  plugin.input_schema.push({
    name: '',
    type: 'string',
    description: '',
    required: false
  })
}

const removeInputParam = (index: number) => {
  plugin.input_schema.splice(index, 1)
}

const previousStep = () => {
  if (currentStep.value > 0) {
    currentStep.value--
  }
}

const nextStep = async () => {
  if (currentStep.value === 0 && basicFormRef.value) {
    const valid = await basicFormRef.value.validate().catch(() => false)
    if (!valid) return
  }
  
  if (currentStep.value < 3) {
    currentStep.value++
  }
}

const testPlugin = async () => {
  testing.value = true
  testResult.value = null
  
  try {
    const response = await fetch('/api/plugins/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        plugin_config: plugin,
        test_params: testParams
      })
    })
    
    testResult.value = await response.json()
  } catch (error: any) {
    testResult.value = {
      success: false,
      error: error.message
    }
  } finally {
    testing.value = false
  }
}

const savePlugin = async () => {
  saving.value = true
  
  try {
    const url = props.pluginId 
      ? `/api/plugins/${props.pluginId}`
      : '/api/plugins'
    const method = props.pluginId ? 'PUT' : 'POST'
    
    const response = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(plugin)
    })
    
    const result = await response.json()
    
    if (result.success || result.id) {
      ElMessage.success('插件保存成功')
      emit('saved', result)
    } else {
      throw new Error(result.error || '保存失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    saving.value = false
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
  fetchMcpServers()
  if (props.pluginId) {
    // Load existing plugin
    fetch(`/api/plugins/${props.pluginId}`)
      .then(res => res.json())
      .then(data => {
        Object.assign(plugin, data)
      })
  }
})
</script>

<style scoped lang="scss">
.plugin-builder {
  padding: 24px;
  
  .el-steps {
    margin-bottom: 32px;
  }
  
  .step-content {
    min-height: 400px;
    
    .step-form {
      max-width: 800px;
      margin: 0 auto;
    }
  }
  
  .headers-editor {
    .header-row {
      display: flex;
      gap: 8px;
      margin-bottom: 8px;
      
      .el-input {
        flex: 1;
      }
    }
  }
  
  .code-editor-wrapper {
    width: 100%;
    
    .code-textarea {
      :deep(textarea) {
        font-family: 'Monaco', 'Consolas', monospace;
        font-size: 13px;
      }
    }
  }
  
  .params-section {
    margin-bottom: 24px;
    
    h4 {
      margin: 0 0 12px;
      font-size: 14px;
    }
    
    .el-table {
      margin-bottom: 12px;
    }
  }
  
  .test-section {
    h4 {
      margin: 0 0 16px;
      font-size: 14px;
    }
    
    .test-actions {
      margin: 16px 0;
    }
    
    .test-result {
      padding: 16px;
      background: var(--el-bg-color-page);
      border-radius: 8px;
      
      .result-content {
        margin-top: 16px;
        
        .result-section {
          margin-bottom: 16px;
          
          h5 {
            margin: 0 0 8px;
            font-size: 13px;
            color: var(--el-text-color-secondary);
          }
          
          pre {
            background: var(--el-fill-color-light);
            padding: 12px;
            border-radius: 6px;
            overflow-x: auto;
            font-size: 12px;
          }
          
          .logs {
            background: #1e1e1e;
            color: #d4d4d4;
            padding: 12px;
            border-radius: 6px;
            font-family: monospace;
            font-size: 12px;
            
            .log-line {
              margin-bottom: 4px;
            }
          }
        }
      }
    }
  }
  
  .builder-footer {
    display: flex;
    justify-content: center;
    gap: 16px;
    margin-top: 32px;
    padding-top: 24px;
    border-top: 1px solid var(--el-border-color-light);
  }
}
</style>
