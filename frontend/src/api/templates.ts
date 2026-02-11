/**
 * Templates API Service - Industry template management
 */
import { api } from './request'
import type { ApiResponse } from '@/types'

// Types
export enum IndustryCategory {
  CUSTOMER_SERVICE = 'customer_service',
  SALES = 'sales',
  EDUCATION = 'education',
  HEALTHCARE = 'healthcare',
  FINANCE = 'finance',
  IT_SUPPORT = 'it_support',
  LEGAL = 'legal',
  HR = 'hr',
  MARKETING = 'marketing',
  GENERAL = 'general'
}

export interface IndustryTemplate {
  id: number
  name: string
  description: string
  industry: IndustryCategory
  template_type: 'agent' | 'workflow' | 'prompt' | 'combined'
  config: TemplateConfig
  prompts: TemplatePrompt[]
  workflows: TemplateWorkflow[]
  plugins: string[]
  sample_dialogues: SampleDialogue[]
  tags: string[]
  metadata: Record<string, any>
  status: 'draft' | 'published' | 'deprecated'
  version: string
  usage_count: number
  avg_rating: number
  created_at: string
  updated_at: string
}

export interface TemplateConfig {
  model?: string
  temperature?: number
  max_tokens?: number
  system_prompt?: string
  welcome_message?: string
  features?: string[]
  settings?: Record<string, any>
}

export interface TemplatePrompt {
  name: string
  content: string
  description?: string
  variables?: string[]
}

export interface TemplateWorkflow {
  name: string
  description?: string
  nodes: any[]
  edges: any[]
}

export interface SampleDialogue {
  user: string
  assistant: string
  context?: string
}

export interface UserTemplateInstance {
  id: number
  user_id: number
  template_id: number
  name: string
  customization: Record<string, any>
  agent_id?: number
  workflow_id?: number
  created_at: string
}

export interface TemplateRating {
  template_id: number
  rating: number
  comment?: string
}

// Templates API
export const templatesApi = {
  // Template Listing
  list: (params?: {
    page?: number
    page_size?: number
    industry?: IndustryCategory
    template_type?: string
    status?: string
    search?: string
    tags?: string[]
  }) => api.get<ApiResponse<{ items: IndustryTemplate[], total: number }>>('/templates', { params }),

  get: (id: number) => 
    api.get<ApiResponse<IndustryTemplate>>(`/templates/${id}`),

  // Template Discovery
  getByIndustry: (industry: IndustryCategory) => 
    api.get<ApiResponse<IndustryTemplate[]>>(`/templates/industry/${industry}`),

  getIndustries: () => 
    api.get<ApiResponse<{
      category: IndustryCategory
      name: string
      description: string
      template_count: number
      icon: string
    }[]>>('/templates/industries'),

  getRecommended: (params?: { limit?: number }) => 
    api.get<ApiResponse<IndustryTemplate[]>>('/templates/recommended', { params }),

  getFeatured: () => 
    api.get<ApiResponse<IndustryTemplate[]>>('/templates/featured'),

  search: (query: string, params?: { industry?: IndustryCategory, limit?: number }) => 
    api.get<ApiResponse<IndustryTemplate[]>>('/templates/search', { params: { query, ...params } }),

  // Template Application
  apply: (id: number, data: {
    name: string
    customization?: Record<string, any>
    create_agent?: boolean
    create_workflow?: boolean
  }) => api.post<ApiResponse<UserTemplateInstance>>(`/templates/${id}/apply`, data),

  preview: (id: number) => 
    api.get<ApiResponse<{
      template: IndustryTemplate
      preview_config: any
      sample_responses: { input: string, output: string }[]
    }>>(`/templates/${id}/preview`),

  // Rating and Feedback
  rate: (id: number, data: TemplateRating) => 
    api.post<ApiResponse<void>>(`/templates/${id}/rate`, data),

  getRatings: (id: number) => 
    api.get<ApiResponse<{
      avg_rating: number
      total_ratings: number
      distribution: Record<number, number>
      recent_comments: { rating: number, comment: string, created_at: string }[]
    }>>(`/templates/${id}/ratings`),

  // Export/Import
  export: (id: number) => 
    api.get<ApiResponse<{ data: string, filename: string }>>(`/templates/${id}/export`),

  import: (data: { template_data: string }) => 
    api.post<ApiResponse<IndustryTemplate>>('/templates/import', data),

  // User Instances
  getUserInstances: () => 
    api.get<ApiResponse<UserTemplateInstance[]>>('/templates/instances'),

  deleteInstance: (id: number) => 
    api.delete<ApiResponse<void>>(`/templates/instances/${id}`),

  // Admin Operations (for template creators)
  create: (data: Omit<IndustryTemplate, 'id' | 'usage_count' | 'avg_rating' | 'created_at' | 'updated_at'>) => 
    api.post<ApiResponse<IndustryTemplate>>('/templates', data),

  update: (id: number, data: Partial<IndustryTemplate>) => 
    api.put<ApiResponse<IndustryTemplate>>(`/templates/${id}`, data),

  delete: (id: number) => 
    api.delete<ApiResponse<void>>(`/templates/${id}`),

  publish: (id: number) => 
    api.post<ApiResponse<IndustryTemplate>>(`/templates/${id}/publish`),

  deprecate: (id: number) => 
    api.post<ApiResponse<IndustryTemplate>>(`/templates/${id}/deprecate`)
}

export default templatesApi
