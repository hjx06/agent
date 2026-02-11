/**
 * 多智能体编排 API
 * 支持 Supervisor 和 Swarm 两种编排模式
 */
import request from './request'

// 类型定义
export interface AgentNode {
  id: string
  name: string
  description?: string
  type: 'worker' | 'supervisor' | 'router'
  config: AgentNodeConfig
  position?: { x: number; y: number }
}

export interface AgentNodeConfig {
  agent_id?: number
  model?: string
  temperature?: number
  system_prompt?: string
  tools?: string[]
  skills?: string[]
  max_iterations?: number
  timeout?: number
}

export interface AgentConnection {
  id: string
  source: string
  target: string
  type: 'handoff' | 'delegation' | 'broadcast'
  condition?: string
}

export interface MultiAgentOrchestration {
  id: number
  name: string
  description?: string
  mode: 'supervisor' | 'swarm'
  nodes: AgentNode[]
  connections: AgentConnection[]
  config: OrchestrationConfig
  status: 'draft' | 'active' | 'inactive'
  created_at: string
  updated_at: string
  created_by?: number
}

export interface OrchestrationConfig {
  max_rounds?: number
  timeout?: number
  error_handling?: 'stop' | 'skip' | 'retry'
  retry_count?: number
  memory_enabled?: boolean
  memory_type?: 'conversation' | 'summary' | 'entity'
  entry_agent_id?: string
  supervisor_agent_id?: string
}

export interface HandoffRule {
  from_agent: string
  to_agent: string
  condition: string
  priority?: number
}

export interface ExecutionRequest {
  orchestration_id: number
  input: string | Record<string, any>
  context?: Record<string, any>
  stream?: boolean
}

export interface ExecutionResult {
  id: string
  status: 'running' | 'completed' | 'failed'
  current_agent?: string
  round?: number
  output?: string | Record<string, any>
  history: ExecutionStep[]
  started_at: string
  completed_at?: string
  error?: string
}

export interface ExecutionStep {
  agent_id: string
  agent_name: string
  action: 'process' | 'handoff' | 'delegate' | 'respond'
  input: string
  output: string
  timestamp: string
  duration_ms?: number
  tools_used?: string[]
}

// API 函数

// 获取编排列表
export function getOrchestrations(params?: {
  mode?: 'supervisor' | 'swarm'
  status?: string
  page?: number
  page_size?: number
}) {
  return request<{
    items: MultiAgentOrchestration[]
    total: number
  }>({
    url: '/multi-agent/orchestrations',
    method: 'get',
    params
  })
}

// 获取编排详情
export function getOrchestration(id: number) {
  return request<MultiAgentOrchestration>({
    url: `/multi-agent/orchestrations/${id}`,
    method: 'get'
  })
}

// 创建编排
export function createOrchestration(data: Partial<MultiAgentOrchestration>) {
  return request<MultiAgentOrchestration>({
    url: '/multi-agent/orchestrations',
    method: 'post',
    data
  })
}

// 更新编排
export function updateOrchestration(id: number, data: Partial<MultiAgentOrchestration>) {
  return request<MultiAgentOrchestration>({
    url: `/multi-agent/orchestrations/${id}`,
    method: 'put',
    data
  })
}

// 删除编排
export function deleteOrchestration(id: number) {
  return request({
    url: `/multi-agent/orchestrations/${id}`,
    method: 'delete'
  })
}

// 复制编排
export function copyOrchestration(id: number, name: string) {
  return request<MultiAgentOrchestration>({
    url: `/multi-agent/orchestrations/${id}/copy`,
    method: 'post',
    data: { name }
  })
}

// 执行编排
export function executeOrchestration(data: ExecutionRequest) {
  return request<ExecutionResult>({
    url: '/multi-agent/execute',
    method: 'post',
    data
  })
}

// 流式执行编排
export function streamExecuteOrchestration(
  data: ExecutionRequest,
  onMessage: (event: MessageEvent) => void,
  onError?: (error: Event) => void
) {
  const eventSource = new EventSource(
    `/api/multi-agent/execute/stream?orchestration_id=${data.orchestration_id}&input=${encodeURIComponent(JSON.stringify(data.input))}`
  )
  
  eventSource.onmessage = onMessage
  if (onError) {
    eventSource.onerror = onError
  }
  
  return eventSource
}

// 停止执行
export function stopExecution(executionId: string) {
  return request({
    url: `/multi-agent/executions/${executionId}/stop`,
    method: 'post'
  })
}

// 获取执行历史
export function getExecutionHistory(orchestrationId: number, params?: {
  page?: number
  page_size?: number
}) {
  return request<{
    items: ExecutionResult[]
    total: number
  }>({
    url: `/multi-agent/orchestrations/${orchestrationId}/executions`,
    method: 'get',
    params
  })
}

// 获取执行详情
export function getExecutionDetail(executionId: string) {
  return request<ExecutionResult>({
    url: `/multi-agent/executions/${executionId}`,
    method: 'get'
  })
}

// 获取可用智能体列表
export function getAvailableAgents() {
  return request<{
    items: {
      id: number
      name: string
      description?: string
      type: string
      skills?: string[]
    }[]
  }>({
    url: '/multi-agent/available-agents',
    method: 'get'
  })
}

// 获取编排模板
export function getOrchestrationTemplates() {
  return request<{
    items: {
      id: string
      name: string
      description: string
      mode: 'supervisor' | 'swarm'
      preview_nodes: AgentNode[]
    }[]
  }>({
    url: '/multi-agent/templates',
    method: 'get'
  })
}

// 从模板创建编排
export function createFromTemplate(templateId: string, name: string) {
  return request<MultiAgentOrchestration>({
    url: `/multi-agent/templates/${templateId}/instantiate`,
    method: 'post',
    data: { name }
  })
}

// 验证编排配置
export function validateOrchestration(data: Partial<MultiAgentOrchestration>) {
  return request<{
    valid: boolean
    errors: string[]
    warnings: string[]
  }>({
    url: '/multi-agent/validate',
    method: 'post',
    data
  })
}

// 导出编排
export function exportOrchestration(id: number) {
  return request({
    url: `/multi-agent/orchestrations/${id}/export`,
    method: 'get',
    responseType: 'blob'
  })
}

// 导入编排
export function importOrchestration(formData: FormData) {
  return request<MultiAgentOrchestration>({
    url: '/multi-agent/orchestrations/import',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

// 获取编排执行统计
export function getOrchestrationStats(id: number, params?: {
  start_date?: string
  end_date?: string
}) {
  return request<{
    total_executions: number
    success_rate: number
    avg_duration_ms: number
    agent_stats: {
      agent_id: string
      agent_name: string
      call_count: number
      avg_duration_ms: number
    }[]
  }>({
    url: `/multi-agent/orchestrations/${id}/stats`,
    method: 'get',
    params
  })
}
