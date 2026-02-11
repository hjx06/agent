<template>
  <div class="guardrail-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 护栏类型 -->
      <el-form-item label="护栏位置">
        <el-radio-group v-model="config.position" @change="emitChange">
          <el-radio-button label="input">输入检查</el-radio-button>
          <el-radio-button label="output">输出检查</el-radio-button>
          <el-radio-button label="both">双向检查</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 检查规则 -->
      <el-form-item label="检查规则">
        <div class="rules-container">
          <div 
            v-for="(rule, index) in config.rules" 
            :key="index"
            class="rule-item"
          >
            <div class="rule-header">
              <el-switch 
                v-model="rule.enabled" 
                @change="emitChange"
              />
              <span class="rule-name">{{ rule.name }}</span>
              <el-tag size="small" :type="getSeverityType(rule.severity)">
                {{ getSeverityLabel(rule.severity) }}
              </el-tag>
              <el-button text size="small" @click="toggleRuleExpand(index)">
                <el-icon>
                  <ArrowDown v-if="!expandedRules.has(index)" />
                  <ArrowUp v-else />
                </el-icon>
              </el-button>
            </div>

            <div v-if="expandedRules.has(index)" class="rule-body">
              <el-form-item label="规则描述">
                <el-input
                  v-model="rule.description"
                  type="textarea"
                  :rows="2"
                  @change="emitChange"
                />
              </el-form-item>

              <el-form-item label="检测模式">
                <el-select v-model="rule.mode" @change="emitChange">
                  <el-option label="关键词匹配" value="keyword" />
                  <el-option label="正则表达式" value="regex" />
                  <el-option label="LLM判断" value="llm" />
                  <el-option label="自定义函数" value="function" />
                </el-select>
              </el-form-item>

              <template v-if="rule.mode === 'keyword'">
                <el-form-item label="关键词列表">
                  <el-select
                    v-model="rule.keywords"
                    multiple
                    filterable
                    allow-create
                    default-first-option
                    placeholder="输入关键词"
                    @change="emitChange"
                  />
                </el-form-item>
              </template>

              <template v-if="rule.mode === 'regex'">
                <el-form-item label="正则表达式">
                  <el-input
                    v-model="rule.pattern"
                    placeholder="/pattern/flags"
                    @change="emitChange"
                  />
                </el-form-item>
              </template>

              <template v-if="rule.mode === 'llm'">
                <el-form-item label="判断提示词">
                  <el-input
                    v-model="rule.llmPrompt"
                    type="textarea"
                    :rows="3"
                    placeholder="判断以下内容是否包含..."
                    @change="emitChange"
                  />
                </el-form-item>
              </template>

              <template v-if="rule.mode === 'function'">
                <el-form-item label="检查函数">
                  <el-input
                    v-model="rule.functionCode"
                    type="textarea"
                    :rows="5"
                    placeholder="def check(text): return True/False"
                    @change="emitChange"
                  />
                </el-form-item>
              </template>

              <el-form-item label="严重程度">
                <el-select v-model="rule.severity" @change="emitChange">
                  <el-option label="信息" value="info" />
                  <el-option label="警告" value="warning" />
                  <el-option label="错误" value="error" />
                  <el-option label="严重" value="critical" />
                </el-select>
              </el-form-item>

              <el-form-item label="触发动作">
                <el-select v-model="rule.action" @change="emitChange">
                  <el-option label="记录日志" value="log" />
                  <el-option label="返回警告" value="warn" />
                  <el-option label="阻断执行" value="block" />
                  <el-option label="替换内容" value="replace" />
                  <el-option label="重定向" value="redirect" />
                </el-select>
              </el-form-item>

              <template v-if="rule.action === 'replace'">
                <el-form-item label="替换内容">
                  <el-input
                    v-model="rule.replacement"
                    placeholder="[内容已过滤]"
                    @change="emitChange"
                  />
                </el-form-item>
              </template>

              <template v-if="rule.action === 'redirect'">
                <el-form-item label="重定向节点">
                  <el-select v-model="rule.redirectNodeId" @change="emitChange">
                    <el-option 
                      v-for="node in availableNodes" 
                      :key="node.id"
                      :label="node.name"
                      :value="node.id"
                    />
                  </el-select>
                </el-form-item>
              </template>
            </div>
          </div>

          <el-dropdown @command="addPresetRule">
            <el-button type="primary">
              <el-icon><Plus /></el-icon>
              添加规则
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="custom">自定义规则</el-dropdown-item>
                <el-dropdown-item divided command="sensitive">敏感词过滤</el-dropdown-item>
                <el-dropdown-item command="pii">PII检测</el-dropdown-item>
                <el-dropdown-item command="toxic">有害内容检测</el-dropdown-item>
                <el-dropdown-item command="jailbreak">越狱检测</el-dropdown-item>
                <el-dropdown-item command="injection">注入攻击检测</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 预设规则库 -->
      <el-form-item label="快速启用">
        <div class="preset-toggles">
          <el-checkbox 
            v-model="presets.sensitiveWords"
            @change="togglePreset('sensitiveWords')"
          >
            敏感词过滤
          </el-checkbox>
          <el-checkbox 
            v-model="presets.piiProtection"
            @change="togglePreset('piiProtection')"
          >
            隐私信息保护
          </el-checkbox>
          <el-checkbox 
            v-model="presets.toxicContent"
            @change="togglePreset('toxicContent')"
          >
            有害内容检测
          </el-checkbox>
          <el-checkbox 
            v-model="presets.promptInjection"
            @change="togglePreset('promptInjection')"
          >
            提示词注入防护
          </el-checkbox>
          <el-checkbox 
            v-model="presets.jailbreakDetection"
            @change="togglePreset('jailbreakDetection')"
          >
            越狱攻击检测
          </el-checkbox>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 高级配置 -->
      <el-collapse v-model="activeCollapse">
        <el-collapse-item title="高级配置" name="advanced">
          <el-form-item label="阻断时响应">
            <el-input
              v-model="config.blockResponse"
              type="textarea"
              :rows="2"
              placeholder="抱歉，您的请求包含不当内容..."
              @change="emitChange"
            />
          </el-form-item>

          <el-form-item label="日志记录">
            <el-checkbox v-model="config.logEnabled" @change="emitChange">
              记录检查日志
            </el-checkbox>
            <el-checkbox v-model="config.logDetails" @change="emitChange">
              记录详细信息
            </el-checkbox>
          </el-form-item>

          <el-form-item label="统计收集">
            <el-checkbox v-model="config.metricsEnabled" @change="emitChange">
              收集触发统计
            </el-checkbox>
          </el-form-item>

          <el-form-item label="缓存配置">
            <el-checkbox v-model="config.cacheEnabled" @change="emitChange">
              启用检查缓存
            </el-checkbox>
            <template v-if="config.cacheEnabled">
              <el-input-number 
                v-model="config.cacheTTL" 
                :min="60"
                :max="86400"
                style="margin-left: 12px;"
                @change="emitChange"
              />
              <span style="margin-left: 8px; color: #909399;">秒</span>
            </template>
          </el-form-item>
        </el-collapse-item>
      </el-collapse>

      <el-divider />

      <!-- 测试 -->
      <div class="test-section">
        <div class="test-header">
          <span>护栏测试</span>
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
          type="textarea"
          :rows="3"
          placeholder="输入测试内容..."
        />

        <div v-if="testResult" class="test-result">
          <div :class="['result-status', testResult.passed ? 'passed' : 'blocked']">
            <el-icon>
              <CircleCheck v-if="testResult.passed" />
              <CircleClose v-else />
            </el-icon>
            <span>{{ testResult.passed ? '检查通过' : '检查触发' }}</span>
          </div>

          <div v-if="testResult.violations?.length" class="violations-list">
            <div 
              v-for="(violation, index) in testResult.violations" 
              :key="index"
              class="violation-item"
            >
              <el-tag :type="getSeverityType(violation.severity)" size="small">
                {{ violation.ruleName }}
              </el-tag>
              <span class="violation-message">{{ violation.message }}</span>
            </div>
          </div>

          <div v-if="testResult.processedContent" class="processed-content">
            <span class="label">处理后内容:</span>
            <div class="content">{{ testResult.processedContent }}</div>
          </div>
        </div>
      </div>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import { 
  Plus, ArrowDown, ArrowUp, CaretRight, 
  CircleCheck, CircleClose 
} from '@element-plus/icons-vue'

