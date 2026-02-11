<template>
  <div class="evaluation-view">
    <div class="page-header">
      <h2>自动化评测与批测</h2>
      <p class="subtitle">通过批量数据测试 Agent 性能，对比不同版本的回答准确率</p>
    </div>

    <div class="eval-dashboard">
      <el-row :gutter="20">
        <el-col :span="6">
          <el-statistic title="平均准确率" :value="88.5">
            <template #suffix>%</template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="平均响应时长" :value="1.2">
            <template #suffix>s</template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="累计评测量" :value="10240" />
        </el-col>
        <el-col :span="6">
          <el-button type="primary" size="large" @click="createTest">
            <el-icon><VideoPlay /></el-icon> 发起新任务
          </el-button>
        </el-col>
      </el-row>
    </div>

    <el-tabs v-model="activeTab" style="margin-top: 20px;">
      <el-tab-pane label="评测任务" name="tasks">
        <el-table :data="tasks" style="width: 100%">
          <el-table-column prop="name" label="任务名称" />
          <el-table-column prop="agent" label="测试 Agent" />
          <el-table-column prop="dataset" label="数据集" />
          <el-table-column prop="status" label="状态">
            <template #default="{ row }">
              <el-tag :type="statusColor(row.status)">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="progress" label="进度" width="200">
            <template #default="{ row }">
              <el-progress :percentage="row.progress" />
            </template>
          </el-table-column>
          <el-table-column label="操作">
            <template #default="{ row }">
              <el-button link type="primary" @click="viewReport(row)">报告</el-button>
              <el-button link type="danger" @click="deleteTask(row)">移除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="对比分析 (v1 vs v2)" name="comparison">
        <div class="comparison-area">
          <div class="comp-item" v-for="item in compData" :key="item.id">
            <div class="question">Q: {{ item.question }}</div>
            <el-row :gutter="10">
              <el-col :span="12">
                <div class="ans-box">
                  <div class="ans-header">版本 A (v1.0) <el-tag size="small" type="danger">75分</el-tag></div>
                  <div class="ans-content">{{ item.ansA }}</div>
                </div>
              </el-col>
              <el-col :span="12">
                <div class="ans-box highlight">
                  <div class="ans-header">版本 B (v1.1) <el-tag size="small" type="success">95分</el-tag></div>
                  <div class="ans-content">{{ item.ansB }}</div>
                </div>
              </el-col>
            </el-row>
            <div class="diff-analysis">
              <b>AI 诊断：</b> 版本 B 的回答包含了具体的物流链接，更符合用户预期。
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 新建任务弹窗 -->
    <el-dialog v-model="dialogVisible" title="发起批测任务" width="500px">
      <el-form label-width="100px">
        <el-form-item label="任务名称">
          <el-input v-model="newTask.name" placeholder="如：电商Agent逻辑自测" />
        </el-form-item>
        <el-form-item label="目标 Agent">
          <el-select v-model="newTask.agentId" style="width: 100%">
             <el-option label="客服助理 v1.1" :value="1" />
          </el-select>
        </el-form-item>
        <el-form-item label="测试数据集">
          <el-upload action="#" :auto-upload="false" style="width: 100%">
            <el-button size="small"><el-icon><Upload /></el-icon> 上传 JSONL/CSV</el-button>
            <template #tip><div class="el-upload__tip">每行包含 question 和 expected_answer</div></template>
          </el-upload>
        </el-form-item>
        <el-form-item label="评测模型">
          <el-select v-model="newTask.judgeModel" style="width: 100%">
             <el-option label="GPT-4o (推荐)" value="gpt-4o" />
             <el-option label="Claude 3.5 Sonnet" value="claude-3-5" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="startTask">开始运行</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { VideoPlay, Upload } from '@element-plus/icons-vue'

const activeTab = ref('tasks')
const dialogVisible = ref(false)
const newTask = ref({ name: '', agentId: null, judgeModel: 'gpt-4o' })

const tasks = ref([
  { id: 1, name: '回归测试-订单查询', agent: '电商助理', dataset: 'Order_QA_50.csv', status: '运行中', progress: 65 },
  { id: 2, name: '意图分类准确率', agent: '通用路由', dataset: 'Intent_Test_200.jsonl', status: '已完成', progress: 100 }
])

const compData = ref([
  { 
    id: 1, 
    question: '我的快递到哪了？单号是 123456',
    ansA: '亲，请提供详细单号，我为您查询。',
    ansB: '经查询，您的快递 123456 正在 [杭州分拨中心] 发往 [上海], 预计明天到达。点击查看详细记录：http://exp.com/123456'
  }
])

const statusColor = (s: string) => {
  if (s === '运行中') return 'primary'
  if (s === '已完成') return 'success'
  return 'info'
}

const createTest = () => { dialogVisible.value = true }
const startTask = () => { 
  dialogVisible.value = false; 
  tasks.value.unshift({ 
    id: Date.now(), 
    name: newTask.value.name || '新评测任务',
    agent: '客服助理', 
    dataset: 'manual_upload.csv', 
    status: '运行中', 
    progress: 0 
  })
}
const viewReport = (row: any) => { ElMessage.info(`查看任务报告: ${row.name}`) }
const deleteTask = (row: any) => { tasks.value = tasks.value.filter(t => t.id !== row.id) }
</script>

<style scoped>
.evaluation-view { padding: 30px; }
.subtitle { color: #888; font-size: 14px; margin-top: 5px; }
.eval-dashboard { background: #f8fafc; padding: 25px; border-radius: 12px; margin-top: 20px; border: 1px solid #edf2f7; }
.comparison-area { padding: 10px; }
.comp-item { margin-bottom: 30px; border-bottom: 1px dashed #eee; padding-bottom: 20px; }
.question { font-weight: 600; margin-bottom: 15px; background: #f0f2f5; padding: 8px 12px; border-radius: 4px; }
.ans-box { border: 1px solid #e4e7ed; border-radius: 8px; overflow: hidden; height: 180px; display: flex; flex-direction: column; }
.ans-box.highlight { border-color: #67C23A; box-shadow: 0 0 8px rgba(103, 194, 58, 0.1); }
.ans-header { background: #f5f7fa; padding: 10px; font-size: 13px; font-weight: bold; border-bottom: 1px solid #eee; display: flex; justify-content: space-between; }
.ans-content { padding: 15px; font-size: 13px; line-height: 1.6; color: #333; overflow-y: auto; flex: 1; }
.diff-analysis { margin-top: 15px; padding: 12px; background: #fdf6ec; border-radius: 6px; font-size: 13px; color: #8a6d3b; border-left: 4px solid #e6a23c; }
</style>
