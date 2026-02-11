/**
 * Workflow Node Types - Frontend type definitions for LangGraph nodes
 */

// Base node interface
export interface WorkflowNode {
  id: string
  type: NodeType
  name: string
  position: { x: number; y: number }
  config: NodeConfig
  inputs?: NodePort[]
  outputs?: NodePort[]
}

export interface NodePort {
  id: string
  name: string
  type: 'input' | 'output'
  dataType?: string
  connected?: boolean
}

export interface NodeConnection {
  id: string
  sourceNodeId: string
  sourcePortId: string
  targetNodeId: string
  targetPortId: string
  condition?: string
}

// All available node types
export type NodeType =
  | 'start'
  | 'end'
  | 'llm'
  | 'llm_with_tools'
  | 'intent'
  | 'multi_intent'
  | 'knowledge'
  | 'hybrid_knowledge'
  | 'code'
  | 'python_function'
  | 'condition'
  | 'switch'
  | 'router'
  | 'loop'
  | 'batch'
  | 'http'
  | 'webhook'
  | 'graphql'
  | 'plugin'
  | 'mcp'
  | 'mcp_batch'
  | 'aggregator'
  | 'parallel_aggregator'
  | 'question'
  | 'form'
  | 'confirm'
  | 'feedback'
  | 'guardrail'
  | 'content_filter'
  | 'output_validator'
  | 'subworkflow'
  | 'human_review'
  | 'agent'
  | 'variable'
  | 'text'
  | 'parallel'

// Node configuration types
export interface NodeConfig {
  [key: string]: any
}

export interface LLMNodeConfig extends NodeConfig {
  model?: string
  prompt_template: string
  temperature?: number
  max_tokens?: number
  system_prompt?: string
  output_key?: string
}

export interface LLMWithToolsNodeConfig extends LLMNodeConfig {
  tools: string[]
  tool_choice?: 'auto' | 'required' | 'none'
}

export interface IntentNodeConfig extends NodeConfig {
  intents: IntentDefinition[]
  default_intent?: string
  confidence_threshold?: number
}

export interface IntentDefinition {
  name: string
  description: string
  examples: string[]
}

export interface KnowledgeNodeConfig extends NodeConfig {
  knowledge_base_ids: number[]
  top_k?: number
  score_threshold?: number
  rerank?: boolean
  output_key?: string
}

export interface CodeNodeConfig extends NodeConfig {
  code: string
  language?: 'python'
  timeout?: number
  input_mappings?: Record<string, string>
  output_key?: string
}

export interface ConditionNodeConfig extends NodeConfig {
  conditions: ConditionRule[]
  default_branch?: string
}

export interface ConditionRule {
  id: string
  name: string
  expression: string
  target_node?: string
}

export interface SwitchNodeConfig extends NodeConfig {
  variable: string
  cases: { value: any; target_node: string }[]
  default_node?: string
}

export interface RouterNodeConfig extends NodeConfig {
  router_type: 'rule' | 'llm' | 'weighted'
  rules?: ConditionRule[]
  llm_prompt?: string
  routes?: { name: string; weight?: number; target_node: string }[]
}

export interface LoopNodeConfig extends NodeConfig {
  loop_type: 'count' | 'while' | 'for_each'
  max_iterations?: number
  condition?: string
  items_key?: string
  item_variable?: string
  body_nodes?: string[]
}

export interface HTTPNodeConfig extends NodeConfig {
  url: string
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  headers?: Record<string, string>
  body_template?: string
  timeout?: number
  auth_type?: 'none' | 'bearer' | 'api_key' | 'basic'
  auth_config?: Record<string, string>
  output_key?: string
}

export interface MCPNodeConfig extends NodeConfig {
  tool_name: string
  parameters_template: Record<string, any>
  timeout?: number
  retry_count?: number
}

export interface AggregatorNodeConfig extends NodeConfig {
  aggregation_type: 'merge' | 'concat' | 'sum' | 'avg' | 'first' | 'last' | 'custom'
  input_keys: string[]
  output_key?: string
  custom_function?: string
}

export interface QuestionNodeConfig extends NodeConfig {
  question_template: string
  input_type?: 'text' | 'select' | 'multiselect' | 'number' | 'date'
  options?: string[]
  validation?: {
    required?: boolean
    min_length?: number
    max_length?: number
    pattern?: string
  }
  output_key?: string
}

export interface FormNodeConfig extends NodeConfig {
  title: string
  description?: string
  fields: FormField[]
  submit_label?: string
}

export interface FormField {
  name: string
  label: string
  type: 'text' | 'textarea' | 'number' | 'select' | 'checkbox' | 'date'
  required?: boolean
  options?: string[]
  default_value?: any
  placeholder?: string
}

export interface GuardrailNodeConfig extends NodeConfig {
  guardrail_type: 'pii' | 'profanity' | 'injection' | 'custom'
  action: 'block' | 'warn' | 'mask' | 'log'
  custom_patterns?: string[]
  sensitivity?: 'low' | 'medium' | 'high'
}

