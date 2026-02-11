<template>
  <div class="multi-agent-config">
    <!-- 配置头部 -->
    <div class="config-header">
      <h3>多智能体编排</h3>
      <el-switch
        v-model="isEnabled"
        active-text="启用"
        inactive-text="禁用"
        @change="onEnableChange"
      />
    </div>

    <template v-if="isEnabled">
      <!-- 编排模式选择 -->
      <div class="mode-selection">
        <h4>编排模式</h4>
        <div class="mode-cards">
          <div
            v-for="mode in orchestrationModes"
            :key="mode.value"
            :class="['mode-card', { selected: selectedMode === mode.value }]"
            @click="selectMode(mode.value)"
          >
            <div class="mode-icon">
              <el-icon :size="28"><component :is="mode.icon" /></el-icon>
            </div>
            <div class="mode-info">
              <h5>{{ mode.label }}</h5>
              <p>{{ mode.description }}</p>
            </div>
            <el-icon v-if="selectedMode === mode.value" class="check-icon"><Check /></el-icon>
          </div>
        </div>
      </div>

      <!-- 智能体列表 -->
      <div class="agents-section">
        <div class="section-header">
          <h4>参与智能体</h4>
          <el-button type="primary" size="small" @click="addAgent">
            <el-icon><Plus /></el-icon>
            添加智能体
          </el-button>
        </div>
        
        <draggable
          v-model="agents"
          class="agents-list"
          item-key="id"
          handle=".drag-handle"
          animation="200"
        >
          <template #item="{ element: agent, index }">
            <div class="agent-item">
              <el-icon class="drag-handle"><Rank /></el-icon>
              
              <div class="agent-avatar">
                <img v-if="agent.avatar" :src="agent.avatar" :alt="agent.name" />
                <el-icon v-else><Avatar /></el-icon>
              </div>
              
              <div class="agent-info">
                <el-select
                  v-model="agent.id"
                  placeholder="选择智能体"
                  style="width: 200px;"
                  @change="onAgentChange(index)"
                >
                  <el-option
                    v-for="a in availableAgents"
                    :key="a.id"
                    :label="a.name"
                    :value="a.id"
                  />
                </el-select>
                
                <el-select
                  v-if="selectedMode === 'supervisor'"
                  v-model="agent.role"
                  placeholder="角色"
                  style="width: 120px; margin-left: 8px;"
                >
                  <el-option label="Supervisor" value="supervisor" />
                  <el-option label="Worker" value="worker" />
                </el-select>
              </div>
              
              <div class="agent-config">
                <el-popover trigger="click" width="300">
                  <template #reference>
                    <el-button size="small" circle>
                      <el-icon><Setting /></el-icon>
                    </el-button>
                  </template>
                  <div class="agent-config-form">
                    <el-form label-position="top" size="small">
                      <el-form-item label="最大迭代次数">
                        <el-input-number v-model="agent.max_iterations" :min="1" :max="100" />
                      </el-form-item>
                      <el-form-item label="超时时间(秒)">
                        <el-input-number v-model="agent.timeout" :min="5" :max="300" />
                      </el-form-item>
                      <el-form-item v-if="selectedMode === 'swarm'" label="移交条件">
                        <el-input
                          v-model="agent.handoff_condition"
                          type="textarea"
                          rows="2"
                          placeholder="定义移交到此智能体的条件..."
                        />
                      </el-form-item>
                    </el-form>
                  </div>
                </el-popover>
                
                <el-button size="small" type="danger" circle @click="removeAgent(index)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
            </div>
          </template>
        </draggable>
        
        <el-empty v-if="agents.length === 0" description="请添加参与的智能体" />
      </div>

      <!-- Supervisor 模式专属配置 -->
      <template v-if="selectedMode === 'supervisor'">
        <div class="supervisor-config">
          <h4>Supervisor 配置</h4>
          <el-form label-position="top" size="small">
            <el-form-item label="任务分配策略">
              <el-select v-model="supervisorConfig.allocation_strategy" style="width: 100%;">
                <el-option label="轮询分配" value="round_robin" />
                <el-option label="负载均衡" value="load_balance" />
                <el-option label="智能匹配" value="smart_match" />
                <el-option label="优先级分配" value="priority" />
              </el-select>
            </el-form-item>
            <el-form-item label="结果聚合方式">
              <el-select v-model="supervisorConfig.aggregation" style="width: 100%;">
                <el-option label="合并所有结果" value="merge" />
                <el-option label="选择最佳结果" value="best" />
                <el-option label="投票决定" value="vote" />
                <el-option label="自定义聚合" value="custom" />
              </el-select>
            </el-form-item>
            <el-form-item label="最大并行执行数">
              <el-input-number v-model="supervisorConfig.max_parallel" :min="1" :max="10" />
            </el-form-item>
          </el-form>
        </div>
      </template>

      <!-- Swarm 模式专属配置 -->
      <template v-if="selectedMode === 'swarm'">
        <div class="swarm-config">
          <h4>Swarm 配置</h4>
          <el-form label-position="top" size="small">
            <el-form-item label="初始智能体">
              <el-select v-model="swarmConfig.initial_agent" style="width: 100%;">
                <el-option
                  v-for="a in agents"
                  :key="a.id"
                  :label="getAgentName(a.id)"
                  :value="a.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="移交策略">
              <el-select v-model="swarmConfig.handoff_strategy" style="width: 100%;">
                <el-option label="基于意图" value="intent" />
                <el-option label="基于规则" value="rule" />
                <el-option label="自动学习" value="auto" />
              </el-select>
            </el-form-item>
            <el-form-item label="上下文传递">
              <el-checkbox v-model="swarmConfig.pass_context">传递完整对话上下文</el-checkbox>
            </el-form-item>
            <el-form-item label="最大移交次数">
              <el-input-number v-model="swarmConfig.max_handoffs" :min="1" :max="20" />
            </el-form-item>
          </el-form>
        </div>
      </template>

      <!-- 高级设置 -->
      <el-collapse>
        <el-collapse-item title="高级设置">
          <el-form label-position="top" size="small">
            <el-form-item label="失败处理策略">
              <el-select v-model="advancedConfig.failure_strategy" style="width: 100%;">
                <el-option label="停止执行" value="stop" />
                <el-option label="跳过失败" value="skip" />
                <el-option label="重试" value="retry" />
                <el-option label="回退到默认" value="fallback" />
              </el-select>
            </el-form-item>
            <el-form-item label="重试次数" v-if="advancedConfig.failure_strategy === 'retry'">
              <el-input-number v-model="advancedConfig.retry_count" :min="1" :max="5" />
            </el-form-item>
            <el-form-item label="启用记忆共享">
              <el-switch v-model="advancedConfig.shared_memory" />
            </el-form-item>
            <el-form-item label="启用执行追踪">
              <el-switch v-model="advancedConfig.enable_tracing" />
            </el-form-item>
          </el-form>
        </el-collapse-item>
      </el-collapse>

      <!-- 可视化预览 -->
      <div class="visualization-preview">
        <h4>编排预览</h4>
        <div class="preview-diagram">
          <!-- Supervisor 模式图 -->
          <template v-if="selectedMode === 'supervisor'">
            <div class="diagram-supervisor">
              <div class="supervisor-node">
                <el-icon><UserFilled /></el-icon>
                <span>Supervisor</span>
              </div>
              <div class="worker-nodes">
                <div 
                  v-for="agent in agents.filter(a => a.role !== 'supervisor')" 
                  :key="agent.id"
                  class="worker-node"
                >
                  <el-icon><Avatar /></el-icon>
                  <span>{{ getAgentName(agent.id) }}</span>
                </div>
              </div>
            </div>
          </template>
          
          <!-- Swarm 模式图 -->
          <template v-if="selectedMode === 'swarm'">
            <div class="diagram-swarm">
              <div 
                v-for="(agent, index) in agents" 
                :key="agent.id"
                class="swarm-node"
                :class="{ initial: agent.id === swarmConfig.initial_agent }"
              >
                <el-icon><Avatar /></el-icon>
                <span>{{ getAgentName(agent.id) }}</span>
                <div class="handoff-arrow" v-if="index < agents.length - 1">→</div>
              </div>
            </div>
          </template>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from 'vue'
