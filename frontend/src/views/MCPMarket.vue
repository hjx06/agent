<template>
  <div class="mcp-market-container">
    <!-- 页面标题 -->
    <div class="page-header">
      <h2>MCP 工具市场</h2>
      <p class="subtitle">发现、安装和管理 MCP 工具，扩展智能体能力</p>
    </div>

    <!-- 搜索和筛选 -->
    <div class="search-filter-bar">
      <el-input
        v-model="searchQuery"
        placeholder="搜索 MCP 工具..."
        clearable
        class="search-input"
        @keyup.enter="handleSearch"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      
      <el-radio-group v-model="filterType" class="filter-group">
        <el-radio-button value="all">全部</el-radio-button>
        <el-radio-button value="installed">已安装</el-radio-button>
        <el-radio-button value="custom">自定义</el-radio-button>
      </el-radio-group>

      <el-button type="primary" @click="showCustomServerDialog = true">
        <el-icon><Plus /></el-icon>
        添加自定义服务器
      </el-button>
    </div>

    <!-- 分类标签 -->
    <div class="category-tabs">
      <el-button
        v-for="category in categories"
        :key="category.id"
        :type="selectedCategory === category.id ? 'primary' : 'default'"
        :plain="selectedCategory !== category.id"
        @click="selectCategory(category.id)"
      >
        <el-icon v-if="category.icon"><component :is="category.icon" /></el-icon>
        {{ category.name }}
        <el-badge :value="category.toolCount" class="category-badge" />
      </el-button>
    </div>

    <!-- 工具列表 -->
    <div class="tools-grid" v-loading="loading">
      <el-card
        v-for="tool in filteredTools"
        :key="tool.id"
        class="tool-card"
        :class="{ 'installed': tool.isInstalled }"
        shadow="hover"
      >
        <div class="tool-header">
          <div class="tool-icon">
            <el-icon :size="32"><component :is="getToolIcon(tool.icon)" /></el-icon>
          </div>
          <div class="tool-info">
            <h3>{{ tool.name }}</h3>
            <el-tag size="small" :type="getCategoryTagType(tool.category)">
              {{ getCategoryName(tool.category) }}
            </el-tag>
          </div>
          <el-tag v-if="tool.isInstalled" type="success" size="small">已安装</el-tag>
        </div>

        <p class="tool-description">{{ tool.description }}</p>

        <div class="tool-meta">
          <span class="meta-item">
            <el-icon><Download /></el-icon>
            {{ tool.installCount || 0 }}
          </span>
          <span class="meta-item">
            <el-icon><Star /></el-icon>
            {{ tool.rating?.toFixed(1) || 'N/A' }}
          </span>
          <span class="meta-item">
            v{{ tool.version }}
          </span>
        </div>

        <div class="tool-methods">
          <span class="method-label">方法：</span>
          <el-tag
            v-for="method in tool.methods.slice(0, 3)"
            :key="method.name"
            size="small"
            type="info"
            class="method-tag"
          >
            {{ method.name }}
          </el-tag>
          <el-tag v-if="tool.methods.length > 3" size="small" type="info">
            +{{ tool.methods.length - 3 }}
          </el-tag>
        </div>

        <div class="tool-actions">
          <el-button size="small" @click="showToolDetail(tool)">
            详情
          </el-button>
          <el-button
            v-if="!tool.isInstalled"
            type="primary"
            size="small"
            @click="handleInstall(tool)"
            :loading="installingId === tool.id"
          >
            安装
          </el-button>
          <template v-else>
            <el-button
              type="success"
              size="small"
              @click="handleTest(tool)"
            >
              测试
            </el-button>
            <el-button
              type="danger"
              size="small"
              @click="handleUninstall(tool)"
            >
              卸载
            </el-button>
          </template>
        </div>
      </el-card>
    </div>

    <!-- 空状态 -->
    <el-empty v-if="!loading && filteredTools.length === 0" description="没有找到匹配的工具" />

    <!-- 工具详情对话框 -->
    <el-dialog
      v-model="showDetailDialog"
      :title="selectedTool?.name"
      width="700px"
    >
      <div v-if="selectedTool" class="tool-detail">
        <div class="detail-header">
          <div class="tool-icon large">
            <el-icon :size="48"><component :is="getToolIcon(selectedTool.icon)" /></el-icon>
          </div>
          <div class="detail-info">
            <h2>{{ selectedTool.name }}</h2>
            <p>{{ selectedTool.description }}</p>
            <div class="detail-meta">
              <el-tag :type="getCategoryTagType(selectedTool.category)">
                {{ getCategoryName(selectedTool.category) }}
              </el-tag>
              <span>版本 {{ selectedTool.version }}</span>
              <span v-if="selectedTool.author">作者: {{ selectedTool.author }}</span>
            </div>
          </div>
        </div>

        <el-divider>方法列表</el-divider>

        <div class="methods-list">
          <el-collapse>
            <el-collapse-item
              v-for="method in selectedTool.methods"
              :key="method.name"
              :name="method.name"
            >
              <template #title>
                <span class="method-title">{{ method.name }}</span>
                <span class="method-desc">{{ method.description }}</span>
              </template>
              <div class="method-detail">
                <h4>参数</h4>
                <el-table :data="method.parameters" size="small">
                  <el-table-column prop="name" label="名称" width="120" />
                  <el-table-column prop="type" label="类型" width="100" />
                  <el-table-column prop="description" label="描述" />
                  <el-table-column prop="required" label="必填" width="60">
                    <template #default="{ row }">
                      {{ row.required ? '是' : '否' }}
                    </template>
                  </el-table-column>
                </el-table>
                <h4>返回值</h4>
                <p>
                  <el-tag size="small">{{ method.returns.type }}</el-tag>
                  {{ method.returns.description }}
                </p>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>

        <el-divider v-if="selectedTool.configSchema">配置项</el-divider>

        <el-form
          v-if="selectedTool.configSchema"
          :model="installConfig"
          label-width="120px"
          class="config-form"
        >
          <el-form-item
            v-for="(schema, key) in selectedTool.configSchema"
            :key="key"
            :label="schema.title || key"
            :required="schema.required"
          >
            <el-input
              v-if="schema.type === 'string'"
              v-model="installConfig[key]"
              :type="schema.format === 'password' ? 'password' : 'text'"
              :placeholder="schema.description"
            />
            <el-input-number
              v-else-if="schema.type === 'number' || schema.type === 'integer'"
              v-model="installConfig[key]"
            />
            <el-switch
              v-else-if="schema.type === 'boolean'"
              v-model="installConfig[key]"
            />
          </el-form-item>
        </el-form>
      </div>

      <template #footer>
        <el-button @click="showDetailDialog = false">关闭</el-button>
        <el-button
          v-if="selectedTool && !selectedTool.isInstalled"
          type="primary"
          @click="handleInstall(selectedTool)"
          :loading="installingId === selectedTool?.id"
        >
          安装
        </el-button>
      </template>
    </el-dialog>

    <!-- 添加自定义服务器对话框 -->
    <el-dialog
      v-model="showCustomServerDialog"
      title="添加自定义 MCP 服务器"
      width="500px"
    >
      <el-form
        ref="customServerFormRef"
        :model="customServerForm"
        :rules="customServerRules"
        label-width="100px"
      >
        <el-form-item label="名称" prop="name">
          <el-input v-model="customServerForm.name" placeholder="服务器名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="customServerForm.description"
            type="textarea"
            :rows="2"
            placeholder="服务器描述"
          />
        </el-form-item>
        <el-form-item label="服务器地址" prop="serverUrl">
          <el-input v-model="customServerForm.serverUrl" placeholder="http://localhost:8080" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input
            v-model="customServerForm.apiKey"
            type="password"
            placeholder="可选的认证密钥"
            show-password
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showCustomServerDialog = false">取消</el-button>
        <el-button @click="handleDiscoverMethods" :loading="discovering">
          发现方法
        </el-button>
        <el-button type="primary" @click="handleAddCustomServer" :loading="adding">
          添加
        </el-button>
      </template>
    </el-dialog>

    <!-- 测试对话框 -->
    <el-dialog
      v-model="showTestDialog"
      title="测试 MCP 工具"
      width="600px"
    >
      <div v-if="testTool" class="test-dialog">
        <el-form label-width="100px">
          <el-form-item label="选择方法">
            <el-select v-model="testMethod" placeholder="选择要测试的方法">
              <el-option
                v-for="method in testTool.methods"
                :key="method.name"
                :label="method.name"
                :value="method.name"
              >
                <span>{{ method.name }}</span>
                <span class="method-desc-small"> - {{ method.description }}</span>
              </el-option>
            </el-select>
          </el-form-item>

          <template v-if="testMethod && selectedMethod">
            <el-form-item
              v-for="param in selectedMethod.parameters"
              :key="param.name"
              :label="param.name"
              :required="param.required"
            >
              <el-input
                v-if="param.type === 'string'"
                v-model="testParams[param.name]"
                :placeholder="param.description"
              />
              <el-input-number
                v-else-if="param.type === 'number' || param.type === 'integer'"
                v-model="testParams[param.name]"
              />
              <el-switch
                v-else-if="param.type === 'boolean'"
                v-model="testParams[param.name]"
              />
              <el-input
                v-else
                v-model="testParams[param.name]"
                :placeholder="param.description"
              />
            </el-form-item>
          </template>
        </el-form>

        <el-divider>测试结果</el-divider>

        <div class="test-result" v-if="testResult">
          <el-alert
            :type="testResult.success ? 'success' : 'error'"
            :title="testResult.success ? '测试成功' : '测试失败'"
            :closable="false"
          >
            <template #default>
              <p v-if="testResult.latency">耗时: {{ testResult.latency }}ms</p>
              <p v-if="testResult.error">错误: {{ testResult.error }}</p>
            </template>
          </el-alert>
          <pre v-if="testResult.result" class="result-json">{{ JSON.stringify(testResult.result, null, 2) }}</pre>
        </div>
      </div>

      <template #footer>
        <el-button @click="showTestDialog = false">关闭</el-button>
        <el-button type="primary" @click="executeTest" :loading="testing">
          执行测试
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Search, Plus, Download, Star,
  Connection, DataBase, FolderOpened, ChatLineSquare, MagicStick, Tools
} from '@element-plus/icons-vue'
import {
  getMCPCategories,
  getMCPTools,
  installMCPTool,
  uninstallMCPTool,
  testMCPTool,
  createCustomMCPServer,
  discoverMCPMethods,
  type MCPTool,
  type MCPCategory,
  type MCPMethod
} from '@/api/mcp-market'

