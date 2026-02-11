<template>
  <div class="mcp-tool-market">
    <!-- 头部 -->
    <div class="market-header">
      <div class="search-box">
        <el-input
          v-model="searchQuery"
          placeholder="搜索 MCP 工具..."
          prefix-icon="Search"
          clearable
        />
      </div>
      <div class="header-actions">
        <el-button @click="refreshTools">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="showAddServer">
          <el-icon><Plus /></el-icon>
          添加服务器
        </el-button>
      </div>
    </div>

    <!-- 分类标签 -->
    <div class="category-tabs">
      <el-tag
        v-for="cat in categories"
        :key="cat.value"
        :type="selectedCategory === cat.value ? 'primary' : 'info'"
        :effect="selectedCategory === cat.value ? 'dark' : 'plain'"
        @click="selectedCategory = cat.value"
        class="category-tag"
      >
        <el-icon><component :is="cat.icon" /></el-icon>
        {{ cat.label }}
        <span class="count">{{ getCategoryCount(cat.value) }}</span>
      </el-tag>
    </div>

    <!-- 工具列表 -->
    <div class="tools-list" v-loading="loading">
      <el-table :data="filteredTools" style="width: 100%">
        <el-table-column label="工具" min-width="220">
          <template #header>
            <div class="table-header-with-icon">
              <el-icon><Tools /></el-icon>
              <span>工具</span>
            </div>
          </template>
          <template #default="{ row }">
            <div class="tool-row">
              <div class="tool-icon" :class="row.category">
                <el-icon :size="20"><component :is="getToolIcon(row.category)" /></el-icon>
              </div>
              <div class="tool-row-info">
                <div class="tool-name">{{ row.name }}</div>
                <div class="tool-desc">{{ row.description || '暂无描述' }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="服务器" min-width="160">
          <template #default="{ row }">
            <span class="server-name">
              <el-icon><Connection /></el-icon>
              {{ row.server_name || '-' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="row.status === 'available' ? 'success' : 'info'" size="small">
              {{ row.status === 'available' ? '可用' : '未启用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="260" align="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status !== 'available'"
              type="primary"
              size="small"
              @click="enableTool(row)"
              :loading="row.enabling"
            >
              启用
            </el-button>
            <el-button
              v-else
              type="success"
              size="small"
              plain
              @click="testTool(row)"
            >
              测试
            </el-button>
            <el-button
              v-if="row.server_id"
              type="danger"
              size="small"
              plain
              @click="removeServer(row.server_id)"
            >
              删除服务器
            </el-button>
            <el-button size="small" @click="showToolDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty
        v-if="!loading && filteredTools.length === 0"
        description="暂无匹配的工具"
      />
    </div>

    <!-- 工具详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="selectedTool?.name"
      width="700px"
    >
      <template v-if="selectedTool">
        <div class="detail-header">
          <div class="tool-icon large" :class="selectedTool.category">
            <el-icon :size="40"><component :is="getToolIcon(selectedTool.category)" /></el-icon>
          </div>
          <div class="detail-info">
            <h3>{{ selectedTool.name }}</h3>
            <p>{{ selectedTool.description }}</p>
          </div>
        </div>

        <el-divider />

        <!-- 参数列表 -->
        <div class="params-section">
          <h4>输入参数</h4>
          <el-table :data="selectedTool.parameters || []" size="small">
            <el-table-column prop="name" label="参数名" width="150" />
            <el-table-column prop="type" label="类型" width="100" />
            <el-table-column prop="description" label="描述" />
            <el-table-column prop="required" label="必填" width="80">
              <template #default="{ row }">
                <el-tag :type="row.required ? 'danger' : 'info'" size="small">
                  {{ row.required ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 使用示例 -->
        <div class="example-section" v-if="selectedTool.example">
          <h4>使用示例</h4>
          <pre class="code-block">{{ selectedTool.example }}</pre>
        </div>

        <!-- 测试面板 -->
        <div class="test-section">
          <h4>快速测试</h4>
          <el-form label-width="120px" size="small" v-if="(selectedTool.parameters || []).length">
            <el-form-item
              v-for="param in selectedTool.parameters"
              :key="param.name"
              :label="param.name"
              :required="param.required"
            >
              <el-input
                v-model="testInputs[param.name]"
                :placeholder="param.description"
              />
            </el-form-item>
          </el-form>
          <el-form label-width="120px" size="small" v-else>
            <el-form-item label="参数 JSON">
              <el-input
                v-model="rawParams"
                type="textarea"
                :rows="6"
                placeholder='例如: {"query": "hello"}'
              />
            </el-form-item>
          </el-form>
          <el-button type="primary" size="small" @click="runTest" :loading="testLoading">
            运行测试
          </el-button>
          
          <div v-if="testOutput" class="test-output">
            <h5>输出结果:</h5>
            <pre>{{ JSON.stringify(testOutput, null, 2) }}</pre>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 添加服务器对话框 -->
    <el-dialog
      v-model="serverDialogVisible"
      title="添加 MCP 服务器"
      width="500px"
    >
      <el-form
        ref="serverFormRef"
        :model="newServer"
        :rules="serverRules"
        label-width="100px"
      >
        <el-form-item label="服务器名称" prop="name">
          <el-input v-model="newServer.name" placeholder="输入服务器名称" />
        </el-form-item>
        <el-form-item label="服务器URL" prop="url">
          <el-input v-model="newServer.url" placeholder="http://localhost:8000" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="newServer.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="认证方式">
          <el-select v-model="newServer.auth_type">
            <el-option label="无" value="none" />
            <el-option label="API Key" value="api_key" />
            <el-option label="Bearer Token" value="bearer" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="newServer.auth_type !== 'none'" label="凭证">
          <el-input v-model="newServer.credentials" type="password" show-password />
        </el-form-item>
        <el-form-item label="工具列表">
          <el-input
            v-model="newServer.tools"
            placeholder="用逗号分隔，例如: user_query, order_list"
          />
          <div class="form-tip">用于在 LLM 中选择工具，留空则需要手动配置</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="serverDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="addServer" :loading="addingServer">
          添加
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import {
  Search, Refresh, Plus, Connection,
  Cloudy, DataLine, Document, Setting, Promotion, Monitor
} from '@element-plus/icons-vue'

// Categories
const categories = [
  { value: 'all', label: '全部', icon: Setting },
  { value: 'weather', label: '天气', icon: Cloudy },
  { value: 'search', label: '搜索', icon: Search },
  { value: 'database', label: '数据库', icon: DataLine },
  { value: 'document', label: '文档', icon: Document },
  { value: 'api', label: 'API', icon: Promotion },
  { value: 'system', label: '系统', icon: Monitor }
]

// State
const loading = ref(false)
const tools = ref<any[]>([])
const searchQuery = ref('')
const selectedCategory = ref('all')

// Tool detail
const detailDialogVisible = ref(false)
const selectedTool = ref<any>(null)
const testInputs = reactive<Record<string, string>>({})
const rawParams = ref('')
const testOutput = ref<any>(null)
const testLoading = ref(false)

// Add server
const serverDialogVisible = ref(false)
const serverFormRef = ref<FormInstance>()
const addingServer = ref(false)
const newServer = reactive({
  name: '',
  url: '',
  description: '',
  auth_type: 'none',
  credentials: '',
  tools: ''
})

const serverRules: FormRules = {
  name: [{ required: true, message: '请输入服务器名称', trigger: 'blur' }],
  url: [
    { required: true, message: '请输入服务器URL', trigger: 'blur' },
    { type: 'url', message: '请输入有效的URL', trigger: 'blur' }
  ]
}

// Computed
const filteredTools = computed(() => {
  return tools.value.filter(tool => {
    if (searchQuery.value) {
      const query = searchQuery.value.toLowerCase()
      if (!tool.name.toLowerCase().includes(query) &&
          !tool.description?.toLowerCase().includes(query)) {
        return false
      }
    }
    if (selectedCategory.value !== 'all' && tool.category !== selectedCategory.value) {
      return false
    }
    return true
  })
})

// Methods
const fetchTools = async () => {
  loading.value = true
  try {
    const token = localStorage.getItem('token')
    const response = await fetch('/api/mcp/tools', {
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    })
    const data = await response.json()
    console.log('🔍 MCP Tools API Response:', data)
    console.log('🔍 Tools count:', data.tools?.length)
    tools.value = data.tools || []
  } catch (error) {
    console.error('Failed to fetch tools:', error)
  } finally {
    loading.value = false
  }
}

const refreshTools = () => {
  fetchTools()
}

const getCategoryCount = (category: string) => {
  if (category === 'all') return tools.value.length
  return tools.value.filter(t => t.category === category).length
}

const getToolIcon = (category: string) => {
  const icons: Record<string, any> = {
    weather: Cloudy,
    search: Search,
    database: DataLine,
    document: Document,
    api: Promotion,
    system: Monitor
  }
  return icons[category] || Setting
}

const enableTool = async (tool: any) => {
  tool.enabling = true
  try {
    const response = await fetch(`/api/mcp/tools/${tool.id}/enable`, {
      method: 'POST'
    })
    const result = await response.json()
    
    if (result.success) {
      tool.status = 'available'
      ElMessage.success('工具已启用')
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '启用失败')
  } finally {
    tool.enabling = false
  }
}

const testTool = (tool: any) => {
  showToolDetail(tool)
}

const showToolDetail = (tool: any) => {
  selectedTool.value = tool
  Object.keys(testInputs).forEach(k => delete testInputs[k])
  rawParams.value = ''
  if (tool?.name === 'search_web') {
    rawParams.value = '{"query":"openagent 是什么","top_k":5}'
  } else if (tool?.name === 'parallel_search_web') {
    rawParams.value = '{"searches":["openagent","MCP 协议"],"top_k":3}'
  }
  testOutput.value = null
  detailDialogVisible.value = true
}

const runTest = async () => {
  testLoading.value = true
  testOutput.value = null
  
  try {
    let params = testInputs
    const paramDefs = selectedTool.value?.parameters || []
    if (paramDefs.length > 0) {
      const missing = paramDefs
        .filter(p => p.required)
        .filter(p => !String(testInputs[p.name] ?? '').trim())
        .map(p => p.name)
      if (missing.length > 0) {
        ElMessage.error(`请填写必填参数: ${missing.join(', ')}`)
        return
      }
    } else {
      if (!rawParams.value.trim()) {
        ElMessage.error('请在参数 JSON 中填写必填字段')
        return
      }
      params = JSON.parse(rawParams.value)
      if (selectedTool.value?.name === 'search_web' && !String(params?.query ?? '').trim()) {
        ElMessage.error('search_web 需要必填参数: query')
        return
      }
      if (selectedTool.value?.name === 'parallel_search_web' && !Array.isArray(params?.searches)) {
        ElMessage.error('parallel_search_web 需要必填参数: searches (数组)')
        return
      }
    }
    const response = await fetch(`/api/mcp/tools/${selectedTool.value.id}/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ params })
    })
    
    const result = await response.json()
    testOutput.value = result
  } catch (error: any) {
    testOutput.value = { error: error.message }
  } finally {
    testLoading.value = false
  }
}

const showAddServer = () => {
  Object.assign(newServer, {
    name: '',
    url: '',
    description: '',
    auth_type: 'none',
    credentials: '',
    tools: ''
  })
  serverDialogVisible.value = true
}

const addServer = async () => {
  if (!serverFormRef.value) return
  
  const valid = await serverFormRef.value.validate().catch(() => false)
  if (!valid) return
  
  addingServer.value = true
  try {
    const tools = newServer.tools
      .split(',')
      .map(item => item.trim())
      .filter(Boolean)
      .map(name => ({ name, description: '' }))

    const token = localStorage.getItem('token')
    const response = await fetch('/api/mcp-market/servers', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify({
        name: newServer.name,
        url: newServer.url,
        description: newServer.description,
        transport: 'http',
        auth: newServer.auth_type === 'none'
          ? null
          : { type: newServer.auth_type, credentials: newServer.credentials },
        tools
      })
    })
    
    const result = await response.json()
    
    if (result.success || result.id) {
      ElMessage.success('服务器添加成功')
      serverDialogVisible.value = false
      fetchTools()
    } else {
      throw new Error(result.error)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '添加失败')
  } finally {
    addingServer.value = false
  }
}

const removeServer = async (serverId: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个 MCP 服务器吗？该服务器下的工具也会被移除。', '确认删除', {
      type: 'warning'
    })
  } catch {
    return
  }

  try {
    const token = localStorage.getItem('token')
    const response = await fetch(`/api/mcp-market/servers/${serverId}`, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    })

    const result = await response.json()
    if (result.success) {
      ElMessage.success('服务器已删除')
      fetchTools()
    } else {
      throw new Error(result.error || '删除失败')
    }
  } catch (error: any) {
    ElMessage.error(error.message || '删除失败')
  }
}

// Lifecycle
onMounted(() => {
  fetchTools()
})
</script>

<style scoped lang="scss">
.mcp-tool-market {
  padding: 20px;
  height: calc(100vh - 120px);
  width: 100%;
  max-width: 100%;
  overflow-y: auto;
  padding-right: 8px;
  
  .market-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
    

  .form-tip {
    margin-top: 4px;
    font-size: 12px;
    color: #8c939d;
  }
    .search-box {
      width: 300px;
    }
    
    .header-actions {
      display: flex;
      gap: 12px;
    }
  }
  
  .category-tabs {
    display: flex;
    gap: 12px;
    margin-bottom: 24px;
    flex-wrap: wrap;
    
    .category-tag {
      cursor: pointer;
      padding: 8px 16px;
      
      .el-icon {
        margin-right: 4px;
      }
      
      .count {
        margin-left: 4px;
        font-size: 12px;
        opacity: 0.8;
      }
    }
  }
  
  .tools-list {
    width: 100%;
  }

  .tool-row {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .tool-row-info {
    display: flex;
    flex-direction: column;
  }

  .tool-name {
    font-weight: 600;
    color: #1f2937;
  }

  .tool-desc {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .tool-icon {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: white;

    &.weather { background: linear-gradient(135deg, #409EFF, #36D1DC); }
    &.search { background: linear-gradient(135deg, #F2994A, #F56C6C); }
    &.database { background: linear-gradient(135deg, #667eea, #764ba2); }
    &.document { background: linear-gradient(135deg, #11998e, #38ef7d); }
    &.api { background: linear-gradient(135deg, #fc4a1a, #f7b733); }
    &.system { background: linear-gradient(135deg, #373B44, #4286f4); }
    &.large {
      width: 72px;
      height: 72px;
    }
  }

  .server-name {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .table-header-with-icon {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: #1f2937;
  }
  
  .detail-header {
    display: flex;
    gap: 20px;
    
    .detail-info {
      flex: 1;
      
      h3 {
        margin: 0 0 8px;
        font-size: 18px;
      }
      
      p {
        margin: 0;
        color: var(--el-text-color-secondary);
      }
    }
  }
  
  .params-section,
  .example-section,
  .test-section {
    margin-top: 20px;
    
    h4 {
      margin: 0 0 12px;
      font-size: 14px;
    }
  }
  
  .code-block {
    background: var(--el-fill-color-light);
    padding: 12px;
    border-radius: 6px;
    font-family: monospace;
    font-size: 13px;
    overflow-x: auto;
  }
  
  .test-output {
    margin-top: 16px;
    
    h5 {
      margin: 0 0 8px;
      font-size: 13px;
    }
    
    pre {
      background: var(--el-fill-color-light);
      padding: 12px;
      border-radius: 6px;
      font-size: 12px;
      max-height: 200px;
      overflow: auto;
    }
  }
}
</style>