import draggable from 'vuedraggable'
import { 
  Check, Plus, Delete, Setting, Rank, Avatar, UserFilled,
  Connection, Share, Switch
} from '@element-plus/icons-vue'

interface AgentConfig {
  id: number | null
  role?: 'supervisor' | 'worker'
  max_iterations: number
  timeout: number
  handoff_condition?: string
  avatar?: string
  name?: string
}

interface Props {
  modelValue?: any
}

const props = defineProps<Props>()
const emit = defineEmits(['update:modelValue', 'config-change'])

// State
const isEnabled = ref(false)
const selectedMode = ref<'supervisor' | 'swarm' | 'pipeline'>('supervisor')
const agents = ref<AgentConfig[]>([])
const availableAgents = ref<any[]>([])

const orchestrationModes = [
  {
    value: 'supervisor',
    label: 'Supervisor 模式',
    description: '集中式协调，一个主智能体分配任务给工作智能体',
    icon: UserFilled
  },
  {
    value: 'swarm',
    label: 'Swarm 模式',
    description: '分布式协作，智能体之间可以互相移交任务',
    icon: Share
  },
  {
    value: 'pipeline',
    label: 'Pipeline 模式',
    description: '流水线执行，智能体按顺序处理任务',
    icon: Switch
  }
]

