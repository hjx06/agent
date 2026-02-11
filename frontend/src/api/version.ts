/**
 * 版本管理 API
 * 用于智能体、工作流、提示词的版本控制
 */
import request from './request'

export type EntityType = 'agent' | 'workflow' | 'prompt' | 'plugin' | 'orchestration'

export interface Version {
  id: number
  entity_type: EntityType
  entity_id: number
  version_number: string
  name?: string
  description?: string
  content: Record<string, any>
  is_current: boolean
  is_published: boolean
  created_at: string
  created_by?: number
  created_by_name?: string
  change_summary?: string
  parent_version_id?: number
}

export interface VersionDiff {
  added: Record<string, any>
  removed: Record<string, any>
  modified: {
    path: string
    old_value: any
    new_value: any
  }[]
}

export interface CreateVersionRequest {
  entity_type: EntityType
  entity_id: number
  name?: string
  description?: string
  change_summary?: string
  auto_increment?: boolean
}

export interface RollbackRequest {
  entity_type: EntityType
  entity_id: number
  target_version_id: number
  create_backup?: boolean
}

export interface PublishRequest {
  entity_type: EntityType
  entity_id: number
  version_id: number
  publish_notes?: string
}

export interface VersionCompareResult {
  version_a: Version
  version_b: Version
  diff: VersionDiff
  summary: string
}

// 获取实体的版本列表
export function getVersions(entityType: EntityType, entityId: number, params?: {
  page?: number
  page_size?: number
  include_content?: boolean
}) {
  return request<{
    items: Version[]
    total: number
    current_version_id?: number
  }>({
    url: `/versions/${entityType}/${entityId}`,
    method: 'get',
    params
  })
}

// 获取版本详情
export function getVersion(versionId: number) {
  return request<Version>({
    url: `/versions/${versionId}`,
    method: 'get'
  })
}

// 创建新版本
export function createVersion(data: CreateVersionRequest) {
  return request<Version>({
    url: '/versions',
    method: 'post',
    data
  })
}

// 更新版本信息（名称、描述等）
export function updateVersion(versionId: number, data: {
  name?: string
  description?: string
  change_summary?: string
}) {
  return request<Version>({
    url: `/versions/${versionId}`,
    method: 'put',
    data
  })
}

// 删除版本
export function deleteVersion(versionId: number) {
  return request({
    url: `/versions/${versionId}`,
    method: 'delete'
  })
}

// 回滚到指定版本
export function rollbackVersion(data: RollbackRequest) {
  return request<{
    success: boolean
    new_version_id?: number
    backup_version_id?: number
  }>({
    url: '/versions/rollback',
    method: 'post',
    data
  })
}

// 发布版本
export function publishVersion(data: PublishRequest) {
  return request<Version>({
    url: '/versions/publish',
    method: 'post',
    data
  })
}

// 取消发布版本
export function unpublishVersion(versionId: number) {
  return request<Version>({
    url: `/versions/${versionId}/unpublish`,
    method: 'post'
  })
}

// 比较两个版本
export function compareVersions(versionAId: number, versionBId: number) {
  return request<VersionCompareResult>({
    url: '/versions/compare',
    method: 'get',
    params: {
      version_a: versionAId,
      version_b: versionBId
    }
  })
}

// 获取版本差异（与当前版本对比）
export function getVersionDiff(versionId: number) {
  return request<{
    current_version: Version
    target_version: Version
    diff: VersionDiff
  }>({
    url: `/versions/${versionId}/diff`,
    method: 'get'
  })
}

// 预览版本内容
export function previewVersion(versionId: number) {
  return request<{
    version: Version
    rendered_content?: string
  }>({
    url: `/versions/${versionId}/preview`,
    method: 'get'
  })
}

// 从版本创建分支
export function branchFromVersion(versionId: number, name: string) {
  return request<Version>({
    url: `/versions/${versionId}/branch`,
    method: 'post',
    data: { name }
  })
}

// 获取版本历史树
export function getVersionTree(entityType: EntityType, entityId: number) {
  return request<{
    nodes: {
      id: number
      version_number: string
      name?: string
      parent_id?: number
      is_current: boolean
      is_published: boolean
      created_at: string
    }[]
    edges: {
      source: number
      target: number
    }[]
  }>({
    url: `/versions/${entityType}/${entityId}/tree`,
    method: 'get'
  })
}

// 获取已发布版本列表
export function getPublishedVersions(entityType: EntityType, entityId: number) {
  return request<Version[]>({
    url: `/versions/${entityType}/${entityId}/published`,
    method: 'get'
  })
}

// 自动保存（创建快照）
export function autoSave(entityType: EntityType, entityId: number, content: Record<string, any>) {
  return request<{
    snapshot_id: string
    saved_at: string
  }>({
    url: `/versions/${entityType}/${entityId}/autosave`,
    method: 'post',
    data: { content }
  })
}

// 恢复自动保存
export function restoreAutoSave(entityType: EntityType, entityId: number, snapshotId: string) {
  return request<{
    content: Record<string, any>
    restored_at: string
  }>({
    url: `/versions/${entityType}/${entityId}/autosave/${snapshotId}/restore`,
    method: 'post'
  })
}

// 获取自动保存列表
export function getAutoSaves(entityType: EntityType, entityId: number) {
  return request<{
    snapshots: {
      id: string
      created_at: string
      content_preview?: string
    }[]
  }>({
    url: `/versions/${entityType}/${entityId}/autosaves`,
    method: 'get'
  })
}

// 清除自动保存
export function clearAutoSaves(entityType: EntityType, entityId: number) {
  return request({
    url: `/versions/${entityType}/${entityId}/autosaves`,
    method: 'delete'
  })
}

// 标记版本（添加标签）
export function tagVersion(versionId: number, tag: string) {
  return request<Version>({
    url: `/versions/${versionId}/tag`,
    method: 'post',
    data: { tag }
  })
}

// 移除版本标签
export function untagVersion(versionId: number, tag: string) {
  return request<Version>({
    url: `/versions/${versionId}/tag`,
    method: 'delete',
    data: { tag }
  })
}
