<template>
  <div class="industry-templates">
    <!-- 头部搜索和筛选 -->
    <div class="templates-header">
      <div class="search-section">
        <el-input
          v-model="searchQuery"
          placeholder="搜索模板..."
          prefix-icon="Search"
          clearable
        />
      </div>
      <div class="filter-section">
        <el-select v-model="selectedIndustry" placeholder="行业" clearable>
          <el-option
            v-for="industry in industries"
            :key="industry.value"
            :label="industry.label"
            :value="industry.value"
          />
        </el-select>
        <el-select v-model="selectedType" placeholder="类型" clearable>
          <el-option label="智能体" value="agent" />
          <el-option label="工作流" value="workflow" />
          <el-option label="提示词" value="prompt" />
        </el-select>
      </div>
    </div>

    <!-- 模板卡片列表 -->
    <div class="templates-grid" v-loading="loading">
      <el-card
        v-for="template in filteredTemplates"
        :key="template.id"
        class="template-card"
        shadow="hover"
        @click="showTemplateDetail(template)"
      >
        <!-- 模板图标 -->
        <div class="template-icon" :style="{ backgroundColor: template.color || '#409EFF' }">
          <el-icon :size="32">
            <component :is="getTemplateIcon(template.type)" />
          </el-icon>
        </div>

        <!-- 模板信息 -->
        <div class="template-info">
          <h4 class="template-name">{{ template.name }}</h4>
          <p class="template-description">{{ template.description }}</p>
          
          <div class="template-meta">
            <el-tag size="small" type="info">{{ getIndustryLabel(template.industry) }}</el-tag>
            <el-tag size="small">{{ getTypeLabel(template.type) }}</el-tag>
            <span class="use-count">
              <el-icon><User /></el-icon>
              {{ template.use_count || 0 }}
            </span>
          </div>
        </div>

        <!-- 使用按钮 -->
        <div class="template-actions" @click.stop>
          <el-button type="primary" size="small" @click="useTemplate(template)">
            使用模板
          </el-button>
          <el-button size="small" @click="openPreview(template)">
            预览
          </el-button>
        </div>
      </el-card>

      <!-- 空状态 -->
      <el-empty
        v-if="!loading && filteredTemplates.length === 0"
        description="暂无匹配的模板"
      />
    </div>

    <!-- 模板详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="selectedTemplate?.name"
      width="800px"
      class="template-detail-dialog"
    >
      <template v-if="selectedTemplate">
        <div class="detail-header">
          <div class="template-icon large" :style="{ backgroundColor: selectedTemplate.color || '#409EFF' }">
            <el-icon :size="48">
              <component :is="getTemplateIcon(selectedTemplate.type)" />
            </el-icon>
          </div>
          <div class="detail-info">
            <h3>{{ selectedTemplate.name }}</h3>
            <p>{{ selectedTemplate.description }}</p>
            <div class="tags">
              <el-tag type="info">{{ getIndustryLabel(selectedTemplate.industry) }}</el-tag>
              <el-tag>{{ getTypeLabel(selectedTemplate.type) }}</el-tag>
              <el-tag type="success">v{{ selectedTemplate.version || '1.0' }}</el-tag>
            </div>
          </div>
        </div>

        <el-divider />

        <!-- 功能特点 -->
        <div class="detail-section" v-if="selectedTemplate.features?.length">
          <h4>功能特点</h4>
          <ul class="feature-list">
            <li v-for="feature in selectedTemplate.features" :key="feature">
              <el-icon><Check /></el-icon>
              {{ feature }}
            </li>
          </ul>
        </div>

        <!-- 包含内容 -->
        <div class="detail-section">
          <h4>包含内容</h4>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="智能体">
              {{ selectedTemplate.content?.agents?.length || 0 }} 个
            </el-descriptions-item>
            <el-descriptions-item label="工作流">
              {{ selectedTemplate.content?.workflows?.length || 0 }} 个
            </el-descriptions-item>
            <el-descriptions-item label="提示词">
              {{ selectedTemplate.content?.prompts?.length || 0 }} 个
            </el-descriptions-item>
            <el-descriptions-item label="插件">
              {{ selectedTemplate.content?.plugins?.length || 0 }} 个
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <!-- 配置参数 -->
        <div class="detail-section" v-if="selectedTemplate.config_schema?.length">
          <h4>配置参数</h4>
          <el-form
            ref="configFormRef"
            :model="templateConfig"
            label-width="120px"
            size="small"
          >
            <el-form-item
              v-for="param in selectedTemplate.config_schema"
              :key="param.name"
              :label="param.label"
              :prop="param.name"
              :rules="param.required ? [{ required: true, message: `请输入${param.label}` }] : []"
            >
              <el-input
                v-if="param.type === 'string'"
                v-model="templateConfig[param.name]"
                :placeholder="param.placeholder"
              />
              <el-input-number
                v-else-if="param.type === 'number'"
                v-model="templateConfig[param.name]"
                :min="param.min"
                :max="param.max"
              />
              <el-switch
                v-else-if="param.type === 'boolean'"
                v-model="templateConfig[param.name]"
              />
              <el-select
                v-else-if="param.type === 'select'"
                v-model="templateConfig[param.name]"
                :placeholder="param.placeholder"
              >
                <el-option
                  v-for="opt in param.options"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>
          </el-form>
        </div>
      </template>

      <template #footer>
        <el-button @click="detailDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="instantiateTemplate" :loading="instantiating">
          创建应用
        </el-button>
      </template>
    </el-dialog>

    <!-- 预览对话框 -->
    <el-dialog
      v-model="previewDialogVisible"
      :title="`预览: ${previewTemplateItem?.name}`"
      width="90%"
      class="preview-dialog"
    >
      <el-tabs v-model="previewTab">
        <el-tab-pane label="工作流" name="workflow" v-if="previewContent.workflows?.length">
          <div class="workflow-preview">
            <div
              v-for="workflow in previewContent.workflows"
              :key="workflow.id"
              class="workflow-item"
            >
              <h5>{{ workflow.name }}</h5>
              <div class="nodes-preview">
                <div
                  v-for="(node, index) in workflow.nodes?.slice(0, 5)"
                  :key="node.id"
                  class="node-preview"
                >
                  <span class="node-type">{{ node.type }}</span>
                  <span class="node-name">{{ node.name }}</span>
                  <span class="arrow" v-if="index < workflow.nodes.length - 1">→</span>
                </div>
                <span v-if="workflow.nodes?.length > 5" class="more">
                  +{{ workflow.nodes.length - 5 }} 更多
                </span>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="提示词" name="prompt" v-if="previewContent.prompts?.length">
          <div class="prompts-preview">
            <el-collapse>
              <el-collapse-item
                v-for="prompt in previewContent.prompts"
                :key="prompt.id"
                :title="prompt.name"
              >
                <pre class="prompt-content">{{ prompt.content }}</pre>
              </el-collapse-item>
            </el-collapse>
          </div>
        </el-tab-pane>

        <el-tab-pane label="智能体" name="agent" v-if="previewContent.agents?.length">
          <div class="agents-preview">
            <el-card
              v-for="agent in previewContent.agents"
              :key="agent.id"
              class="agent-preview-card"
            >
              <template #header>{{ agent.name }}</template>
              <p>{{ agent.description }}</p>
              <div class="agent-meta">
                <el-tag size="small">模式: {{ agent.mode }}</el-tag>
              </div>
            </el-card>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { 
  Search, User, Check, Avatar, Setting, Document, ChatDotRound
} from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  preselectedIndustry?: string
}>()

