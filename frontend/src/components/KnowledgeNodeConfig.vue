<template>
  <div class="knowledge-node-config">
    <el-form :model="config" label-width="100px" size="small">
      <!-- 知识库选择 -->
      <el-form-item label="知识库">
        <el-select
          v-model="config.knowledge_base_ids"
          multiple
          placeholder="选择知识库"
          filterable
        >
          <el-option
            v-for="kb in knowledgeBases"
            :key="kb.id"
            :label="kb.name"
            :value="kb.id"
          >
            <div class="kb-option">
              <span>{{ kb.name }}</span>
              <el-tag size="small" type="info">{{ kb.document_count }} 文档</el-tag>
            </div>
          </el-option>
        </el-select>
      </el-form-item>

      <!-- 检索配置 -->
      <el-form-item label="检索数量">
        <el-input-number v-model="config.top_k" :min="1" :max="20" />
        <span class="hint">返回最相关的 Top K 个文档片段</span>
      </el-form-item>

      <el-form-item label="相似度阈值">
        <el-slider
          v-model="config.similarity_threshold"
          :min="0"
          :max="1"
          :step="0.05"
          show-input
        />
      </el-form-item>

      <el-form-item label="检索方式">
        <el-radio-group v-model="config.retrieval_mode">
          <el-radio label="vector">向量检索</el-radio>
          <el-radio label="keyword">关键词检索</el-radio>
          <el-radio label="hybrid">混合检索</el-radio>
        </el-radio-group>
      </el-form-item>

      <!-- 混合检索权重 -->
      <el-form-item v-if="config.retrieval_mode === 'hybrid'" label="混合权重">
        <div class="weight-slider">
          <span>向量</span>
          <el-slider v-model="config.vector_weight" :min="0" :max="1" :step="0.1" />
          <span>关键词</span>
        </div>
      </el-form-item>

      <!-- 重排序 -->
      <el-form-item label="重排序">
        <el-switch v-model="config.enable_rerank" />
        <span class="hint">使用重排序模型优化结果</span>
      </el-form-item>

      <el-form-item v-if="config.enable_rerank" label="重排序模型">
        <el-select v-model="config.rerank_model" placeholder="选择模型">
          <el-option label="bge-reranker-base" value="bge-reranker-base" />
          <el-option label="bge-reranker-large" value="bge-reranker-large" />
          <el-option label="cohere-rerank-v3" value="cohere-rerank-v3" />
        </el-select>
      </el-form-item>

      <!-- 上下文处理 -->
      <el-divider content-position="left">上下文处理</el-divider>

      <el-form-item label="上下文模板">
        <el-input
          v-model="config.context_template"
          type="textarea"
          :rows="4"
          placeholder="使用 {documents} 插入检索到的文档，{query} 插入用户查询"
        />
      </el-form-item>

      <el-form-item label="文档分隔符">
        <el-input v-model="config.document_separator" placeholder="\n---\n" />
      </el-form-item>

      <el-form-item label="包含元数据">
        <el-checkbox-group v-model="config.include_metadata">
          <el-checkbox label="source">来源</el-checkbox>
          <el-checkbox label="page">页码</el-checkbox>
          <el-checkbox label="title">标题</el-checkbox>
          <el-checkbox label="score">相似度</el-checkbox>
        </el-checkbox-group>
      </el-form-item>

      <!-- 高级选项 -->
      <el-collapse>
        <el-collapse-item title="高级选项" name="advanced">
          <el-form-item label="查询重写">
            <el-switch v-model="config.enable_query_rewrite" />
            <span class="hint">使用LLM重写查询以提高检索效果</span>
          </el-form-item>

          <el-form-item label="多轮对话">
            <el-switch v-model="config.use_conversation_context" />
            <span class="hint">结合对话历史优化检索</span>
          </el-form-item>

          <el-form-item label="最大上下文长度">
            <el-input-number v-model="config.max_context_length" :min="1000" :max="32000" :step="1000" />
            <span class="hint">tokens</span>
          </el-form-item>

          <el-form-item label="过滤条件">
            <el-input
              v-model="config.filter_expression"
              placeholder='{"category": "技术文档"}'
            />
          </el-form-item>
        </el-collapse-item>
      </el-collapse>
    </el-form>

    <!-- 测试检索 -->
    <div class="test-section">
      <h4>测试检索</h4>
      <el-input
        v-model="testQuery"
        placeholder="输入测试查询..."
        @keyup.enter="runTest"
      >
        <template #append>
          <el-button @click="runTest" :loading="testing">测试</el-button>
        </template>
      </el-input>

      <div v-if="testResults.length" class="test-results">
        <div
          v-for="(result, index) in testResults"
          :key="index"
          class="result-item"
        >
          <div class="result-header">
            <span class="rank">#{{ index + 1 }}</span>
            <span class="source">{{ result.metadata?.source || '未知来源' }}</span>
            <el-tag size="small" type="success">{{ (result.score * 100).toFixed(1) }}%</el-tag>
          </div>
          <div class="result-content">{{ result.content }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'

// Props
const props = defineProps<{
  nodeId: string
  modelValue: any
}>()

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: any): void
}>()