const supervisorConfig = reactive({
  allocation_strategy: 'smart_match',
  aggregation: 'merge',
  max_parallel: 3
})

const swarmConfig = reactive({
  initial_agent: null as number | null,
  handoff_strategy: 'intent',
  pass_context: true,
  max_handoffs: 10
})

const advancedConfig = reactive({
  failure_strategy: 'skip',
  retry_count: 3,
  shared_memory: true,
  enable_tracing: true
})

// Methods
const selectMode = (mode: typeof selectedMode.value) => {
  selectedMode.value = mode
  emitConfig()
}

const addAgent = () => {
  agents.value.push({
    id: null,
    role: 'worker',
    max_iterations: 10,
    timeout: 60
  })
}

const removeAgent = (index: number) => {
  agents.value.splice(index, 1)
  emitConfig()
}

const onAgentChange = (index: number) => {
  const agent = agents.value[index]
  const selected = availableAgents.value.find(a => a.id === agent.id)
  if (selected) {
    agent.name = selected.name
    agent.avatar = selected.avatar
  }
  emitConfig()
}

const getAgentName = (id: number | null) => {
  if (!id) return '未选择'
  const agent = availableAgents.value.find(a => a.id === id)
  return agent?.name || `智能体 ${id}`
}

const onEnableChange = (value: boolean) => {
  if (!value) {
    agents.value = []
  }
  emitConfig()
}

const fetchAvailableAgents = async () => {
  try {
    const response = await fetch('/api/agents')
    const data = await response.json()
    availableAgents.value = data.agents || data || []
  } catch (error) {
    console.error('Failed to fetch agents:', error)
  }
}

const emitConfig = () => {
  const config = {
    enabled: isEnabled.value,
    mode: selectedMode.value,
    agents: agents.value,
    supervisor: selectedMode.value === 'supervisor' ? supervisorConfig : undefined,
    swarm: selectedMode.value === 'swarm' ? swarmConfig : undefined,
    advanced: advancedConfig
  }
  emit('update:modelValue', config)
  emit('config-change', config)
}

// Initialize from modelValue
const initFromValue = () => {
  if (props.modelValue) {
    isEnabled.value = props.modelValue.enabled || false
    selectedMode.value = props.modelValue.mode || 'supervisor'
    agents.value = props.modelValue.agents || []
    
    if (props.modelValue.supervisor) {
      Object.assign(supervisorConfig, props.modelValue.supervisor)
    }
    if (props.modelValue.swarm) {
      Object.assign(swarmConfig, props.modelValue.swarm)
    }
    if (props.modelValue.advanced) {
      Object.assign(advancedConfig, props.modelValue.advanced)
    }
  }
}

