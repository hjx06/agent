<template>
  <div class="prompt-management">
    <div class="page-header">
      <div class="title-section">
        <h2>提示词工程与调优 (Prompt Engineering)</h2>
        <span class="subtitle">管理提示词生命周期，支持变量注入与 A/B 测试</span>
      </div>
      <div class="actions">
        <el-button type="primary" @click="createNewPrompt">
          <el-icon><Plus /></el-icon> 新建模板
        </el-button>
      </div>
    </div>

    <div class="main-layout">
      <!-- 左侧列表 -->
      <div class="sidebar">
        <el-input v-model="searchQuery" placeholder="搜索模版..." size="small" style="margin-bottom: 15px;">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <div 
          v-for="p in prompts" :key="p.id" 
          class="prompt-item" 
          :class="{ active: currentPrompt?.id === p.id }"
          @click="selectPrompt(p)"
        >
          <div class="item-title">{{ p.name }}</div>
          <div class="item-meta">
            <el-tag size="small" type="info">{{ p.category }}</el-tag>
            <span class="version">v{{ typeof p.version === 'number' ? p.version.toFixed(1) : p.version }}</span>
          </div>
        </div>
      </div>

      <!-- 右侧编辑器 -->
      <div class="editor-container" v-if="currentPrompt">
        <div class="editor-header">
          <div class="editor-title">
            <el-input v-if="currentPrompt" v-model="currentPrompt.name" size="small" placeholder="提示词名称" style="width:360px; margin-right:12px;" />
          </div>
          <el-tabs v-model="activeEditorTab">
            <el-tab-pane label="内容编辑" name="edit" />
            <el-tab-pane label="变量配置" name="vars" />
            <el-tab-pane label="版本历史" name="history" />
            <el-tab-pane label="效果预览" name="preview" />
          </el-tabs>
          <div class="header-tools">
            <el-button size="small" type="success" @click="optimizePrompt">
              <el-icon><MagicStick /></el-icon> AI 优化
            </el-button>
            <el-button size="small" type="primary" @click="savePrompt">保存更改</el-button>
            <el-button size="small" type="danger" @click="deletePrompt">删除提示词</el-button>
          </div>
        </div>

        <div class="editor-body">
          <div v-if="activeEditorTab === 'edit'" class="content-tab">
            <el-input
              v-model="currentPrompt.content"
              type="textarea"
              :rows="20"
              placeholder="输入 System Prompt... 使用 {{variable}} 定义变量"
            />
            <div class="variable-tags">
              <span>识别到的变量:</span>
              <el-tag v-for="v in detectedVars" :key="v" size="small" style="margin-left: 5px;">{{ v }}</el-tag>
            </div>
          </div>

          <div v-if="activeEditorTab === 'vars'" class="vars-tab">
            <el-table :data="currentPrompt.variables" size="small">
              <el-table-column prop="name" label="变量名" width="150" />
              <el-table-column prop="description" label="描述">
                <template #default="{ row }">
                  <el-input v-model="row.description" size="small" />
                </template>
              </el-table-column>
              <el-table-column prop="default_value" label="默认值">
                <template #default="{ row }">
                  <el-input v-model="row.default_value" size="small" />
                </template>
              </el-table-column>
            </el-table>
          </div>

          <div v-if="activeEditorTab === 'history'" class="history-tab">
            <el-timeline>
              <el-timeline-item
                v-for="h in history"
                :key="h.id"
                :timestamp="h.time"
                :type="h.isCurrent ? 'primary' : ''"
              >
                <div class="history-card">
                  <h4>版本 v{{ h.version }} <el-tag v-if="h.isCurrent" size="small">当前</el-tag></h4>
                  <p>{{ h.remark }}</p>
                  <div class="history-ops">
                    <el-button link type="primary" size="small" @click="viewCompare(h)">查看对比</el-button>
                    <el-button link type="warning" size="small" v-if="!h.isCurrent" @click="rollbackVersion(h)">回滚此版本</el-button>
                  </div>
                </div>
              </el-timeline-item>
            </el-timeline>

            <el-dialog v-model:visible="compareDialogVisible" width="60%" title="版本对比">
              <div v-if="compareLoading">正在加载对比...</div>
              <div v-else>
                <h4>内容差异</h4>
                <pre style="background:#f7f7f7;padding:10px;border-radius:4px;max-height:400px;overflow:auto">{{ compareText }}</pre>
                <h4 style="margin-top:12px">变量差异</h4>
                <div v-if="compareVars">
                  <div><strong>新增:</strong> {{ compareVars.added || [] }}</div>
                  <div><strong>移除:</strong> {{ compareVars.removed || [] }}</div>
                  <div><strong>修改:</strong> {{ compareVars.modified || [] }}</div>
                </div>
              </div>
              <template #footer>
                <el-button @click="compareDialogVisible = false">关闭</el-button>
              </template>
            </el-dialog>
          </div>

          <div v-if="activeEditorTab === 'preview'" class="preview-tab">
             <div class="preview-inputs">
                <h5>预览变量注入</h5>
                <div v-for="v in currentPrompt.variables" :key="v.name" class="p-input-row">
                  <span>{{ v.name }}:</span>
                  <el-input v-model="previewData[v.name]" size="small" />
                </div>
             </div>
             <el-divider />
             <div class="preview-result">
                <h5>渲染结果</h5>
                <pre class="rendered-text">{{ renderedContent }}</pre>
             </div>
          </div>
        </div>
      </div>
      <div v-else class="empty-state">
        <el-empty description="请从左侧选择一个提示词模版或新建" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { Plus, Search, MagicStick } from '@element-plus/icons-vue'
