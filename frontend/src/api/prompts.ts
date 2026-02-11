/**
 * Prompt API Service - Prompt template management
 */
import { api } from './request'
import type { ApiResponse } from '@/types'

// Types
export interface PromptTemplate {
  id: number
  name: string
  content: string
  description: string
  category: string
  tags: string[]
  variables: PromptVariable[]
  status: 'draft' | 'published' | 'deprecated'
  version: number
  usage_count: number
  avg_rating: number
  created_at: string
  updated_at: string
}

export interface PromptVariable {
  name: string
  type: 'string' | 'number' | 'boolean' | 'array' | 'object'
  description: string
  required: boolean
  default_value?: any
}

export interface PromptVersion {
  id: number
  prompt_id: number
  version: number
  content: string
  variables: PromptVariable[]
  changelog: string
  created_at: string
}

export interface PromptTestCase {
  id: number
  prompt_id: number
  name: string
  input_variables: Record<string, any>
  expected_output?: string
  actual_output?: string
  score?: number
  created_at: string
}

export interface PromptOptimization {
  id: number
  prompt_id: number
  original_content: string
  optimized_content: string
  optimization_type: string
  improvement_score: number
  applied: boolean
  created_at: string
}

export interface PromptCreateInput {
  name: string
  content: string
  description?: string
  category?: string
  tags?: string[]
}

// Prompt API
export const promptApi = {
  // CRUD Operations
  list: (params?: {
    page?: number
    page_size?: number
    category?: string
    status?: string
    search?: string
    tags?: string[]
  }) => api.get<ApiResponse<{ items: PromptTemplate[], total: number }>>('/prompts', { params }),

  get: (id: number) => 
    api.get<ApiResponse<PromptTemplate>>(`/prompts/${id}`),

  create: (data: PromptCreateInput) => 
    api.post<ApiResponse<PromptTemplate>>('/prompts', data),

  update: (id: number, data: Partial<PromptCreateInput>) => 
    api.put<ApiResponse<PromptTemplate>>(`/prompts/${id}`, data),

  delete: (id: number) => 
    api.delete<ApiResponse<void>>(`/prompts/${id}`),

  // Rendering and Validation
  render: (id: number, variables: Record<string, any>) => 
    api.post<ApiResponse<{ rendered: string }>>(`/prompts/${id}/render`, { variables }),

  validate: (id: number, variables: Record<string, any>) => 
    api.post<ApiResponse<{ valid: boolean, errors: string[] }>>(`/prompts/${id}/validate`, { variables }),

  // Version Management
  getVersions: (id: number) => 
    api.get<ApiResponse<PromptVersion[]>>(`/prompts/${id}/versions`),

  compare: (id: number, version1: number, version2: number) => 
    api.get<ApiResponse<{ version1: PromptVersion, version2: PromptVersion, diff: any }>>(`/prompts/${id}/compare`, {
      params: { version1, version2 }
    }),

  rollback: (id: number, version: number) =>
    api.post<ApiResponse<{ success: boolean }>>(`/prompts/${id}/rollback/${version}`),

  // Test Cases
  getTestCases: (id: number) => 
    api.get<ApiResponse<PromptTestCase[]>>(`/prompts/${id}/test-cases`),

  addTestCase: (id: number, data: Omit<PromptTestCase, 'id' | 'prompt_id' | 'created_at'>) => 
    api.post<ApiResponse<PromptTestCase>>(`/prompts/${id}/test-cases`, data),

  runTestCases: (id: number) => 
    api.post<ApiResponse<PromptTestCase[]>>(`/prompts/${id}/test-cases/run`),

  // Statistics
  getStats: (id: number) => 
    api.get<ApiResponse<{
      usage_count: number
      avg_rating: number
      version_count: number
      test_case_count: number
    }>>(`/prompts/${id}/stats`),

  // Optimization
  optimize: (id: number, options?: { optimization_type?: string }) => 
    api.post<ApiResponse<PromptOptimization>>(`/prompts/${id}/optimize`, options),

  getOptimizations: (id: number) => 
    api.get<ApiResponse<PromptOptimization[]>>(`/prompts/${id}/optimizations`),

  applyOptimization: (id: number, optimizationId: number) => 
    api.post<ApiResponse<PromptTemplate>>(`/prompts/${id}/optimizations/${optimizationId}/apply`),

  // Template Discovery
  getTemplates: (category?: string) => 
    api.get<ApiResponse<PromptTemplate[]>>('/prompts/templates', { params: { category } }),

  // Categories
  getCategories: () => 
    api.get<ApiResponse<string[]>>('/prompts/categories')
}

export default promptApi
