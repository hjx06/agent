<template>
  <div class="batch-evaluation">
    <!-- 头部操作栏 -->
    <div class="evaluation-header">
      <h3>批量评测</h3>
      <div class="header-actions">
        <el-button @click="showDatasetDialog">
          <el-icon><Document /></el-icon>
          管理数据集
        </el-button>
        <el-button type="primary" @click="showCreateDialog">
          <el-icon><Plus /></el-icon>
          新建评测
        </el-button>
      </div>
    </div>

    <!-- 评测任务列表 -->
    <el-table :data="evaluations" v-loading="loading">
      <el-table-column prop="name" label="评测名称" min-width="180">
        <template #default="{ row }">
          <div class="task-name">
            <span>{{ row.name }}</span>
            <el-tag v-if="row.is_comparison" size="small" type="warning">对比</el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="agent_name" label="评测对象" width="150" />
      <el-table-column prop="dataset_name" label="数据集" width="150" />
      <el-table-column prop="status" label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)" size="small">
            {{ getStatusText(row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="进度" width="180">
        <template #default="{ row }">
          <el-progress
            :percentage="row.progress || 0"
            :status="row.status === 'completed' ? 'success' : row.status === 'failed' ? 'exception' : ''"
          />
        </template>
      </el-table-column>
      <el-table-column label="得分" width="100">
        <template #default="{ row }">
          <span v-if="row.score !== undefined" class="score" :class="getScoreClass(row.score)">
            {{ row.score.toFixed(1) }}
          </span>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160">
        <template #default="{ row }">
          {{ formatDate(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 'pending'"
            size="small"
            type="primary"
            text
            @click="startEvaluation(row)"
          >
            开始
          </el-button>
          <el-button
            v-if="row.status === 'running'"
            size="small"
            type="warning"
            text
            @click="stopEvaluation(row)"
          >
            停止
          </el-button>
          <el-button
            v-if="row.status === 'completed'"
            size="small"
            type="success"
            text
            @click="viewResults(row)"
          >
            结果
          </el-button>
          <el-button size="small" text @click="deleteEvaluation(row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建评测对话框 -->
    <el-dialog v-model="createDialogVisible" title="新建评测任务" width="600px">
      <el-form
        ref="createFormRef"
        :model="newEvaluation"
        :rules="createRules"
        label-width="100px"
      >
        <el-form-item label="评测名称" prop="name">
          <el-input v-model="newEvaluation.name" placeholder="输入评测名称" />
        </el-form-item>
        
        <el-form-item label="评测类型" prop="type">
          <el-radio-group v-model="newEvaluation.type">
            <el-radio label="single">单版本评测</el-radio>
            <el-radio label="comparison">版本对比</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="评测对象" prop="agent_id">
          <el-select v-model="newEvaluation.agent_id" placeholder="选择智能体" filterable>
            <el-option
              v-for="agent in agents"
              :key="agent.id"
              :label="agent.name"
              :value="agent.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item v-if="newEvaluation.type === 'comparison'" label="对比版本" prop="version_ids">
          <el-select
            v-model="newEvaluation.version_ids"
            multiple
            placeholder="选择要对比的版本（至少2个）"
          >
            <el-option
              v-for="version in agentVersions"
              :key="version.id"
              :label="`v${version.version} - ${version.description || ''}`"
              :value="version.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="测试数据集" prop="dataset_id">
          <el-select v-model="newEvaluation.dataset_id" placeholder="选择数据集" filterable>
            <el-option
              v-for="dataset in datasets"
              :key="dataset.id"
              :label="`${dataset.name} (${dataset.item_count}条)`"
              :value="dataset.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="评测维度" prop="dimensions">
          <el-checkbox-group v-model="newEvaluation.dimensions">
            <el-checkbox label="accuracy">准确性</el-checkbox>
            <el-checkbox label="relevance">相关性</el-checkbox>
            <el-checkbox label="fluency">流畅性</el-checkbox>
            <el-checkbox label="safety">安全性</el-checkbox>
            <el-checkbox label="latency">响应速度</el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item label="并发数">
          <el-input-number v-model="newEvaluation.concurrency" :min="1" :max="10" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="createEvaluation" :loading="creating">
          创建
        </el-button>
      </template>
    </el-dialog>

    <!-- 数据集管理对话框 -->
    <el-dialog v-model="datasetDialogVisible" title="数据集管理" width="800px">
      <div class="dataset-manager">
        <div class="dataset-actions">
          <el-button type="primary" size="small" @click="showUploadDataset">
            <el-icon><Upload /></el-icon>
            上传数据集
          </el-button>
        </div>

        <el-table :data="datasets" size="small">
          <el-table-column prop="name" label="名称" min-width="150" />
          <el-table-column prop="description" label="描述" min-width="200" />
          <el-table-column prop="item_count" label="数据量" width="100" />
          <el-table-column prop="created_at" label="创建时间" width="160">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150">
            <template #default="{ row }">
              <el-button size="small" text @click="previewDataset(row)">预览</el-button>
              <el-button size="small" text type="danger" @click="deleteDataset(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>

    <!-- 上传数据集对话框 -->
    <el-dialog v-model="uploadDialogVisible" title="上传数据集" width="500px">
      <el-form :model="newDataset" label-width="100px">
        <el-form-item label="数据集名称" required>
          <el-input v-model="newDataset.name" placeholder="输入数据集名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="newDataset.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="数据文件" required>
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            accept=".json,.csv,.xlsx"
            :limit="1"
            :on-change="handleFileChange"
          >
            <template #trigger>
              <el-button type="primary">选择文件</el-button>
            </template>
            <template #tip>
              <div class="upload-tip">
                支持 JSON、CSV、Excel 格式。JSON 格式：[{"input": "...", "expected_output": "..."}]
              </div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="uploadDataset" :loading="uploading">
          上传
        </el-button>
      </template>
    </el-dialog>

    <!-- 评测结果对话框 -->
    <el-dialog
      v-model="resultsDialogVisible"
      :title="`评测结果: ${selectedEvaluation?.name}`"
      width="90%"
      fullscreen
    >
      <EvaluationResultsView
        v-if="selectedEvaluation"
        :evaluation-id="selectedEvaluation.id"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Document, Upload } from '@element-plus/icons-vue'
import EvaluationResultsView from './EvaluationResultsView.vue'

// State
const loading = ref(false)
const evaluations = ref<any[]>([])
const agents = ref<any[]>([])
const agentVersions = ref<any[]>([])
const datasets = ref<any[]>([])

// Create evaluation
const createDialogVisible = ref(false)
const createFormRef = ref<FormInstance>()
const creating = ref(false)
const newEvaluation = reactive({
  name: '',
  type: 'single',
  agent_id: null as number | null,
  version_ids: [] as number[],
  dataset_id: null as number | null,
  dimensions: ['accuracy', 'relevance', 'fluency'],
  concurrency: 3
})

const createRules: FormRules = {
  name: [{ required: true, message: '请输入评测名称', trigger: 'blur' }],
  agent_id: [{ required: true, message: '请选择智能体', trigger: 'change' }],
  dataset_id: [{ required: true, message: '请选择数据集', trigger: 'change' }],
  dimensions: [{ type: 'array', min: 1, message: '请选择至少一个评测维度', trigger: 'change' }]
}

// Dataset management
const datasetDialogVisible = ref(false)
const uploadDialogVisible = ref(false)
const uploading = ref(false)
const newDataset = reactive({
  name: '',
  description: '',
  file: null as File | null
})

// Results
const resultsDialogVisible = ref(false)
const selectedEvaluation = ref<any>(null)

// Watch agent change to load versions
watch(() => newEvaluation.agent_id, async (agentId) => {
  if (agentId) {
    try {
      const response = await fetch(`/api/agents/${agentId}/versions`)
      const data = await response.json()
      agentVersions.value = data.versions || []
    } catch (error) {
      console.error('Failed to fetch versions:', error)
    }
  }
})

// Methods
const fetchEvaluations = async () => {
  loading.value = true
  try {
    const response = await fetch('/api/evaluations')
    const data = await response.json()
    evaluations.value = data.evaluations || []
  } catch (error) {
    console.error('Failed to fetch evaluations:', error)
  } finally {
    loading.value = false
  }
}

const fetchAgents = async () => {
  try {
    const response = await fetch('/api/agents')
    const data = await response.json()
    agents.value = data.agents || []
  } catch (error) {
    console.error('Failed to fetch agents:', error)
  }
}

const fetchDatasets = async () => {
  try {
    const response = await fetch('/api/evaluation-datasets')
    const data = await response.json()
    datasets.value = data.datasets || []
  } catch (error) {
    console.error('Failed to fetch datasets:', error)
  }
}

const showCreateDialog = () => {
  Object.assign(newEvaluation, {
    name: '',
    type: 'single',
    agent_id: null,
    version_ids: [],
    dataset_id: null,
    dimensions: ['accuracy', 'relevance', 'fluency'],
    concurrency: 3
  })
  createDialogVisible.value = true
}

const createEvaluation = async () => {
  if (!createFormRef.value) return
  
  const valid = await createFormRef.value.validate().catch(() => false)
  if (!valid) return
  
  creating.value = true
  try {
    const response = await fetch('/api/evaluations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...newEvaluation,
        is_comparison: newEvaluation.type === 'comparison'
      })
    })
    
    const result = await response.json()
    
    if (result.id) {
      ElMessage.success('评测任务创建成功')
      createDialogVisible.value = false
      fetchEvaluations()
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '创建失败')
  } finally {
    creating.value = false
  }
}

const startEvaluation = async (evaluation: any) => {
  try {
    const response = await fetch(`/api/evaluations/${evaluation.id}/start`, {
      method: 'POST'
    })
    const result = await response.json()
    
    if (result.success) {
      ElMessage.success('评测已开始')
      evaluation.status = 'running'
      // Poll for updates
      pollEvaluationStatus(evaluation.id)
    }
  } catch (error) {
    ElMessage.error('启动评测失败')
  }
}

const pollEvaluationStatus = (evaluationId: number) => {
  const interval = setInterval(async () => {
    try {
      const response = await fetch(`/api/evaluations/${evaluationId}`)
      const data = await response.json()
      
      const evaluation = evaluations.value.find(e => e.id === evaluationId)
      if (evaluation) {
        evaluation.status = data.status
        evaluation.progress = data.progress
        evaluation.score = data.score
        
        if (data.status === 'completed' || data.status === 'failed') {
          clearInterval(interval)
        }
      }
    } catch (error) {
      clearInterval(interval)
    }
  }, 2000)
}

const stopEvaluation = async (evaluation: any) => {
  await ElMessageBox.confirm('确定要停止此评测任务吗？', '提示')
  
  try {
    await fetch(`/api/evaluations/${evaluation.id}/stop`, { method: 'POST' })
    evaluation.status = 'stopped'
    ElMessage.success('评测已停止')
  } catch (error) {
    ElMessage.error('停止失败')
  }
}

const viewResults = (evaluation: any) => {
  selectedEvaluation.value = evaluation
  resultsDialogVisible.value = true
}

const deleteEvaluation = async (evaluation: any) => {
  await ElMessageBox.confirm('确定要删除此评测任务吗？', '提示', { type: 'warning' })
  
  try {
    await fetch(`/api/evaluations/${evaluation.id}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    fetchEvaluations()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// Dataset methods
const showDatasetDialog = () => {
  datasetDialogVisible.value = true
}

const showUploadDataset = () => {
  Object.assign(newDataset, { name: '', description: '', file: null })
  uploadDialogVisible.value = true
}

const handleFileChange = (uploadFile: any) => {
  newDataset.file = uploadFile.raw
}

const uploadDataset = async () => {
  if (!newDataset.name || !newDataset.file) {
    ElMessage.warning('请填写名称并选择文件')
    return
  }
  
  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('name', newDataset.name)
    formData.append('description', newDataset.description)
    formData.append('file', newDataset.file)
    
    const response = await fetch('/api/evaluation-datasets', {
      method: 'POST',
      body: formData
    })
    
    const result = await response.json()
    
    if (result.id) {
      ElMessage.success('数据集上传成功')
      uploadDialogVisible.value = false
      fetchDatasets()
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

const previewDataset = async (dataset: any) => {
  // Could open a preview dialog
  ElMessage.info(`数据集 "${dataset.name}" 包含 ${dataset.item_count} 条数据`)
}

const deleteDataset = async (dataset: any) => {
  await ElMessageBox.confirm('确定要删除此数据集吗？', '提示', { type: 'warning' })
  
  try {
    await fetch(`/api/evaluation-datasets/${dataset.id}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    fetchDatasets()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// Helpers
const formatDate = (dateStr: string) => {
  return new Date(dateStr).toLocaleString('zh-CN')
}

const getStatusType = (status: string) => {
  const types: Record<string, string> = {
    pending: 'info',
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    stopped: 'info'
  }
  return types[status] || 'info'
}

const getStatusText = (status: string) => {
  const texts: Record<string, string> = {
    pending: '待执行',
    running: '运行中',
    completed: '已完成',
    failed: '失败',
    stopped: '已停止'
  }
  return texts[status] || status
}

const getScoreClass = (score: number) => {
  if (score >= 80) return 'high'
  if (score >= 60) return 'medium'
  return 'low'
}

// Lifecycle
onMounted(() => {
  fetchEvaluations()
  fetchAgents()
  fetchDatasets()
})
</script>

<style scoped lang="scss">
.batch-evaluation {
  padding: 20px;
  
  .evaluation-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
    
    h3 {
      margin: 0;
      font-size: 18px;
    }
    
    .header-actions {
      display: flex;
      gap: 12px;
    }
  }
  
  .task-name {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  
  .score {
    font-weight: 600;
    font-size: 16px;
    
    &.high { color: var(--el-color-success); }
    &.medium { color: var(--el-color-warning); }
    &.low { color: var(--el-color-danger); }
  }
  
  .dataset-manager {
    .dataset-actions {
      margin-bottom: 16px;
    }
  }
  
  .upload-tip {
    margin-top: 8px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
}
</style>