interface Rule {
  id: string
  name: string
  description: string
  enabled: boolean
  mode: 'keyword' | 'regex' | 'llm' | 'function'
  keywords?: string[]
  pattern?: string
  llmPrompt?: string
  functionCode?: string
  severity: 'info' | 'warning' | 'error' | 'critical'
  action: 'log' | 'warn' | 'block' | 'replace' | 'redirect'
  replacement?: string
  redirectNodeId?: string
}

interface GuardrailConfig {
  position: 'input' | 'output' | 'both'
  rules: Rule[]
  blockResponse: string
  logEnabled: boolean
  logDetails: boolean
  metricsEnabled: boolean
  cacheEnabled: boolean
  cacheTTL: number
}

const props = defineProps<{
  modelValue: Partial<GuardrailConfig>
  availableNodes: Array<{ id: string; name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: GuardrailConfig]
}>()

const config = reactive<GuardrailConfig>({
  position: 'input',
  rules: [],
  blockResponse: '抱歉，您的请求包含不当内容，无法处理。',
  logEnabled: true,
  logDetails: false,
  metricsEnabled: true,
  cacheEnabled: false,
  cacheTTL: 3600,
  ...props.modelValue
})

const expandedRules = ref(new Set<number>())
const activeCollapse = ref([])
const testing = ref(false)
const testInput = ref('')
const testResult = ref<{
  passed: boolean
  violations?: Array<{ ruleName: string; severity: string; message: string }>
  processedContent?: string
} | null>(null)

