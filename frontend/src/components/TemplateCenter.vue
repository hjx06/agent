<template>
  <div class="template-center">
    <div class="page-header">
      <h2>行业模版中心</h2>
      <p class="subtitle">预置多种场景的最佳实践，一键创建你的专属 Agent</p>
    </div>

    <div class="filter-section">
      <el-tag 
        v-for="cat in categories" :key="cat" 
        :effect="activeCat === cat ? 'dark' : 'plain'"
        class="cat-tag"
        @click="activeCat = cat"
      >
        {{ cat }}
      </el-tag>
    </div>

    <el-row :gutter="20" class="template-grid">
      <el-col :span="8" v-for="tpl in filteredTemplates" :key="tpl.id">
        <el-card class="tpl-card" shadow="hover">
          <div class="tpl-icon" :style="{ background: tpl.color }">
            <el-icon><component :is="tpl.icon" /></el-icon>
          </div>
          <h3>{{ tpl.title }}</h3>
          <p class="tpl-desc">{{ tpl.description }}</p>
          
          <div class="tpl-features">
            <el-tag v-for="f in tpl.features" :key="f" size="small" effect="light">{{ f }}</el-tag>
          </div>

          <template #footer>
            <div class="card-footer">
              <span class="use-count">已使用 {{ tpl.useCount }}+</span>
              <el-button type="primary" size="small" @click="useTemplate(tpl)">基于模版创建</el-button>
            </div>
          </template>
        </el-card>
      </el-col>
    </el-row>

    <!-- 预览弹窗 -->
    <el-dialog v-model="previewVisible" title="模版详情" width="600px">
      <div v-if="selectedTemplate" class="tpl-preview">
         <section>
            <h4>工作流结构</h4>
            <el-image :src="selectedTemplate.flowImage" placeholder="加载中..." />
         </section>
         <section>
            <h4>核心提示词预览</h4>
            <div class="prompt-box">{{ selectedTemplate.prompt }}</div>
         </section>
      </div>
      <template #footer>
        <el-button @click="previewVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmUse">立即使用</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { ChatLineRound, Reading, Search, DataLine, Files, Postcard } from '@element-plus/icons-vue'
import templatesApi from '@/api/templates'
import { ElMessage } from 'element-plus'

const activeCat = ref('全部')
const categories = ref<string[]>(['全部'])
const industriesData = ref<any[]>([])

const templates = ref<any[]>([])
const loading = ref(false)

const fetchIndustries = async () => {
  try {
    const res = await templatesApi.getIndustries()
    if (res.code === 200) {
      industriesData.value = res.data
      categories.value = ['全部', ...res.data.map(i => i.name)]
    }
  } catch (error) {
    console.error('Failed to fetch industries:', error)
  }
}

const fetchTemplates = async () => {
  loading.value = true
  try {
    const industry = industriesData.value.find(i => i.name === activeCat.value)?.category
    let res
    if (activeCat.value === '全部') {
      res = await templatesApi.list({ page_size: 20 })
    } else {
      res = await templatesApi.getByIndustry(industry)
    }

    if (res.code === 200) {
      const items = Array.isArray(res.data) ? res.data : (res.data as any).items || []
      templates.value = items.map((t: any) => ({
        id: t.id,
        title: t.name,
        category: industriesData.value.find(i => i.category === t.industry)?.name || t.industry,
        icon: 'ChatLineRound',
        color: '#409EFF',
        description: t.description,
        features: t.config?.features || [],
        useCount: t.usage_count,
        prompt: t.config?.system_prompt || '',
        flowImage: t.metadata?.flow_image || '/api/static/tpl/ecommerce_flow.png'
      }))
    }
  } catch (error) {
    console.error('Failed to fetch templates:', error)
  } finally {
    loading.value = false
  }
}

watch(activeCat, () => {
  fetchTemplates()
})

onMounted(() => {
  fetchIndustries()
  fetchTemplates()
})

const previewVisible = ref(false)
const selectedTemplate = ref<any>(null)

const filteredTemplates = computed(() => templates.value)

const useTemplate = (tpl: any) => {
  selectedTemplate.value = tpl
  previewVisible.value = true
}

const confirmUse = async () => {
  if (!selectedTemplate.value) return
  try {
    const res = await templatesApi.apply(selectedTemplate.value.id, {
      name: `我的${selectedTemplate.value.title}`,
      create_agent: true
    })
    if (res.code === 200) {
      ElMessage.success('已根据模版创建 Agent')
      previewVisible.value = false
    }
  } catch (error) {
    ElMessage.error('模版应用失败')
  }
}
</script>

<style scoped>
.template-center { padding: 30px; }
.subtitle { color: #888; margin-top: 5px; }
.filter-section { margin: 30px 0; display: flex; gap: 10px; }
.cat-tag { cursor: pointer; padding: 0 15px; }
.template-grid { margin-top: 20px; }
.tpl-card { margin-bottom: 25px; transition: transform 0.2s; border-radius: 12px; }
.tpl-card:hover { transform: translateY(-5px); }
.tpl-icon { width: 48px; height: 48px; border-radius: 10px; display: flex; align-items: center; justify-content: center; color: white; font-size: 24px; margin-bottom: 15px; }
.tpl-desc { font-size: 13px; color: #666; height: 40px; line-height: 1.5; overflow: hidden; margin: 10px 0; }
.tpl-features { display: flex; flex-wrap: wrap; gap: 5px; height: 28px; overflow: hidden; }
.card-footer { display: flex; justify-content: space-between; align-items: center; }
.use-count { font-size: 12px; color: #999; }
.prompt-box { background: #f5f7fa; padding: 15px; border-radius: 4px; border: 1px solid #e4e7ed; font-size: 13px; margin-top: 10px; color: #606266; }
</style>
