<template>
  <div class="agent-management-enhanced">
    <el-tabs v-model="activeTab" type="border-card">
      <!-- 智能体列表 -->
      <el-tab-pane label="智能体列表" name="agents">
        <div class="tab-header">
          <el-input
            v-model="searchQuery"
            placeholder="搜索智能体..."
            prefix-icon="Search"
            clearable
            style="width: 300px;"
          />
          <el-button type="primary" @click="showCreateAgent">
            <el-icon><Plus /></el-icon>
            新建智能体
          </el-button>
        </div>

        <el-table :data="filteredAgents" v-loading="loading" @row-click="viewAgent">
          <el-table-column prop="name" label="名称" min-width="150">
            <template #default="{ row }">
              <div class="agent-name-cell">
                <el-avatar :size="32" :style="{ backgroundColor: row.avatar_color || '#409EFF' }">
                  {{ row.name?.charAt(0) }}
                </el-avatar>
                <div class="name-info">
                  <span class="name">{{ row.name }}</span>
                  <span class="description">{{ row.description || '暂无描述' }}</span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="mode" label="模式" width="120">
            <template #default="{ row }">
              <el-tag :type="getModeType(row.mode)" size="small">
                {{ getModeLabel(row.mode) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
                {{ row.status === 'active' ? '启用' : '停用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="current_version" label="版本" width="80">
            <template #default="{ row }">
              v{{ row.current_version || 1 }}
            </template>
          </el-table-column>
          <el-table-column prop="updated_at" label="更新时间" width="160">
            <template #default="{ row }">
              {{ formatDate(row.updated_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="200" fixed="right">
            <template #default="{ row }">
              <el-button size="small" text type="primary" @click.stop="editAgent(row)">
                编辑
              </el-button>
              <el-button size="small" text @click.stop="showVersions(row)">
                版本
              </el-button>
              <el-button size="small" text type="danger" @click.stop="deleteAgent(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- 多智能体编排 -->
      <el-tab-pane label="多智能体编排" name="multi-agent">
        <div class="multi-agent-section">
          <div class="section-header">
            <h3>多智能体协作配置</h3>
            <el-button type="primary" @click="showCreateMultiAgent">
              <el-icon><Plus /></el-icon>
              新建编排
            </el-button>
          </div>

          <div class="orchestrations-grid">
            <el-card
              v-for="orch in orchestrations"
              :key="orch.id"
              class="orchestration-card"
              shadow="hover"
              @click="editOrchestration(orch)"
            >
              <div class="orch-header">
                <el-tag :type="orch.mode === 'supervisor' ? 'primary' : 'warning'" size="small">
                  {{ orch.mode === 'supervisor' ? '监督者模式' : '群集模式' }}
                </el-tag>
                <el-tag v-if="orch.is_active" type="success" size="small">运行中</el-tag>
              </div>
              <h4>{{ orch.name }}</h4>
              <p>{{ orch.description }}</p>
              <div class="agent-avatars">
                <el-avatar
                  v-for="agent in orch.agents?.slice(0, 5)"
                  :key="agent.id"
                  :size="28"
                  :style="{ backgroundColor: agent.color }"
                >
                  {{ agent.name?.charAt(0) }}
                </el-avatar>
                <span v-if="orch.agents?.length > 5" class="more">
                  +{{ orch.agents.length - 5 }}
                </span>
              </div>
            </el-card>
          </div>
        </div>
      </el-tab-pane>

      <!-- 应用预置 -->
      <el-tab-pane label="应用预置" name="templates">
        <IndustryTemplates @template-used="handleTemplateUsed" />
      </el-tab-pane>

      <!-- 应用评测 -->
      <el-tab-pane label="应用评测" name="evaluation">
        <BatchEvaluation />
      </el-tab-pane>

      <!-- 资产迁移 -->
      <el-tab-pane label="资产迁移" name="migration">
        <AssetMigration />
      </el-tab-pane>
    </el-tabs>

    <!-- 新建/编辑智能体对话框 -->
    <el-dialog
      v-model="agentDialogVisible"
      :title="isEditing ? '编辑智能体' : '新建智能体'"
      width="800px"
      class="agent-dialog"
    >
      <el-form
        ref="agentFormRef"
        :model="agentForm"
        :rules="agentRules"
        label-width="100px"
      >
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="名称" prop="name">
              <el-input v-model="agentForm.name" placeholder="智能体名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="模式" prop="mode">
              <el-select v-model="agentForm.mode" placeholder="选择模式">
                <el-option label="单智能体" value="single" />
                <el-option label="ReAct" value="react" />
                <el-option label="工作流" value="workflow" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="agentForm.description"
            type="textarea"
            :rows="3"
            placeholder="智能体描述"
          />
        </el-form-item>

        <el-form-item label="系统提示词" prop="system_prompt">
          <el-input
            v-model="agentForm.system_prompt"
            type="textarea"
            :rows="6"
            placeholder="系统提示词"
          />
          <PromptVariableEditor
            v-model="agentForm.prompt_variables"
            :content="agentForm.system_prompt"
            style="margin-top: 12px;"
          />
        </el-form-item>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="LLM模型">
              <el-select v-model="agentForm.llm_model" placeholder="选择模型">
                <el-option label="GPT-4" value="gpt-4" />
                <el-option label="GPT-4o" value="gpt-4o" />
                <el-option label="GPT-3.5-Turbo" value="gpt-3.5-turbo" />
                <el-option label="Claude 3.5 Sonnet" value="claude-3-5-sonnet" />
                <el-option label="Qwen-Max" value="qwen-max" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="温度">
              <el-slider v-model="agentForm.temperature" :min="0" :max="2" :step="0.1" show-input />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="知识库">
          <el-select
            v-model="agentForm.knowledge_base_ids"
            multiple
            filterable
            placeholder="选择关联的知识库"
          >
            <el-option
              v-for="kb in knowledgeBases"
              :key="kb.id"
              :label="kb.name"
              :value="kb.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="工具/插件">
          <el-select
            v-model="agentForm.tool_ids"
            multiple
            filterable
            placeholder="选择可用工具"
          >
            <el-option-group label="插件">
              <el-option
                v-for="plugin in plugins"
                :key="`plugin_${plugin.id}`"
                :label="plugin.name"
                :value="`plugin_${plugin.id}`"
              />
            </el-option-group>
            <el-option-group label="MCP工具">
              <el-option
                v-for="tool in mcpTools"
                :key="`mcp_${tool.id}`"
                :label="tool.name"
                :value="`mcp_${tool.id}`"
              />
            </el-option-group>
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="agentDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveAgent" :loading="savingAgent">
          保存
        </el-button>
      </template>
    </el-dialog>

    <!-- 多智能体配置对话框 -->
    <el-dialog
      v-model="multiAgentDialogVisible"
      title="多智能体编排配置"
      width="900px"
    >
      <MultiAgentConfig
        v-if="selectedOrchestration"
        v-model="selectedOrchestration"
        :available-agents="agents"
      />
      <template #footer>
        <el-button @click="multiAgentDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveOrchestration" :loading="savingOrch">
          保存
        </el-button>
      </template>
    </el-dialog>

    <!-- 版本管理对话框 -->
    <el-dialog
      v-model="versionDialogVisible"
      title="版本管理"
      width="800px"
    >
      <VersionManager
        v-if="selectedAgent"
        entity-type="agent"
        :entity-id="selectedAgent.id"
        @rollback="handleRollback"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import IndustryTemplates from './IndustryTemplates.vue'
import BatchEvaluation from './BatchEvaluation.vue'
import AssetMigration from './AssetMigration.vue'
import MultiAgentConfig from './MultiAgentConfig.vue'
import VersionManager from './VersionManager.vue'
import PromptVariableEditor from './PromptVariableEditor.vue'

const router = useRouter()

// State
const activeTab = ref('agents')
const loading = ref(false)
const searchQuery = ref('')

// Agents
const agents = ref<any[]>([])
const agentDialogVisible = ref(false)
const isEditing = ref(false)
const agentFormRef = ref<FormInstance>()
const savingAgent = ref(false)

const agentForm = reactive({
  id: null as number | null,
  name: '',
  description: '',
  mode: 'single',
  system_prompt: '',
  prompt_variables: [] as any[],
  llm_model: 'gpt-4',
  temperature: 0.7,
  knowledge_base_ids: [] as number[],
  tool_ids: [] as string[]
})

const agentRules: FormRules = {
  name: [{ required: true, message: '请输入智能体名称', trigger: 'blur' }],
  mode: [{ required: true, message: '请选择模式', trigger: 'change' }]
}

// Multi-agent
const orchestrations = ref<any[]>([])
const multiAgentDialogVisible = ref(false)
const selectedOrchestration = ref<any>(null)
const savingOrch = ref(false)

// Version
const versionDialogVisible = ref(false)
const selectedAgent = ref<any>(null)

// Resources
const knowledgeBases = ref<any[]>([])
const plugins = ref<any[]>([])
const mcpTools = ref<any[]>([])

// Computed
const filteredAgents = computed(() => {
  if (!searchQuery.value) return agents.value
  const query = searchQuery.value.toLowerCase()
  return agents.value.filter(a => 
    a.name?.toLowerCase().includes(query) ||
    a.description?.toLowerCase().includes(query)
  )
})

// Methods
const fetchAgents = async () => {
  loading.value = true
  try {
    const response = await fetch('/api/agents')
    const data = await response.json()
    agents.value = data.agents || []
  } catch (error) {
    console.error('Failed to fetch agents:', error)
  } finally {
    loading.value = false
  }
}

const fetchOrchestrations = async () => {
  try {
    const response = await fetch('/api/multi-agent/orchestrations')
    const data = await response.json()
    orchestrations.value = data.orchestrations || []
  } catch (error) {
    console.error('Failed to fetch orchestrations:', error)
  }
}

const fetchResources = async () => {
  try {
    const [kbRes, pluginRes, mcpRes] = await Promise.all([
      fetch('/api/knowledge-bases'),
      fetch('/api/plugins'),
      fetch('/api/mcp/tools')
    ])
    
    const kbData = await kbRes.json()
    const pluginData = await pluginRes.json()
    const mcpData = await mcpRes.json()
    
    knowledgeBases.value = kbData.knowledge_bases || []
    plugins.value = pluginData.plugins || []
    mcpTools.value = mcpData.tools || []
  } catch (error) {
    console.error('Failed to fetch resources:', error)
  }
}

const showCreateAgent = () => {
  isEditing.value = false
  Object.assign(agentForm, {
    id: null,
    name: '',
    description: '',
    mode: 'single',
    system_prompt: '',
    prompt_variables: [],
    llm_model: 'gpt-4',
    temperature: 0.7,
    knowledge_base_ids: [],
    tool_ids: []
  })
  agentDialogVisible.value = true
}

const editAgent = (agent: any) => {
  isEditing.value = true
  Object.assign(agentForm, {
    id: agent.id,
    name: agent.name,
    description: agent.description,
    mode: agent.mode,
    system_prompt: agent.system_prompt || '',
    prompt_variables: agent.prompt_variables || [],
    llm_model: agent.llm_model || 'gpt-4',
    temperature: agent.temperature || 0.7,
    knowledge_base_ids: agent.knowledge_base_ids || [],
    tool_ids: agent.tool_ids || []
  })
  agentDialogVisible.value = true
}

const viewAgent = (agent: any) => {
  router.push(`/agents/${agent.id}`)
}

const saveAgent = async () => {
  if (!agentFormRef.value) return
  
  const valid = await agentFormRef.value.validate().catch(() => false)
  if (!valid) return
  
  savingAgent.value = true
  try {
    const url = agentForm.id ? `/api/agents/${agentForm.id}` : '/api/agents'
    const method = agentForm.id ? 'PUT' : 'POST'
    
    const response = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(agentForm)
    })
    
    const result = await response.json()
    
    if (result.id) {
      ElMessage.success('保存成功')
      agentDialogVisible.value = false
      fetchAgents()
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '保存失败')
  } finally {
    savingAgent.value = false
  }
}

const deleteAgent = async (agent: any) => {
  await ElMessageBox.confirm(`确定要删除智能体 "${agent.name}" 吗？`, '确认删除', {
    type: 'warning'
  })
  
  try {
    await fetch(`/api/agents/${agent.id}`, { method: 'DELETE' })
    ElMessage.success('删除成功')
    fetchAgents()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

const showVersions = (agent: any) => {
  selectedAgent.value = agent
  versionDialogVisible.value = true
}

const handleRollback = async (version: any) => {
  try {
    await fetch(`/api/agents/${selectedAgent.value.id}/versions/${version.id}/rollback`, {
      method: 'POST'
    })
    ElMessage.success('回滚成功')
    versionDialogVisible.value = false
    fetchAgents()
  } catch (error) {
    ElMessage.error('回滚失败')
  }
}

// Multi-agent
const showCreateMultiAgent = () => {
  selectedOrchestration.value = {
    name: '',
    description: '',
    mode: 'supervisor',
    agents: [],
    config: {}
  }
  multiAgentDialogVisible.value = true
}

const editOrchestration = (orch: any) => {
  selectedOrchestration.value = { ...orch }
  multiAgentDialogVisible.value = true
}

const saveOrchestration = async () => {
  savingOrch.value = true
  try {
    const url = selectedOrchestration.value.id
      ? `/api/multi-agent/orchestrations/${selectedOrchestration.value.id}`
      : '/api/multi-agent/orchestrations'
    const method = selectedOrchestration.value.id ? 'PUT' : 'POST'
    
    const response = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(selectedOrchestration.value)
    })
    
    const result = await response.json()
    
    if (result.id) {
      ElMessage.success('保存成功')
      multiAgentDialogVisible.value = false
      fetchOrchestrations()
    }
  } catch (error) {
    ElMessage.error('保存失败')
  } finally {
    savingOrch.value = false
  }
}

const handleTemplateUsed = (template: any) => {
  ElMessage.success('模板应用成功')
  fetchAgents()
}

// Helpers
const getModeType = (mode: string) => {
  const types: Record<string, string> = {
    single: 'info',
    react: 'warning',
    workflow: 'primary'
  }
  return types[mode] || 'info'
}

const getModeLabel = (mode: string) => {
  const labels: Record<string, string> = {
    single: '单智能体',
    react: 'ReAct',
    workflow: '工作流'
  }
  return labels[mode] || mode
}

const formatDate = (dateStr: string) => {
  return new Date(dateStr).toLocaleString('zh-CN')
}

// Lifecycle
onMounted(() => {
  fetchAgents()
  fetchOrchestrations()
  fetchResources()
})
</script>

<style scoped lang="scss">
.agent-management-enhanced {
  padding: 20px;
  
  .tab-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
  }
  
  .agent-name-cell {
    display: flex;
    align-items: center;
    gap: 12px;
    
    .name-info {
      display: flex;
      flex-direction: column;
      
      .name {
        font-weight: 500;
      }
      
      .description {
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }
    }
  }
  
  .multi-agent-section {
    .section-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      
      h3 {
        margin: 0;
        font-size: 16px;
      }
    }
    
    .orchestrations-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
      gap: 20px;
      
      .orchestration-card {
        cursor: pointer;
        
        .orch-header {
          display: flex;
          gap: 8px;
          margin-bottom: 12px;
        }
        
        h4 {
          margin: 0 0 8px;
          font-size: 16px;
        }
        
        p {
          margin: 0 0 12px;
          font-size: 13px;
          color: var(--el-text-color-secondary);
        }
        
        .agent-avatars {
          display: flex;
          align-items: center;
          
          .el-avatar {
            margin-right: -8px;
            border: 2px solid white;
          }
          
          .more {
            margin-left: 16px;
            font-size: 12px;
            color: var(--el-text-color-secondary);
          }
        }
      }
    }
  }
}

.agent-dialog {
  :deep(.el-dialog__body) {
    max-height: 70vh;
    overflow-y: auto;
  }
}
</style>
