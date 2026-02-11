/**
 * Plugin API Service - Enhanced plugin lifecycle management
 */
import { api } from './request'
import type { ApiResponse } from '@/types'

// Types
export interface Plugin {
  id: number
  name: string
  description: string
  category: string
  config: Record<string, any>
  tools: PluginTool[]
  auth_type: 'none' | 'api_key' | 'bearer' | 'oauth2' | 'basic'
  auth_config: Record<string, any>
  rate_limit: RateLimit
  status: 'draft' | 'published' | 'deprecated' | 'disabled'
  version: string
  execution_count: number
  success_count: number
  avg_latency_ms: number
  created_at: string
  updated_at: string
}

export interface PluginTool {
  name: string
  description: string
  parameters: {
    type: string
    properties: Record<string, any>
    required: string[]
  }
}

export interface RateLimit {
  requests_per_minute: number
  requests_per_hour?: number
  requests_per_day?: number
}

export interface PluginCreateInput {
  name: string
  description: string
  category: string
  config?: Record<string, any>
  tools?: PluginTool[]
  auth_type?: string
  auth_config?: Record<string, any>
  rate_limit?: RateLimit
}

export interface PluginVersion {
  id: number
  plugin_id: number
  version: string
  config: Record<string, any>
  tools: PluginTool[]
  changelog: string
  created_at: string
}

export interface PluginExecution {
  plugin_id: number
  tool_name: string
  parameters: Record<string, any>
}

export interface PluginStats {
  total_executions: number
  success_rate: number
  avg_latency_ms: number
  daily_stats: {
    date: string
    executions: number
    success_rate: number
  }[]
}

// Plugin API
export const pluginApi = {
  // CRUD Operations
  list: (params?: {
    page?: number
    page_size?: number
    category?: string
    status?: string
    search?: string
  }) => api.get<ApiResponse<{ items: Plugin[], total: number }>>('/plugins', { params }),

  get: (id: number) => 
    api.get<ApiResponse<Plugin>>(`/plugins/${id}`),

  create: (data: PluginCreateInput) => 
    api.post<ApiResponse<Plugin>>('/plugins', data),

  update: (id: number, data: Partial<PluginCreateInput>) => 
    api.put<ApiResponse<Plugin>>(`/plugins/${id}`, data),

  delete: (id: number) => 
    api.delete<ApiResponse<void>>(`/plugins/${id}`),

  // Lifecycle Management
  publish: (id: number) => 
    api.post<ApiResponse<Plugin>>(`/plugins/${id}/publish`),

  deprecate: (id: number) => 
    api.post<ApiResponse<Plugin>>(`/plugins/${id}/deprecate`),

  enable: (id: number) => 
    api.post<ApiResponse<Plugin>>(`/plugins/${id}/enable`),

  disable: (id: number) => 
    api.post<ApiResponse<Plugin>>(`/plugins/${id}/disable`),

  // Testing
  test: (id: number, data: { tool_name: string, parameters: Record<string, any> }) => 
    api.post<ApiResponse<any>>(`/plugins/${id}/test`, data),

  // Statistics
  getStats: (id: number, params?: { days?: number }) => 
    api.get<ApiResponse<PluginStats>>(`/plugins/${id}/stats`, { params }),

  // Version Management
  getVersions: (id: number) => 
    api.get<ApiResponse<PluginVersion[]>>(`/plugins/${id}/versions`),

  rollback: (id: number, versionId: number) => 
    api.post<ApiResponse<Plugin>>(`/plugins/${id}/versions/${versionId}/rollback`),

  // Marketplace
  getFeatured: () => 
    api.get<ApiResponse<Plugin[]>>('/plugins/featured'),

  search: (query: string) => 
    api.get<ApiResponse<Plugin[]>>('/plugins/search', { params: { query } })
}

export default pluginApi
