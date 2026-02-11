/**
 * Evaluation API Service - Automated evaluation management
 */
import { api } from './request'
import type { ApiResponse } from '@/types'

// Types
export interface EvaluationDataset {
  id: number
  name: string
  description: string
  data_type: 'qa' | 'dialogue' | 'generation' | 'classification' | 'safety'
  samples: DatasetSample[]
  sample_count: number
  metadata: Record<string, any>
  created_at: string
  updated_at: string
}

export interface DatasetSample {
  id: string
  input: string
  expected_output?: string
  context?: string
  metadata?: Record<string, any>
}

export interface Evaluation {
  id: number
  name: string
  description: string
  agent_id: number
  dataset_id: number
  eval_type: 'accuracy' | 'relevance' | 'coherence' | 'fluency' | 'harmlessness' | 'comprehensive'
  config: EvaluationConfig
  status: 'pending' | 'running' | 'completed' | 'failed'
  progress: number
  results?: EvaluationResults
  created_at: string
  completed_at?: string
}

export interface EvaluationConfig {
  llm_as_judge?: boolean
  judge_model?: string
  metrics?: string[]
  sampling?: {
    enabled: boolean
    sample_size?: number
    random_seed?: number
  }
}

export interface EvaluationResults {
  overall_score: number
  dimension_scores: Record<string, number>
  sample_results: SampleResult[]
  statistics: {
    total_samples: number
    completed_samples: number
    avg_latency_ms: number
  }
}

export interface SampleResult {
  sample_id: string
  input: string
  expected_output?: string
  actual_output: string
  scores: Record<string, number>
  feedback?: string
}

export interface PromptEvaluation {
  id: number
  name: string
  prompt_id: number
  dataset_id: number
  versions: number[]
  status: 'pending' | 'running' | 'completed' | 'failed'
  results?: PromptEvaluationResults
  created_at: string
}

export interface PromptEvaluationResults {
  version_scores: Record<number, number>
  best_version: number
  comparison: {
    version1: number
    version2: number
    winner: number
    score_diff: number
  }[]
}

export interface ABTest {
  id: number
  name: string
  description: string
  prompt_id: number
  variant_a: number
  variant_b: number
  traffic_split: number
  status: 'active' | 'paused' | 'completed'
  results?: ABTestResults
  created_at: string
  ended_at?: string
}

export interface ABTestResults {
  variant_a_score: number
  variant_b_score: number
  winner: 'A' | 'B' | 'tie'
  confidence: number
  sample_sizes: {
    variant_a: number
    variant_b: number
  }
}

// Evaluation API
export const evaluationApi = {
  // Dataset Management
  listDatasets: (params?: {
    page?: number
    page_size?: number
    data_type?: string
    search?: string
  }) => api.get<ApiResponse<{ items: EvaluationDataset[], total: number }>>('/evaluations/datasets', { params }),

  getDataset: (id: number) => 
    api.get<ApiResponse<EvaluationDataset>>(`/evaluations/datasets/${id}`),

  createDataset: (data: Omit<EvaluationDataset, 'id' | 'sample_count' | 'created_at' | 'updated_at'>) => 
    api.post<ApiResponse<EvaluationDataset>>('/evaluations/datasets', data),

  updateDataset: (id: number, data: Partial<EvaluationDataset>) => 
    api.put<ApiResponse<EvaluationDataset>>(`/evaluations/datasets/${id}`, data),

  deleteDataset: (id: number) => 
    api.delete<ApiResponse<void>>(`/evaluations/datasets/${id}`),

  addSamples: (id: number, samples: DatasetSample[]) => 
    api.post<ApiResponse<EvaluationDataset>>(`/evaluations/datasets/${id}/samples`, { samples }),

  // Evaluation Management
  listEvaluations: (params?: {
    page?: number
    page_size?: number
    status?: string
    agent_id?: number
  }) => api.get<ApiResponse<{ items: Evaluation[], total: number }>>('/evaluations', { params }),

  getEvaluation: (id: number) => 
    api.get<ApiResponse<Evaluation>>(`/evaluations/${id}`),

  createEvaluation: (data: {
    name: string
    description?: string
    agent_id: number
    dataset_id: number
    eval_type: string
    config?: EvaluationConfig
  }) => api.post<ApiResponse<Evaluation>>('/evaluations', data),

  runEvaluation: (id: number) => 
    api.post<ApiResponse<Evaluation>>(`/evaluations/${id}/run`),

  stopEvaluation: (id: number) => 
    api.post<ApiResponse<Evaluation>>(`/evaluations/${id}/stop`),

  getResults: (id: number) => 
    api.get<ApiResponse<EvaluationResults>>(`/evaluations/${id}/results`),

  // Prompt Evaluation
  createPromptEvaluation: (data: {
    name: string
    prompt_id: number
    dataset_id: number
    versions: number[]
  }) => api.post<ApiResponse<PromptEvaluation>>('/evaluations/prompts', data),

  getPromptEvaluation: (id: number) => 
    api.get<ApiResponse<PromptEvaluation>>(`/evaluations/prompts/${id}`),

  comparePrompts: (data: {
    prompt_ids: number[]
    dataset_id: number
    sample_size?: number
  }) => api.post<ApiResponse<{
    scores: Record<number, number>
    ranking: number[]
    details: any[]
  }>>('/evaluations/prompts/compare', data),

  // A/B Testing
  listABTests: () => 
    api.get<ApiResponse<ABTest[]>>('/evaluations/ab-tests'),

  createABTest: (data: {
    name: string
    description?: string
    prompt_id: number
    variant_a: number
    variant_b: number
    traffic_split?: number
  }) => api.post<ApiResponse<ABTest>>('/evaluations/ab-tests', data),

  getABTest: (id: number) => 
    api.get<ApiResponse<ABTest>>(`/evaluations/ab-tests/${id}`),

  updateABTest: (id: number, data: { status?: string, traffic_split?: number }) => 
    api.put<ApiResponse<ABTest>>(`/evaluations/ab-tests/${id}`, data),

  getABTestResults: (id: number) => 
    api.get<ApiResponse<ABTestResults>>(`/evaluations/ab-tests/${id}/results`),

  // Metrics
  getMetrics: (params?: { agent_id?: number, date_range?: string }) => 
    api.get<ApiResponse<{
      total_evaluations: number
      avg_score: number
      score_trend: { date: string, score: number }[]
      dimension_breakdown: Record<string, number>
    }>>('/evaluations/metrics', { params })
}

export default evaluationApi
