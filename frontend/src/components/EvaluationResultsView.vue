<template>
  <div class="evaluation-results">
    <!-- 结果概览 -->
    <div class="results-overview">
      <el-row :gutter="20">
        <el-col :span="6">
          <div class="stat-card">
            <div class="stat-icon success">
              <el-icon><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ successCount }}</div>
              <div class="stat-label">成功</div>
            </div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-card">
            <div class="stat-icon danger">
              <el-icon><CircleClose /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ failureCount }}</div>
              <div class="stat-label">失败</div>
            </div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-card">
            <div class="stat-icon primary">
              <el-icon><Timer /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ avgLatency }}ms</div>
              <div class="stat-label">平均延迟</div>
            </div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-card">
            <div class="stat-icon warning">
              <el-icon><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overallScore }}%</div>
              <div class="stat-label">综合得分</div>
            </div>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 维度得分 -->
    <div class="dimension-scores">
      <h4>维度评分</h4>
      <div class="scores-grid">
        <div 
          v-for="(score, dimension) in dimensionScores" 
          :key="dimension"
          class="dimension-item"
        >
          <div class="dimension-header">
            <span class="dimension-name">{{ getDimensionName(dimension as string) }}</span>
            <span class="dimension-value">{{ (score * 100).toFixed(1) }}%</span>
          </div>
          <el-progress 
            :percentage="score * 100" 
            :color="getScoreColor(score)"
            :stroke-width="8"
          />
        </div>
      </div>
    </div>

    <!-- 雷达图 -->
    <div class="radar-chart" ref="radarChartRef"></div>

    <!-- 详细结果表格 -->
    <div class="results-table">
      <h4>详细结果</h4>
      <el-table :data="results" stripe>
        <el-table-column type="index" label="#" width="50" />
        <el-table-column label="输入" min-width="200">
          <template #default="{ row }">
            <el-popover trigger="hover" width="400">
              <template #reference>
                <span class="truncate">{{ truncate(formatInput(row.test_case), 50) }}</span>
              </template>
              <pre class="preview-content">{{ formatInput(row.test_case) }}</pre>
            </el-popover>
          </template>
        </el-table-column>
        <el-table-column label="输出" min-width="200">
          <template #default="{ row }">
            <el-popover trigger="hover" width="400">
              <template #reference>
                <span class="truncate">{{ truncate(row.output, 50) }}</span>
              </template>
              <pre class="preview-content">{{ row.output }}</pre>
            </el-popover>
          </template>
        </el-table-column>
        <el-table-column label="预期" min-width="200">
          <template #default="{ row }">
            <el-popover trigger="hover" width="400" v-if="row.expected">
              <template #reference>
                <span class="truncate">{{ truncate(row.expected, 50) }}</span>
              </template>
              <pre class="preview-content">{{ row.expected }}</pre>
            </el-popover>
            <span v-else class="no-data">-</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'success' ? 'success' : 'danger'" size="small">
              {{ row.status === 'success' ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="得分" width="200">
          <template #default="{ row }">
            <div v-if="row.scores" class="score-badges">
              <el-tag 
                v-for="(score, key) in row.scores" 
                :key="key"
                :type="getScoreTagType(score)"
                size="small"
              >
                {{ key }}: {{ (score * 100).toFixed(0) }}%
              </el-tag>
            </div>
            <span v-else class="no-data">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row, $index }">
            <el-button size="small" text @click="viewDetail(row, $index)">
              <el-icon><View /></el-icon>
            </el-button>
            <el-button size="small" text type="primary" @click="rerunTest(row, $index)">
              <el-icon><Refresh /></el-icon>
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 版本对比 -->
    <div class="version-comparison" v-if="comparisonData">
      <h4>版本对比</h4>
      <div class="comparison-chart" ref="comparisonChartRef"></div>
    </div>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="评测详情" width="800px">
      <div v-if="selectedResult" class="result-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="测试编号">{{ selectedIndex + 1 }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="selectedResult.status === 'success' ? 'success' : 'danger'">
              {{ selectedResult.status }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>
        
        <div class="detail-section">
          <h5>输入</h5>
          <pre>{{ formatInput(selectedResult.test_case) }}</pre>
        </div>
        
        <div class="detail-section">
          <h5>渲染后的提示词</h5>
          <pre>{{ selectedResult.input }}</pre>
        </div>
        
        <div class="detail-section">
          <h5>模型输出</h5>
          <pre>{{ selectedResult.output }}</pre>
        </div>
        
        <div class="detail-section" v-if="selectedResult.expected">
          <h5>预期输出</h5>
          <pre>{{ selectedResult.expected }}</pre>
        </div>
        
        <div class="detail-section" v-if="selectedResult.scores">
          <h5>评分详情</h5>
          <el-descriptions :column="3" border>
            <el-descriptions-item 
              v-for="(score, key) in selectedResult.scores" 
              :key="key"
              :label="getDimensionName(key as string)"
            >
              <el-progress 
                :percentage="score * 100" 
                :color="getScoreColor(score)"
                :show-text="true"
              />
            </el-descriptions-item>
          </el-descriptions>
        </div>
        
        <div class="detail-section" v-if="selectedResult.error">
          <h5>错误信息</h5>
          <el-alert type="error" :closable="false">
            {{ selectedResult.error }}
          </el-alert>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { 
  CircleCheck, CircleClose, Timer, TrendCharts, View, Refresh 
} from '@element-plus/icons-vue'
import * as echarts from 'echarts'

interface EvaluationResult {
  test_case: any
  input?: string
  output?: string
  expected?: string
  status: 'success' | 'error'
  scores?: Record<string, number>
  error?: string
}

interface Props {
  results: EvaluationResult[]
  aggregateScores?: Record<string, number>
  comparisonData?: any
}

const props = defineProps<Props>()
const emit = defineEmits(['rerun', 'view-detail'])

// Refs for charts
const radarChartRef = ref<HTMLElement | null>(null)
const comparisonChartRef = ref<HTMLElement | null>(null)
let radarChart: echarts.ECharts | null = null
let comparisonChart: echarts.ECharts | null = null

// State
const detailDialogVisible = ref(false)
const selectedResult = ref<EvaluationResult | null>(null)
const selectedIndex = ref(0)

// Computed
const successCount = computed(() => 
  props.results.filter(r => r.status === 'success').length
)

const failureCount = computed(() => 
  props.results.filter(r => r.status === 'error').length
)

const avgLatency = computed(() => {
  // Placeholder - would be calculated from actual latency data
  return 120
})

const overallScore = computed(() => {
  if (!props.aggregateScores) return 0
  const scores = Object.values(props.aggregateScores)
  if (scores.length === 0) return 0
  return ((scores.reduce((a, b) => a + b, 0) / scores.length) * 100).toFixed(1)
})

const dimensionScores = computed(() => props.aggregateScores || {})

// Dimension name mapping
const dimensionNames: Record<string, string> = {
  accuracy: '准确性',
  relevance: '相关性',
  coherence: '连贯性',
  fluency: '流畅性',
  harmlessness: '无害性',
  helpfulness: '有用性',
  semantic: '语义相似度'
}

const getDimensionName = (key: string) => dimensionNames[key] || key

// Score helpers
const getScoreColor = (score: number) => {
  if (score >= 0.8) return '#67C23A'
  if (score >= 0.6) return '#E6A23C'
  return '#F56C6C'
}

const getScoreTagType = (score: number) => {
  if (score >= 0.8) return 'success'
  if (score >= 0.6) return 'warning'
  return 'danger'
}

// Format helpers
const truncate = (text: string, length: number) => {
  if (!text) return ''
  return text.length > length ? text.slice(0, length) + '...' : text
}

const formatInput = (testCase: any) => {
  if (typeof testCase === 'string') return testCase
  if (testCase?.variables) {
    return JSON.stringify(testCase.variables, null, 2)
  }
  return JSON.stringify(testCase, null, 2)
}

// Actions
const viewDetail = (result: EvaluationResult, index: number) => {
  selectedResult.value = result
  selectedIndex.value = index
  detailDialogVisible.value = true
  emit('view-detail', { result, index })
}

const rerunTest = (result: EvaluationResult, index: number) => {
  emit('rerun', { result, index })
}

// Charts
const initRadarChart = () => {
  if (!radarChartRef.value || !props.aggregateScores) return
  
  if (radarChart) {
    radarChart.dispose()
  }
  
  radarChart = echarts.init(radarChartRef.value)
  
  const dimensions = Object.keys(props.aggregateScores)
  const values = Object.values(props.aggregateScores).map(v => v * 100)
  
  const option = {
    radar: {
      indicator: dimensions.map(d => ({
        name: getDimensionName(d),
        max: 100
      })),
      shape: 'polygon',
      splitNumber: 5,
      axisName: {
        color: '#666'
      }
    },
    series: [{
      type: 'radar',
      data: [{
        value: values,
        name: '评分',
        areaStyle: {
          color: 'rgba(64, 158, 255, 0.3)'
        },
        lineStyle: {
          color: '#409EFF'
        },
        itemStyle: {
          color: '#409EFF'
        }
      }]
    }]
  }
  
  radarChart.setOption(option)
}

const initComparisonChart = () => {
  if (!comparisonChartRef.value || !props.comparisonData) return
  
  if (comparisonChart) {
    comparisonChart.dispose()
  }
  
  comparisonChart = echarts.init(comparisonChartRef.value)
  
  const { versions, scores } = props.comparisonData
  
  const option = {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: versions
    },
    xAxis: {
      type: 'category',
      data: Object.keys(scores[0] || {}).map(k => getDimensionName(k))
    },
    yAxis: {
      type: 'value',
      max: 100
    },
    series: versions.map((version: string, idx: number) => ({
      name: version,
      type: 'bar',
      data: Object.values(scores[idx] || {}).map((v: any) => v * 100)
    }))
  }
  
  comparisonChart.setOption(option)
}

// Lifecycle
onMounted(() => {
  nextTick(() => {
    initRadarChart()
    initComparisonChart()
  })
})

watch(() => props.aggregateScores, () => {
  nextTick(initRadarChart)
}, { deep: true })

watch(() => props.comparisonData, () => {
  nextTick(initComparisonChart)
}, { deep: true })
</script>

<style scoped lang="scss">
.evaluation-results {
  .results-overview {
    margin-bottom: 24px;
    
    .stat-card {
      display: flex;
      align-items: center;
      gap: 16px;
      padding: 20px;
      background: var(--el-bg-color);
      border-radius: 8px;
      box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
      
      .stat-icon {
        width: 48px;
        height: 48px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 24px;
        
        &.success {
          background: var(--el-color-success-light-9);
          color: var(--el-color-success);
        }
        
        &.danger {
          background: var(--el-color-danger-light-9);
          color: var(--el-color-danger);
        }
        
        &.primary {
          background: var(--el-color-primary-light-9);
          color: var(--el-color-primary);
        }
        
        &.warning {
          background: var(--el-color-warning-light-9);
          color: var(--el-color-warning);
        }
      }
      
      .stat-info {
        .stat-value {
          font-size: 24px;
          font-weight: 600;
        }
        
        .stat-label {
          font-size: 13px;
          color: var(--el-text-color-secondary);
        }
      }
    }
  }
  
  .dimension-scores {
    margin-bottom: 24px;
    padding: 20px;
    background: var(--el-bg-color);
    border-radius: 8px;
    
    h4 {
      margin: 0 0 16px;
      font-size: 14px;
    }
    
    .scores-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 16px;
      
      .dimension-item {
        .dimension-header {
          display: flex;
          justify-content: space-between;
          margin-bottom: 8px;
          
          .dimension-name {
            font-size: 13px;
            color: var(--el-text-color-regular);
          }
          
          .dimension-value {
            font-weight: 600;
            font-size: 14px;
          }
        }
      }
    }
  }
  
  .radar-chart {
    height: 300px;
    margin-bottom: 24px;
    background: var(--el-bg-color);
    border-radius: 8px;
    padding: 16px;
  }
  
  .results-table {
    margin-bottom: 24px;
    
    h4 {
      margin: 0 0 16px;
      font-size: 14px;
    }
    
    .truncate {
      display: block;
      max-width: 200px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    
    .score-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }
    
    .no-data {
      color: var(--el-text-color-secondary);
    }
    
    .preview-content {
      max-height: 300px;
      overflow-y: auto;
      font-size: 12px;
      white-space: pre-wrap;
      word-break: break-all;
    }
  }
  
  .version-comparison {
    h4 {
      margin: 0 0 16px;
      font-size: 14px;
    }
    
    .comparison-chart {
      height: 300px;
      background: var(--el-bg-color);
      border-radius: 8px;
      padding: 16px;
    }
  }
  
  .result-detail {
    .detail-section {
      margin-top: 16px;
      
      h5 {
        margin: 0 0 8px;
        font-size: 13px;
        color: var(--el-text-color-secondary);
      }
      
      pre {
        padding: 12px;
        background: var(--el-fill-color-light);
        border-radius: 6px;
        font-size: 12px;
        max-height: 200px;
        overflow-y: auto;
        white-space: pre-wrap;
        word-break: break-all;
      }
    }
  }
}
</style>
