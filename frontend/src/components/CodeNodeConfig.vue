<template>
  <div class="code-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 代码语言选择 -->
      <el-form-item label="执行语言">
        <el-radio-group v-model="config.language" @change="handleLanguageChange">
          <el-radio-button label="python">Python</el-radio-button>
          <el-radio-button label="javascript">JavaScript</el-radio-button>
          <el-radio-button label="jinja2">Jinja2模板</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 代码编辑器 -->
      <el-form-item label="代码">
        <div class="code-editor-container">
          <div class="editor-toolbar">
            <el-button-group size="small">
              <el-button @click="formatCode">
                <el-icon><MagicStick /></el-icon>
                格式化
              </el-button>
              <el-button @click="insertTemplate">
                <el-icon><Document /></el-icon>
                模板
              </el-button>
              <el-button @click="insertVariable">
                <el-icon><Link /></el-icon>
                插入变量
              </el-button>
            </el-button-group>
            <div class="editor-actions">
              <el-button size="small" @click="toggleFullscreen">
                <el-icon><FullScreen /></el-icon>
              </el-button>
            </div>
          </div>
          
          <div class="code-editor" :class="{ fullscreen: isFullscreen }">
            <div class="line-numbers">
              <div v-for="n in lineCount" :key="n" class="line-number">{{ n }}</div>
            </div>
            <el-input
              ref="codeInputRef"
              v-model="config.code"
              type="textarea"
              :rows="isFullscreen ? 30 : 15"
              class="code-textarea"
              @input="emitChange"
              @keydown.tab.prevent="handleTab"
            />
          </div>

          <div class="editor-footer">
            <span>行数: {{ lineCount }}</span>
            <span>字符: {{ config.code?.length || 0 }}</span>
          </div>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 输入输出配置 -->
      <el-form-item label="输入参数">
        <div class="params-config">
          <div v-for="(param, index) in config.inputParams" :key="index" class="param-item">
            <el-input 
              v-model="param.name" 
              placeholder="参数名"
              @change="emitChange"
            />
            <el-select 
              v-model="param.source" 
              placeholder="数据来源"
              @change="emitChange"
            >
              <el-option label="从变量获取" value="variable" />
              <el-option label="固定值" value="static" />
              <el-option label="表达式" value="expression" />
            </el-select>
            <el-input
              v-if="param.source === 'variable'"
              v-model="param.variableName"
              placeholder="变量名"
              @change="emitChange"
            >
              <template #prefix>
                <span class="variable-prefix">{{}}</span>
              </template>
            </el-input>
            <el-input
              v-else
              v-model="param.value"
              placeholder="值"
              @change="emitChange"
            />
            <el-button type="danger" text @click="removeInputParam(index)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <el-button type="primary" text @click="addInputParam">
            <el-icon><Plus /></el-icon>
            添加参数
          </el-button>
        </div>
      </el-form-item>

      <el-form-item label="输出配置">
        <div class="output-config">
          <el-input
            v-model="config.outputVariable"
            placeholder="输出变量名"
            @change="emitChange"
          >
            <template #prepend>变量名</template>
          </el-input>
          
          <el-checkbox 
            v-model="config.multipleOutputs" 
            @change="emitChange"
            style="margin-top: 8px;"
          >
            多值输出
          </el-checkbox>

          <template v-if="config.multipleOutputs">
            <div 
              v-for="(output, index) in config.outputMappings" 
              :key="index"
              class="output-mapping"
            >
              <el-input 
                v-model="output.key" 
                placeholder="输出键"
                @change="emitChange"
              />
              <span class="arrow">→</span>
              <el-input 
                v-model="output.variable" 
                placeholder="变量名"
                @change="emitChange"
              />
              <el-button type="danger" text @click="removeOutputMapping(index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
            <el-button type="primary" text @click="addOutputMapping">
              <el-icon><Plus /></el-icon>
              添加输出映射
            </el-button>
          </template>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 执行配置 -->
      <el-collapse v-model="activeCollapse">
        <el-collapse-item title="执行配置" name="execution">
          <el-form-item label="超时时间(秒)">
            <el-input-number 
              v-model="config.timeout" 
              :min="1" 
              :max="300"
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="内存限制(MB)">
            <el-input-number 
              v-model="config.memoryLimit" 
              :min="64" 
              :max="4096"
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="错误处理">
            <el-select v-model="config.errorHandling" @change="emitChange">
              <el-option label="抛出异常" value="throw" />
              <el-option label="返回空值" value="null" />
              <el-option label="返回默认值" value="default" />
              <el-option label="忽略继续" value="ignore" />
            </el-select>
          </el-form-item>

          <template v-if="config.errorHandling === 'default'">
            <el-form-item label="默认值">
              <el-input
                v-model="config.defaultValue"
                placeholder="发生错误时的默认返回值"
                @change="emitChange"
              />
            </el-form-item>
          </template>

          <el-form-item label="安全限制">
            <el-checkbox v-model="config.sandboxEnabled" @change="emitChange">
              启用沙箱执行
            </el-checkbox>
            <el-checkbox v-model="config.networkDisabled" @change="emitChange">
              禁用网络访问
            </el-checkbox>
            <el-checkbox v-model="config.fsDisabled" @change="emitChange">
              禁用文件系统
            </el-checkbox>
          </el-form-item>
        </el-collapse-item>

        <el-collapse-item title="依赖配置" name="dependencies">
          <template v-if="config.language === 'python'">
            <el-form-item label="Python包依赖">
              <el-select
                v-model="config.pythonPackages"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入包名并回车"
                @change="emitChange"
              >
                <el-option label="pandas" value="pandas" />
                <el-option label="numpy" value="numpy" />
                <el-option label="requests" value="requests" />
                <el-option label="beautifulsoup4" value="beautifulsoup4" />
                <el-option label="openpyxl" value="openpyxl" />
              </el-select>
            </el-form-item>
          </template>

          <template v-if="config.language === 'javascript'">
            <el-form-item label="NPM包依赖">
              <el-select
                v-model="config.npmPackages"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入包名并回车"
                @change="emitChange"
              >
                <el-option label="lodash" value="lodash" />
                <el-option label="dayjs" value="dayjs" />
                <el-option label="axios" value="axios" />
              </el-select>
            </el-form-item>
          </template>
        </el-collapse-item>
      </el-collapse>

      <el-divider />

      <!-- 测试运行 -->
      <div class="test-section">
        <div class="test-header">
          <span>测试运行</span>
          <el-button 
            type="primary" 
            size="small"
            :loading="testing"
            @click="runTest"
          >
            <el-icon><CaretRight /></el-icon>
            运行
          </el-button>
        </div>

        <!-- 测试输入 -->
        <div class="test-inputs">
          <div 
            v-for="param in config.inputParams" 
            :key="param.name"
            class="test-input-item"
          >
            <span class="input-label">{{ param.name }}:</span>
            <el-input 
              v-model="testInputs[param.name]" 
              size="small"
              placeholder="测试值"
            />
          </div>
        </div>

        <!-- 测试结果 -->
        <div v-if="testResult" class="test-result">
          <div :class="['result-header', testResult.success ? 'success' : 'error']">
            <span>{{ testResult.success ? '✓ 执行成功' : '✗ 执行失败' }}</span>
            <span class="result-meta">用时: {{ testResult.duration }}ms</span>
          </div>
          <div class="result-content">
            <template v-if="testResult.success">
              <pre>{{ JSON.stringify(testResult.output, null, 2) }}</pre>
            </template>
            <template v-else>
              <div class="error-message">{{ testResult.error }}</div>
              <div v-if="testResult.stackTrace" class="stack-trace">
                <pre>{{ testResult.stackTrace }}</pre>
              </div>
            </template>
          </div>
        </div>
      </div>
    </el-form>

    <!-- 代码模板对话框 -->
    <el-dialog v-model="templateDialogVisible" title="代码模板" width="500px">
      <div class="template-list">
        <div 
          v-for="template in codeTemplates" 
          :key="template.id"
          class="template-item"
          @click="applyTemplate(template)"
        >
          <div class="template-title">{{ template.title }}</div>
          <div class="template-desc">{{ template.description }}</div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { 
  MagicStick, Document, Link, Delete, Plus, 
  CaretRight, FullScreen 
} from '@element-plus/icons-vue'