// Emits
const emit = defineEmits<{
  (e: 'template-used', template: any): void
}>()

// Industries
const industries = [
  { value: 'ecommerce', label: '电商零售' },
  { value: 'finance', label: '金融服务' },
  { value: 'healthcare', label: '医疗健康' },
  { value: 'education', label: '教育培训' },
  { value: 'manufacturing', label: '制造业' },
  { value: 'logistics', label: '物流运输' },
  { value: 'government', label: '政务服务' },
  { value: 'technology', label: '科技互联网' },
  { value: 'general', label: '通用' }
]

// State
const loading = ref(false)
const templates = ref<any[]>([])
const searchQuery = ref('')
const selectedIndustry = ref(props.preselectedIndustry || '')
const selectedType = ref('')

// Template detail
const detailDialogVisible = ref(false)
const selectedTemplate = ref<any>(null)
const templateConfig = reactive<Record<string, any>>({})
const configFormRef = ref<FormInstance>()
const instantiating = ref(false)

// Preview
const previewDialogVisible = ref(false)
const previewTemplateItem = ref<any>(null)
const previewContent = ref<any>({})
const previewTab = ref('workflow')

// Computed
const filteredTemplates = computed(() => {
  return templates.value.filter(t => {
    if (searchQuery.value && !t.name.includes(searchQuery.value) && 
        !t.description?.includes(searchQuery.value)) {
      return false
    }
    if (selectedIndustry.value && t.industry !== selectedIndustry.value) {
      return false
    }
    if (selectedType.value && t.type !== selectedType.value) {
      return false
    }
    return true
  })
})

// Methods
const fetchTemplates = async () => {
  loading.value = true
  try {
    const response = await fetch('/api/industry-templates')
    const data = await response.json()
    templates.value = data.templates || []
  } catch (error) {
    console.error('Failed to fetch templates:', error)
    ElMessage.error('获取模板失败')
  } finally {
    loading.value = false
  }
}

const getTemplateIcon = (type: string) => {
  const icons: Record<string, any> = {
    agent: Avatar,
    workflow: Setting,
    prompt: Document,
    mixed: ChatDotRound
  }
  return icons[type] || Setting
}

const getIndustryLabel = (industry: string) => {
  return industries.find(i => i.value === industry)?.label || industry
}

const getTypeLabel = (type: string) => {
  const types: Record<string, string> = {
    agent: '智能体',
    workflow: '工作流',
    prompt: '提示词',
    mixed: '综合'
  }
  return types[type] || type
}

