/**
 * MCP API Service - MCP tools and services management
 */
import { api } from './request'
import type { ApiResponse } from '@/types'

// Types
export interface MCPTool {
  name: string
  description: string
  category: string
  parameters: {
    type: string
    properties: Record<string, MCPToolParameter>
    required: string[]
  }
  is_builtin: boolean
  source?: string
}

export interface MCPToolParameter {
  type: string
  description: string
  default?: any
  enum?: string[]
}

export interface MCPService {
  id: number
  name: string
  description: string
  endpoint: string
  status: 'active' | 'inactive' | 'error'
  tools: MCPTool[]
  config: Record<string, any>
  last_health_check?: string
  error_message?: string
  created_at: string
}

export interface ToolExecutionRequest {
  tool_name: string
  parameters: Record<string, any>
  context?: Record<string, any>
}

export interface ToolExecutionResult {
  success: boolean
  result?: any
  error?: string
  execution_time_ms: number
}

// Quick tool types
export interface EmailSendRequest {
  to: string[]
  subject: string
  body: string
  cc?: string[]
  bcc?: string[]
  attachments?: { name: string, content: string }[]
}

export interface CalendarEventRequest {
  title: string
  start_time: string
  end_time: string
  description?: string
  location?: string
  attendees?: string[]
}

export interface DatabaseQueryRequest {
  sql: string
  database?: string
  params?: Record<string, any>
}

export interface FileOperationRequest {
  path: string
  content?: string
  encoding?: string
}

export interface WebSearchRequest {
  query: string
  num_results?: number
  site?: string
}

export interface HttpRequestOptions {
  url: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  headers?: Record<string, string>
  body?: any
  timeout?: number
}

// MCP API
export const mcpApi = {
  // Tool Discovery
  listTools: (params?: { category?: string, builtin_only?: boolean }) => 
    api.get<ApiResponse<MCPTool[]>>('/mcp/tools', { params }),

  getTool: (name: string) => 
    api.get<ApiResponse<MCPTool>>(`/mcp/tools/${name}`),

  getCategories: () => 
    api.get<ApiResponse<{
      name: string
      description: string
      tool_count: number
      icon: string
    }[]>>('/mcp/categories'),

  // Tool Execution
  executeTool: (data: ToolExecutionRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/execute', data),

  // Service Management
  listServices: () => 
    api.get<ApiResponse<MCPService[]>>('/mcp/services'),

  getService: (id: number) => 
    api.get<ApiResponse<MCPService>>(`/mcp/services/${id}`),

  registerService: (data: {
    name: string
    description?: string
    endpoint: string
    config?: Record<string, any>
  }) => api.post<ApiResponse<MCPService>>('/mcp/services', data),

  updateService: (id: number, data: Partial<MCPService>) => 
    api.put<ApiResponse<MCPService>>(`/mcp/services/${id}`, data),

  deleteService: (id: number) => 
    api.delete<ApiResponse<void>>(`/mcp/services/${id}`),

  testService: (id: number) => 
    api.post<ApiResponse<{ status: string, latency_ms: number, tools: string[] }>>(`/mcp/services/${id}/test`),

  refreshService: (id: number) => 
    api.post<ApiResponse<MCPService>>(`/mcp/services/${id}/refresh`),

  // Quick Tool Shortcuts
  sendEmail: (data: EmailSendRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/email/send', data),

  searchEmails: (query: string, params?: { folder?: string, limit?: number }) => 
    api.get<ApiResponse<ToolExecutionResult>>('/mcp/quick/email/search', { params: { query, ...params } }),

  createCalendarEvent: (data: CalendarEventRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/calendar/create', data),

  listCalendarEvents: (params: { start_date: string, end_date: string }) => 
    api.get<ApiResponse<ToolExecutionResult>>('/mcp/quick/calendar/list', { params }),

  queryDatabase: (data: DatabaseQueryRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/database/query', data),

  executeSQL: (data: DatabaseQueryRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/database/execute', data),

  readFile: (data: FileOperationRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/file/read', data),

  writeFile: (data: FileOperationRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/file/write', data),

  listFiles: (path: string, params?: { pattern?: string, recursive?: boolean }) => 
    api.get<ApiResponse<ToolExecutionResult>>('/mcp/quick/file/list', { params: { path, ...params } }),

  webSearch: (data: WebSearchRequest) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/search/web', data),

  httpRequest: (data: HttpRequestOptions) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/http', data),

  calculate: (expression: string) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/calculate', { expression }),

  datetime: (operation: string, params?: { datetime?: string, delta?: any, format?: string }) => 
    api.post<ApiResponse<ToolExecutionResult>>('/mcp/quick/datetime', { operation, ...params }),

  // Batch Operations
  executeBatch: (requests: ToolExecutionRequest[]) => 
    api.post<ApiResponse<ToolExecutionResult[]>>('/mcp/batch', { requests }),

  // Health Check
  healthCheck: () => 
    api.get<ApiResponse<{
      status: string
      services: { name: string, status: string }[]
      builtin_tools: number
      external_tools: number
    }>>('/mcp/health')
}

export default mcpApi