import { promptApi } from '@/api/prompts'
import { ElMessage } from 'element-plus'

const activeEditorTab = ref('edit')
const searchQuery = ref('')
const currentPrompt = ref<any>(null)
const previewData = ref<any>({})
const loading = ref(false)

const prompts = ref<any[]>([])
const history = ref<any[]>([])
const compareDialogVisible = ref(false)
const compareLoading = ref(false)
const compareText = ref('')
const compareVars = ref<any>(null)

// 获取提示词列表
const fetchPrompts = async () => {
  loading.value = true
  try {
    const res = await promptApi.list({ search: searchQuery.value })
    if (res.code === 200) {
      prompts.value = res.data.items
    }
  } catch (error) {
    console.error('Failed to fetch prompts:', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchPrompts()
})

// 监听内容中的变量变化，自动同步到变量配置表
const detectedVars = computed(() => {
  if (!currentPrompt.value || !currentPrompt.value.content) return []
  const matches = currentPrompt.value.content.match(/\{\{([^}]+)\}\}/g)
  return matches ? [...new Set(matches.map((m: string) => m.replace(/[\{\}]/g, '').trim()))] : []
})

watch(detectedVars, (newVars) => {
  if (!currentPrompt.value) return
  
  const existingVars = currentPrompt.value.variables || []
  const updatedVars = newVars.map(varName => {
    const existing = existingVars.find((v: any) => v.name === varName)
    return existing || { 
      name: varName, 
      type: 'string',
      description: '', 
      required: true,
      default_value: '' 
    }
  })
  
  currentPrompt.value.variables = updatedVars
  
  newVars.forEach(varName => {
    if (previewData.value[varName] === undefined) {
      const vConfig = updatedVars.find((v: any) => v.name === varName)
      previewData.value[varName] = vConfig?.default_value || ''
    }
  })
}, { deep: true })

const renderedContent = computed(() => {
  if (!currentPrompt.value || !currentPrompt.value.content) return ''
  let text = currentPrompt.value.content
  const vars = currentPrompt.value.variables || []
  vars.forEach((v: any) => {
    const val = previewData.value[v.name] || `[${v.name}]`
    text = text.replace(new RegExp(`\\{\\{\\s*${v.name}\\s*\\}\\}`, 'g'), val)
  })
  return text
})

const selectPrompt = async (p: any) => {
  try {
    const res = await promptApi.get(p.id)
    if (res.code === 200) {
      currentPrompt.value = JSON.parse(JSON.stringify(res.data))
      
      // 获取历史版本
      const versionRes = await promptApi.getVersions(p.id)
      if (versionRes.code === 200) {
        history.value = versionRes.data.map(v => ({
          id: v.id,
          version: v.version,
          time: new Date(v.created_at).toLocaleString(),
          remark: v.changelog || '无备注',
          isCurrent: v.version === res.data.version
        }))
      }

      previewData.value = {}
      if (currentPrompt.value.variables) {
        currentPrompt.value.variables.forEach((v: any) => { 
          previewData.value[v.name] = v.default_value || ''
        })
      }
    }
  } catch (error) {
    ElMessage.error('获取提示词详情失败')
  }
}

const optimizePrompt = async () => {
  if (!currentPrompt.value) return
  ElMessage.info('AI 正在分析并优化指令结构...')
  
  try {
    const res = await promptApi.optimize(currentPrompt.value.id)
    if (res.code === 200) {
      currentPrompt.value.content = res.data.optimized_content
      ElMessage.success('提示词已通过 AI 最佳实践完成优化')
    }
  } catch (error) {
    ElMessage.error('AI 优化失败')
  }
}