// 状态
const loading = ref(false)
const searchQuery = ref('')
const filterType = ref('all')
const selectedCategory = ref<MCPCategory | 'all'>('all')
const tools = ref<MCPTool[]>([])
const categories = ref<{ id: MCPCategory | 'all'; name: string; icon: string; toolCount: number }[]>([])

// 对话框状态
const showDetailDialog = ref(false)
const showCustomServerDialog = ref(false)
const showTestDialog = ref(false)
const selectedTool = ref<MCPTool | null>(null)
const installingId = ref<string | null>(null)
const installConfig = ref<Record<string, any>>({})

// 自定义服务器表单
const customServerFormRef = ref()
const customServerForm = ref({
  name: '',
  description: '',
  serverUrl: '',
  apiKey: ''
})
const customServerRules = {
  name: [{ required: true, message: '请输入服务器名称', trigger: 'blur' }],
  serverUrl: [{ required: true, message: '请输入服务器地址', trigger: 'blur' }]
}
const discovering = ref(false)
const adding = ref(false)

// 测试相关
const testTool = ref<MCPTool | null>(null)
const testMethod = ref('')
const testParams = ref<Record<string, any>>({})
const testResult = ref<{ success: boolean; result: any; error?: string; latency: number } | null>(null)
const testing = ref(false)