export interface SubWorkflowNodeConfig extends NodeConfig {
  workflow_id: number
  input_mappings: Record<string, string>
  output_mappings: Record<string, string>
  async_execution?: boolean
}

export interface HumanReviewNodeConfig extends NodeConfig {
  review_prompt?: string
  timeout_minutes?: number
  fallback_action?: 'approve' | 'reject' | 'escalate'
  assignee?: string
}

export interface ParallelNodeConfig extends NodeConfig {
  branches: ParallelBranch[]
  aggregation_strategy: 'wait_all' | 'wait_first' | 'wait_n'
  wait_count?: number
  timeout?: number
}

export interface ParallelBranch {
  id: string
  name: string
  nodes: string[]
  condition?: string
}

// Node category definitions for UI
export interface NodeCategory {
  id: string
  name: string
  icon: string
  color: string
  nodes: NodeTypeDefinition[]
}

export interface NodeTypeDefinition {
  type: NodeType
  name: string
  description: string
  icon: string
  color: string
  category: string
  defaultConfig: NodeConfig
  ports: {
    inputs: { id: string; name: string; dataType?: string }[]
    outputs: { id: string; name: string; dataType?: string }[]
  }
}

// Node categories configuration
export const NODE_CATEGORIES: NodeCategory[] = [
  {
    id: 'flow',
    name: '流程控制',
    icon: 'Share',
    color: '#409eff',
    nodes: []
  },
  {
    id: 'ai',
    name: 'AI能力',
    icon: 'Cpu',
    color: '#67c23a',
    nodes: []
  },
  {
    id: 'data',
    name: '数据处理',
    icon: 'DataLine',
    color: '#e6a23c',
    nodes: []
  },
  {
    id: 'integration',
    name: '外部集成',
    icon: 'Connection',
    color: '#9c27b0',
    nodes: []
  },
  {
    id: 'interaction',
    name: '人机交互',
    icon: 'ChatLineRound',
    color: '#00bcd4',
    nodes: []
  },
  {
    id: 'safety',
    name: '安全控制',
    icon: 'Lock',
    color: '#f56c6c',
    nodes: []
  }
]

