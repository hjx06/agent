<template>
  <div class="intent-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 识别模式 -->
      <el-form-item label="识别模式">
        <el-radio-group v-model="config.mode" @change="emitChange">
          <el-radio-button label="llm">LLM识别</el-radio-button>
          <el-radio-button label="keyword">关键词匹配</el-radio-button>
          <el-radio-button label="classifier">分类器</el-radio-button>
          <el-radio-button label="hybrid">混合模式</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 意图列表 -->
      <el-form-item label="意图定义">
        <div class="intents-container">
          <div 
            v-for="(intent, index) in config.intents" 
            :key="index"
            class="intent-item"
          >
            <div class="intent-header">
              <div 
                class="intent-color" 
                :style="{ backgroundColor: getIntentColor(index) }"
              />
              <el-input 
                v-model="intent.name" 
                placeholder="意图名称"
                @change="emitChange"
              />
              <el-button type="danger" text @click="removeIntent(index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>

            <div class="intent-body">
              <el-input
                v-model="intent.description"
                type="textarea"
                :rows="2"
                placeholder="意图描述（用于LLM理解）"
                @change="emitChange"
              />

              <!-- 关键词模式 -->
              <template v-if="config.mode === 'keyword' || config.mode === 'hybrid'">
                <div class="keywords-section">
                  <span class="section-label">关键词:</span>
                  <el-select
                    v-model="intent.keywords"
                    multiple
                    filterable
                    allow-create
                    default-first-option
                    placeholder="输入关键词并回车"
                    @change="emitChange"
                  />
                </div>
              </template>

              <!-- 示例句子 -->
              <div class="examples-section">
                <span class="section-label">示例句子:</span>
                <div 
                  v-for="(example, eIndex) in intent.examples" 
                  :key="eIndex"
                  class="example-item"
                >
                  <el-input 
                    v-model="intent.examples[eIndex]" 
                    placeholder="示例句子"
                    size="small"
                    @change="emitChange"
                  />
                  <el-button 
                    type="danger" 
                    text 
                    size="small"
                    @click="removeExample(intent, eIndex)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-button 
                  type="primary" 
                  text 
                  size="small"
                  @click="addExample(intent)"
                >
                  <el-icon><Plus /></el-icon>
                  添加示例
                </el-button>
              </div>

              <!-- 跳转配置 -->
              <div class="target-section">
                <span class="section-label">匹配后跳转:</span>
                <el-select 
                  v-model="intent.targetNodeId" 
                  placeholder="选择目标节点"
                  @change="emitChange"
                >
                  <el-option 
                    v-for="node in availableNodes" 
                    :key="node.id"
                    :label="node.name"
                    :value="node.id"
                  />
                </el-select>
              </div>
            </div>
          </div>

          <el-button type="primary" @click="addIntent">
            <el-icon><Plus /></el-icon>
            添加意图
          </el-button>
        </div>
      </el-form-item>

      <el-divider />

      <!-- LLM配置 -->
      <template v-if="config.mode === 'llm' || config.mode === 'hybrid'">
        <el-form-item label="LLM模型">
          <el-select v-model="config.llmModel" @change="emitChange">
            <el-option label="GPT-4o-mini" value="gpt-4o-mini" />
            <el-option label="GPT-4o" value="gpt-4o" />
            <el-option label="GLM-4-Flash" value="glm-4-flash" />
          </el-select>
        </el-form-item>

        <el-form-item label="识别提示词">
          <el-input
            v-model="config.llmPrompt"
            type="textarea"
            :rows="4"
            placeholder="请分析用户意图，返回意图名称..."
            @change="emitChange"
          />
        </el-form-item>
      </template>

      <!-- 分类器配置 -->
      <template v-if="config.mode === 'classifier'">
        <el-form-item label="分类模型">
          <el-select v-model="config.classifierModel" @change="emitChange">
            <el-option label="内置BERT分类器" value="bert" />
            <el-option label="自定义模型" value="custom" />
          </el-select>
        </el-form-item>

        <el-form-item label="置信度阈值">
          <div class="slider-with-value">
            <el-slider 
              v-model="config.confidenceThreshold" 
              :min="0" 
              :max="1" 
              :step="0.05"
              @change="emitChange"
            />
            <span class="slider-value">{{ config.confidenceThreshold }}</span>
          </div>
        </el-form-item>
      </template>

      <!-- 默认意图 -->
      <el-form-item label="未识别处理">
        <el-select v-model="config.fallbackAction" @change="emitChange">
          <el-option label="跳转到默认节点" value="node" />
          <el-option label="返回澄清问题" value="clarify" />
          <el-option label="重试识别" value="retry" />
        </el-select>
      </el-form-item>

      <template v-if="config.fallbackAction === 'node'">
        <el-form-item label="默认跳转节点">
          <el-select v-model="config.fallbackNodeId" @change="emitChange">
            <el-option 
              v-for="node in availableNodes" 
              :key="node.id"
              :label="node.name"
              :value="node.id"
            />
          </el-select>
        </el-form-item>
      </template>

      <template v-if="config.fallbackAction === 'clarify'">
        <el-form-item label="澄清问题模板">
          <el-input
            v-model="config.clarifyPrompt"
            type="textarea"
            :rows="2"
            placeholder="抱歉，我不太理解您的意思，您是想..."
            @change="emitChange"
          />
        </el-form-item>
      </template>

      <el-divider />

      <!-- 输出配置 -->
      <el-form-item label="输出变量">
        <div class="output-variables">
          <el-input v-model="config.intentVariable" @change="emitChange">
            <template #prepend>意图名称</template>
          </el-input>
          <el-input v-model="config.confidenceVariable" @change="emitChange">
            <template #prepend>置信度</template>
          </el-input>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 测试 -->
      <div class="test-section">
        <div class="test-header">
          <span>意图测试</span>
          <el-button 
            type="primary" 
            size="small"
            :loading="testing"
            @click="runTest"
          >
            <el-icon><CaretRight /></el-icon>
            测试
          </el-button>
        </div>

        <el-input
          v-model="testInput"
          placeholder="输入测试文本..."
          @keyup.enter="runTest"
        />

        <div v-if="testResult" class="test-result">
          <div class="result-item">
            <span class="result-label">识别意图:</span>
            <el-tag :type="testResult.intent ? 'success' : 'danger'">
              {{ testResult.intent || '未识别' }}
            </el-tag>
          </div>
          <div class="result-item">
            <span class="result-label">置信度:</span>
            <el-progress 
              :percentage="testResult.confidence * 100" 
              :stroke-width="10"
              :format="() => `${(testResult.confidence * 100).toFixed(1)}%`"
            />
          </div>
          <div v-if="testResult.alternatives?.length" class="result-item">
            <span class="result-label">其他可能:</span>
            <div class="alternatives">
              <span 
                v-for="alt in testResult.alternatives" 
                :key="alt.intent"
                class="alternative-tag"
              >
                {{ alt.intent }} ({{ (alt.confidence * 100).toFixed(0) }}%)
              </span>
            </div>
          </div>
        </div>
      </div>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import { Delete, Plus, CaretRight } from '@element-plus/icons-vue'