// 计算属性
const filteredTools = computed(() => {
  let result = tools.value

  // 按分类筛选
  if (selectedCategory.value !== 'all') {
    result = result.filter(t => t.category === selectedCategory.value)
  }

  // 按类型筛选
  if (filterType.value === 'installed') {
    result = result.filter(t => t.isInstalled)
  }

  // 按搜索词筛选
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    result = result.filter(t =>
      t.name.toLowerCase().includes(query) ||
      t.description.toLowerCase().includes(query)
    )
  }

  return result
})

const selectedMethod = computed(() => {
  if (!testTool.value || !testMethod.value) return null
  return testTool.value.methods.find(m => m.name === testMethod.value)
})

// 方法
const loadCategories = async () => {
  try {
    const res = await getMCPCategories()
    categories.value = [
      { id: 'all', name: '全部', icon: 'Grid', toolCount: 0 },
      ...res.categories.map(c => ({
        id: c.id,
        name: c.name,
        icon: getCategoryIconName(c.id),
        toolCount: c.toolCount
      }))
    ]
  } catch (error) {
    console.error('Failed to load categories:', error)
  }
}

const loadTools = async () => {
  loading.value = true
  try {
    const res = await getMCPTools({
      category: selectedCategory.value === 'all' ? undefined : selectedCategory.value,
      search: searchQuery.value || undefined
    })
    tools.value = res.items
    // 更新全部分类的计数
    if (categories.value.length > 0) {
      categories.value[0].toolCount = res.total
    }
  } catch (error) {
    console.error('Failed to load tools:', error)
    ElMessage.error('加载工具列表失败')
  } finally {
    loading.value = false
  }
}

