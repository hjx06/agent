<template>
  <div class="condition-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 条件模式选择 -->
      <el-form-item label="条件模式">
        <el-radio-group v-model="config.mode" @change="handleModeChange">
          <el-radio-button label="expression">表达式模式</el-radio-button>
          <el-radio-button label="rules">规则模式</el-radio-button>
          <el-radio-button label="llm">LLM判断</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 表达式模式 -->
      <template v-if="config.mode === 'expression'">
        <el-form-item label="条件表达式">
          <el-input
            v-model="config.expression"
            type="textarea"
            :rows="3"
            placeholder="例如: {{user_type}} == 'vip' && {{order_count}} > 10"
            @change="emitChange"
          />
          <div class="form-tip">
            支持的操作符: ==, !=, >, <, >=, <=, &&, ||, !
          </div>
        </el-form-item>

        <el-form-item label="变量引用助手">
          <div class="variable-helper">
            <el-tag 
              v-for="variable in availableVariables" 
              :key="variable.name"
              size="small"
              class="variable-tag"
              @click="insertVariable(variable.name)"
            >
              {{ variable.name }}
            </el-tag>
          </div>
        </el-form-item>
      </template>

      <!-- 规则模式 -->
      <template v-if="config.mode === 'rules'">
        <el-form-item label="条件规则">
          <div class="rules-container">
            <div class="rules-operator">
              <el-radio-group v-model="config.rulesOperator" size="small" @change="emitChange">
                <el-radio-button label="and">全部满足 (AND)</el-radio-button>
                <el-radio-button label="or">任一满足 (OR)</el-radio-button>
              </el-radio-group>
            </div>

            <div 
              v-for="(rule, index) in config.rules" 
              :key="index"
              class="rule-item"
            >
              <el-select 
                v-model="rule.variable" 
                placeholder="选择变量"
                filterable
                @change="emitChange"
              >
                <el-option 
                  v-for="variable in availableVariables" 
                  :key="variable.name"
                  :label="variable.name"
                  :value="variable.name"
                />
              </el-select>

              <el-select 
                v-model="rule.operator" 
                placeholder="操作符"
                @change="emitChange"
              >
                <el-option label="等于" value="==" />
                <el-option label="不等于" value="!=" />
                <el-option label="大于" value=">" />
                <el-option label="小于" value="<" />
                <el-option label="大于等于" value=">=" />
                <el-option label="小于等于" value="<=" />
                <el-option label="包含" value="contains" />
                <el-option label="不包含" value="not_contains" />
                <el-option label="为空" value="is_empty" />
                <el-option label="不为空" value="is_not_empty" />
                <el-option label="匹配正则" value="regex" />
              </el-select>

              <el-input 
                v-if="!['is_empty', 'is_not_empty'].includes(rule.operator)"
                v-model="rule.value"
                placeholder="比较值"
                @change="emitChange"
              />

              <el-button 
                type="danger" 
                text 
                @click="removeRule(index)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>

            <el-button type="primary" text @click="addRule">
              <el-icon><Plus /></el-icon>
              添加规则
            </el-button>
          </div>
        </el-form-item>
      </template>

      <!-- LLM 判断模式 -->
      <template v-if="config.mode === 'llm'">
        <el-form-item label="判断提示词">
          <el-input
            v-model="config.llmPrompt"
            type="textarea"
            :rows="4"
            placeholder="请根据以下信息判断用户意图..."
            @change="emitChange"
          />
        </el-form-item>

        <el-form-item label="输入变量">
          <el-select 
            v-model="config.llmInputVariables" 
            multiple
            placeholder="选择传入LLM的变量"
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

        <el-form-item label="LLM 模型">
          <el-select v-model="config.llmModel" @change="emitChange">
            <el-option label="GPT-4o" value="gpt-4o" />
            <el-option label="GPT-4o-mini" value="gpt-4o-mini" />
            <el-option label="Claude-3.5" value="claude-3.5-sonnet" />
            <el-option label="智谱 GLM-4" value="glm-4" />
          </el-select>
        </el-form-item>
      </template>

      <el-divider />

      <!-- 分支配置 -->
      <el-form-item label="条件分支">
        <div class="branches-container">
          <div 
            v-for="(branch, index) in config.branches" 
            :key="index"
            class="branch-item"
          >
            <div class="branch-header">
              <div class="branch-indicator" :style="{ backgroundColor: getBranchColor(index) }">
                {{ index === config.branches.length - 1 ? 'ELSE' : `分支 ${index + 1}` }}
              </div>
              <el-button 
                v-if="config.branches.length > 2 && index < config.branches.length - 1"
                type="danger" 
                text
                size="small"
                @click="removeBranch(index)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>

            <div class="branch-config">
              <template v-if="index < config.branches.length - 1">
                <el-input
                  v-if="config.mode === 'expression' || config.mode === 'llm'"
                  v-model="branch.condition"
                  placeholder="分支条件"
                  size="small"
                  @change="emitChange"
                />
                <el-input
                  v-if="config.mode === 'llm'"
                  v-model="branch.keyword"
                  placeholder="LLM返回关键词"
                  size="small"
                  @change="emitChange"
                />
              </template>
              <template v-else>
                <span class="else-label">默认分支（其他情况）</span>
              </template>

              <div class="branch-target">
                <span class="target-label">跳转到:</span>
                <el-select 
                  v-model="branch.targetNodeId" 
                  placeholder="选择目标节点"
                  size="small"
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

          <el-button 
            type="primary" 
            text 
            @click="addBranch"
            :disabled="config.branches.length >= 10"
          >
            <el-icon><Plus /></el-icon>
            添加分支
          </el-button>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 可视化预览 -->
      <div class="condition-preview">
        <div class="preview-header">
          <el-icon><View /></el-icon>
          <span>分支预览</span>
        </div>
        <div class="preview-content">
          <div class="condition-node">
            <div class="condition-icon">
              <el-icon><Switch /></el-icon>
            </div>
            <span>条件判断</span>
          </div>
          <div class="branches-visual">
            <div 
              v-for="(branch, index) in config.branches" 
              :key="index"
              class="branch-visual"
            >
              <div class="branch-line" :style="{ backgroundColor: getBranchColor(index) }"></div>
              <div class="branch-label">
                {{ index === config.branches.length - 1 ? 'else' : branch.condition || `条件${index + 1}` }}
              </div>
              <div class="branch-arrow">→</div>
              <div class="target-node">
                {{ getNodeName(branch.targetNodeId) || '未设置' }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { Delete, Plus, View, Switch } from '@element-plus/icons-vue'

interface Rule {
  variable: string
  operator: string
  value: string
}

interface Branch {
  condition: string
  keyword?: string
  targetNodeId: string
}

interface ConditionConfig {
  mode: 'expression' | 'rules' | 'llm'
  expression: string
  rules: Rule[]
  rulesOperator: 'and' | 'or'
  llmPrompt: string
  llmInputVariables: string[]
  llmModel: string
  branches: Branch[]
}

const props = defineProps<{
  modelValue: Partial<ConditionConfig>
  availableNodes: Array<{ id: string; name: string; type: string }>
  availableVariables: Array<{ name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: ConditionConfig]
}>()

const config = reactive<ConditionConfig>({
  mode: 'expression',
  expression: '',
  rules: [],
  rulesOperator: 'and',
  llmPrompt: '',
  llmInputVariables: [],
  llmModel: 'gpt-4o-mini',
  branches: [
    { condition: '', targetNodeId: '' },
    { condition: '', targetNodeId: '' }  // 默认else分支
  ],
  ...props.modelValue
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 处理模式变化
const handleModeChange = () => {
  emitChange()
}

// 添加规则
const addRule = () => {
  config.rules.push({
    variable: '',
    operator: '==',
    value: ''
  })
  emitChange()
}

// 移除规则
const removeRule = (index: number) => {
  config.rules.splice(index, 1)
  emitChange()
}

// 添加分支
const addBranch = () => {
  // 在else分支前插入新分支
  config.branches.splice(config.branches.length - 1, 0, {
    condition: '',
    targetNodeId: ''
  })
  emitChange()
}

// 移除分支
const removeBranch = (index: number) => {
  config.branches.splice(index, 1)
  emitChange()
}

// 插入变量
const insertVariable = (variableName: string) => {
  config.expression += `{{${variableName}}}`
  emitChange()
}

// 获取分支颜色
const getBranchColor = (index: number) => {
  const colors = [
    '#409eff', '#67c23a', '#e6a23c', '#f56c6c', 
    '#909399', '#b37feb', '#36cfc9', '#ff85c0'
  ]
  return colors[index % colors.length]
}

// 获取节点名称
const getNodeName = (nodeId: string) => {
  const node = props.availableNodes.find(n => n.id === nodeId)
  return node?.name
}
</script>

<style scoped lang="scss">
.condition-node-config {
  padding: 16px;
}

.form-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.variable-helper {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;

  .variable-tag {
    cursor: pointer;
    
    &:hover {
      background: #409eff;
      color: white;
    }
  }
}

.rules-container {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 8px;

  .rules-operator {
    margin-bottom: 12px;
  }

  .rule-item {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
    padding: 8px;
    background: white;
    border-radius: 4px;
    border: 1px solid #e4e7ed;

    .el-select, .el-input {
      flex: 1;
    }
  }
}

.branches-container {
  .branch-item {
    margin-bottom: 12px;
    padding: 12px;
    background: #f5f7fa;
    border-radius: 8px;
    border: 1px solid #e4e7ed;

    .branch-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;

      .branch-indicator {
        padding: 4px 12px;
        border-radius: 4px;
        color: white;
        font-size: 12px;
        font-weight: 500;
      }
    }

    .branch-config {
      display: flex;
      flex-direction: column;
      gap: 8px;

      .else-label {
        color: #909399;
        font-size: 12px;
      }

      .branch-target {
        display: flex;
        align-items: center;
        gap: 8px;

        .target-label {
          color: #606266;
          font-size: 12px;
          white-space: nowrap;
        }

        .el-select {
          flex: 1;
        }
      }
    }
  }
}

.condition-preview {
  background: #1e1e1e;
  border-radius: 8px;
  overflow: hidden;

  .preview-header {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 12px;
    background: #2d2d2d;
    color: #dcdcdc;
    font-size: 12px;
  }

  .preview-content {
    padding: 16px;

    .condition-node {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 16px;
      background: #3c3c3c;
      border-radius: 8px;
      color: #dcdcdc;
      width: fit-content;
      margin: 0 auto 16px;

      .condition-icon {
        width: 24px;
        height: 24px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: #e6a23c;
        border-radius: 4px;
      }
    }

    .branches-visual {
      display: flex;
      flex-direction: column;
      gap: 8px;

      .branch-visual {
        display: flex;
        align-items: center;
        gap: 8px;
        padding-left: 40px;

        .branch-line {
          width: 4px;
          height: 24px;
          border-radius: 2px;
        }

        .branch-label {
          color: #909399;
          font-size: 12px;
          min-width: 80px;
        }

        .branch-arrow {
          color: #dcdcdc;
        }

        .target-node {
          padding: 4px 12px;
          background: #3c3c3c;
          border-radius: 4px;
          color: #67c23a;
          font-size: 12px;
        }
      }
    }
  }
}
</style>