interface InputParam {
  name: string
  source: 'variable' | 'static' | 'expression'
  variableName?: string
  value?: string
}

interface OutputMapping {
  key: string
  variable: string
}

interface CodeConfig {
  language: 'python' | 'javascript' | 'jinja2'
  code: string
  inputParams: InputParam[]
  outputVariable: string
  multipleOutputs: boolean
  outputMappings: OutputMapping[]
  timeout: number
  memoryLimit: number
  errorHandling: 'throw' | 'null' | 'default' | 'ignore'
  defaultValue: string
  sandboxEnabled: boolean
  networkDisabled: boolean
  fsDisabled: boolean
  pythonPackages: string[]
  npmPackages: string[]
}

const props = defineProps<{
  modelValue: Partial<CodeConfig>
  availableVariables: Array<{ name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: CodeConfig]
}>()

const config = reactive<CodeConfig>({
  language: 'python',
  code: '',
  inputParams: [],
  outputVariable: 'code_result',
  multipleOutputs: false,
  outputMappings: [],
  timeout: 30,
  memoryLimit: 256,
  errorHandling: 'throw',
  defaultValue: '',
  sandboxEnabled: true,
  networkDisabled: false,
  fsDisabled: false,
  pythonPackages: [],
  npmPackages: [],
  ...props.modelValue
})