const showTemplateDetail = (template: any) => {
  selectedTemplate.value = template
  // Initialize config with default values
  Object.keys(templateConfig).forEach(key => delete templateConfig[key])
  template.config_schema?.forEach((param: any) => {
    templateConfig[param.name] = param.default
  })
  detailDialogVisible.value = true
}

const openPreview = async (template: any) => {
  previewTemplateItem.value = template
  try {
    const response = await fetch(`/api/industry-templates/${template.id}/preview`)
    const data = await response.json()
    previewContent.value = data.content || {}
    previewTab.value = data.content?.workflows?.length ? 'workflow' : 
                       data.content?.prompts?.length ? 'prompt' : 'agent'
    previewDialogVisible.value = true
  } catch (error) {
    ElMessage.error('加载预览失败')
  }
}

const useTemplate = (template: any) => {
  showTemplateDetail(template)
}

const instantiateTemplate = async () => {
  if (configFormRef.value) {
    const valid = await configFormRef.value.validate().catch(() => false)
    if (!valid) return
  }

  instantiating.value = true
  try {
    const response = await fetch(`/api/industry-templates/${selectedTemplate.value.id}/instantiate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        config: templateConfig
      })
    })

    const result = await response.json()
    
    if (result.success) {
      ElMessage.success('应用创建成功')
      detailDialogVisible.value = false
      emit('template-used', result.created)
    } else {
      throw new Error(result.error || '创建失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '创建失败')
  } finally {
    instantiating.value = false
  }
}

// Lifecycle
onMounted(() => {
  fetchTemplates()
})
</script>

<style scoped lang="scss">
.industry-templates {
  padding: 20px;
  
  .templates-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
    
    .search-section {
      width: 300px;
    }
    
    .filter-section {
      display: flex;
      gap: 12px;
      
      .el-select {
        width: 140px;
      }
    }
  }
  
  .templates-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 20px;
    
    .template-card {
      cursor: pointer;
      transition: transform 0.2s;
      
      &:hover {
        transform: translateY(-4px);
      }
      
      :deep(.el-card__body) {
        padding: 20px;
      }
      
      .template-icon {
        width: 64px;
        height: 64px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        margin-bottom: 16px;
        
        &.large {
          width: 80px;
          height: 80px;
        }
      }
      
      .template-info {
        .template-name {
          margin: 0 0 8px;
          font-size: 16px;
          font-weight: 600;
        }
        
        .template-description {
          margin: 0 0 12px;
          font-size: 13px;
          color: var(--el-text-color-secondary);
          line-height: 1.5;
          display: -webkit-box;
          -webkit-line-clamp: 2;
          -webkit-box-orient: vertical;
          overflow: hidden;
        }
        
        .template-meta {
          display: flex;
          align-items: center;
          gap: 8px;
          
          .use-count {
            margin-left: auto;
            font-size: 12px;
            color: var(--el-text-color-secondary);
            display: flex;
            align-items: center;
            gap: 4px;
          }
        }
      }
      
      .template-actions {
        margin-top: 16px;
        padding-top: 16px;
        border-top: 1px solid var(--el-border-color-light);
        display: flex;
        gap: 8px;
      }
    }
  }
}

.template-detail-dialog {
  .detail-header {
    display: flex;
    gap: 20px;
    
    .detail-info {
      flex: 1;
      
      h3 {
        margin: 0 0 8px;
        font-size: 20px;
      }
      
      p {
        margin: 0 0 12px;
        color: var(--el-text-color-secondary);
      }
      
      .tags {
        display: flex;
        gap: 8px;
      }
    }
  }
  
  .detail-section {
    margin-bottom: 20px;
    
    h4 {
      margin: 0 0 12px;
      font-size: 14px;
    }
    
    .feature-list {
      margin: 0;
      padding: 0;
      list-style: none;
      
      li {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
        
        .el-icon {
          color: var(--el-color-success);
        }
      }
    }
  }
}

.preview-dialog {
  .workflow-preview {
    .workflow-item {
      padding: 16px;
      background: var(--el-bg-color-page);
      border-radius: 8px;
      margin-bottom: 12px;
      
      h5 {
        margin: 0 0 12px;
      }
      
      .nodes-preview {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
        
        .node-preview {
          display: flex;
          align-items: center;
          gap: 4px;
          
          .node-type {
            background: var(--el-color-primary-light-8);
            color: var(--el-color-primary);
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 12px;
          }
          
          .node-name {
            font-size: 12px;
          }
          
          .arrow {
            color: var(--el-text-color-secondary);
          }
        }
        
        .more {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
    }
  }
  
  .prompts-preview {
    .prompt-content {
      background: var(--el-bg-color-page);
      padding: 12px;
      border-radius: 6px;
      font-size: 13px;
      white-space: pre-wrap;
      max-height: 300px;
      overflow-y: auto;
    }
  }
  
  .agents-preview {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
    
    .agent-preview-card {
      p {
        margin: 0 0 12px;
        font-size: 13px;
        color: var(--el-text-color-secondary);
      }
    }
  }
}
</style>