// State
const config = reactive({
  knowledge_base_ids: [] as number[],
  top_k: 5,
  similarity_threshold: 0.7,
  retrieval_mode: 'hybrid',
  vector_weight: 0.7,
  enable_rerank: false,
  rerank_model: 'bge-reranker-base',
  context_template: '以下是相关背景信息:\n\n{documents}\n\n请基于以上信息回答用户问题: {query}',
  document_separator: '\n---\n',
  include_metadata: ['source'],
  enable_query_rewrite: false,
  use_conversation_context: false,
  max_context_length: 8000,
  filter_expression: ''
})

const knowledgeBases = ref<any[]>([])
const testQuery = ref('')
const testing = ref(false)
const testResults = ref<any[]>([])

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
const fetchKnowledgeBases = async () => {
  try {
    const response = await fetch('/api/knowledge-bases')
    const data = await response.json()
    knowledgeBases.value = data.knowledge_bases || []
  } catch (error) {
    console.error('Failed to fetch knowledge bases:', error)
  }
}

const runTest = async () => {
  if (!testQuery.value.trim()) {
    ElMessage.warning('请输入测试查询')
    return
  }
  
  if (!config.knowledge_base_ids.length) {
    ElMessage.warning('请选择知识库')
    return
  }
  
  testing.value = true
  testResults.value = []
  
  try {
    const response = await fetch('/api/knowledge-bases/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: testQuery.value,
        knowledge_base_ids: config.knowledge_base_ids,
        top_k: config.top_k,
        similarity_threshold: config.similarity_threshold,
        retrieval_mode: config.retrieval_mode,
        vector_weight: config.vector_weight,
        enable_rerank: config.enable_rerank,
        rerank_model: config.rerank_model
      })
    })
    
    const data = await response.json()
    testResults.value = data.results || []
    
    if (testResults.value.length === 0) {
      ElMessage.info('未找到匹配的文档')
    }
  } catch (error) {
    ElMessage.error('检索测试失败')
  } finally {
    testing.value = false
  }
}

// Lifecycle
onMounted(() => {
  fetchKnowledgeBases()
})
</script>

<style scoped lang="scss">
.knowledge-node-config {
  padding: 16px;
  
  .hint {
    margin-left: 12px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
  
  .kb-option {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
  }
  
  .weight-slider {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    
    span {
      font-size: 12px;
      white-space: nowrap;
    }
    
    .el-slider {
      flex: 1;
    }
  }
  
  .test-section {
    margin-top: 24px;
    padding-top: 16px;
    border-top: 1px solid var(--el-border-color-light);
    
    h4 {
      margin: 0 0 12px;
      font-size: 14px;
    }
    
    .test-results {
      margin-top: 16px;
      max-height: 400px;
      overflow-y: auto;
      
      .result-item {
        padding: 12px;
        margin-bottom: 8px;
        background: var(--el-bg-color-page);
        border-radius: 6px;
        
        .result-header {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 8px;
          
          .rank {
            font-weight: 600;
            color: var(--el-color-primary);
          }
          
          .source {
            flex: 1;
            font-size: 12px;
            color: var(--el-text-color-secondary);
          }
        }
        
        .result-content {
          font-size: 13px;
          line-height: 1.6;
          color: var(--el-text-color-regular);
          display: -webkit-box;
          -webkit-line-clamp: 3;
          -webkit-box-orient: vertical;
          overflow: hidden;
        }
      }
    }
  }
}
</style>
