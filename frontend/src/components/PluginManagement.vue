<template>
  <div class="plugin-management">
    <div class="page-header">
      <h2>插件全生命周期管理</h2>
      <div class="header-actions">
        <el-button type="primary" @click="createNewPlugin">
          <el-icon><Plus /></el-icon>
          新建插件
        </el-button>
        <el-button @click="importMCP">
          <el-icon><Download /></el-icon>
          导入 MCP 服务
        </el-button>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="plugin-tabs">
      <el-tab-pane label="插件列表" name="list">
        <div class="search-bar">
          <el-input v-model="searchQuery" placeholder="搜索插件名称或描述..." style="width: 300px;">
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <el-radio-group v-model="pluginType" size="small" style="margin-left: 20px;">
            <el-radio-button label="all">全部</el-radio-button>
            <el-radio-button label="http">HTTP 接口</el-radio-button>
            <el-radio-button label="mcp">MCP 服务</el-radio-button>
          </el-radio-group>
        </div>

        <el-table :data="filteredPlugins" style="width: 100%">
          <el-table-column prop="name" label="插件名称" width="180">
            <template #default="{ row }">
              <div class="plugin-info">
                <el-icon><component :is="row.type === 'mcp' ? 'Cpu' : 'Link'" /></el-icon>
                <span style="margin-left: 8px">{{ row.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="description" label="描述" show-overflow-tooltip />
          <el-table-column prop="type" label="类型" width="100">
            <template #default="{ row }">
              <el-tag :type="row.type === 'mcp' ? 'success' : 'primary'">
                {{ (row.type || 'http').toUpperCase() }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-switch v-model="row.enabled" size="small" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="200">
            <template #default="{ row }">
              <el-button link type="primary" @click="editPlugin(row)">编辑</el-button>
              <el-button link type="primary" @click="testPlugin(row)">测试</el-button>
              <el-button link type="danger" @click="deletePlugin(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="预置工具 (10+)" name="preset">
        <el-row :gutter="20">
          <el-col :span="6" v-for="tool in presetTools" :key="tool.name">
            <el-card class="tool-card" shadow="hover">
              <template #header>
                <div class="card-header">
                  <span>{{ tool.title }}</span>
                  <el-icon><component :is="tool.icon" /></el-icon>
                </div>
              </template>
              <p class="tool-desc">{{ tool.description }}</p>
              <div class="tool-footer">
                <el-tag size="small">{{ tool.category }}</el-tag>
                <el-button size="small" type="primary" link @click="installPreset(tool)">安装</el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </el-tab-pane>
    </el-tabs>

    <!-- 插件编辑/新建弹窗 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑插件' : '新建插件'" width="700px">
      <el-form :model="editingPlugin" label-width="100px" size="small">
        <el-form-item label="插件名称" required>
          <el-input v-model="editingPlugin.name" placeholder="英文标识，如 weather_api" />
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model="editingPlugin.title" placeholder="如：天气查询工具" />
        </el-form-item>
        <el-form-item label="接口地址" required>
          <el-input v-model="editingPlugin.url" placeholder="https://api.example.com/v1" />
        </el-form-item>
        <el-form-item label="鉴权方式">
          <el-select v-model="editingPlugin.auth_type" style="width: 100%">
            <el-option label="不鉴权" value="none" />
            <el-option label="API Key (Header)" value="api_key" />
            <el-option label="Bearer Token" value="bearer" />
            <el-option label="用户级鉴权 (OAuth2)" value="oauth2" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="editingPlugin.auth_type !== 'none'" label="密钥记录">
          <el-input v-model="editingPlugin.api_key" type="password" show-password />
        </el-form-item>
        <el-divider content-position="left">输入参数定义</el-divider>
        <div v-for="(param, index) in editingPlugin.parameters" :key="index" class="param-row">
          <el-input v-model="param.name" placeholder="参数名" style="width: 150px" />
          <el-select v-model="param.type" style="width: 100px">
            <el-option label="String" value="string" />
            <el-option label="Number" value="number" />
            <el-option label="Boolean" value="boolean" />
          </el-select>
          <el-checkbox v-model="param.required">必填</el-checkbox>
          <el-input v-model="param.description" placeholder="描述" style="flex: 1" />
          <el-button type="danger" circle icon="Delete" @click="removeParam(index)" />
        </div>
        <el-button style="width: 100%; margin-top: 10px; border-style: dashed;" @click="addParam">
          <el-icon><Plus /></el-icon> 添加参数
        </el-button>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="savePlugin">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, Link, Cpu, Download, Delete, Files, Connection, Operation, Picture } from '@element-plus/icons-vue'
import pluginApi from '@/api/plugins'
import { ElMessage } from 'element-plus'

const router = useRouter()

const activeTab = ref('list')
const searchQuery = ref('')
const pluginType = ref('all')
const dialogVisible = ref(false)
const isEdit = ref(false)

const plugins = ref<any[]>([])
const loading = ref(false)

const fetchPlugins = async () => {
  loading.value = true
  try {
    const res = await pluginApi.list()
    if (res.code === 200) {
      plugins.value = res.data.items.map((p: any) => ({
        ...p,
        type: p.type || (p.config?.is_mcp ? 'mcp' : 'http'),
        enabled: p.status !== 'disabled'
      }))
    }
  } catch (error) {
    console.error('Failed to fetch plugins:', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchPlugins()
})

const presetTools = ref([
  { name: 'file_reader', title: '文件解析器', description: '支持 PDF/Excel/Word 多格式解析', icon: 'Files', category: '文件处理' },
  { name: 'web_browser', title: '网页浏览器', description: '实时抓取网页内容并转换 Markdown', icon: 'Connection', category: '搜索增强' },
  { name: 'calculator', title: '高级计算器', description: '支持复杂数学公式与符号运算', icon: 'Operation', category: '通用工具' },
  { name: 'interpreter', title: '代码解释器', description: '安全沙箱执行 Python 代码', icon: 'Cpu', category: '代码执行' },
  { name: 'image_gen', title: '绘图专家', description: '基于 DALL-E 3 生成高质量图片', icon: 'Picture', category: '多媒体' }
])

const editingPlugin = ref({
  id: undefined as number | undefined,
  name: '',
  title: '',
  description: '',
  url: '',
  auth_type: 'none',
  api_key: '',
  parameters: [] as any[],
  category: 'tools'
})

const filteredPlugins = computed(() => {
  return plugins.value.filter(p => {
    const matchSearch = p.name.toLowerCase().includes(searchQuery.value.toLowerCase()) || 
                      (p.description && p.description.toLowerCase().includes(searchQuery.value.toLowerCase()))
    const matchType = pluginType.value === 'all' || 
                    (pluginType.value === 'mcp' && p.config?.is_mcp) || 
                    (pluginType.value === 'http' && !p.config?.is_mcp)
    return matchSearch && matchType
  })
})

const editPlugin = (plugin: any) => {
  isEdit.value = true
  editingPlugin.value = JSON.parse(JSON.stringify(plugin))
  dialogVisible.value = true
}

const testPlugin = async (plugin: any) => {
  ElMessage.info(`启动插件 ${plugin.name} 测试沙箱...`)
}

const deletePlugin = async (plugin: any) => {
  try {
    const res = await pluginApi.delete(plugin.id)
    if (res.code === 200) {
      ElMessage.success('插件已删除')
      fetchPlugins()
    }
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

const importMCP = () => {
  router.push({ name: 'MCPMarket' })
}

const addParam = () => {
  if (!editingPlugin.value.parameters) editingPlugin.value.parameters = []
  editingPlugin.value.parameters.push({ name: '', type: 'string', required: true, description: '' })
}

const removeParam = (index: number) => {
  editingPlugin.value.parameters.splice(index, 1)
}

const createNewPlugin = () => {
  isEdit.value = false
  editingPlugin.value = {
    id: undefined,
    name: '',
    title: '',
    description: '',
    url: '',
    auth_type: 'none',
    api_key: '',
    parameters: [],
    category: 'tools'
  }
  dialogVisible.value = true
}

const savePlugin = async () => {
  try {
    // 构建正确的插件数据结构
    const pluginData = {
      name: editingPlugin.value.name,
      description: editingPlugin.value.description || editingPlugin.value.title || '',
      category: editingPlugin.value.category || 'tools',
      config: {
        url: editingPlugin.value.url,
        method: 'GET',
        headers: {},
        parameters: editingPlugin.value.parameters || []
      },
      tools: [],
      auth_type: editingPlugin.value.auth_type || 'none',
      auth_config: editingPlugin.value.auth_type !== 'none' ? {
        api_key: editingPlugin.value.api_key,
        token: editingPlugin.value.api_key  // bearer token 也用这个字段
      } : null
    }
    
    if (isEdit.value && editingPlugin.value.id) {
      await pluginApi.update(editingPlugin.value.id, pluginData)
      ElMessage.success('插件更新成功')
    } else {
      await pluginApi.create(pluginData as any)
      ElMessage.success('插件创建成功')
    }
    dialogVisible.value = false
    fetchPlugins()
  } catch (error) {
    ElMessage.error('保存失败')
  }
}

const installPreset = async (tool: any) => {
  try {
    const res = await pluginApi.create({
      name: tool.name,
      description: tool.description,
      category: tool.category,
      config: { is_preset: true, icon: tool.icon }
    })
    if (res.code === 200) {
      ElMessage.success(`预置工具 ${tool.title} 已安装`)
      fetchPlugins()
    }
  } catch (error) {
    ElMessage.error('安装失败')
  }
}
</script>

<style scoped>
.plugin-management { padding: 20px; }
.plugin-tabs { margin-top: 20px; }
.search-bar { margin-bottom: 20px; display: flex; align-items: center; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.tool-card { margin-bottom: 20px; }
.tool-desc { font-size: 13px; color: #666; height: 40px; overflow: hidden; }
.tool-footer { margin-top: 15px; display: flex; justify-content: space-between; align-items: center; }
.param-row { display: flex; gap: 10px; margin-bottom: 10px; align-items: center; }
</style>