// Full node type definitions
export const NODE_TYPE_DEFINITIONS: NodeTypeDefinition[] = [
  // Flow control nodes
  {
    type: 'start',
    name: '开始',
    description: '工作流的入口节点',
    icon: 'VideoPlay',
    color: '#67c23a',
    category: 'flow',
    defaultConfig: { inputs: [] },
    ports: { inputs: [], outputs: [{ id: 'default', name: '输出' }] }
  },
  {
    type: 'end',
    name: '结束',
    description: '工作流的出口节点',
    icon: 'CircleClose',
    color: '#f56c6c',
    category: 'flow',
    defaultConfig: { outputs: [] },
    ports: { inputs: [{ id: 'default', name: '输入' }], outputs: [] }
  },
  {
    type: 'condition',
    name: '条件分支',
    description: '根据条件选择不同的执行路径',
    icon: 'SwitchFilled',
    color: '#e6a23c',
    category: 'flow',
    defaultConfig: { conditions: [], default_branch: 'false' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'true', name: '是' }, { id: 'false', name: '否' }] 
    }
  },
  {
    type: 'switch',
    name: '多路分支',
    description: '根据变量值选择多个分支之一',
    icon: 'Grid',
    color: '#e6a23c',
    category: 'flow',
    defaultConfig: { variable: '', cases: [], default_node: '' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'case_0', name: '分支1' }, { id: 'default', name: '默认' }] 
    }
  },
  {
    type: 'loop',
    name: '循环',
    description: '重复执行一组节点',
    icon: 'RefreshRight',
    color: '#e6a23c',
    category: 'flow',
    defaultConfig: { loop_type: 'count', max_iterations: 10 },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'body', name: '循环体' }, { id: 'complete', name: '完成' }] 
    }
  },
  {
    type: 'parallel',
    name: '并行执行',
    description: '同时执行多个分支',
    icon: 'More',
    color: '#e6a23c',
    category: 'flow',
    defaultConfig: { branches: [], aggregation_strategy: 'wait_all' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'branch_0', name: '分支1' }, { id: 'merged', name: '合并' }] 
    }
  },

  // AI nodes
  {
    type: 'llm',
    name: 'LLM对话',
    description: '调用大语言模型生成回复',
    icon: 'ChatDotRound',
    color: '#67c23a',
    category: 'ai',
    defaultConfig: { prompt_template: '{{input}}', temperature: 0.7 },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },
  {
    type: 'llm_with_tools',
    name: 'LLM工具调用',
    description: '支持工具调用的LLM节点',
    icon: 'SetUp',
    color: '#67c23a',
    category: 'ai',
    defaultConfig: { prompt_template: '{{input}}', tools: [], tool_choice: 'auto' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }, { id: 'tool_call', name: '工具调用' }] 
    }
  },
  {
    type: 'intent',
    name: '意图识别',
    description: '识别用户输入的意图',
    icon: 'Aim',
    color: '#67c23a',
    category: 'ai',
    defaultConfig: { intents: [], confidence_threshold: 0.7 },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '识别结果' }] 
    }
  },
  {
    type: 'knowledge',
    name: '知识库检索',
    description: '从知识库检索相关内容',
    icon: 'Reading',
    color: '#67c23a',
    category: 'ai',
    defaultConfig: { knowledge_base_ids: [], top_k: 5 },
    ports: { 
      inputs: [{ id: 'default', name: '查询' }], 
      outputs: [{ id: 'default', name: '检索结果' }] 
    }
  },

  // Data processing nodes
  {
    type: 'code',
    name: 'Python代码',
    description: '执行Python代码进行数据处理',
    icon: 'Cpu',
    color: '#e6a23c',
    category: 'data',
    defaultConfig: { code: '', timeout: 30 },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },
  {
    type: 'variable',
    name: '变量设置',
    description: '设置或修改工作流变量',
    icon: 'Coin',
    color: '#e6a23c',
    category: 'data',
    defaultConfig: { assignments: [] },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },
  {
    type: 'aggregator',
    name: '数据聚合',
    description: '聚合多个数据源的结果',
    icon: 'Merge',
    color: '#e6a23c',
    category: 'data',
    defaultConfig: { aggregation_type: 'merge', input_keys: [] },
    ports: { 
      inputs: [{ id: 'input_0', name: '输入1' }, { id: 'input_1', name: '输入2' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },

  // Integration nodes
  {
    type: 'http',
    name: 'HTTP请求',
    description: '发送HTTP请求到外部API',
    icon: 'Connection',
    color: '#9c27b0',
    category: 'integration',
    defaultConfig: { url: '', method: 'GET' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '响应' }] 
    }
  },
  {
    type: 'mcp',
    name: 'MCP工具',
    description: '调用MCP工具执行操作',
    icon: 'Tools',
    color: '#9c27b0',
    category: 'integration',
    defaultConfig: { tool_name: '', parameters_template: {} },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '结果' }] 
    }
  },
  {
    type: 'subworkflow',
    name: '子工作流',
    description: '调用另一个工作流',
    icon: 'Share',
    color: '#9c27b0',
    category: 'integration',
    defaultConfig: { workflow_id: null, input_mappings: {}, output_mappings: {} },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },

  // Interaction nodes
  {
    type: 'question',
    name: '问答交互',
    description: '向用户提问并等待回答',
    icon: 'QuestionFilled',
    color: '#00bcd4',
    category: 'interaction',
    defaultConfig: { question_template: '', input_type: 'text' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '用户回答' }] 
    }
  },
  {
    type: 'form',
    name: '表单收集',
    description: '显示表单收集用户信息',
    icon: 'Document',
    color: '#00bcd4',
    category: 'interaction',
    defaultConfig: { title: '', fields: [] },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '表单数据' }] 
    }
  },
  {
    type: 'human_review',
    name: '人工审核',
    description: '暂停工作流等待人工审核',
    icon: 'User',
    color: '#00bcd4',
    category: 'interaction',
    defaultConfig: { review_prompt: '', timeout_minutes: 60 },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'approved', name: '通过' }, { id: 'rejected', name: '拒绝' }] 
    }
  },

  // Safety nodes
  {
    type: 'guardrail',
    name: '安全护栏',
    description: '检测并处理敏感内容',
    icon: 'Shield',
    color: '#f56c6c',
    category: 'safety',
    defaultConfig: { guardrail_type: 'pii', action: 'mask' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'safe', name: '安全' }, { id: 'blocked', name: '阻止' }] 
    }
  },
  {
    type: 'content_filter',
    name: '内容过滤',
    description: '过滤不当内容',
    icon: 'Filter',
    color: '#f56c6c',
    category: 'safety',
    defaultConfig: { filters: [], action: 'block' },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'default', name: '输出' }] 
    }
  },
  {
    type: 'output_validator',
    name: '输出验证',
    description: '验证LLM输出格式',
    icon: 'Check',
    color: '#f56c6c',
    category: 'safety',
    defaultConfig: { schema: {}, retry_on_failure: true },
    ports: { 
      inputs: [{ id: 'default', name: '输入' }], 
      outputs: [{ id: 'valid', name: '有效' }, { id: 'invalid', name: '无效' }] 
    }
  }
]

// Helper functions
export function getNodeDefinition(type: NodeType): NodeTypeDefinition | undefined {
  return NODE_TYPE_DEFINITIONS.find(n => n.type === type)
}

export function getNodesByCategory(categoryId: string): NodeTypeDefinition[] {
  return NODE_TYPE_DEFINITIONS.filter(n => n.category === categoryId)
}

export function createNode(type: NodeType, position: { x: number; y: number }): WorkflowNode {
  const definition = getNodeDefinition(type)
  if (!definition) {
    throw new Error(`Unknown node type: ${type}`)
  }
  
  return {
    id: `node_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
    type,
    name: definition.name,
    position,
    config: { ...definition.defaultConfig },
    inputs: definition.ports.inputs.map(p => ({ ...p, type: 'input' as const, connected: false })),
    outputs: definition.ports.outputs.map(p => ({ ...p, type: 'output' as const, connected: false }))
  }
}
