<template>
  <div class="knowledge-container">
    <div class="knowledge-header">
      <h1>知识库管理</h1>
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon>
        创建知识库
      </el-button>
    </div>
    
    <div class="knowledge-content">
      <!-- 知识库列表 -->
      <div class="knowledge-list">
        <el-card
          v-for="kb in knowledgeBases"
          :key="kb.id"
          class="knowledge-card"
          shadow="hover"
        >
          <template #header>
            <div class="card-header">
              <span class="kb-name">{{ kb.name }}</span>
              <el-dropdown @command="(command) => handleKnowledgeCommand(command, kb)">
                <el-button type="text" size="small">
                  <el-icon><MoreFilled /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="edit">编辑</el-dropdown-item>
                    <el-dropdown-item command="delete" divided>删除</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </template>
          
          <div class="kb-info">
            <p class="kb-description">{{ kb.description || '暂无描述' }}</p>
            <div class="kb-stats">
              <el-tag size="small">{{ kb.document_count || 0 }} 个文档</el-tag>
              <span class="kb-time">{{ formatTime(kb.updated_at) }}</span>
            </div>
          </div>
          
          <div class="kb-actions">
            <el-button size="small" @click="viewDocuments(kb)">
              查看文档
            </el-button>
            <el-button type="primary" size="small" @click="uploadDocument(kb)">
              上传文档
            </el-button>
          </div>
        </el-card>
        
        <!-- 空状态 -->
        <div v-if="knowledgeBases.length === 0" class="empty-state">
          <el-empty description="暂无知识库">
            <el-button type="primary" @click="showCreateDialog = true">
              创建第一个知识库
            </el-button>
          </el-empty>
        </div>
      </div>
      
      <!-- 文档列表 -->
      <div v-if="selectedKnowledgeBase" class="documents-panel">
        <div class="panel-header">
          <h3>{{ selectedKnowledgeBase.name }} - 文档列表</h3>
          <div class="panel-actions">
            <el-button size="small" @click="selectedKnowledgeBase = null">
              关闭
            </el-button>
            <el-button type="primary" size="small" @click="uploadDocument(selectedKnowledgeBase)">
              上传文档
            </el-button>
          </div>
        </div>
        
        <div class="documents-list">
          <el-table :data="documents" style="width: 100%">
            <el-table-column prop="filename" label="文件名" />
            <el-table-column prop="size" label="大小" width="100">
              <template #default="{ row }">
                {{ formatFileSize(row.size) }}
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="getDocumentStatusType(row.status)">
                  {{ getDocumentStatusText(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="上传时间" width="180">
              <template #default="{ row }">
                {{ formatTime(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <el-button
                  type="primary"
                  size="small"
                  text
                  @click="viewDocumentDetails(row)"
                  :disabled="row.status !== 'processed'"
                >
                  查看详情
                </el-button>
                <el-button
                  type="danger"
                  size="small"
                  text
                  @click="deleteDocument(row)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
    
    <!-- 创建知识库对话框 -->
    <el-dialog
      v-model="showCreateDialog"
      title="创建知识库"
      width="500px"
    >
      <el-form
        ref="createFormRef"
        :model="createForm"
        :rules="createRules"
        label-width="80px"
      >
        <el-form-item label="名称" prop="name">
          <el-input v-model="createForm.name" placeholder="请输入知识库名称" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入知识库描述"
          />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="createKnowledgeBase">
          创建
        </el-button>
      </template>
    </el-dialog>
    
    <!-- 编辑知识库对话框 -->
    <el-dialog
      v-model="showEditDialog"
      title="编辑知识库"
      width="500px"
    >
      <el-form
        ref="editFormRef"
        :model="editForm"
        :rules="createRules"
        label-width="80px"
      >
        <el-form-item label="名称" prop="name">
          <el-input v-model="editForm.name" placeholder="请输入知识库名称" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入知识库描述"
          />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" :loading="updating" @click="updateKnowledgeBase">
          保存
        </el-button>
      </template>
    </el-dialog>
    
    <!-- 文件上传对话框 -->
    <el-dialog
      v-model="showUploadDialog"
      title="上传文档"
      width="700px"
    >
      <!-- 先设置切片策略 -->
      <div class="chunk-strategy-section">
        <h4 style="margin: 0 0 15px 0; color: #303133;">
          <el-icon style="vertical-align: middle;"><Setting /></el-icon>
          切片策略设置
        </h4>
        <el-form :model="uploadOptions" label-width="120px">
          <el-form-item label="切片方式">
            <el-radio-group v-model="uploadOptions.chunk_strategy" size="default">
              <el-radio label="recursive" border>递归切片（推荐）</el-radio>
              <el-radio label="character" border>字符切片</el-radio>
              <el-radio label="token" border>Token切片</el-radio>
            </el-radio-group>
            <div class="strategy-description">
              <template v-if="uploadOptions.chunk_strategy === 'recursive'">
                智能递归切分，保持语义完整性，适合大多数文档
              </template>
              <template v-else-if="uploadOptions.chunk_strategy === 'character'">
                按字符数固定切分，简单快速，适合结构化文本
              </template>
              <template v-else-if="uploadOptions.chunk_strategy === 'token'">
                按Token数切分，适合需要精确控制模型输入的场景
              </template>
            </div>
          </el-form-item>
          
          <el-form-item label="分块大小">
            <el-slider
              v-model="uploadOptions.chunk_size"
              :min="200"
              :max="4000"
              :step="100"
              :marks="chunkSizeMarks"
              show-input
              style="width: 100%"
            />
            <div class="param-hint">字符数，建议 500-2000</div>
          </el-form-item>
          
          <el-form-item label="重叠大小">
            <el-slider
              v-model="uploadOptions.chunk_overlap"
              :min="0"
              :max="500"
              :step="50"
              :marks="chunkOverlapMarks"
              show-input
              style="width: 100%"
            />
            <div class="param-hint">字符数，建议 100-300</div>
          </el-form-item>
        </el-form>
      </div>
      
      <el-divider />
      
      <!-- 再选择文件 -->
      <div style="margin-top: 20px;">
        <h4 style="margin: 0 0 15px 0; color: #303133;">
          <el-icon style="vertical-align: middle;"><Upload /></el-icon>
          选择文档
        </h4>
        <el-upload
          ref="uploadRef"
          class="upload-demo"
          drag
          multiple
          :auto-upload="false"
          :on-change="handleFileChange"
          :file-list="fileList"
        >
          <el-icon class="el-icon--upload"><upload-filled /></el-icon>
          <div class="el-upload__text">
            将文件拖到此处，或<em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
              支持 txt, pdf, doc, docx, md 格式文件，单个文件不超过 10MB
            </div>
          </template>
        </el-upload>
      </div>
      
      <template #footer>
        <el-button @click="showUploadDialog = false">取消</el-button>
        <el-button
          type="primary"
          :loading="uploading"
          :disabled="fileList.length === 0"
          @click="handleUpload"
        >
          上传
        </el-button>
      </template>
    </el-dialog>

    <!-- 文档详情对话框 -->
    <el-dialog
      v-model="showDocumentDialog"
      title="文档详情"
      width="80%"
      top="5vh"
    >
      <div v-if="currentDocument" class="document-details">
        <div class="document-info">
          <h3>{{ currentDocument.filename }}</h3>
          <div class="document-meta">
            <el-tag>{{ formatFileSize(currentDocument.size) }}</el-tag>
            <el-tag :type="getDocumentStatusType(currentDocument.status)">
              {{ getDocumentStatusText(currentDocument.status) }}
            </el-tag>
            <span class="upload-time">上传时间：{{ formatTime(currentDocument.created_at) }}</span>
          </div>
        </div>
        
        <el-divider />
        
        <div class="document-chunks">
          <h4>文档分段内容</h4>
          <div v-if="documentChunks.length === 0 && !loadingChunks" class="empty-chunks">
            <el-empty description="暂无分段内容" />
          </div>
          <div v-else-if="loadingChunks" class="loading-chunks">
            <el-skeleton :rows="3" animated />
          </div>
          <div v-else class="chunks-list">
            <el-card
              v-for="(chunk, index) in documentChunks"
              :key="chunk.id"
              class="chunk-card"
              shadow="hover"
            >
              <template #header>
                <div class="chunk-header">
                  <span class="chunk-title">分段 {{ index + 1 }}</span>
                  <el-tag size="small">{{ chunk.content.length }} 字符</el-tag>
                </div>
              </template>
              <div class="chunk-content">
                {{ chunk.content }}
              </div>
              <div v-if="chunk.metadata" class="chunk-metadata">
                <el-divider content-position="left">元数据</el-divider>
                <pre class="metadata-content">{{ JSON.stringify(chunk.metadata, null, 2) }}</pre>
              </div>
            </el-card>
          </div>
        </div>
      </div>
      
      <template #footer>
        <el-button @click="showDocumentDialog = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { Plus, MoreFilled, UploadFilled, Setting, Upload } from '@element-plus/icons-vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import { formatTime, formatFileSize, getDocumentStatusColor, getDocumentStatusText } from '@/utils'
import type { KnowledgeBase, Document, ChunkStrategy } from '@/types'
import { CHUNK_STRATEGIES } from '@/types'

const knowledgeStore = useKnowledgeStore()

const showCreateDialog = ref(false)
const showEditDialog = ref(false)
const showUploadDialog = ref(false)
const showDocumentDialog = ref(false)
const creating = ref(false)
const updating = ref(false)
const uploading = ref(false)
const loadingChunks = ref(false)
const selectedKnowledgeBase = ref<KnowledgeBase | null>(null)
const currentEditingKB = ref<KnowledgeBase | null>(null)
const currentDocument = ref<Document | null>(null)
const documentChunks = ref<any[]>([])
const fileList = ref<UploadFile[]>([])

const createFormRef = ref<FormInstance>()
const editFormRef = ref<FormInstance>()
const uploadRef = ref()

// 切片策略配置
const chunkStrategies = CHUNK_STRATEGIES
const uploadOptions = reactive({
  chunk_strategy: 'recursive' as ChunkStrategy,
  chunk_size: 1000,
  chunk_overlap: 200
})

const chunkSizeMarks = {
  500: '500',
  1000: '1000',
  2000: '2000',
  3000: '3000'
}

const chunkOverlapMarks = {
  0: '0',
  100: '100',
  200: '200',
  300: '300',
  500: '500'
}

const currentStrategyDescription = computed(() => {
  const strategy = chunkStrategies.find(s => s.value === uploadOptions.chunk_strategy)
  return strategy?.description || ''
})

const createForm = reactive({
  name: '',
  description: ''
})

const editForm = reactive({
  name: '',
  description: ''
})

const createRules: FormRules = {
  name: [
    { required: true, message: '请输入知识库名称', trigger: 'blur' },
    { min: 2, max: 50, message: '名称长度在2-50个字符', trigger: 'blur' }
  ]
}

const knowledgeBases = computed(() => knowledgeStore.knowledgeBases)
const documents = computed(() => knowledgeStore.documents)

onMounted(() => {
  knowledgeStore.loadKnowledgeBases()
})

const handleKnowledgeCommand = (command: string, kb: KnowledgeBase) => {
  switch (command) {
    case 'edit':
      editKnowledgeBase(kb)
      break
    case 'delete':
      deleteKnowledgeBase(kb)
      break
  }
}

const createKnowledgeBase = async () => {
  if (!createFormRef.value) return
  
  try {
    await createFormRef.value.validate()
    creating.value = true
    
    await knowledgeStore.createKnowledgeBase(createForm)
    ElMessage.success('创建成功')
    showCreateDialog.value = false
    
    // 重置表单
    createForm.name = ''
    createForm.description = ''
  } catch (error) {
    console.error('创建失败:', error)
  } finally {
    creating.value = false
  }
}

const editKnowledgeBase = (kb: KnowledgeBase) => {
  currentEditingKB.value = kb
  editForm.name = kb.name
  editForm.description = kb.description || ''
  showEditDialog.value = true
}

const updateKnowledgeBase = async () => {
  if (!editFormRef.value || !currentEditingKB.value) return
  
  try {
    await editFormRef.value.validate()
    updating.value = true
    
    await knowledgeStore.updateKnowledgeBase(currentEditingKB.value.id, editForm)
    ElMessage.success('更新成功')
    showEditDialog.value = false
  } catch (error) {
    console.error('更新失败:', error)
  } finally {
    updating.value = false
  }
}

const deleteKnowledgeBase = async (kb: KnowledgeBase) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除知识库 "${kb.name}" 吗？此操作不可恢复。`,
      '确认删除',
      { type: 'warning' }
    )
    
    await knowledgeStore.deleteKnowledgeBase(kb.id)
    ElMessage.success('删除成功')
    
    // 如果当前选中的知识库被删除，关闭文档面板
    if (selectedKnowledgeBase.value?.id === kb.id) {
      selectedKnowledgeBase.value = null
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const viewDocuments = async (kb: KnowledgeBase) => {
  selectedKnowledgeBase.value = kb
  await knowledgeStore.loadDocuments(kb.id)
}

const uploadDocument = (kb: KnowledgeBase) => {
  selectedKnowledgeBase.value = kb
  showUploadDialog.value = true
  fileList.value = []
}

const handleFileChange = (file: UploadFile) => {
  // 文件类型验证
  const allowedTypes = ['txt', 'pdf', 'doc', 'docx', 'md']
  const fileExtension = file.name.split('.').pop()?.toLowerCase()
  
  if (!fileExtension || !allowedTypes.includes(fileExtension)) {
    ElMessage.error('不支持的文件类型')
    return false
  }
  
  // 文件大小验证（10MB）
  if (file.size && file.size > 10 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 10MB')
    return false
  }
  
  return true
}

const handleUpload = async () => {
  if (!selectedKnowledgeBase.value || fileList.value.length === 0) return
  
  uploading.value = true
  
  try {
    for (const file of fileList.value) {
      if (file.raw) {
        await knowledgeStore.uploadDocument(
          selectedKnowledgeBase.value.id, 
          file.raw,
          {
            chunk_strategy: uploadOptions.chunk_strategy,
            chunk_size: uploadOptions.chunk_size,
            chunk_overlap: uploadOptions.chunk_overlap
          }
        )
      }
    }
    
    ElMessage.success('上传成功')
    showUploadDialog.value = false
    fileList.value = []
    
    // 刷新文档列表
    if (selectedKnowledgeBase.value) {
      await knowledgeStore.loadDocuments(selectedKnowledgeBase.value.id)
    }
  } catch (error) {
    ElMessage.error('上传失败')
  } finally {
    uploading.value = false
  }
}

const viewDocumentDetails = async (document: Document) => {
  currentDocument.value = document
  showDocumentDialog.value = true
  loadingChunks.value = true
  documentChunks.value = []
  
  try {
    // 调用API获取文档分段内容
    const chunks = await knowledgeStore.getDocumentChunks(document.id)
    documentChunks.value = chunks
  } catch (error) {
    console.error('获取文档分段失败:', error)
    ElMessage.error('获取文档分段内容失败')
  } finally {
    loadingChunks.value = false
  }
}

const deleteDocument = async (document: Document) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除文档 "${document.filename}" 吗？`,
      '确认删除',
      { type: 'warning' }
    )
    
    await knowledgeStore.deleteDocument(document.knowledge_base_id, document.id)
    ElMessage.success('删除成功')
    
    // 刷新文档列表
    if (selectedKnowledgeBase.value) {
      await knowledgeStore.loadDocuments(selectedKnowledgeBase.value.id)
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const getDocumentStatusType = (status: string) => {
  switch (status) {
    case 'processed':
      return 'success'
    case 'processing':
      return 'warning'
    case 'failed':
      return 'danger'
    default:
      return 'info'
  }
}
</script>

<style scoped>
.knowledge-container {
  padding: 20px 24px;
  max-width: 1200px;
  margin: 0 auto;
  /* 深蓝底叠加橙色高光，贴近物流海报配色 */
  background:
    radial-gradient(circle at 80% 0%, rgba(255, 141, 33, 0.32) 0, transparent 55%),
    radial-gradient(circle at 0% 100%, rgba(255, 141, 33, 0.18) 0, transparent 55%),
    linear-gradient(135deg, #050910 0%, #0b1220 45%, #050910 100%);
  border-radius: 16px;
}

.knowledge-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding: 12px 16px 16px;
  background: linear-gradient(90deg, rgba(15, 23, 42, 0.96) 0%, rgba(29, 78, 216, 0.45) 40%, rgba(255, 158, 62, 0.9) 100%);
  border-radius: 12px;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.75);
}

.knowledge-header h1 {
  margin: 0;
  color: #f9fafb;
}

.knowledge-content {
  display: flex;
  gap: 20px;
  margin-top: 8px;
}

.knowledge-list {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.knowledge-card {
  height: fit-content;
  background: rgba(15, 23, 42, 0.96);
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.45);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.85);
  color: #e5e9f0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.kb-name {
  font-weight: 600;
  font-size: 16px;
  color: #f9fafb;
}

.kb-info {
  margin-bottom: 15px;
}

.kb-description {
  color: #9ca3af;
  margin: 0 0 10px 0;
  line-height: 1.5;
}

.kb-stats {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.kb-time {
  font-size: 12px;
  color: #94a3b8;
}

.kb-actions {
  display: flex;
  gap: 10px;
}

.empty-state {
  grid-column: 1 / -1;
  text-align: center;
  padding: 40px;
  color: #e5e9f0;
}

.documents-panel {
  width: 500px;
  background: rgba(10, 19, 40, 0.96);
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.45);
  height: fit-content;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.85);
}

.panel-header {
  padding: 16px 20px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.45);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.panel-header h3 {
  margin: 0;
  font-size: 16px;
  color: #f9fafb;
}

.panel-actions {
  display: flex;
  gap: 10px;
}

.documents-list {
  padding: 20px;
}

.upload-demo {
  width: 100%;
}

/* 文档详情弹窗样式 */
.document-details {
  max-height: 70vh;
  overflow-y: auto;
}

.document-info h3 {
  margin: 0 0 15px 0;
  color: #f9fafb;
  font-size: 18px;
}

.document-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.upload-time {
  color: #9ca3af;
  font-size: 14px;
}

.document-chunks h4 {
  margin: 0 0 15px 0;
  color: #e5e9f0;
  font-size: 16px;
}

.chunks-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
  max-height: 50vh;
  overflow-y: auto;
}

.chunk-card {
  border: 1px solid rgba(148, 163, 184, 0.45);
}

.chunk-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chunk-title {
  font-weight: 600;
  color: #333;
}

.chunk-content {
  line-height: 1.6;
  color: #555;
  white-space: pre-wrap;
  word-break: break-word;
  margin-bottom: 10px;
}

.chunk-metadata {
  margin-top: 10px;
}

.metadata-content {
  background: #f5f5f5;
  padding: 10px;
  border-radius: 4px;
  font-size: 12px;
  color: #666;
  margin: 0;
  overflow-x: auto;
}

.empty-chunks,
.loading-chunks {
  text-align: center;
  padding: 40px 20px;
}

/* 切片策略选择样式 */
.chunk-strategy-section {
  margin-top: 20px;
  padding: 20px;
  background: #f5f7fa;
  border-radius: 8px;
  border: 1px solid #e4e7ed;
}

.chunk-strategy-section :deep(.el-divider__text) {
  color: #303133;
  font-size: 14px;
  font-weight: 600;
}

.chunk-strategy-section :deep(.el-form-item__label) {
  color: #606266;
  font-weight: 500;
}

.chunk-strategy-section :deep(.el-radio-group) {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.chunk-strategy-section :deep(.el-radio.is-bordered) {
  margin-right: 0;
  margin-bottom: 10px;
}

.strategy-description {
  margin-top: 12px;
  padding: 12px 16px;
  background: #ecf5ff;
  border-left: 3px solid #409eff;
  border-radius: 4px;
  color: #606266;
  font-size: 13px;
  line-height: 1.6;
}

.param-hint {
  margin-top: 8px;
  color: #909399;
  font-size: 12px;
}

.chunk-strategy-section :deep(.el-slider) {
  padding: 0 10px;
}
</style>