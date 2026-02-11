<template>
  <div class="memory-node-config">
    <el-form :model="config" label-width="100px" size="small">
      <!-- 记忆类型 -->
      <el-form-item label="记忆类型">
        <el-radio-group v-model="config.memory_type">
          <el-radio-button label="conversation">对话记忆</el-radio-button>
          <el-radio-button label="summary">摘要记忆</el-radio-button>
          <el-radio-button label="entity">实体记忆</el-radio-button>
          <el-radio-button label="knowledge">知识记忆</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 对话记忆配置 -->
      <template v-if="config.memory_type === 'conversation'">
        <el-form-item label="窗口大小">
          <el-input-number v-model="config.window_size" :min="1" :max="50" />
          <span class="hint">保留最近 N 轮对话</span>
        </el-form-item>

        <el-form-item label="Token限制">
          <el-input-number v-model="config.max_tokens" :min="100" :max="16000" :step="100" />
          <span class="hint">最大上下文token数</span>
        </el-form-item>
      </template>

      <!-- 摘要记忆配置 -->
      <template v-if="config.memory_type === 'summary'">
        <el-form-item label="摘要触发">
          <el-input-number v-model="config.summary_trigger_count" :min="3" :max="20" />
          <span class="hint">每 N 轮对话生成摘要</span>
        </el-form-item>

        <el-form-item label="摘要模型">
          <el-select v-model="config.summary_model" placeholder="选择模型">
            <el-option label="gpt-3.5-turbo" value="gpt-3.5-turbo" />
            <el-option label="gpt-4" value="gpt-4" />
            <el-option label="qwen-plus" value="qwen-plus" />
          </el-select>
        </el-form-item>

        <el-form-item label="摘要提示词">
          <el-input
            v-model="config.summary_prompt"
            type="textarea"
            :rows="3"
            placeholder="请将以上对话内容总结为简洁的摘要..."
          />
        </el-form-item>
      </template>

      <!-- 实体记忆配置 -->
      <template v-if="config.memory_type === 'entity'">
        <el-form-item label="实体类型">
          <el-checkbox-group v-model="config.entity_types">
            <el-checkbox label="person">人物</el-checkbox>
            <el-checkbox label="organization">组织</el-checkbox>
            <el-checkbox label="location">地点</el-checkbox>
            <el-checkbox label="product">产品</el-checkbox>
            <el-checkbox label="event">事件</el-checkbox>
            <el-checkbox label="custom">自定义</el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item v-if="config.entity_types.includes('custom')" label="自定义实体">
          <el-select
            v-model="config.custom_entities"
            multiple
            filterable
            allow-create
            placeholder="添加自定义实体类型"
          />
        </el-form-item>

        <el-form-item label="实体抽取模型">
          <el-select v-model="config.entity_extraction_model">
            <el-option label="LLM提取" value="llm" />
            <el-option label="NER模型" value="ner" />
          </el-select>
        </el-form-item>
      </template>

      <!-- 知识记忆配置 -->
      <template v-if="config.memory_type === 'knowledge'">
        <el-form-item label="存储方式">
          <el-radio-group v-model="config.knowledge_storage">
            <el-radio label="vector">向量数据库</el-radio>
            <el-radio label="graph">知识图谱</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="知识更新">
          <el-switch v-model="config.auto_update_knowledge" />
          <span class="hint">从对话中自动提取知识</span>
        </el-form-item>

        <el-form-item label="知识过期">
          <el-input-number v-model="config.knowledge_ttl_days" :min="0" :max="365" />
          <span class="hint">天 (0表示永不过期)</span>
        </el-form-item>
      </template>

      <!-- 通用配置 -->
      <el-divider content-position="left">通用配置</el-divider>

      <el-form-item label="持久化">
        <el-switch v-model="config.persistent" />
        <span class="hint">跨会话保持记忆</span>
      </el-form-item>

      <el-form-item v-if="config.persistent" label="存储标识">
        <el-radio-group v-model="config.storage_key_type">
          <el-radio label="user">用户维度</el-radio>
          <el-radio label="session">会话维度</el-radio>
          <el-radio label="agent">智能体维度</el-radio>
        </el-radio-group>
      </el-form-item>

      <el-form-item label="读取操作">
        <el-radio-group v-model="config.operation">
          <el-radio label="read">读取记忆</el-radio>
          <el-radio label="write">写入记忆</el-radio>
          <el-radio label="both">读写</el-radio>
        </el-radio-group>
      </el-form-item>

      <!-- 输出格式 -->
      <el-form-item label="输出格式">
        <el-select v-model="config.output_format">
          <el-option label="原始格式" value="raw" />
          <el-option label="JSON" value="json" />
          <el-option label="Markdown" value="markdown" />
        </el-select>
      </el-form-item>

      <el-form-item label="输出模板">
        <el-input
          v-model="config.output_template"
          type="textarea"
          :rows="3"
          placeholder="使用 {memory} 插入记忆内容"
        />
      </el-form-item>
    </el-form>

    <!-- 记忆预览 -->
    <div class="memory-preview">
      <div class="preview-header">
        <h4>当前记忆预览</h4>
        <el-button size="small" text type="primary" @click="loadMemory" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>

      <div v-if="memoryContent" class="preview-content">
        <template v-if="config.memory_type === 'conversation'">
          <div
            v-for="(msg, index) in memoryContent.messages || []"
            :key="index"
            class="message-item"
            :class="msg.role"
          >
            <span class="role">{{ msg.role === 'user' ? '用户' : 'AI' }}</span>
            <span class="content">{{ msg.content }}</span>
          </div>
        </template>

        <template v-else-if="config.memory_type === 'summary'">
          <div class="summary-content">
            <p>{{ memoryContent.summary }}</p>
            <div class="meta">
              更新时间: {{ memoryContent.updated_at }}
            </div>
          </div>
        </template>

        <template v-else-if="config.memory_type === 'entity'">
          <div class="entity-list">
            <div
              v-for="entity in memoryContent.entities || []"
              :key="entity.id"
              class="entity-item"
            >
              <el-tag :type="getEntityTagType(entity.type)" size="small">
                {{ entity.type }}
              </el-tag>
              <span class="entity-name">{{ entity.name }}</span>
              <span class="entity-desc">{{ entity.description }}</span>
            </div>
          </div>
        </template>

        <template v-else-if="config.memory_type === 'knowledge'">
          <div class="knowledge-list">
            <div
              v-for="item in memoryContent.knowledge || []"
              :key="item.id"
              class="knowledge-item"
            >
              <div class="knowledge-title">{{ item.title }}</div>
              <div class="knowledge-content">{{ item.content }}</div>
            </div>
          </div>
        </template>
      </div>

      <el-empty v-else-if="!loading" description="暂无记忆数据" :image-size="60" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  nodeId: string
  modelValue: any
  sessionId?: string
}>()

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: any): void
}>()

