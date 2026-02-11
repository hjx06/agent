/**
 * Workflow API Service - Enhanced workflow execution
 */
import { api } from './request'
import type { ApiResponse } from '@/types'
import type { WorkflowNode, NodeConnection, NodeType } from '@/types/workflow-nodes'

// Types
export interface Workflow {
  id: number
  name: string
  description?: string
  nodes: WorkflowNode[]
  edges: NodeConnection[]
  config: WorkflowConfig
  status: 'DRAFT' | 'PUBLISHED' | 'ARCHIVED'
  version: number
  created_at: string
  updated_at: string
  created_by?: number
}

export interface WorkflowConfig {
  timeout?: number
  max_iterations?: number
  enable_checkpointing?: boolean
  enable_streaming?: boolean
  memory_config?: MemoryConfig
}

export interface MemoryConfig {
  type: 'none' | 'conversation' | 'entity' | 'combined'
  max_messages?: number
  ttl_seconds?: number
}

export interface WorkflowExecution {
  id: string
  workflow_id: number
  status: 'pending' | 'running' | 'completed' | 'failed' | 'paused'
  inputs: Record<string, any>
  outputs?: Record<string, any>
  current_node?: string
  node_states: Record<string, NodeExecutionState>
  error?: string
  started_at: string
  completed_at?: string
  duration_ms?: number
}

export interface NodeExecutionState {
  node_id: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped'
  inputs?: Record<string, any>
  outputs?: Record<string, any>
  error?: string
  started_at?: string
  completed_at?: string
  duration_ms?: number
}

export interface WorkflowRunRequest {
  inputs: Record<string, any>
  config?: Partial<WorkflowConfig>
  checkpoint_id?: string
  stream?: boolean
}

export interface WorkflowRunResponse {
  execution_id: string
  status: string
  outputs?: Record<string, any>
  node_states: Record<string, NodeExecutionState>
}

export interface WorkflowStreamEvent {
  type: 'node_start' | 'node_complete' | 'node_error' | 'workflow_complete' | 'message'
  node_id?: string
  data: any
  timestamp: string
}

export interface WorkflowVersion {
  id: number
  workflow_id: number
  version: number
  nodes: WorkflowNode[]
  edges: NodeConnection[]
  config: WorkflowConfig
  changelog: string
  created_at: string
  created_by?: number
}

export interface WorkflowTemplate {
  id: number
  name: string
  description: string
  category: string
  nodes: WorkflowNode[]
  edges: NodeConnection[]
  config: WorkflowConfig
  preview_image?: string
  usage_count: number
}

