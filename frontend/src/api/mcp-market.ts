/**
 * MCP 市场 API
 * MCP 工具市场和管理
 */
import request from './request'

// MCP 工具分类
export type MCPCategory = 'web' | 'database' | 'file' | 'communication' | 'ai' | 'utility'

// MCP 工具定义
export interface MCPTool {
  id: string
  name: string
  description: string
  category: MCPCategory
  icon: string
  version: string
  author?: string
  methods: MCPMethod[]
  configSchema: Record<string, any>
  isInstalled?: boolean
  installCount?: number
  rating?: number
}

// MCP 方法定义
export interface MCPMethod {
  name: string
  description: string
  parameters: MCPParameter[]
  returns: {
    type: string
    description: string
  }
}

// MCP 参数定义
export interface MCPParameter {
  name: string
  type: string
  description: string
  required: boolean
  default?: any
  options?: string[]
}

// 已安装的 MCP 服务
export interface InstalledMCPServer {
  id: string
  toolId: string
  name: string
  status: 'running' | 'stopped' | 'error'
  config: Record<string, any>
  installedAt: string
  lastUsedAt?: string
  usageCount: number
}

// 自定义 MCP 服务器
export interface CustomMCPServer {
  id: string
  name: string
  description?: string
  serverUrl: string
  apiKey?: string
  methods: MCPMethod[]
  status: 'active' | 'inactive'
  createdAt: string
}

// ==================== MCP 市场 API ====================

// 获取分类列表
export function getMCPCategories() {
  return request<{
    categories: {
      id: MCPCategory
      name: string
      description: string
      icon: string
      toolCount: number
    }[]
  }>({
    url: '/mcp-market/categories',
    method: 'get'
  })
}

// 获取工具列表
export function getMCPTools(params?: {
  category?: MCPCategory
  search?: string
  installed?: boolean
  page?: number
  pageSize?: number
}) {
  return request<{
    items: MCPTool[]
    total: number
  }>({
    url: '/mcp-market/tools',
    method: 'get',
    params
  })
}

// 获取工具详情
export function getMCPToolDetail(toolId: string) {
  return request<MCPTool>({
    url: `/mcp-market/tools/${toolId}`,
    method: 'get'
  })
}

// 安装工具
export function installMCPTool(toolId: string, config?: Record<string, any>) {
  return request<InstalledMCPServer>({
    url: `/mcp-market/tools/${toolId}/install`,
    method: 'post',
    data: { config }
  })
}

// 卸载工具
export function uninstallMCPTool(toolId: string) {
  return request<{ success: boolean }>({
    url: `/mcp-market/tools/${toolId}/uninstall`,
    method: 'delete'
  })
}

// 测试工具
export function testMCPTool(toolId: string, method: string, params: Record<string, any>) {
  return request<{
    success: boolean
    result: any
    error?: string
    latency: number
  }>({
    url: `/mcp-market/tools/${toolId}/test`,
    method: 'post',
    data: { method, params }
  })
}

// ==================== 已安装服务 API ====================

// 获取已安装的服务列表
export function getInstalledMCPServers() {
  return request<InstalledMCPServer[]>({
    url: '/mcp-market/installed',
    method: 'get'
  })
}

// 获取已安装服务详情
export function getInstalledMCPServer(serverId: string) {
  return request<InstalledMCPServer>({
    url: `/mcp-market/installed/${serverId}`,
    method: 'get'
  })
}

// 更新服务配置
export function updateMCPServerConfig(serverId: string, config: Record<string, any>) {
  return request<InstalledMCPServer>({
    url: `/mcp-market/installed/${serverId}/config`,
    method: 'put',
    data: { config }
  })
}

// 启动服务
export function startMCPServer(serverId: string) {
  return request<{ success: boolean }>({
    url: `/mcp-market/installed/${serverId}/start`,
    method: 'post'
  })
}

// 停止服务
export function stopMCPServer(serverId: string) {
  return request<{ success: boolean }>({
    url: `/mcp-market/installed/${serverId}/stop`,
    method: 'post'
  })
}

// 重启服务
export function restartMCPServer(serverId: string) {
  return request<{ success: boolean }>({
    url: `/mcp-market/installed/${serverId}/restart`,
    method: 'post'
  })
}

// 获取服务日志
export function getMCPServerLogs(serverId: string, options?: {
  limit?: number
  level?: string
}) {
  return request<{
    logs: {
      timestamp: string
      level: string
      message: string
    }[]
  }>({
    url: `/mcp-market/installed/${serverId}/logs`,
    method: 'get',
    params: options
  })
}

// ==================== 自定义服务器 API ====================

// 获取自定义服务器列表
export function getCustomMCPServers() {
  return request<CustomMCPServer[]>({
    url: '/mcp-market/custom',
    method: 'get'
  })
}

// 创建自定义服务器
export function createCustomMCPServer(data: {
  name: string
  description?: string
  serverUrl: string
  apiKey?: string
}) {
  return request<CustomMCPServer>({
    url: '/mcp-market/custom',
    method: 'post',
    data
  })
}

// 更新自定义服务器
export function updateCustomMCPServer(serverId: string, updates: Partial<CustomMCPServer>) {
  return request<CustomMCPServer>({
    url: `/mcp-market/custom/${serverId}`,
    method: 'put',
    data: updates
  })
}

// 删除自定义服务器
export function deleteCustomMCPServer(serverId: string) {
  return request<{ success: boolean }>({
    url: `/mcp-market/custom/${serverId}`,
    method: 'delete'
  })
}

// 发现服务器方法
export function discoverMCPMethods(serverUrl: string, apiKey?: string) {
  return request<{
    methods: MCPMethod[]
  }>({
    url: '/mcp-market/custom/discover',
    method: 'post',
    data: { serverUrl, apiKey }
  })
}

// 测试自定义服务器
export function testCustomMCPServer(serverId: string, method: string, params: Record<string, any>) {
  return request<{
    success: boolean
    result: any
    error?: string
    latency: number
  }>({
    url: `/mcp-market/custom/${serverId}/test`,
    method: 'post',
    data: { method, params }
  })
}

// ==================== 统计 API ====================

// 获取 MCP 使用统计
export function getMCPUsageStats() {
  return request<{
    totalCalls: number
    successRate: number
    avgLatency: number
    byTool: {
      toolId: string
      toolName: string
      calls: number
      successRate: number
    }[]
    dailyTrend: {
      date: string
      calls: number
    }[]
  }>({
    url: '/mcp-market/stats',
    method: 'get'
  })
}