const selectCategory = (category: MCPCategory | 'all') => {
  selectedCategory.value = category
  loadTools()
}

const handleSearch = () => {
  loadTools()
}

const getToolIcon = (iconName: string) => {
  const iconMap: Record<string, any> = {
    'Connection': Connection,
    'DataBase': DataBase,
    'FolderOpened': FolderOpened,
    'ChatLineSquare': ChatLineSquare,
    'MagicStick': MagicStick,
    'Tools': Tools
  }
  return iconMap[iconName] || Tools
}

const getCategoryIconName = (category: MCPCategory): string => {
  const iconMap: Record<MCPCategory, string> = {
    'web': 'Connection',
    'database': 'DataBase',
    'file': 'FolderOpened',
    'communication': 'ChatLineSquare',
    'ai': 'MagicStick',
    'utility': 'Tools'
  }
  return iconMap[category] || 'Tools'
}

const getCategoryTagType = (category: MCPCategory): string => {
  const typeMap: Record<MCPCategory, string> = {
    'web': 'primary',
    'database': 'success',
    'file': 'warning',
    'communication': 'info',
    'ai': 'danger',
    'utility': ''
  }
  return typeMap[category] || ''
}

const getCategoryName = (category: MCPCategory): string => {
  const nameMap: Record<MCPCategory, string> = {
    'web': '网络服务',
    'database': '数据库',
    'file': '文件操作',
    'communication': '通讯',
    'ai': 'AI 服务',
    'utility': '实用工具'
  }
  return nameMap[category] || category
}

const showToolDetail = (tool: MCPTool) => {
  selectedTool.value = tool
  installConfig.value = {}
  showDetailDialog.value = true
}

const handleInstall = async (tool: MCPTool) => {
  installingId.value = tool.id
  try {
    await installMCPTool(tool.id, installConfig.value)
    ElMessage.success(`${tool.name} 安装成功`)
    tool.isInstalled = true
    showDetailDialog.value = false
  } catch (error) {
    console.error('Install failed:', error)
    ElMessage.error('安装失败')
  } finally {
    installingId.value = null
  }
}

const handleUninstall = async (tool: MCPTool) => {
  try {
    await ElMessageBox.confirm(
      `确定要卸载 ${tool.name} 吗？`,
      '确认卸载',
      { type: 'warning' }
    )
    await uninstallMCPTool(tool.id)
    ElMessage.success(`${tool.name} 已卸载`)
    tool.isInstalled = false
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('卸载失败')
    }
  }
}

const handleTest = (tool: MCPTool) => {
  testTool.value = tool
  testMethod.value = ''
  testParams.value = {}
  testResult.value = null
  showTestDialog.value = true
}

const executeTest = async () => {
  if (!testTool.value || !testMethod.value) {
    ElMessage.warning('请选择要测试的方法')
    return
  }

  testing.value = true
  try {
    const res = await testMCPTool(testTool.value.id, testMethod.value, testParams.value)
    testResult.value = res
  } catch (error) {
    console.error('Test failed:', error)
    testResult.value = {
      success: false,
      result: null,
      error: '测试执行失败',
      latency: 0
    }
  } finally {
    testing.value = false
  }
}