const codeInputRef = ref()
const activeCollapse = ref(['execution'])
const isFullscreen = ref(false)
const templateDialogVisible = ref(false)
const testing = ref(false)
const testInputs = ref<Record<string, string>>({})
const testResult = ref<{
  success: boolean
  output?: any
  error?: string
  stackTrace?: string
  duration: number
} | null>(null)

const lineCount = computed(() => {
  return (config.code || '').split('\n').length
})

const codeTemplates = computed(() => {
  if (config.language === 'python') {
    return [
      {
        id: 1,
        title: '数据处理',
        description: '基础的数据处理模板',
        code: `def process(data):
    """处理输入数据"""
    result = []
    for item in data:
        # 处理逻辑
        result.append(item)
    return result

# 执行
output = process(input_data)`
      },
      {
        id: 2,
        title: 'HTTP请求',
        description: '发送HTTP请求获取数据',
        code: `import requests

def fetch_data(url, params=None):
    """发送GET请求"""
    response = requests.get(url, params=params)
    response.raise_for_status()
    return response.json()

# 执行
output = fetch_data(api_url)`
      },
      {
        id: 3,
        title: '文本处理',
        description: '文本清洗和处理',
        code: `import re

def clean_text(text):
    """清洗文本"""
    # 移除多余空白
    text = re.sub(r'\\s+', ' ', text)
    # 移除特殊字符
    text = re.sub(r'[^\\w\\s]', '', text)
    return text.strip()

# 执行
output = clean_text(input_text)`
      }
    ]
  } else if (config.language === 'javascript') {
    return [
      {
        id: 1,
        title: '数据处理',
        description: '基础的数据处理模板',
        code: `function process(data) {
  return data.map(item => {
    // 处理逻辑
    return item;
  });
}

// 执行
const output = process(inputData);`
      },
      {
        id: 2,
        title: '数据过滤',
        description: '过滤和转换数据',
        code: `function filterAndTransform(data, condition) {
  return data
    .filter(item => condition(item))
    .map(item => ({
      ...item,
      processed: true
    }));
}

// 执行
const output = filterAndTransform(inputData, item => item.active);`
      }
    ]
  } else {
    return [
      {
        id: 1,
        title: '条件渲染',
        description: 'Jinja2条件渲染模板',
        code: `{% if user.vip %}
尊贵的VIP用户 {{ user.name }}，您好！
{% else %}
{{ user.name }}，您好！
{% endif %}`
      },
      {
        id: 2,
        title: '列表渲染',
        description: 'Jinja2列表循环模板',
        code: `{% for item in items %}
- {{ item.name }}: {{ item.value }}
{% endfor %}`
      }
    ]
  }
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 处理语言变化
const handleLanguageChange = () => {
  // 清空语言相关配置
  if (config.language === 'python') {
    config.npmPackages = []
  } else if (config.language === 'javascript') {
    config.pythonPackages = []
  }
  emitChange()
}

// 格式化代码
const formatCode = () => {
  // 简单的格式化（实际可以调用后端格式化服务）
  ElMessage.info('格式化功能开发中...')
}

// 插入模板
const insertTemplate = () => {
  templateDialogVisible.value = true
}

// 应用模板
const applyTemplate = (template: { code: string }) => {
  config.code = template.code
  templateDialogVisible.value = false
  emitChange()
}

// 插入变量
const insertVariable = () => {
  // 简化实现：直接在光标位置插入
  const input = codeInputRef.value?.$el?.querySelector('textarea')
  if (input) {
    const start = input.selectionStart
    const end = input.selectionEnd
    const text = config.code
    config.code = text.substring(0, start) + '{{variable_name}}' + text.substring(end)
    emitChange()
  }
}

// 处理Tab键
const handleTab = (e: KeyboardEvent) => {
  const input = e.target as HTMLTextAreaElement
  const start = input.selectionStart
  const end = input.selectionEnd
  config.code = config.code.substring(0, start) + '    ' + config.code.substring(end)
  setTimeout(() => {
    input.selectionStart = input.selectionEnd = start + 4
  })
  emitChange()
}

// 切换全屏
const toggleFullscreen = () => {
  isFullscreen.value = !isFullscreen.value
}

// 添加输入参数
const addInputParam = () => {
  config.inputParams.push({
    name: '',
    source: 'variable',
    variableName: ''
  })
  emitChange()
}

// 移除输入参数
const removeInputParam = (index: number) => {
  config.inputParams.splice(index, 1)
  emitChange()
}

// 添加输出映射
const addOutputMapping = () => {
  config.outputMappings.push({
    key: '',
    variable: ''
  })
  emitChange()
}

// 移除输出映射
const removeOutputMapping = (index: number) => {
  config.outputMappings.splice(index, 1)
  emitChange()
}

// 运行测试
const runTest = async () => {
  testing.value = true
  testResult.value = null
  
  try {
    // 模拟执行
    await new Promise(resolve => setTimeout(resolve, 800))
    
    testResult.value = {
      success: true,
      output: { result: 'test output', count: 42 },
      duration: 156
    }
  } catch (error) {
    testResult.value = {
      success: false,
      error: '执行失败',
      duration: 0
    }
  } finally {
    testing.value = false
  }
}
</script>

<style scoped lang="scss">
.code-node-config {
  padding: 16px;
}

.code-editor-container {
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  overflow: hidden;

  .editor-toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px;
    background: #f5f7fa;
    border-bottom: 1px solid #dcdfe6;
  }

  .code-editor {
    display: flex;
    font-family: 'Consolas', 'Monaco', monospace;

    &.fullscreen {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      z-index: 1000;
      background: white;
    }

    .line-numbers {
      padding: 8px 4px;
      background: #f5f7fa;
      border-right: 1px solid #dcdfe6;
      text-align: right;
      user-select: none;

      .line-number {
        font-size: 12px;
        line-height: 1.5;
        color: #909399;
        padding: 0 8px;
      }
    }

    .code-textarea {
      flex: 1;

      :deep(textarea) {
        font-family: 'Consolas', 'Monaco', monospace;
        font-size: 13px;
        line-height: 1.5;
        border: none;
        resize: none;
      }
    }
  }

  .editor-footer {
    display: flex;
    gap: 16px;
    padding: 4px 12px;
    background: #f5f7fa;
    border-top: 1px solid #dcdfe6;
    font-size: 12px;
    color: #909399;
  }
}

.params-config {
  .param-item {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;

    .el-input, .el-select {
      flex: 1;
    }

    .variable-prefix {
      color: #409eff;
      font-weight: bold;
    }
  }
}

.output-config {
  .output-mapping {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 8px;

    .el-input {
      flex: 1;
    }

    .arrow {
      color: #909399;
    }
  }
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

  .test-inputs {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
    margin-bottom: 12px;

    .test-input-item {
      display: flex;
      align-items: center;
      gap: 8px;

      .input-label {
        min-width: 80px;
        color: #606266;
      }
    }
  }

  .test-result {
    background: white;
    border-radius: 4px;
    overflow: hidden;
    border: 1px solid #e4e7ed;

    .result-header {
      display: flex;
      justify-content: space-between;
      padding: 8px 12px;
      font-size: 12px;

      &.success {
        background: #f0f9eb;
        color: #67c23a;
      }

      &.error {
        background: #fef0f0;
        color: #f56c6c;
      }

      .result-meta {
        color: #909399;
      }
    }

    .result-content {
      padding: 12px;

      pre {
        margin: 0;
        font-size: 12px;
        white-space: pre-wrap;
      }

      .error-message {
        color: #f56c6c;
        margin-bottom: 8px;
      }

      .stack-trace {
        background: #fafafa;
        padding: 8px;
        border-radius: 4px;
        font-size: 11px;
        color: #909399;
      }
    }
  }
}

.template-list {
  .template-item {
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

    .template-title {
      font-weight: 500;
      margin-bottom: 4px;
    }

    .template-desc {
      color: #909399;
      font-size: 12px;
    }
  }
}
</style>
