<template>
  <div class="prompt-variable-editor">
    <!-- 变量列表 -->
    <div class="variable-list">
      <div class="list-header">
        <h4>变量定义</h4>
        <el-button type="primary" size="small" @click="addVariable">
          <el-icon><Plus /></el-icon>
          添加变量
        </el-button>
      </div>
      
      <draggable
        v-model="variables"
        item-key="name"
        handle=".drag-handle"
        animation="200"
        @change="emitVariables"
      >
        <template #item="{ element: variable, index }">
          <div class="variable-item">
            <el-icon class="drag-handle"><Rank /></el-icon>
            
            <div class="variable-content">
              <div class="variable-header">
                <el-input
                  v-model="variable.name"
                  placeholder="变量名"
                  size="small"
                  style="width: 150px;"
                  @change="emitVariables"
                >
                  <template #prefix><span v-pre>{{</span></template>
                  <template #suffix><span v-pre>}}</span></template>
                </el-input>
                
                <el-select 
                  v-model="variable.var_type" 
                  size="small" 
                  style="width: 100px;"
                  @change="emitVariables"
                >
                  <el-option label="文本" value="text" />
                  <el-option label="数字" value="number" />
                  <el-option label="列表" value="list" />
                  <el-option label="JSON" value="json" />
                  <el-option label="文件" value="file" />
                </el-select>
                
                <el-checkbox 
                  v-model="variable.required" 
                  size="small"
                  @change="emitVariables"
                >
                  必填
                </el-checkbox>
              </div>
              
              <div class="variable-details">
                <el-input
                  v-model="variable.description"
                  placeholder="变量描述"
                  size="small"
                  @change="emitVariables"
                />
                
                <el-input
                  v-model="variable.default_value"
                  placeholder="默认值"
                  size="small"
                  style="width: 150px;"
                  @change="emitVariables"
                />
              </div>
              
              <!-- 高级配置 -->
              <el-collapse v-if="showAdvanced">
                <el-collapse-item title="高级设置">
                  <el-form label-position="top" size="small">
                    <el-form-item label="验证正则表达式">
                      <el-input
                        v-model="variable.validation_regex"
                        placeholder="例如: ^[a-zA-Z]+$"
                        @change="emitVariables"
                      />
                    </el-form-item>
                    <el-form-item label="枚举值" v-if="variable.var_type === 'text'">
                      <el-select
                        v-model="variable.enum_values"
                        multiple
                        filterable
                        allow-create
                        placeholder="添加可选值"
                        @change="emitVariables"
                      />
                    </el-form-item>
                    <el-form-item label="最小/最大值" v-if="variable.var_type === 'number'">
                      <el-input-number 
                        v-model="variable.min_value" 
                        placeholder="最小" 
                        style="width: 100px;"
                        @change="emitVariables"
                      />
                      <span style="margin: 0 8px;">~</span>
                      <el-input-number 
                        v-model="variable.max_value" 
                        placeholder="最大" 
                        style="width: 100px;"
                        @change="emitVariables"
                      />
                    </el-form-item>
                  </el-form>
                </el-collapse-item>
              </el-collapse>
            </div>
            
            <el-button 
              size="small" 
              type="danger" 
              circle 
              @click="removeVariable(index)"
            >
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
        </template>
      </draggable>
      
      <el-empty v-if="variables.length === 0" description="暂无变量" :image-size="60" />
    </div>

    <!-- 变量预览 -->
    <div class="variable-preview" v-if="variables.length > 0">
      <h4>变量使用示例</h4>
        <div class="preview-content">
          <code v-for="v in variables" :key="v.name">
            <span v-pre>{{</span>{{ v.name }}<span v-pre>}}</span> - {{ v.description || v.var_type }}
          </code>
        </div>
    </div>

    <!-- 自动提取 -->
    <div class="auto-extract" v-if="promptContent">
      <el-button 
        size="small" 
        @click="extractVariables"
        :loading="extracting"
      >
        <el-icon><MagicStick /></el-icon>
        从提示词自动提取变量
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import draggable from 'vuedraggable'
import { Plus, Delete, Rank, MagicStick } from '@element-plus/icons-vue'

interface Variable {
  name: string
  var_type: 'text' | 'number' | 'list' | 'json' | 'file'
  description: string
  default_value?: any
  required: boolean
  validation_regex?: string
  enum_values?: string[]
  min_value?: number
  max_value?: number
}

interface Props {
  modelValue: Variable[]
  promptContent?: string
  showAdvanced?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  showAdvanced: false
})

const emit = defineEmits(['update:modelValue'])

// State
const variables = ref<Variable[]>([])
const extracting = ref(false)

// Watch for external changes
watch(() => props.modelValue, (newVal) => {
  if (newVal) {
    variables.value = [...newVal]
  }
}, { immediate: true, deep: true })

// Methods
const addVariable = () => {
  variables.value.push({
    name: `var_${variables.value.length + 1}`,
    var_type: 'text',
    description: '',
    required: true
  })
  emitVariables()
}

const removeVariable = (index: number) => {
  variables.value.splice(index, 1)
  emitVariables()
}

const emitVariables = () => {
  emit('update:modelValue', [...variables.value])
}

const extractVariables = () => {
  if (!props.promptContent) return
  
  extracting.value = true
  
  try {
    // Extract {{variable_name}} patterns
    const pattern = /\{\{([a-zA-Z_][a-zA-Z0-9_]*)\}\}/g
    const matches = props.promptContent.matchAll(pattern)
    const extracted = new Set<string>()
    
    for (const match of matches) {
      extracted.add(match[1])
    }
    
    // Add new variables that don't exist
    const existingNames = new Set(variables.value.map(v => v.name))
    let addedCount = 0
    
    for (const name of extracted) {
      if (!existingNames.has(name)) {
        variables.value.push({
          name,
          var_type: 'text',
          description: `自动提取的变量: ${name}`,
          required: true
        })
        addedCount++
      }
    }
    
    if (addedCount > 0) {
      ElMessage.success(`已提取 ${addedCount} 个新变量`)
      emitVariables()
    } else {
      ElMessage.info('未发现新变量')
    }
  } catch (error) {
    ElMessage.error('提取变量失败')
  } finally {
    extracting.value = false
  }
}
</script>

<style scoped lang="scss">
.prompt-variable-editor {
  .list-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    
    h4 {
      margin: 0;
      font-size: 14px;
    }
  }
  
  .variable-item {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 12px;
    margin-bottom: 8px;
    background: var(--el-bg-color-page);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 6px;
    
    .drag-handle {
      cursor: grab;
      color: var(--el-text-color-secondary);
      margin-top: 8px;
    }
    
    .variable-content {
      flex: 1;
      
      .variable-header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 8px;
      }
      
      .variable-details {
        display: flex;
        gap: 12px;
      }
    }
  }
  
  .variable-preview {
    margin-top: 16px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 6px;
    
    h4 {
      margin: 0 0 8px;
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }
    
    .preview-content {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      
      code {
        display: inline-block;
        padding: 4px 8px;
        background: var(--el-bg-color);
        border-radius: 4px;
        font-size: 12px;
        color: var(--el-color-primary);
      }
    }
  }
  
  .auto-extract {
    margin-top: 12px;
    text-align: right;
  }
}
</style>