interface Intent {
  name: string
  description: string
  keywords: string[]
  examples: string[]
  targetNodeId: string
}

interface IntentConfig {
  mode: 'llm' | 'keyword' | 'classifier' | 'hybrid'
  intents: Intent[]
  llmModel: string
  llmPrompt: string
  classifierModel: string
  confidenceThreshold: number
  fallbackAction: 'node' | 'clarify' | 'retry'
  fallbackNodeId: string
  clarifyPrompt: string
  intentVariable: string
  confidenceVariable: string
}

const props = defineProps<{
  modelValue: Partial<IntentConfig>
  availableNodes: Array<{ id: string; name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: IntentConfig]
}>()

const config = reactive<IntentConfig>({
  mode: 'llm',
  intents: [],
  llmModel: 'gpt-4o-mini',
  llmPrompt: '请分析用户输入的意图，从以下选项中选择最匹配的意图：\n{{intent_list}}\n\n用户输入: {{user_input}}',
  classifierModel: 'bert',
  confidenceThreshold: 0.7,
  fallbackAction: 'clarify',
  fallbackNodeId: '',
  clarifyPrompt: '抱歉，我不太理解您的意思。您是想咨询产品信息、查询订单，还是其他问题？',
  intentVariable: 'detected_intent',
  confidenceVariable: 'intent_confidence',
  ...props.modelValue
})

