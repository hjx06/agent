/**
 * 资产迁移 API
 * 用于智能体/工作流/提示词等资产的导入导出
 */
import request from './request'

export interface MigrationAsset {
  id: number | string
  type: 'agent' | 'workflow' | 'prompt' | 'plugin' | 'knowledge_base'
  name: string
  description?: string
  version?: string
  created_at?: string
  updated_at?: string
}

export interface ExportConfig {
  include_versions?: boolean
  include_dependencies?: boolean
  format?: 'json' | 'yaml' | 'zip'
  password?: string
}

export interface ImportConfig {
  conflict_strategy: 'skip' | 'replace' | 'rename'
  target_folder?: string
  validate_only?: boolean
}

export interface ExportRequest {
  assets: {
    type: string
    ids: (number | string)[]
  }[]
  config: ExportConfig
}

export interface ImportRequest {
  file_path: string
  config: ImportConfig
}

export interface MigrationHistory {
  id: number
  type: 'export' | 'import'
  assets_count: number
  status: 'success' | 'failed' | 'partial'
  created_at: string
  created_by: string
  details?: string
  error_message?: string
}

export interface ValidationResult {
  valid: boolean
  errors: string[]
  warnings: string[]
  assets_preview: MigrationAsset[]
}

export interface ImportResult {
  success: boolean
  imported_count: number
  skipped_count: number
  failed_count: number
  details: {
    asset_type: string
    asset_name: string
    status: 'imported' | 'skipped' | 'failed'
    message?: string
  }[]
}

// 获取可导出的资产列表
export function getExportableAssets(params?: {
  type?: string
  search?: string
  page?: number
  page_size?: number
}) {
  return request({
    url: '/assets/exportable',
    method: 'get',
    params
  })
}

// 导出资产
export function exportAssets(data: ExportRequest) {
  return request({
    url: '/assets/export',
    method: 'post',
    data,
    responseType: 'blob'
  })
}

// 上传导入文件
export function uploadImportFile(formData: FormData) {
  return request({
    url: '/assets/import/upload',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

// 验证导入文件
export function validateImportFile(fileId: string) {
  return request<ValidationResult>({
    url: `/assets/import/validate/${fileId}`,
    method: 'get'
  })
}

// 执行导入
export function executeImport(data: ImportRequest) {
  return request<ImportResult>({
    url: '/assets/import/execute',
    method: 'post',
    data
  })
}

// 获取迁移历史
export function getMigrationHistory(params?: {
  type?: 'export' | 'import'
  page?: number
  page_size?: number
}) {
  return request<{
    items: MigrationHistory[]
    total: number
  }>({
    url: '/assets/history',
    method: 'get',
    params
  })
}

// 下载导出文件
export function downloadExportedFile(historyId: number) {
  return request({
    url: `/assets/export/download/${historyId}`,
    method: 'get',
    responseType: 'blob'
  })
}

// 删除迁移历史记录
export function deleteMigrationHistory(historyId: number) {
  return request({
    url: `/assets/history/${historyId}`,
    method: 'delete'
  })
}

// 获取资产依赖关系
export function getAssetDependencies(assetType: string, assetId: number | string) {
  return request<{
    dependencies: MigrationAsset[]
    dependents: MigrationAsset[]
  }>({
    url: `/assets/dependencies/${assetType}/${assetId}`,
    method: 'get'
  })
}

// 批量导出预览
export function previewExport(data: ExportRequest) {
  return request<{
    total_size: number
    assets_count: number
    includes_dependencies: MigrationAsset[]
  }>({
    url: '/assets/export/preview',
    method: 'post',
    data
  })
}