const savePrompt = async () => {
  if (!currentPrompt.value) return
  
  try {
    const res = await promptApi.update(currentPrompt.value.id, {
      name: currentPrompt.value.name,
      content: currentPrompt.value.content,
      description: currentPrompt.value.description,
      category: currentPrompt.value.category
    })
    
    if (res.code === 200) {
      ElMessage.success(`模板保存成功，已更新版本 v${res.data.version.toFixed(1)}`)
      fetchPrompts()
      selectPrompt(res.data)
    }
  } catch (error) {
    ElMessage.error('保存失败')
  }
}

const createNewPrompt = async () => {
  try {
    const res = await promptApi.create({
      name: '新建提示词',
      content: '你好 {{name}}，请开始你的工作。',
      category: '通用',
      description: '手动创建的新提示词'
    })
    if (res.code === 200) {
      fetchPrompts()
      selectPrompt(res.data)
    }
  } catch (error) {
    ElMessage.error('创建失败')
  }
}

// 查看对比
const viewCompare = async (h: any) => {
  if (!currentPrompt.value) return
  compareDialogVisible.value = true
  compareLoading.value = true
  compareText.value = ''
  compareVars.value = null
  try {
    const v1 = Number(h.version)
    const v2 = Number(currentPrompt.value.version)
    const res = await promptApi.compare(currentPrompt.value.id, v1, v2)
    if (res.code === 200) {
      const data = res.data
      // 后端可能返回 content_diff 或 content_diff 字段
      const diff = data.content_diff || data.diff || data.content_diff
      if (Array.isArray(diff)) {
        compareText.value = diff.join('\n')
      } else if (typeof diff === 'string') {
        compareText.value = diff
      } else if (data.content_diff) {
        compareText.value = JSON.stringify(data.content_diff, null, 2)
      } else {
        compareText.value = '未返回差异内容'
      }

      compareVars.value = data.variables || {}
    } else {
      compareText.value = '获取对比失败'
    }
  } catch (e) {
    compareText.value = '获取对比出错'
  } finally {
    compareLoading.value = false
  }
}

// 回滚版本
const rollbackVersion = async (h: any) => {
  if (!currentPrompt.value) return
  try {
    const v = Number(h.version)
    const res = await promptApi.rollback(currentPrompt.value.id, v)
    if (res.code === 200) {
      ElMessage.success('回滚成功')
      // 重新加载当前提示词与列表
      await fetchPrompts()
      await selectPrompt(currentPrompt.value)
    } else {
      ElMessage.error('回滚失败')
    }
  } catch (e) {
    ElMessage.error('回滚出错')
  }
}

// 删除提示词
const deletePrompt = async () => {
  if (!currentPrompt.value) return
  const ok = window.confirm('确认要删除当前提示词吗？此操作不可撤销。')
  if (!ok) return
  try {
    const res = await promptApi.delete(currentPrompt.value.id)
    if (res.status === 200 || res.code === 200) {
      ElMessage.success('提示词已删除')
      currentPrompt.value = null
      // 刷新列表
      await fetchPrompts()
    } else {
      ElMessage.error('删除失败')
    }
  } catch (e) {
    ElMessage.error('删除出错')
  }
}
</script>

<style scoped>
/* 占满剩余屏幕：头部固定高度，主区域占满其余高度且水平填充 */
.prompt-management {
  position: relative;
  height: 100vh;
  width: 100%;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}
.page-header {
  padding: 12px 20px;
  border-bottom: 1px solid #eee;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex: 0 0 56px; /* 固定头部高度 */
}
.main-layout {
  flex: 1 1 auto;
  display: flex;
  width: 100%;
  height: auto;
  overflow: hidden;
}
.sidebar {
  width: 260px;
  border-right: 1px solid #eee;
  padding: 15px;
  overflow-y: auto;
  height: 100%;
  box-sizing: border-box;
}
.prompt-item { padding: 12px; border-radius: 6px; cursor: pointer; margin-bottom: 8px; border: 1px solid transparent; }
.prompt-item:hover { background: #f5f7fa; }
.prompt-item.active { background: #ecf5ff; border-color: #409eff; }
.item-title { font-weight: 500; font-size: 14px; margin-bottom: 5px; }
.item-meta { display: flex; justify-content: space-between; align-items: center; }
.version { font-size: 12px; color: #999; }
.editor-container {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  background: #fff;
  height: 100%;
  box-sizing: border-box;
}
.editor-header { padding: 0 20px; border-bottom: 1px solid #eee; display: flex; justify-content: space-between; align-items: center; flex: 0 0 56px; }
.editor-body { flex: 1 1 auto; padding: 20px; overflow: auto; height: calc(100% - 56px); box-sizing: border-box; }
.variable-tags { margin-top: 15px; color: #666; font-size: 13px; }
.p-input-row { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.p-input-row span { width: 100px; text-align: right; }
.rendered-text { background: #f9f9f9; padding: 15px; border-radius: 4px; white-space: pre-wrap; font-family: monospace; }
</style>