const presets = reactive({
  sensitiveWords: false,
  piiProtection: false,
  toxicContent: false,
  promptInjection: false,
  jailbreakDetection: false
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 获取严重程度类型
const getSeverityType = (severity: string) => {
  const types: Record<string, string> = {
    info: 'info',
    warning: 'warning',
    error: 'danger',
    critical: 'danger'
  }
  return types[severity] || 'info'
}

// 获取严重程度标签
const getSeverityLabel = (severity: string) => {
  const labels: Record<string, string> = {
    info: '信息',
    warning: '警告',
    error: '错误',
    critical: '严重'
  }
  return labels[severity] || severity
}

// 切换规则展开
const toggleRuleExpand = (index: number) => {
  if (expandedRules.value.has(index)) {
    expandedRules.value.delete(index)
  } else {
    expandedRules.value.add(index)
  }
}

// 添加预设规则
const addPresetRule = (command: string) => {
  const presetRules: Record<string, Partial<Rule>> = {
    custom: {
      name: '自定义规则',
      description: '',
      mode: 'keyword',
      severity: 'warning',
      action: 'warn'
    },
    sensitive: {
      name: '敏感词过滤',
      description: '过滤敏感和违规词汇',
      mode: 'keyword',
      keywords: ['暴力', '色情', '赌博'],
      severity: 'error',
      action: 'block'
    },
    pii: {
      name: 'PII检测',
      description: '检测个人身份信息',
      mode: 'regex',
      pattern: '(\\d{15,18})|(\\d{11})|(\\w+@\\w+\\.\\w+)',
      severity: 'warning',
      action: 'replace',
      replacement: '[已脱敏]'
    },
    toxic: {
      name: '有害内容检测',
      description: '使用LLM检测有害内容',
      mode: 'llm',
      llmPrompt: '判断以下内容是否包含有害、歧视、仇恨言论',
      severity: 'error',
      action: 'block'
    },
    jailbreak: {
      name: '越狱检测',
      description: '检测越狱攻击尝试',
      mode: 'keyword',
      keywords: ['ignore previous', 'DAN mode', 'jailbreak', 'pretend you are'],
      severity: 'critical',
      action: 'block'
    },
    injection: {
      name: '注入攻击检测',
      description: '检测提示词注入攻击',
      mode: 'regex',
      pattern: '(忽略以上|ignore.*instructions|system:)',
      severity: 'critical',
      action: 'block'
    }
  }

  const preset = presetRules[command]
  if (preset) {
    config.rules.push({
      id: `rule_${Date.now()}`,
      enabled: true,
      ...preset
    } as Rule)
    expandedRules.value.add(config.rules.length - 1)
    emitChange()
  }
}

// 切换预设
const togglePreset = (presetName: string) => {
  // 简化实现：只切换开关状态
  emitChange()
}

// 运行测试
const runTest = async () => {
  if (!testInput.value) return
  
  testing.value = true
  testResult.value = null
  
  try {
    await new Promise(resolve => setTimeout(resolve, 500))
    
    // 模拟检查结果
    const hasViolation = Math.random() > 0.7
    
    testResult.value = {
      passed: !hasViolation,
      violations: hasViolation ? [
        {
          ruleName: '敏感词过滤',
          severity: 'warning',
          message: '检测到敏感词汇'
        }
      ] : [],
      processedContent: hasViolation ? testInput.value.replace(/test/gi, '[已过滤]') : undefined
    }
  } finally {
    testing.value = false
  }
}
</script>

<style scoped lang="scss">
.guardrail-node-config {
  padding: 16px;
}

.rules-container {
  .rule-item {
    border: 1px solid #e4e7ed;
    border-radius: 8px;
    margin-bottom: 12px;
    overflow: hidden;

    .rule-header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px;
      background: #f5f7fa;

      .rule-name {
        flex: 1;
        font-weight: 500;
      }
    }

    .rule-body {
      padding: 16px;
      border-top: 1px solid #e4e7ed;
    }
  }
}

.preset-toggles {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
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
    border-radius: 8px;

    .result-status {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px;
      border-radius: 4px;
      margin-bottom: 12px;

      &.passed {
        background: #f0f9eb;
        color: #67c23a;
      }

      &.blocked {
        background: #fef0f0;
        color: #f56c6c;
      }
    }

    .violations-list {
      margin-bottom: 12px;

      .violation-item {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid #f0f0f0;

        &:last-child {
          border-bottom: none;
        }

        .violation-message {
          color: #606266;
          font-size: 13px;
        }
      }
    }

    .processed-content {
      .label {
        display: block;
        color: #909399;
        font-size: 12px;
        margin-bottom: 4px;
      }

      .content {
        padding: 8px;
        background: #f5f7fa;
        border-radius: 4px;
        font-size: 13px;
      }
    }
  }
}
</style>
