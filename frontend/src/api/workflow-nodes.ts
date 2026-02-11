/**
 * 工作流节点 API
 * 管理工作流中的各类节点
 */
import request from './request'

// 节点类型定义
export type NodeType = 
  | 'start' | 'end' 
  | 'llm' | 'intent' | 'knowledge' | 'questioner'
  | 'code' | 'plugin' | 'mcp'
  | 'condition' | 'loop' | 'parallel' | 'aggregator' | 'sub_workflow'
  | 'memory' | 'guardrail'

// 节点配置基础接口
export interface NodeConfigBase {
  id: string
  type: NodeType
  name: string
  description?: string
  position: { x: number; y: number }
  inputs?: string[]
  outputs?: string[]
}

// LLM 节点配置
export interface LLMNodeConfig extends NodeConfigBase {
  type: 'llm'
  modelConfigId: number
  systemPrompt: string
  userPromptTemplate?: string
  temperature?: number
  maxTokens?: number
  topP?: number
  stopSequences?: string[]
  inputVariables?: string[]
  outputVariable?: string
  outputFormat?: 'text' | 'json' | 'markdown' | 'structured'
  streaming?: boolean
}

// 意图识别节点配置
export interface IntentNodeConfig extends NodeConfigBase {
  type: 'intent'
  mode: 'llm' | 'keyword' | 'classifier' | 'hybrid'
  intents: {
    name: string
    description: string
    keywords?: string[]
    examples?: string[]
    targetNodeId: string
  }[]
  fallbackAction: 'node' | 'clarify' | 'retry'
  fallbackNodeId?: string
}

// 知识库节点配置
export interface KnowledgeNodeConfig extends NodeConfigBase {
  type: 'knowledge'
  knowledgeBaseIds: number[]
  retrievalMode: 'vector' | 'keyword' | 'hybrid'
  topK: number
  scoreThreshold: number
  rerankEnabled: boolean
  contextTemplate?: string
}

// 条件节点配置
export interface ConditionNodeConfig extends NodeConfigBase {
  type: 'condition'
  mode: 'expression' | 'rules' | 'llm'
  expression?: string
  rules?: {
    variable: string
    operator: string
    value: string
  }[]
  branches: {
    condition: string
    targetNodeId: string
  }[]
}

// 循环节点配置
export interface LoopNodeConfig extends NodeConfigBase {
  type: 'loop'
  loopType: 'count' | 'condition' | 'foreach'
  count?: number
  condition?: string
  dataSource?: string
  bodyNodes: string[]
  maxIterations: number
  resultVariable?: string
}

// 并行节点配置
export interface ParallelNodeConfig extends NodeConfigBase {
  type: 'parallel'
  branches: {
    id: string
    name: string
    nodes: string[]
    timeout?: number
  }[]
  failureStrategy: 'fail_fast' | 'continue' | 'rollback'
  aggregation: 'merge' | 'first' | 'all'
}

// 记忆节点配置
export interface MemoryNodeConfig extends NodeConfigBase {
  type: 'memory'
  memoryType: 'conversation' | 'summary' | 'entity' | 'knowledge'
  operation: 'read' | 'write' | 'clear'
  key?: string
  ttl?: number
}

// 代码节点配置
export interface CodeNodeConfig extends NodeConfigBase {
  type: 'code'
  language: 'python' | 'javascript' | 'jinja2'
  code: string
  inputParams: {
    name: string
    source: 'variable' | 'static' | 'expression'
    value?: string
  }[]
  outputVariable?: string
  timeout?: number
}

// 护栏节点配置
export interface GuardrailNodeConfig extends NodeConfigBase {
  type: 'guardrail'
  position: 'input' | 'output' | 'both'
  rules: {
    id: string
    name: string
    enabled: boolean
    mode: 'keyword' | 'regex' | 'llm' | 'function'
    severity: 'info' | 'warning' | 'error' | 'critical'
    action: 'log' | 'warn' | 'block' | 'replace' | 'redirect'
  }[]
}