const testing = ref(false)
const testInput = ref('')
const testResult = ref<{
  intent: string | null
  confidence: number
  alternatives?: Array<{ intent: string; confidence: number }>
} | null>(null)

const intentColors = [
  '#409eff', '#67c23a', '#e6a23c', '#f56c6c', 
  '#909399', '#b37feb', '#36cfc9', '#ff85c0'
]

const getIntentColor = (index: number) => {
  return intentColors[index % intentColors.length]
}

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 添加意图
const addIntent = () => {
  config.intents.push({
    name: `意图${config.intents.length + 1}`,
    description: '',
    keywords: [],
    examples: [],
    targetNodeId: ''
  })
  emitChange()
}

// 移除意图
const removeIntent = (index: number) => {
  config.intents.splice(index, 1)
  emitChange()
}

// 添加示例
const addExample = (intent: Intent) => {
  intent.examples.push('')
  emitChange()
}

// 移除示例
const removeExample = (intent: Intent, index: number) => {
  intent.examples.splice(index, 1)
  emitChange()
}

// 运行测试
const runTest = async () => {
  if (!testInput.value) return
  
  testing.value = true
  testResult.value = null
  
  try {
    await new Promise(resolve => setTimeout(resolve, 500))
    
    // 模拟识别结果
    const randomIntent = config.intents.length > 0 
      ? config.intents[Math.floor(Math.random() * config.intents.length)].name
      : null
      
    testResult.value = {
      intent: randomIntent,
      confidence: 0.85 + Math.random() * 0.15,
      alternatives: config.intents
        .filter(i => i.name !== randomIntent)
        .slice(0, 2)
        .map(i => ({
          intent: i.name,
          confidence: Math.random() * 0.5
        }))
    }
  } finally {
    testing.value = false
  }
}
</script>

<style scoped lang="scss">
.intent-node-config {
  padding: 16px;
}

.intents-container {
  .intent-item {
    border: 1px solid #e4e7ed;
    border-radius: 8px;
    margin-bottom: 12px;
    overflow: hidden;

    .intent-header {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 12px;
      background: #f5f7fa;

      .intent-color {
        width: 12px;
        height: 12px;
        border-radius: 50%;
      }

      .el-input {
        flex: 1;
      }
    }

    .intent-body {
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 12px;

      .section-label {
        display: block;
        font-size: 12px;
        color: #606266;
        margin-bottom: 4px;
      }

      .keywords-section,
      .examples-section,
      .target-section {
        margin-top: 8px;
      }

      .example-item {
        display: flex;
        gap: 8px;
        margin-bottom: 4px;
      }
    }
  }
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

.output-variables {
  display: flex;
  flex-direction: column;
  gap: 8px;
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
    padding: 12px;
    background: white;
    border-radius: 4px;

    .result-item {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 8px;

      &:last-child {
        margin-bottom: 0;
      }

      .result-label {
        min-width: 80px;
        color: #606266;
        font-size: 13px;
      }

      .el-progress {
        flex: 1;
      }
    }

    .alternatives {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;

      .alternative-tag {
        padding: 2px 8px;
        background: #f0f2f5;
        border-radius: 4px;
        font-size: 12px;
        color: #909399;
      }
    }
  }
}
</style>