// Enhanced Workflow API
export const workflowApiEnhanced = {
  // Basic CRUD
  list: (params?: {
    page?: number
    page_size?: number
    status?: string
    search?: string
  }) => api.get<ApiResponse<{ items: Workflow[], total: number }>>('/workflows', { params }),

  get: (id: number) => 
    api.get<ApiResponse<Workflow>>(`/workflows/${id}`),

  create: (data: Partial<Workflow>) => 
    api.post<ApiResponse<Workflow>>('/workflows', data),

  update: (id: number, data: Partial<Workflow>) => 
    api.put<ApiResponse<Workflow>>(`/workflows/${id}`, data),

  delete: (id: number) => 
    api.delete<ApiResponse<void>>(`/workflows/${id}`),

  // Workflow execution
  run: (id: number, data: WorkflowRunRequest) => 
    api.post<ApiResponse<WorkflowRunResponse>>(`/workflows/${id}/run`, data),

  runStream: (id: number, data: WorkflowRunRequest): EventSource => {
    const params = new URLSearchParams({
      inputs: JSON.stringify(data.inputs),
      ...data.config
    })
    return new EventSource(`/api/workflows/${id}/run/stream?${params}`)
  },

  stop: (id: number, executionId: string) => 
    api.post<ApiResponse<void>>(`/workflows/${id}/executions/${executionId}/stop`),

  pause: (id: number, executionId: string) => 
    api.post<ApiResponse<void>>(`/workflows/${id}/executions/${executionId}/pause`),

  resume: (id: number, executionId: string, data?: { user_input?: any }) => 
    api.post<ApiResponse<WorkflowRunResponse>>(`/workflows/${id}/executions/${executionId}/resume`, data),

  // Execution history
  getExecutions: (id: number, params?: {
    page?: number
    page_size?: number
    status?: string
  }) => api.get<ApiResponse<{ items: WorkflowExecution[], total: number }>>(`/workflows/${id}/executions`, { params }),

  getExecution: (id: number, executionId: string) => 
    api.get<ApiResponse<WorkflowExecution>>(`/workflows/${id}/executions/${executionId}`),

  // Version management
  getVersions: (id: number) => 
    api.get<ApiResponse<WorkflowVersion[]>>(`/workflows/${id}/versions`),

  getVersion: (id: number, versionId: number) => 
    api.get<ApiResponse<WorkflowVersion>>(`/workflows/${id}/versions/${versionId}`),

  createVersion: (id: number, data: { changelog: string }) => 
    api.post<ApiResponse<WorkflowVersion>>(`/workflows/${id}/versions`, data),

  rollback: (id: number, versionId: number) => 
    api.post<ApiResponse<Workflow>>(`/workflows/${id}/versions/${versionId}/rollback`),

  compareVersions: (id: number, v1: number, v2: number) => 
    api.get<ApiResponse<{
      version1: WorkflowVersion
      version2: WorkflowVersion
      diff: {
        added_nodes: string[]
        removed_nodes: string[]
        modified_nodes: string[]
        added_edges: string[]
        removed_edges: string[]
      }
    }>>(`/workflows/${id}/versions/compare`, { params: { v1, v2 } }),

  // Lifecycle
  publish: (id: number) => 
    api.post<ApiResponse<Workflow>>(`/workflows/${id}/publish`),

  archive: (id: number) => 
    api.post<ApiResponse<Workflow>>(`/workflows/${id}/archive`),

  duplicate: (id: number, data: { name: string }) => 
    api.post<ApiResponse<Workflow>>(`/workflows/${id}/duplicate`, data),

  // Import/Export
  export: (id: number) => 
    api.get<ApiResponse<{ data: string, filename: string }>>(`/workflows/${id}/export`),

  import: (data: { workflow_data: string }) => 
    api.post<ApiResponse<Workflow>>('/workflows/import', data),

  // Templates
  getTemplates: (category?: string) => 
    api.get<ApiResponse<WorkflowTemplate[]>>('/workflows/templates', { params: { category } }),

  createFromTemplate: (templateId: number, data: { name: string }) => 
    api.post<ApiResponse<Workflow>>(`/workflows/templates/${templateId}/create`, data),

  // Validation
  validate: (id: number) => 
    api.post<ApiResponse<{
      valid: boolean
      errors: { node_id: string, message: string }[]
      warnings: { node_id: string, message: string }[]
    }>>(`/workflows/${id}/validate`),

  // Debug
  debugNode: (id: number, nodeId: string, data: { inputs: Record<string, any> }) => 
    api.post<ApiResponse<NodeExecutionState>>(`/workflows/${id}/nodes/${nodeId}/debug`, data),

  // Statistics
  getStats: (id: number, params?: { days?: number }) => 
    api.get<ApiResponse<{
      total_executions: number
      success_rate: number
      avg_duration_ms: number
      node_stats: {
        node_id: string
        execution_count: number
        avg_duration_ms: number
        error_rate: number
      }[]
      daily_stats: {
        date: string
        executions: number
        success_rate: number
      }[]
    }>>(`/workflows/${id}/stats`, { params }),

  // Node types
  getNodeTypes: () => 
    api.get<ApiResponse<{
      categories: {
        id: string
        name: string
        icon: string
        nodes: {
          type: NodeType
          name: string
          description: string
          icon: string
        }[]
      }[]
    }>>('/workflows/node-types')
}

export default workflowApiEnhanced
