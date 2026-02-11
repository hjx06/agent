import request from './request';

// ==================== 1. 应用指令配置与智能优化 ====================

/**
 * 优化 Agent 指令
 */
export async function optimizeInstruction(agentId: number, data: { instruction: string; context?: string; tone?: string }) {
  return request({
    url: `/v2/agents/${agentId}/instructions/optimize`,
    method: 'post',
    data,
    timeout: 120000, // 增加超时时间到120秒
  });
}

/**
 * 分析指令 quality
 */
export async function analyzeInstruction(agentId: number, instruction: string) {
  return request({
    url: `/v2/agents/${agentId}/instructions/analyze`,
    method: 'post',
    data: { instruction },
    timeout: 60000, // 增加超时时间到60秒
  });
}

// ==================== 2. 第三方插件注册管理 ====================

/**
 * 注册插件
 */
export async function registerPlugin(data: any) {
  return request({
    url: '/v2/agents/plugins/register',
    method: 'post',
    data,
  });
}

/**
 * 获取插件列表
 */
export async function listPlugins(params?: any) {
  return request({
    url: '/v2/agents/plugins',
    method: 'get',
    params,
  });
}

/**
 * 发现插件工具
 */
export async function discoverPluginTools(pluginId: number) {
  return request({
    url: `/v2/agents/plugins/${pluginId}/discover`,
    method: 'post',
  });
}

// ==================== 3. 开场白与推荐问题配置 ====================

/**
 * 获取开场配置
 */
export async function getConversationStarter(agentId: number) {
  return request({
    url: `/v2/agents/${agentId}/conversation-starter`,
    method: 'get',
  });
}

/**
 * 更新开场配置
 */
export async function updateConversationStarter(agentId: number, data: any) {
  return request({
    url: `/v2/agents/${agentId}/conversation-starter`,
    method: 'put',
    data,
  });
}

/**
 * 自动生成开场内容
 */
export async function generateConversationStarter(agentId: number, data?: { system_prompt?: string; description?: string }) {
  return request({
    url: `/v2/agents/${agentId}/conversation-starter/generate`,
    method: 'post',
    data,
    timeout: 60000, // 增加超时时间到60秒
  });
}

// ==================== 4. 应用预览和调试功能 ====================

/**
 * 调试 Agent
 */
export async function debugAgent(agentId: number, data: { query: string; debug_level?: string; include_state_snapshots?: boolean }) {
  return request({
    url: `/v2/agents/${agentId}/debug`,
    method: 'post',
    data,
    timeout: 60000, // 增加超时时间到60秒
  });
}

/**
 * 诊断 Agent 错误
 */
export async function diagnoseAgent(agentId: number, errorMessage: string) {
  return request({
    url: `/v2/agents/${agentId}/diagnose`,
    method: 'post',
    data: { error_message: errorMessage },
  });
}

// ==================== 5. 应用列表管理操作 ====================

/**
 * 获取 Agent 列表（增强版）
 */
export async function listAgents(params: any) {
  return request({
    url: '/v2/agents/',
    method: 'get',
    params,
  });
}

/**
 * 创建新 Agent
 */
export async function createAgent(data: any) {
  return request({
    url: '/v2/agents/',
    method: 'post',
    data,
  });
}

/**
 * 更新现有 Agent
 */
export async function updateAgent(agentId: number, data: any) {
  return request({
    url: `/v2/agents/${agentId}`,
    method: 'put',
    data,
  });
}

/**
 * 复制 Agent
 */
export async function duplicateAgent(agentId: number, newName?: string) {
  return request({
    url: `/v2/agents/${agentId}/duplicate`,
    method: 'post',
    data: { new_name: newName },
  });
}

/**
 * 批量删除 Agent
 */
export async function batchDeleteAgents(agentIds: number[]) {
  return request({
    url: '/v2/agents/batch',
    method: 'delete',
    data: agentIds,
  });
}

/**
 * 获取仪表盘统计
 */
export async function getDashboardStats() {
  return request({
    url: '/v2/agents/dashboard',
    method: 'get',
  });
}

// ==================== 6. 原生RAG知识库能力 ====================

/**
 * 上传文档（增强版）
 */
export async function uploadRAGDocument(agentId: number, data: any) {
  return request({
    url: `/v2/agents/${agentId}/knowledge/upload`,
    method: 'post',
    data,
  });
}

/**
 * RAG 命中测试
 */
export async function ragHitTest(agentId: number, data: { query: string; top_k?: number; score_threshold?: number }) {
  return request({
    url: `/v2/agents/${agentId}/knowledge/hit-test`,
    method: 'post',
    data,
    timeout: 60000, // 增加超时时间到60秒
  });
}

// ==================== 7. 模型灵活配置 ====================

/**
 * 获取模型提供商
 */
export async function getModelProviders() {
  return request({
    url: '/v2/agents/models/providers',
    method: 'get',
  });
}

/**
 * 获取可用模型
 */
export async function getAvailableModels(provider?: string) {
  return request({
    url: '/v2/agents/models',
    method: 'get',
    params: { provider },
  });
}

/**
 * 获取参数预设
 */
export async function getParameterPresets() {
  return request({
    url: '/v2/agents/models/presets',
    method: 'get',
  });
}

// ==================== 8. 多版本管理与回溯 ====================

/**
 * 获取版本列表
 */
export async function listAgentVersions(agentId: number) {
  return request({
    url: `/v2/agents/${agentId}/versions`,
    method: 'get',
  });
}

/**
 * 切换版本
 */
export async function switchAgentVersion(agentId: number, versionId: number) {
  return request({
    url: `/v2/agents/${agentId}/versions/${versionId}/switch`,
    method: 'post',
  });
}

/**
 * 回滚版本
 */
export async function rollbackAgentVersion(agentId: number, data: { target_version: number; reason?: string }) {
  return request({
    url: `/v2/agents/${agentId}/versions/rollback`,
    method: 'post',
    data,
  });
}

/**
 * 比较版本
 */
export async function compareAgentVersions(agentId: number, versionA: number, versionB: number) {
  return request({
    url: `/v2/agents/${agentId}/versions/compare`,
    method: 'get',
    params: { version_a: versionA, version_b: versionB },
  });
}
