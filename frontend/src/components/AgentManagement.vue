<template>
  <div class="agent-management">
    <div class="agent-header">
      <h2>智能体管理</h2>
      <div class="header-actions">
        <el-button @click="importAgent">
          <el-icon><Upload /></el-icon>
          导入智能体
        </el-button>
        <el-button type="primary" @click="createAgent">
          <el-icon><Plus /></el-icon>
          创建智能体
        </el-button>
      </div>
    </div>
    
    <div class="agent-content">
      <!-- 智能体列表 -->
      <div class="agent-list-section">
        <div class="list-header">
          <div class="search-filters">
            <el-input
              v-model="searchQuery"
              placeholder="搜索智能体..."
              size="small"
              clearable
              style="width: 200px;"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
            
            <el-select v-model="filterCategory" placeholder="分类" size="small" style="width: 120px;">
              <el-option label="全部" value="" />
              <el-option label="客服" value="customer_service" />
              <el-option label="销售" value="sales" />
              <el-option label="技术" value="technical" />
              <el-option label="创意" value="creative" />
            </el-select>
            
            <el-select v-model="filterStatus" placeholder="状态" size="small" style="width: 100px;">
              <el-option label="全部" value="" />
              <el-option label="活跃" value="active" />
              <el-option label="停用" value="inactive" />
              <el-option label="训练中" value="training" />
            </el-select>
          </div>
          
          <div class="view-toggle">
            <el-radio-group v-model="viewMode" size="small">
              <el-radio-button label="grid">卡片</el-radio-button>
              <el-radio-button label="list">列表</el-radio-button>
            </el-radio-group>
          </div>
        </div>
        
        <!-- 卡片视图 -->
        <div v-if="viewMode === 'grid'" class="agent-grid">
          <div 
            v-for="agent in filteredAgents" 
            :key="agent.id"
            :class="['agent-card', { selected: selectedAgent?.id === agent.id }]"
            @click="selectAgent(agent)"
          >
            <div class="card-header">
              <div class="agent-avatar">
                <img v-if="agent.avatar" :src="agent.avatar" :alt="agent.name" />
                <el-icon v-else class="default-avatar"><Avatar /></el-icon>
              </div>
              <div class="agent-info">
                <h3 class="agent-name">{{ agent.name }}</h3>
                <span class="agent-category">{{ getCategoryText(agent.category) }}</span>
              </div>
              <div class="agent-status">
                <el-tag :type="getStatusType(agent.status)" size="small">
                  {{ getStatusText(agent.status) }}
                </el-tag>
              </div>
            </div>
            
            <div class="card-content">
              <p class="agent-description">{{ agent.description }}</p>
              <div class="agent-stats">
                <div class="stat-item">
                  <span class="stat-label">对话数</span>
                  <span class="stat-value">{{ agent.conversation_count }}</span>
                </div>
                <div class="stat-item">
                  <span class="stat-label">满意度</span>
                  <span class="stat-value">{{ agent.satisfaction_rate }}%</span>
                </div>
              </div>
            </div>
            
            <div class="card-actions">
              <el-button size="small" @click.stop="testAgent(agent)">
                <el-icon><ChatDotRound /></el-icon>
                测试
              </el-button>
              <el-button size="small" @click.stop="editAgent(agent)">
                <el-icon><Edit /></el-icon>
                编辑
              </el-button>
              <el-dropdown @command="handleAgentAction" trigger="click">
                <el-button size="small">
                  <el-icon><MoreFilled /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item :command="{ action: 'duplicate', agent }">
                      <el-icon><CopyDocument /></el-icon>
                      复制
                    </el-dropdown-item>
                    <el-dropdown-item :command="{ action: 'export', agent }">
                      <el-icon><Download /></el-icon>
                      导出
                    </el-dropdown-item>
                    <el-dropdown-item :command="{ action: 'delete', agent }" divided>
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>
        </div>
        
        <!-- 列表视图 -->
        <div v-else class="agent-table">
          <el-table :data="filteredAgents" @row-click="selectAgent">
            <el-table-column width="60">
              <template #default="{ row }">
                <div class="table-avatar">
                  <img v-if="row.avatar" :src="row.avatar" :alt="row.name" />
                  <el-icon v-else><Avatar /></el-icon>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="名称" width="150" />
            <el-table-column prop="category" label="分类" width="100">
              <template #default="{ row }">
                {{ getCategoryText(row.category) }}
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述" show-overflow-tooltip />
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="getStatusType(row.status)" size="small">
                  {{ getStatusText(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="conversation_count" label="对话数" width="80" />
            <el-table-column prop="satisfaction_rate" label="满意度" width="80">
              <template #default="{ row }">
                {{ row.satisfaction_rate }}%
              </template>
            </el-table-column>
            <el-table-column prop="updated_at" label="更新时间" width="120">
              <template #default="{ row }">
                {{ formatTime(row.updated_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150">
              <template #default="{ row }">
                <el-button size="small" @click.stop="testAgent(row)">
                  测试
                </el-button>
                <el-button size="small" @click.stop="editAgent(row)">
                  编辑
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
      
      <!-- 智能体详情/编辑面板 -->
      <div v-if="selectedAgent" class="agent-detail">
        <div class="detail-header">
          <h3>{{ isEditing ? '编辑智能体' : '智能体详情' }}</h3>
          <div class="detail-actions">
            <el-button v-if="!isEditing" @click="startEdit">
              <el-icon><Edit /></el-icon>
              编辑
            </el-button>
            <template v-else>
              <el-button @click="cancelEdit">取消</el-button>
              <el-button type="primary" @click="saveAgent">保存</el-button>
            </template>
          </div>
        </div>
        
        <div class="detail-content">
          <el-tabs v-model="activeTab">
            <!-- 基本信息 -->
            <el-tab-pane label="基本信息" name="basic">
              <el-form :model="editingAgent" label-width="80px">
                <el-form-item label="头像">
                  <div class="avatar-upload">
                    <div class="avatar-preview">
                      <img v-if="editingAgent.avatar" :src="editingAgent.avatar" alt="头像" />
                      <el-icon v-else class="default-avatar"><Avatar /></el-icon>
                    </div>
                    <el-button v-if="isEditing" size="small" @click="uploadAvatar">
                      上传头像
                    </el-button>
                  </div>
                </el-form-item>
                
                <el-form-item label="名称">
                  <el-input v-model="editingAgent.name" :disabled="!isEditing" />
                </el-form-item>
                
                <el-form-item label="分类">
                  <el-select v-model="editingAgent.category" :disabled="!isEditing">
                    <el-option label="客服" value="customer_service" />
                    <el-option label="销售" value="sales" />
                    <el-option label="技术" value="technical" />
                    <el-option label="创意" value="creative" />
                  </el-select>
                </el-form-item>
                
                <el-form-item label="状态">
                  <el-select v-model="editingAgent.status" :disabled="!isEditing">
                    <el-option label="活跃" value="active" />
                    <el-option label="停用" value="inactive" />
                    <el-option label="训练中" value="training" />
                  </el-select>
                </el-form-item>
                
                <el-form-item label="描述">
                  <el-input 
                    v-model="editingAgent.description" 
                    type="textarea" 
                    :rows="3" 
                    :disabled="!isEditing" 
                  />
                </el-form-item>
              </el-form>
            </el-tab-pane>
            
            <!-- 提示词配置 -->
            <el-tab-pane label="提示词" name="prompt">
              <div class="prompt-section">
                <el-form :model="editingAgent" label-width="80px">
                  <el-form-item label="系统提示">
                    <div class="prompt-input-wrapper">
                      <el-input 
                        v-model="editingAgent.system_prompt" 
                        type="textarea" 
                        :rows="6" 
                        :disabled="!isEditing"
                        placeholder="请输入系统提示词，定义智能体的角色和行为..."
                      />
                      <el-button 
                        v-if="isEditing" 
                        class="optimize-btn" 
                        size="small" 
                        type="success" 
                        link
                        :loading="optimizeLoading"
                        @click="optimizeInstruction"
                      >
                        <el-icon v-if="!optimizeLoading"><MagicStick /></el-icon>
                        AI 智能优化
                      </el-button>
                      <el-button 
                        v-if="isEditing" 
                        class="analyze-btn" 
                        size="small" 
                        type="info" 
                        link
                        :loading="analyzeLoading"
                        @click="analyzePrompt"
                      >
                        <el-icon v-if="!analyzeLoading"><Aim /></el-icon>
                        质量分析
                      </el-button>
                    </div>
                  </el-form-item>
                  
                  <el-form-item label="用户提示">
                    <el-input 
                      v-model="editingAgent.user_prompt" 
                      type="textarea" 
                      :rows="4" 
                      :disabled="!isEditing"
                      placeholder="请输入用户提示词模板..."
                    />
                  </el-form-item>
                  
                  <el-form-item label="温度">
                    <el-slider 
                      v-model="editingAgent.temperature" 
                      :min="0" 
                      :max="2" 
                      :step="0.1" 
                      :disabled="!isEditing"
                      show-input
                    />
                  </el-form-item>
                  
                  <el-form-item label="最大长度">
                    <el-input-number 
                      v-model="editingAgent.max_tokens" 
                      :min="1" 
                      :max="4096" 
                      :disabled="!isEditing"
                    />
                  </el-form-item>
                </el-form>
              </div>
            </el-tab-pane>
            
            <!-- 知识库 -->
            <el-tab-pane label="知识库" name="knowledge">
              <div class="knowledge-section">
                <div class="section-header">
                  <h4>关联知识库</h4>
                  <el-button v-if="isEditing" size="small" @click="addKnowledge">
                    <el-icon><Plus /></el-icon>
                    添加知识库
                  </el-button>
                </div>
                
                <div class="knowledge-list">
                  <div 
                    v-for="kb in (editingAgent?.knowledge_bases || [])" 
                    :key="kb.id"
                    class="knowledge-item"
                  >
                    <div class="knowledge-info">
                      <span class="knowledge-name">{{ kb.name }}</span>
                      <span class="knowledge-desc">{{ kb.description }}</span>
                    </div>
                    <div class="knowledge-actions">
                      <el-button v-if="isEditing" size="small" text type="danger" @click="removeKnowledge(kb.id)">
                        <el-icon><Delete /></el-icon>
                      </el-button>
                    </div>
                  </div>
                </div>

                <div class="rag-test-section" v-if="!isEditing && (editingAgent?.knowledge_bases?.length || 0) > 0">
                  <h4>检索测试 (RAG)</h4>
                  <div class="test-input">
                    <el-input 
                      v-model="ragQuery" 
                      placeholder="输入测试问题，查看知识库检索效果..." 
                      size="small"
                    >
                      <template #append>
                        <el-button @click="testRag" :loading="ragLoading">测试</el-button>
                      </template>
                    </el-input>
                  </div>
                  <div v-if="ragResults.length > 0" class="test-results">
                    <div v-for="(hit, i) in ragResults" :key="i" class="hit-item">
                      <div class="hit-meta">
                        <el-tag size="small">相关度: {{ (hit.score * 100).toFixed(1) }}%</el-tag>
                        <span class="hit-source">{{ hit.source }}</span>
                      </div>
                      <div class="hit-content">{{ hit.content }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </el-tab-pane>
            
            <!-- 交互设置 -->
            <el-tab-pane label="交互设置" name="interaction">
              <el-form :model="editingAgent" label-width="100px">
                <el-form-item label="开场设置">
                  <el-button 
                    v-if="isEditing" 
                    size="small" 
                    type="primary" 
                    plain
                    style="margin-bottom: 10px;"
                    @click="autoGenerateStarter"
                  >
                    <el-icon><MagicStick /></el-icon>
                    智能生成建议问
                  </el-button>
                  <el-input 
                    v-model="editingAgent.opening_remarks" 
                    type="textarea" 
                    :rows="2" 
                    :disabled="!isEditing"
                    placeholder="用户进入对话时的首条欢迎语"
                  />
                </el-form-item>
                <el-form-item label="推荐问题">
                  <div v-for="(q, i) in (editingAgent?.suggested_questions || [])" :key="i" class="suggest-row">
                    <el-input v-model="editingAgent.suggested_questions[i]" size="small" :disabled="!isEditing" style="margin-bottom: 5px;"/>
                    <el-button v-if="isEditing" icon="Delete" link type="danger" @click="editingAgent.suggested_questions.splice(i, 1)" />
                  </div>
                  <el-button v-if="isEditing" size="small" type="primary" link @click="(editingAgent.suggested_questions = editingAgent.suggested_questions || []).push('')">
                    <el-icon><Plus /></el-icon>添加推荐问
                  </el-button>
                </el-form-item>
              </el-form>
            </el-tab-pane>

            <!-- 版本历史 -->
            <el-tab-pane label="版本历史" name="versions">
              <div class="version-actions" style="margin-bottom: 15px;">
                <el-button size="small" :disabled="agentVersions.length < 2" @click="compareVisible = true">
                  <el-icon><Connection /></el-icon>
                  版本比对
                </el-button>
              </div>
              <el-table :data="agentVersions" size="small" style="width: 100%">
                <el-table-column prop="version" label="版本" width="70" />
                <el-table-column prop="remark" label="说明" />
                <el-table-column prop="created_at" label="创建时间">
                   <template #default="{ row }">
                      {{ formatTime(row.created_at) }}
                   </template>
                </el-table-column>
                <el-table-column label="操作" width="120">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="rollbackVersion(row)">回滚</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            
            <!-- 统计数据 -->
            <el-tab-pane label="统计" name="stats">
              <div class="stats-section">
                <!-- ... stat cards ... -->
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </div>
    </div>

    <!-- 调试对话框 -->
    <el-dialog v-model="debugVisible" title="智能体调试" width="700px">
      <div class="debug-container">
        <div class="debug-chat">
          <div class="debug-input">
            <el-input 
              v-model="debugQuery" 
              type="textarea" 
              :rows="3" 
              placeholder="发送消息进行测试..." 
            />
            <el-button type="primary" @click="runDebug" :loading="debugLoading" style="margin-top: 10px;">
              发送进行调试
            </el-button>
          </div>
          
          <div class="debug-trace-list" v-if="debugTrace.length > 0">
            <h4>执行追踪 (LangGraph Trace)</h4>
            <el-timeline>
              <el-timeline-item
                v-for="(step, index) in debugTrace"
                :key="index"
                :timestamp="step.timestamp"
                :type="step.type === 'error' ? 'danger' : 'primary'"
              >
                <div class="trace-step">
                  <div class="step-name">节点: {{ step.node }}</div>
                  <div class="step-content">{{ step.content }}</div>
                </div>
              </el-timeline-item>
            </el-timeline>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 版本比对对话框 -->
    <el-dialog v-model="compareVisible" title="版本差异比对" width="800px">
      <div class="compare-selectors" style="margin-bottom: 20px;">
        <el-select v-model="compareVersionA" placeholder="选择版本 A" style="width: 180px; margin-right: 10px;">
          <el-option v-for="v in agentVersions" :key="v.version" :label="'V'+v.version" :value="v.version" />
        </el-select>
        <span style="font-size: 18px;">VS</span>
        <el-select v-model="compareVersionB" placeholder="选择版本 B" style="width: 180px; margin-left: 10px;">
          <el-option v-for="v in agentVersions" :key="v.version" :label="'V'+v.version" :value="v.version" />
        </el-select>
        <el-button type="primary" @click="compareVersions" style="margin-left: 20px;">开始比对</el-button>
      </div>
      
      <div v-if="diffResult" class="diff-viewer">
        <div v-for="(change, field) in diffResult" :key="field" class="diff-field">
          <div class="field-label">字段: {{ field }}</div>
          <div class="diff-values">
            <div class="old-val">旧值: {{ change.old }}</div>
            <div class="new-val">新值: {{ change.new }}</div>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 知识库选择对话框 -->
    <el-dialog v-model="knowledgeDialogVisible" title="选择知识库" width="520px">
      <el-form label-width="80px">
        <el-form-item label="知识库">
          <el-select
            v-model="knowledgeSelection"
            multiple
            filterable
            clearable
            placeholder="请选择要关联的知识库"
            style="width: 100%"
            :loading="knowledgeLoading"
          >
            <el-option
              v-for="kb in knowledgeBases"
              :key="kb.id"
              :label="kb.name"
              :value="kb.id"
            >
              <div class="kb-option">
                <span class="kb-name">{{ kb.name }}</span>
                <span class="kb-desc">{{ kb.description || '无描述' }}</span>
              </div>
            </el-option>
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="knowledgeDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmKnowledgeSelection">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as EnhancedAgentApi from '@/api/enhanced_agent'
import { knowledgeApi } from '@/api/knowledge'
import {
  Plus,
  Search,
  Upload,
  Avatar,
  ChatDotRound,
  Edit,
  MoreFilled,
  CopyDocument,
  Download,
  Delete,
  Star,
  Timer,
  User,
  MagicStick,
  Cpu,
  Connection,
  Clock,
  Setting,
  Aim
} from '@element-plus/icons-vue'

// 类型定义
interface KnowledgeBase {
  id: number
  name: string
  description: string
}

interface Agent {
  id: any
  name: string
  description: string
  category: string
  status: string
  avatar?: string
  system_prompt: string
  user_prompt: string
  temperature: number
  max_tokens: number
  knowledge_bases: KnowledgeBase[]
  conversation_count: number
  satisfaction_rate: number
  avg_response_time: number
  active_users: number
  created_at: string
  updated_at: string
  model_name?: string
  model_config_id?: number
  opening_remarks?: string
  suggested_questions?: any[]
  chunk_strategy?: string
}

// 响应式数据
const searchQuery = ref('')
const filterCategory = ref('')
const filterStatus = ref('')
const viewMode = ref<'grid' | 'list'>('grid')
const activeTab = ref('basic')
const selectedAgent = ref<Agent | null>(null)
const editingAgent = ref<Agent | null>(null)
const isEditing = ref(false)
const ragQuery = ref('')
const ragResults = ref([])
const ragLoading = ref(false)
const optimizeLoading = ref(false)
const analyzeLoading = ref(false)
const ragStrategy = ref('recursive')

// 知识库选择
const knowledgeBases = ref<KnowledgeBase[]>([])
const knowledgeDialogVisible = ref(false)
const knowledgeLoading = ref(false)
const knowledgeSelection = ref<number[]>([])

// 调试相关
const debugVisible = ref(false)
const debugQuery = ref('')
const debugLoading = ref(false)
const debugTrace = ref<any[]>([])

// 模型配置
const modelProviders = ref([])
const availableModels = ref([])
const parameterPresets = ref([])

// 版本管理
const agentVersions = ref([])
const compareVisible = ref(false)
const compareVersionA = ref(null)
const compareVersionB = ref(null)
const diffResult = ref(null)

// 仪表盘统计
const dashboardStats = ref({
  total_agents: 0,
  active_sessions: 0,
  total_conversations: 0,
  avg_satisfaction: 0
})

const agents = ref<Agent[]>([])

// 生命周期
onMounted(() => {
  fetchAgents()
  fetchStats()
  fetchModelInfo()
})

const loadKnowledgeBases = async () => {
  try {
    knowledgeLoading.value = true
    const res = await knowledgeApi.getKnowledgeBases()
    knowledgeBases.value = res.data || []
  } catch (e) {
    console.error('Load knowledge bases failed:', e)
    ElMessage.error('加载知识库列表失败')
  } finally {
    knowledgeLoading.value = false
  }
}

const fetchAgents = async () => {
  try {
    const res = await EnhancedAgentApi.listAgents({
      search: searchQuery.value,
      status: filterStatus.value,
      sort_by: 'updated_at'
    })
    const data = res.data
    agents.value = (data.items || data) as Agent[]
  } catch (e) {
    ElMessage.error('获取智能体列表失败')
  }
}

const fetchStats = async () => {
  try {
    const res = await EnhancedAgentApi.getDashboardStats()
    dashboardStats.value = res.data
  } catch (e) { /* silent */ }
}

const fetchModelInfo = async () => {
  try {
    const providerRes = await EnhancedAgentApi.getModelProviders()
    modelProviders.value = providerRes.data
    
    const presetRes = await EnhancedAgentApi.getParameterPresets()
    parameterPresets.value = presetRes.data
    
    const modelRes = await EnhancedAgentApi.getAvailableModels()
    availableModels.value = modelRes.data
  } catch (e) { /* silent */ }
}

const fetchVersions = async (agentId: number) => {
  try {
    const res = await EnhancedAgentApi.listAgentVersions(agentId)
    agentVersions.value = res.data
  } catch (e) {
    ElMessage.error('获取版本列表失败')
  }
}

const testRag = async () => {
    if (!ragQuery.value || !selectedAgent.value) return
    ragLoading.value = true
    try {
        const res = await EnhancedAgentApi.ragHitTest(parseInt(selectedAgent.value.id), {
          query: ragQuery.value,
          top_k: 5
        })
        ragResults.value = res.data.hits || []
    } catch (e) {
        ElMessage.error('检索测试失败')
    } finally {
        ragLoading.value = false
    }
}

const optimizeInstruction = async () => {
    if (!editingAgent.value || !selectedAgent.value) return
    optimizeLoading.value = true
    try {
        const res = await EnhancedAgentApi.optimizeInstruction(parseInt(selectedAgent.value.id), {
          instruction: editingAgent.value.system_prompt,
          tone: 'professional'
        })
        if (res.data && (res.data.optimized_instruction || res.data.optimized_prompt)) {
            editingAgent.value.system_prompt = res.data.optimized_instruction || res.data.optimized_prompt
            ElMessage.success('优化成功')
        } else {
            console.warn('Optimization returned no content:', res.data)
            ElMessage.warning('优化未产生显著变化')
        }
    } catch (e) {
        console.error('Optimization error:', e)
        ElMessage.error('优化失败')
    } finally {
        optimizeLoading.value = false
    }
}

const analyzePrompt = async () => {
  if (!editingAgent.value || !selectedAgent.value) return
  analyzeLoading.value = true
  try {
    const res = await EnhancedAgentApi.analyzeInstruction(parseInt(selectedAgent.value.id), editingAgent.value.system_prompt)
    const data = res.data
    ElMessageBox.alert(
      `
      <div><b>评分：</b>${data.overall_score}/10</div>
      <div><b>建议：</b></div>
      <ul>${data.recommendations?.map((r: string) => `<li>${r}</li>`).join('') || '暂无建议'}</ul>
      `,
      '指令质量分析',
      { dangerouslyUseHTMLString: true }
    )
  } catch (e) {
    ElMessage.error('分析失败')
  } finally {
    analyzeLoading.value = false
  }
}

const autoGenerateStarter = async () => {
  if (!selectedAgent.value) return
  try {
    const agentId = parseInt(selectedAgent.value.id) || 0
    const requestData = agentId === 0 ? {
      system_prompt: editingAgent.value?.system_prompt || '默认智能体',
      description: editingAgent.value?.description
    } : undefined
    
    const res = await EnhancedAgentApi.generateConversationStarter(agentId, requestData)
    const data = res.data
    if (editingAgent.value) {
      editingAgent.value.opening_remarks = data.opening_message
      editingAgent.value.suggested_questions = data.suggested_questions
    }
    ElMessage.success('自动生成完成')
  } catch (e) {
    ElMessage.error('生成失败')
  }
}

const testAgent = (agent: Agent) => {
  selectedAgent.value = agent
  debugVisible.value = true
  debugQuery.value = ''
  debugTrace.value = []
}

const runDebug = async () => {
  if (!debugQuery.value || !selectedAgent.value) return
  debugLoading.value = true
  try {
    const res = await EnhancedAgentApi.debugAgent(parseInt(selectedAgent.value.id), {
      query: debugQuery.value,
      debug_level: 'normal'
    })
    debugTrace.value = res.data.trace || []
    ElMessage.success('执行完成')
  } catch (e) {
    ElMessage.error('调试请求失败')
  } finally {
    debugLoading.value = false
  }
}

const rollbackVersion = (version: any) => {
    ElMessageBox.confirm(`确定要回滚到版本 ${version.version} 吗？`, '警告', {
        type: 'warning'
    }).then(async () => {
        try {
          await EnhancedAgentApi.rollbackAgentVersion(parseInt(selectedAgent.value!.id), {
            target_version: version.version
          })
          ElMessage.success('回滚成功')
          fetchVersions(parseInt(selectedAgent.value!.id))
        } catch (e) {
          ElMessage.error('回滚失败')
        }
    })
}

const compareVersions = async () => {
  if (!compareVersionA.value || !compareVersionB.value || !selectedAgent.value) return
  try {
    const res = await EnhancedAgentApi.compareAgentVersions(
      parseInt(selectedAgent.value.id),
      compareVersionA.value,
      compareVersionB.value
    )
    diffResult.value = res.data
  } catch (e) {
    ElMessage.error('比较版本失败')
  }
}

// 模拟数据接口替代
const filteredAgents = computed(() => {
  let filtered = agents.value
  if (searchQuery.value) {
    filtered = filtered.filter(a => a.name.includes(searchQuery.value))
  }
  return filtered
})

const selectAgent = (agent: Agent) => {
  selectedAgent.value = agent
  editingAgent.value = { ...agent }
  isEditing.value = false
  activeTab.value = 'basic'
  if (agent.id) {
    fetchVersions(parseInt(agent.id))
  }
}

const importAgent = () => {
  ElMessage.info('导入智能体功能开发中...')
}

const createAgent = () => {
  const newAgent: Agent = {
    id: 0,
    name: '新智能体',
    description: '',
    category: 'customer_service',
    status: 'inactive',
    avatar: '',
    system_prompt: '',
    user_prompt: '',
    temperature: 0.7,
    max_tokens: 1000,
    knowledge_bases: [],
    conversation_count: 0,
    satisfaction_rate: 0,
    avg_response_time: 0,
    active_users: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString()
  }
  agents.value.unshift(newAgent)
  selectAgent(newAgent)
  isEditing.value = true
}

const startEdit = () => { isEditing.value = true }

const cancelEdit = () => {
  if (selectedAgent.value) { editingAgent.value = { ...selectedAgent.value } }
  isEditing.value = false
}

const saveAgent = async () => {
  if (!editingAgent.value) return
  try {
    const agentData = { ...editingAgent.value }
    agentData.knowledge_base_ids = (editingAgent.value.knowledge_bases || []).map(kb => kb.id)
    const agentId = parseInt(agentData.id) || 0
    
    if (agentId === 0) {
      // 创建新智能体
      await EnhancedAgentApi.createAgent(agentData)
      ElMessage.success('智能体创建成功')
    } else {
      // 更新现有智能体
      await EnhancedAgentApi.updateAgent(agentId, agentData)
      ElMessage.success('智能体更新成功')
    }
    
    isEditing.value = false
    fetchAgents()
  } catch (e) {
    console.error('Save agent error:', e)
    ElMessage.error('保存失败')
  }
}

const editAgent = (agent: Agent) => {
  selectAgent(agent)
  startEdit()
}

const handleAgentAction = ({ action, agent }: any) => {
  if (action === 'duplicate') duplicateAgent(agent)
  else if (action === 'delete') deleteAgent(agent)
}

const duplicateAgent = async (agent: Agent) => {
  try {
    await EnhancedAgentApi.duplicateAgent(parseInt(agent.id))
    ElMessage.success('复制成功')
    fetchAgents()
  } catch (e) { ElMessage.error('复制失败') }
}

const deleteAgent = async (agent: Agent) => {
  try {
    await ElMessageBox.confirm(`确定要删除智能体 "${agent.name}" 吗？`, '警告', { type: 'warning' })
    await EnhancedAgentApi.batchDeleteAgents([parseInt(agent.id)])
    ElMessage.success('删除成功')
    fetchAgents()
  } catch (e) {}
}

const uploadAvatar = () => { ElMessage.info('功能开发中...') }
const addKnowledge = async () => {
  if (!editingAgent.value) return
  if (knowledgeBases.value.length === 0) {
    await loadKnowledgeBases()
  }
  knowledgeSelection.value = (editingAgent.value.knowledge_bases || []).map(kb => kb.id)
  knowledgeDialogVisible.value = true
}

const confirmKnowledgeSelection = () => {
  if (!editingAgent.value) return
  const selected = knowledgeBases.value.filter(kb => knowledgeSelection.value.includes(kb.id))
  editingAgent.value.knowledge_bases = selected
  knowledgeDialogVisible.value = false
}

const removeKnowledge = (kbId: string) => {
  if (editingAgent.value) {
    editingAgent.value.knowledge_bases = editingAgent.value.knowledge_bases.filter(kb => kb.id !== kbId)
  }
}

const getCategoryText = (cat: string) => cat
const getStatusText = (status: string) => status

const getStatusType = (status: string) => {
  const typeMap = {
    active: 'success',
    inactive: 'info',
    training: 'warning'
  }
  return typeMap[status] || 'info'
}

const formatTime = (time: string) => new Date(time).toLocaleDateString('zh-CN')

// 监听选中智能体变化
watch(selectedAgent, (newAgent) => {
  if (newAgent) {
    editingAgent.value = { ...newAgent }
  }
})
</script>

<style scoped>
.agent-management {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  /* 明亮淡蓝背景，统一聊天页风格 */
  background:
    radial-gradient(circle at 10% 0%, rgba(173, 216, 255, 0.35) 0, transparent 55%),
    radial-gradient(circle at 90% 100%, rgba(144, 205, 244, 0.3) 0, transparent 55%),
    linear-gradient(135deg, #edf5ff 0%, #f7fbff 45%, #e7f0ff 100%);
}

.agent-header {
  padding: 20px;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ffffff;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
}

.agent-header h2 {
  margin: 0;
  color: #1a202c;
  font-weight: 700;
  font-size: 24px;
  letter-spacing: 0.01em;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.agent-content {
  flex: 1;
  display: flex;
  overflow: hidden;
  background: transparent;
}

.kb-option {
  display: flex;
  flex-direction: column;
}

.kb-option .kb-name {
  font-weight: 600;
  color: #1f2937;
}

.kb-option .kb-desc {
  font-size: 12px;
  color: #6b7280;
  margin-top: 2px;
}

/* 智能体列表区域 */
.agent-list-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: transparent;
}

.list-header {
  padding: 16px 20px;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ffffff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.search-filters {
  display: flex;
  gap: 12px;
  align-items: center;
}

.view-toggle {
  display: flex;
  align-items: center;
}

/* 卡片视图 */
.agent-grid {
  flex: 1;
  padding: 20px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
  overflow-y: auto;
}

/* 列表视图整体背景，浅色主题 */
.agent-table {
  flex: 1;
  padding: 20px;
  background: transparent;
}

.agent-table :deep(.el-table) {
  background-color: #ffffff !important;
  border: 1px solid #e2e8f0 !important;
  --el-table-header-bg-color: #f8fafc !important;
  --el-table-row-hover-bg-color: #f8fafc !important;
  --el-table-border-color: #e2e8f0 !important;
}

.agent-table :deep(.el-table th) {
  background-color: #f8fafc !important;
  color: #1a202c !important;
  font-weight: 700 !important;
}

.agent-table :deep(.el-table td) {
  background-color: #ffffff !important;
  color: #2d3748 !important;
}

.agent-table :deep(.el-table__body tr:nth-child(even) td) {
  background-color: #ffffff !important;
}

.agent-table :deep(.el-table__body tr:nth-child(odd) td) {
  background-color: #f8fafc !important;
}

.agent-card {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #ffffff;
  transition: all 0.3s ease;
  cursor: pointer;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.agent-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
  transform: translateY(-2px);
  border-color: #3498db;
}

.agent-card.selected {
  border-color: #3498db;
  box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.2);
  background: #f8fafc;
}

.card-header {
  padding: 16px;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  gap: 12px;
  background: #ffffff;
}

.agent-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  background: #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #e2e8f0;
}

.agent-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.default-avatar {
  font-size: 20px;
  color: #718096;
}

.agent-info {
  flex: 1;
}

.agent-name {
  margin: 0 0 4px 0;
  font-size: 16px;
  font-weight: 700;
  color: #1a202c;
}

.agent-category {
  font-size: 12px;
  color: #718096;
}

.card-content {
  padding: 16px;
  background: #ffffff;
}

.agent-description {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #4a5568;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.agent-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.stat-item {
  text-align: center;
}

.stat-label {
  display: block;
  font-size: 11px;
  color: #718096;
  margin-bottom: 2px;
  font-weight: 500;
}

.stat-value {
  display: block;
  font-size: 14px;
  font-weight: 700;
  color: #2d3748;
}

.card-actions {
  padding: 12px 16px;
  border-top: 1px solid #e2e8f0;
  display: flex;
  gap: 8px;
  background: #f8fafc;
}

/* 列表视图 */
.agent-table {
  flex: 1;
  padding: 20px;
  overflow-y: auto;
}

.table-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  overflow: hidden;
  background: #f0f0f0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.table-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

/* 智能体详情面板 */
.agent-detail {
  width: 400px;
  border-left: 1px solid #e2e8f0;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.04);
}

.detail-header {
  padding: 20px;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ffffff;
}

.detail-header h3 {
  margin: 0;
  font-size: 18px;
  color: #1a202c;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.detail-actions {
  display: flex;
  gap: 8px;
}

.detail-content {
  flex: 1;
  overflow: hidden;
  color: #2d3748;
  background: #ffffff;
}

/* 右侧详情 Tabs（基本信息 / 提示词 / 知识库 / 统计）浅色主题 */
.agent-detail :deep(.el-tabs__header) {
  background: #ffffff;
  border-bottom: 1px solid #e2e8f0;
}

.agent-detail :deep(.el-tabs__item) {
  color: #718096;
  font-weight: 500;
}

.agent-detail :deep(.el-tabs__item.is-active) {
  color: #3498db;
  font-weight: 600;
}

.agent-detail :deep(.el-tabs__active-bar) {
  background: linear-gradient(90deg, #3498db, #3498db);
}

.avatar-upload {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar-preview {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  overflow: hidden;
  background: #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #e2e8f0;
}

.avatar-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.prompt-section {
  padding: 20px;
}

.knowledge-section {
  padding: 20px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-header h4 {
  margin: 0;
  font-size: 16px;
  color: #1a202c;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.knowledge-item {
  padding: 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #ffffff;
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.knowledge-item:hover {
  border-color: #cbd5e0;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}

.knowledge-info {
  flex: 1;
}

.knowledge-name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: #2d3748;
  margin-bottom: 4px;
}

.knowledge-desc {
  display: block;
  font-size: 12px;
  color: #718096;
}

.stats-section {
  padding: 20px;
}

.stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.stat-card {
  padding: 16px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #ffffff;
  display: flex;
  align-items: center;
  gap: 12px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.stat-icon {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: #e2f2fc;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  color: #3498db;
}

.stat-content {
  flex: 1;
}

.stat-number {
  font-size: 20px;
  font-weight: 700;
  color: #2d3748;
  margin-bottom: 4px;
}

.stat-label {
  font-size: 12px;
  color: #718096;
  font-weight: 500;
}

/* Element Plus 浅色主题适配 */
:deep(.el-button) {
  background: #ffffff;
  border-color: #e2e8f0;
  color: #2d3748;
}

:deep(.el-button:hover) {
  background: #f8fafc;
  border-color: #cbd5e0;
  color: #1a202c;
}

:deep(.el-button--primary) {
  background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
  border-color: #3498db;
  color: #ffffff;
}

:deep(.el-button--primary:hover) {
  background: linear-gradient(135deg, #2980b9 0%, #1f6391 100%);
  border-color: #2980b9;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(52, 152, 219, 0.3);
}

:deep(.el-input__wrapper) {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
  border-radius: 8px;
}

:deep(.el-input__wrapper:hover) {
  border-color: #cbd5e0;
}

:deep(.el-input__wrapper.is-focus) {
  border-color: #3498db;
  box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.1);
}

:deep(.el-input__inner) {
  color: #2d3748;
  background: transparent;
  font-size: 14px;
}

:deep(.el-input__inner::placeholder) {
  color: #718096;
  opacity: 1;
}

:deep(.el-input__prefix) {
  color: #718096;
}

:deep(.el-input__wrapper.is-focus .el-input__prefix) {
  color: #3498db;
}

:deep(.el-select .el-input__wrapper) {
  background: #ffffff;
  border-color: #e2e8f0;
}

:deep(.el-select-dropdown) {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

:deep(.el-select-dropdown__item) {
  color: #2d3748;
}

:deep(.el-select-dropdown__item:hover) {
  background: #f8fafc;
  color: #1a202c;
}

:deep(.el-select-dropdown__item.selected) {
  background: #e2f2fc;
  color: #3498db;
  font-weight: 600;
}

:deep(.el-textarea__inner) {
  background: #ffffff;
  border-color: #e2e8f0;
  color: #2d3748;
  border-radius: 8px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

:deep(.el-textarea__inner:hover) {
  border-color: #cbd5e0;
}

:deep(.el-textarea__inner:focus) {
  border-color: #3498db;
  box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.1);
}

:deep(.el-textarea__inner::placeholder) {
  color: #718096;
  opacity: 1;
}

:deep(.el-form-item__label) {
  color: #1a202c;
  font-weight: 600;
}

:deep(.el-form-item__content) {
  color: #2d3748;
}

:deep(.el-table) {
  background: #ffffff;
  color: #2d3748;
  border: 1px solid #e2e8f0;
}

:deep(.el-table th) {
  background: #f8fafc;
  color: #1a202c;
  border-bottom: 1px solid #e2e8f0;
  font-weight: 700;
}

:deep(.el-table td) {
  border-bottom: 1px solid #e2e8f0;
  color: #2d3748;
}

:deep(.el-table tr:hover > td) {
  background: #f8fafc;
}

/* 标签样式 */
:deep(.el-tag) {
  border-radius: 4px;
  font-weight: 500;
}

:deep(.el-tag--success) {
  background-color: #d1fae5 !important;
  border-color: #10b981 !important;
  color: #065f46 !important;
}

:deep(.el-tag--warning) {
  background-color: #fef3c7 !important;
  border-color: #f59e0b !important;
  color: #92400e !important;
}

:deep(.el-tag--danger) {
  background-color: #fee2e2 !important;
  border-color: #ef4444 !important;
  color: #991b1b !important;
}

:deep(.el-tag--info) {
  background-color: #f1f5f9 !important;
  border-color: #cbd5e0 !important;
  color: #4a5568 !important;
}

/* 单选按钮组样式 */
:deep(.el-radio-button__inner) {
  background: #ffffff;
  border-color: #e2e8f0;
  color: #2d3748;
}

:deep(.el-radio-button__inner:hover) {
  color: #3498db;
}

:deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background: #3498db;
  border-color: #3498db;
  color: #ffffff;
  box-shadow: 0 2px 4px rgba(52, 152, 219, 0.2);
}

:deep(.el-pagination) {
  color: #2d3748;
}

:deep(.el-pagination .el-pager li) {
  background: #ffffff;
  color: #2d3748;
  border: 1px solid #e2e8f0;
}

:deep(.el-pagination .el-pager li:hover) {
  background: #f8fafc;
  color: #3498db;
}

:deep(.el-pagination .el-pager li.active) {
  background: #3498db;
  color: #ffffff;
  border-color: #3498db;
}

:deep(.el-pagination button) {
  background: #ffffff;
  color: #2d3748;
  border: 1px solid #e2e8f0;
}

:deep(.el-pagination button:hover) {
  background: #8b5cf6;
  color: #ffffff;
}
</style>