const handleDiscoverMethods = async () => {
  if (!customServerForm.value.serverUrl) {
    ElMessage.warning('请输入服务器地址')
    return
  }

  discovering.value = true
  try {
    const res = await discoverMCPMethods(
      customServerForm.value.serverUrl,
      customServerForm.value.apiKey
    )
    ElMessage.success(`发现 ${res.methods.length} 个方法`)
  } catch (error) {
    ElMessage.error('发现方法失败，请检查服务器地址')
  } finally {
    discovering.value = false
  }
}

const handleAddCustomServer = async () => {
  try {
    await customServerFormRef.value?.validate()
  } catch {
    return
  }

  adding.value = true
  try {
    await createCustomMCPServer(customServerForm.value)
    ElMessage.success('自定义服务器添加成功')
    showCustomServerDialog.value = false
    customServerForm.value = { name: '', description: '', serverUrl: '', apiKey: '' }
    loadTools()
  } catch (error) {
    ElMessage.error('添加失败')
  } finally {
    adding.value = false
  }
}

// 监听筛选类型变化
watch(filterType, () => {
  loadTools()
})

// 初始化
onMounted(() => {
  loadCategories()
  loadTools()
})
</script>

<style scoped lang="scss">
.mcp-market-container {
  padding: 20px;
}

.page-header {
  margin-bottom: 24px;

  h2 {
    margin: 0 0 8px 0;
    font-size: 24px;
  }

  .subtitle {
    color: #666;
    margin: 0;
  }
}

.search-filter-bar {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
  align-items: center;

  .search-input {
    width: 300px;
  }

  .filter-group {
    margin-left: auto;
  }
}

.category-tabs {
  display: flex;
  gap: 12px;
  margin-bottom: 24px;
  flex-wrap: wrap;

  .category-badge {
    margin-left: 8px;
  }
}

.tools-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
}

.tool-card {
  transition: all 0.3s;

  &.installed {
    border-color: var(--el-color-success-light-3);
  }

  .tool-header {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 12px;

    .tool-icon {
      width: 48px;
      height: 48px;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
    }

    .tool-info {
      flex: 1;

      h3 {
        margin: 0 0 4px 0;
        font-size: 16px;
      }
    }
  }

  .tool-description {
    color: #666;
    font-size: 14px;
    line-height: 1.5;
    margin-bottom: 12px;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .tool-meta {
    display: flex;
    gap: 16px;
    font-size: 12px;
    color: #999;
    margin-bottom: 12px;

    .meta-item {
      display: flex;
      align-items: center;
      gap: 4px;
    }
  }

  .tool-methods {
    margin-bottom: 16px;

    .method-label {
      font-size: 12px;
      color: #666;
      margin-right: 8px;
    }

    .method-tag {
      margin-right: 4px;
    }
  }

  .tool-actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
  }
}

.tool-detail {
  .detail-header {
    display: flex;
    gap: 20px;
    margin-bottom: 20px;

    .tool-icon.large {
      width: 80px;
      height: 80px;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      border-radius: 16px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
    }

    .detail-info {
      flex: 1;

      h2 {
        margin: 0 0 8px 0;
      }

      p {
        color: #666;
        margin: 0 0 12px 0;
      }

      .detail-meta {
        display: flex;
        gap: 12px;
        align-items: center;
        font-size: 13px;
        color: #999;
      }
    }
  }

  .methods-list {
    .method-title {
      font-weight: 500;
      margin-right: 12px;
    }

    .method-desc {
      color: #999;
      font-size: 13px;
    }

    .method-detail {
      padding: 12px;

      h4 {
        margin: 12px 0 8px 0;
        font-size: 14px;
        color: #666;

        &:first-child {
          margin-top: 0;
        }
      }
    }
  }

  .config-form {
    margin-top: 16px;
  }
}

.test-dialog {
  .method-desc-small {
    color: #999;
    font-size: 12px;
  }

  .test-result {
    margin-top: 16px;

    .result-json {
      background: #f5f5f5;
      padding: 12px;
      border-radius: 6px;
      font-size: 12px;
      max-height: 300px;
      overflow: auto;
      margin-top: 12px;
    }
  }
}
</style>