// 联合类型
export type NodeConfig = 
  | LLMNodeConfig 
  | IntentNodeConfig 
  | KnowledgeNodeConfig
  | ConditionNodeConfig
  | LoopNodeConfig
  | ParallelNodeConfig
  | MemoryNodeConfig
  | CodeNodeConfig
  | GuardrailNodeConfig
  | NodeConfigBase

// 连接定义
export interface NodeConnection {
  id: string
  sourceNodeId: string
  sourceHandle?: string
  targetNodeId: string
  targetHandle?: string
  label?: string
  condition?: string
}

// 工作流定义
export interface WorkflowDefinition {
  id?: number
  name: string
  description?: string
  nodes: NodeConfig[]
  connections: NodeConnection[]
  variables: {
    name: string
    type: string
    defaultValue?: any
    description?: string
  }[]
  config: {
    maxIterations?: number
    timeout?: number
    errorHandling?: string
  }
}

// ==================== API 函数 ====================

// 获取节点类型列表
export function getNodeTypes() {
  return request<{
    types: {
      type: NodeType
      name: string
      description: string
      category: string
      icon: string
      configSchema: Record<string, any>
    }[]
  }>({
    url: '/workflows/node-types',
    method: 'get'
  })
}

// 获取工作流定义
export function getWorkflowDefinition(workflowId: number) {
  return request<WorkflowDefinition>({
    url: `/workflows/${workflowId}/definition`,
    method: 'get'
  })
}

// 保存工作流定义
export function saveWorkflowDefinition(workflowId: number, definition: WorkflowDefinition) {
  return request<{ success: boolean }>({
    url: `/workflows/${workflowId}/definition`,
    method: 'put',
    data: definition
  })
}

// 验证工作流
export function validateWorkflow(definition: WorkflowDefinition) {
  return request<{
    valid: boolean
    errors: { nodeId?: string; message: string }[]
    warnings: { nodeId?: string; message: string }[]
  }>({
    url: '/workflows/validate',
    method: 'post',
    data: definition
  })
}

// 执行工作流
export function executeWorkflow(workflowId: number, input: Record<string, any>) {
  return request<{
    executionId: string
    status: string
    output: Record<string, any>
  }>({
    url: `/workflows/${workflowId}/execute`,
    method: 'post',
    data: input
  })
}

// 获取节点执行详情
export function getNodeExecution(executionId: string, nodeId: string) {
  return request<{
    nodeId: string
    status: string
    input: Record<string, any>
    output: Record<string, any>
    startTime: string
    endTime: string
    durationMs: number
    error?: string
  }>({
    url: `/workflows/executions/${executionId}/nodes/${nodeId}`,
    method: 'get'
  })
}

// 测试单个节点
export function testNode(nodeConfig: NodeConfig, input: Record<string, any>) {
  return request<{
    success: boolean
    output: any
    logs: string[]
    durationMs: number
    error?: string
  }>({
    url: '/workflows/nodes/test',
    method: 'post',
    data: { config: nodeConfig, input }
  })
}

// 获取节点模板
export function getNodeTemplates(nodeType: NodeType) {
  return request<{
    templates: {
      id: string
      name: string
      description: string
      config: Partial<NodeConfig>
    }[]
  }>({
    url: `/workflows/nodes/templates/${nodeType}`,
    method: 'get'
  })
}

// 复制节点
export function copyNodes(workflowId: number, nodeIds: string[]) {
  return request<{
    nodes: NodeConfig[]
  }>({
    url: `/workflows/${workflowId}/nodes/copy`,
    method: 'post',
    data: { nodeIds }
  })
}

// 粘贴节点
export function pasteNodes(
  workflowId: number, 
  nodes: NodeConfig[], 
  offset: { x: number; y: number }
) {
  return request<{
    nodes: NodeConfig[]
    idMapping: Record<string, string>
  }>({
    url: `/workflows/${workflowId}/nodes/paste`,
    method: 'post',
    data: { nodes, offset }
  })
}

// 导出节点为子工作流
export function exportAsSubWorkflow(
  workflowId: number,
  nodeIds: string[],
  name: string
) {
  return request<{
    subWorkflowId: number
    subWorkflowNode: NodeConfig
  }>({
    url: `/workflows/${workflowId}/nodes/export-subworkflow`,
    method: 'post',
    data: { nodeIds, name }
  })
}