// State
const config = reactive({
  memory_type: 'conversation',
  // Conversation memory
  window_size: 10,
  max_tokens: 4000,
  // Summary memory
  summary_trigger_count: 5,
  summary_model: 'gpt-3.5-turbo',
  summary_prompt: '请将以上对话内容总结为简洁的摘要，保留关键信息。',
  // Entity memory
  entity_types: ['person', 'organization'],
  custom_entities: [] as string[],
  entity_extraction_model: 'llm',
  // Knowledge memory
  knowledge_storage: 'vector',
  auto_update_knowledge: true,
  knowledge_ttl_days: 30,
  // Common
  persistent: true,
  storage_key_type: 'user',
  operation: 'both',
  output_format: 'raw',
  output_template: ''
})

const loading = ref(false)
const memoryContent = ref<any>(null)

// Watch config changes
watch(config, (newConfig) => {
  emit('update:modelValue', { ...newConfig })
}, { deep: true })

// Initialize from props
watch(() => props.modelValue, (value) => {
  if (value) {
    Object.assign(config, value)
  }
}, { immediate: true })

// Methods
const loadMemory = async () => {
  if (!props.sessionId) return
  
  loading.value = true
  try {
    const response = await fetch(`/api/memory/${props.sessionId}?type=${config.memory_type}`)
    const data = await response.json()
    memoryContent.value = data
  } catch (error) {
    console.error('Failed to load memory:', error)
  } finally {
    loading.value = false
  }
}

const getEntityTagType = (type: string) => {
  const types: Record<string, string> = {
    person: '',
    organization: 'success',
    location: 'warning',
    product: 'info',
    event: 'danger'
  }
  return types[type] || 'info'
}

// Lifecycle
onMounted(() => {
  if (props.sessionId) {
    loadMemory()
  }
})
</script>

<style scoped lang="scss">
.memory-node-config {
  padding: 16px;
  
  .hint {
    margin-left: 12px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
  
  .memory-preview {
    margin-top: 24px;
    padding: 16px;
    background: var(--el-bg-color-page);
    border-radius: 8px;
    
    .preview-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
      
      h4 {
        margin: 0;
        font-size: 14px;
      }
    }
    
    .preview-content {
      max-height: 300px;
      overflow-y: auto;
      
      .message-item {
        display: flex;
        gap: 8px;
        padding: 8px 12px;
        margin-bottom: 8px;
        border-radius: 6px;
        
        &.user {
          background: var(--el-color-primary-light-9);
        }
        
        &.assistant {
          background: var(--el-fill-color-light);
        }
        
        .role {
          font-weight: 500;
          min-width: 40px;
        }
        
        .content {
          flex: 1;
          font-size: 13px;
        }
      }
      
      .summary-content {
        padding: 12px;
        background: white;
        border-radius: 6px;
        
        p {
          margin: 0 0 8px;
          line-height: 1.6;
        }
        
        .meta {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
      
      .entity-list {
        .entity-item {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px 0;
          border-bottom: 1px solid var(--el-border-color-lighter);
          
          .entity-name {
            font-weight: 500;
          }
          
          .entity-desc {
            flex: 1;
            font-size: 12px;
            color: var(--el-text-color-secondary);
          }
        }
      }
      
      .knowledge-list {
        .knowledge-item {
          padding: 12px;
          margin-bottom: 8px;
          background: white;
          border-radius: 6px;
          
          .knowledge-title {
            font-weight: 500;
            margin-bottom: 4px;
          }
          
          .knowledge-content {
            font-size: 13px;
            color: var(--el-text-color-secondary);
          }
        }
      }
    }
  }
}
</style>