// Lifecycle
onMounted(() => {
  fetchAvailableAgents()
  initFromValue()
})

watch(() => props.modelValue, initFromValue, { deep: true })
</script>

<style scoped lang="scss">
.multi-agent-config {
  padding: 16px;
  
  .config-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
    
    h3 {
      margin: 0;
      font-size: 16px;
    }
  }
  
  h4 {
    font-size: 14px;
    margin: 16px 0 12px;
    color: var(--el-text-color-primary);
  }
  
  .mode-selection {
    .mode-cards {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      
      .mode-card {
        position: relative;
        padding: 16px;
        border: 2px solid var(--el-border-color);
        border-radius: 8px;
        cursor: pointer;
        transition: all 0.2s;
        
        &:hover {
          border-color: var(--el-color-primary-light-5);
        }
        
        &.selected {
          border-color: var(--el-color-primary);
          background: var(--el-color-primary-light-9);
        }
        
        .mode-icon {
          margin-bottom: 8px;
          color: var(--el-color-primary);
        }
        
        .mode-info {
          h5 {
            margin: 0 0 4px;
            font-size: 14px;
          }
          
          p {
            margin: 0;
            font-size: 12px;
            color: var(--el-text-color-secondary);
          }
        }
        
        .check-icon {
          position: absolute;
          top: 8px;
          right: 8px;
          color: var(--el-color-primary);
        }
      }
    }
  }
  
  .agents-section {
    .section-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    
    .agents-list {
      .agent-item {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 12px;
        margin-bottom: 8px;
        background: var(--el-bg-color);
        border: 1px solid var(--el-border-color-lighter);
        border-radius: 6px;
        
        .drag-handle {
          cursor: grab;
          color: var(--el-text-color-secondary);
          
          &:active {
            cursor: grabbing;
          }
        }
        
        .agent-avatar {
          width: 40px;
          height: 40px;
          border-radius: 50%;
          background: var(--el-fill-color);
          display: flex;
          align-items: center;
          justify-content: center;
          overflow: hidden;
          
          img {
            width: 100%;
            height: 100%;
            object-fit: cover;
          }
        }
        
        .agent-info {
          flex: 1;
          display: flex;
          align-items: center;
        }
        
        .agent-config {
          display: flex;
          gap: 8px;
        }
      }
    }
  }
  
  .supervisor-config,
  .swarm-config {
    padding: 16px;
    background: var(--el-bg-color-page);
    border-radius: 6px;
    margin-top: 16px;
  }
  
  .visualization-preview {
    margin-top: 20px;
    
    .preview-diagram {
      padding: 24px;
      background: var(--el-bg-color-page);
      border-radius: 8px;
      min-height: 120px;
      display: flex;
      justify-content: center;
      align-items: center;
      
      .diagram-supervisor {
        text-align: center;
        
        .supervisor-node {
          display: inline-flex;
          flex-direction: column;
          align-items: center;
          padding: 12px 20px;
          background: var(--el-color-primary);
          color: white;
          border-radius: 8px;
          margin-bottom: 20px;
        }
        
        .worker-nodes {
          display: flex;
          gap: 16px;
          justify-content: center;
          
          .worker-node {
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 8px 16px;
            background: var(--el-fill-color);
            border-radius: 6px;
          }
        }
      }
      
      .diagram-swarm {
        display: flex;
        align-items: center;
        gap: 8px;
        
        .swarm-node {
          position: relative;
          display: flex;
          flex-direction: column;
          align-items: center;
          padding: 8px 16px;
          background: var(--el-fill-color);
          border-radius: 6px;
          
          &.initial {
            background: var(--el-color-primary-light-7);
            border: 2px solid var(--el-color-primary);
          }
          
          .handoff-arrow {
            position: absolute;
            right: -20px;
            font-size: 18px;
            color: var(--el-color-primary);
          }
        }
      }
    }
  }
}
</style>
