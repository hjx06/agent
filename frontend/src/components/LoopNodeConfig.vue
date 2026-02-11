<template>
  <div class="loop-node-config">
    <el-form :model="config" label-position="top" size="small">
      <!-- 循环类型 -->
      <el-form-item label="循环类型">
        <el-radio-group v-model="config.loopType" @change="handleLoopTypeChange">
          <el-radio-button label="count">固定次数</el-radio-button>
          <el-radio-button label="condition">条件循环</el-radio-button>
          <el-radio-button label="foreach">遍历循环</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 固定次数配置 -->
      <template v-if="config.loopType === 'count'">
        <el-form-item label="循环次数">
          <el-input-number 
            v-model="config.count" 
            :min="1" 
            :max="100"
            @change="emitChange"
          />
        </el-form-item>
      </template>

      <!-- 条件循环配置 -->
      <template v-if="config.loopType === 'condition'">
        <el-form-item label="循环条件">
          <el-input
            v-model="config.condition"
            type="textarea"
            :rows="3"
            placeholder="例如: {{counter}} < 10"
            @change="emitChange"
          />
          <div class="form-tip">
            <el-icon><InfoFilled /></el-icon>
            使用 {{变量名}} 引用工作流变量
          </div>
        </el-form-item>

        <el-form-item label="最大迭代次数">
          <el-input-number 
            v-model="config.maxIterations" 
            :min="1" 
            :max="1000"
            @change="emitChange"
          />
          <div class="form-tip">
            防止无限循环的安全限制
          </div>
        </el-form-item>
      </template>

      <!-- 遍历循环配置 -->
      <template v-if="config.loopType === 'foreach'">
        <el-form-item label="遍历数据源">
          <el-select 
            v-model="config.dataSource" 
            placeholder="选择变量或表达式"
            filterable
            allow-create
            @change="emitChange"
          >
            <el-option 
              v-for="variable in availableVariables" 
              :key="variable.name"
              :label="variable.name"
              :value="`{{${variable.name}}}`"
            >
              <span>{{ variable.name }}</span>
              <span style="color: #909399; font-size: 12px; margin-left: 8px">
                {{ variable.type }}
              </span>
            </el-option>
          </el-select>
        </el-form-item>

        <el-form-item label="迭代变量名">
          <el-input
            v-model="config.iteratorVariable"
            placeholder="item"
            @change="emitChange"
          />
        </el-form-item>

        <el-form-item label="索引变量名">
          <el-input
            v-model="config.indexVariable"
            placeholder="index (可选)"
            @change="emitChange"
          />
        </el-form-item>
      </template>

      <el-divider />

      <!-- 循环体节点 -->
      <el-form-item label="循环体">
        <div class="loop-body-config">
          <div class="loop-body-header">
            <span>循环内执行的节点</span>
            <el-button type="primary" size="small" text @click="addLoopNode">
              <el-icon><Plus /></el-icon>
              添加节点
            </el-button>
          </div>

          <draggable 
            v-model="config.bodyNodes" 
            item-key="id"
            handle=".drag-handle"
            @end="emitChange"
          >
            <template #item="{ element, index }">
              <div class="loop-node-item">
                <el-icon class="drag-handle"><Rank /></el-icon>
                <span class="node-index">{{ index + 1 }}</span>
                <el-select 
                  v-model="element.nodeId" 
                  placeholder="选择节点"
                  size="small"
                  @change="emitChange"
                >
                  <el-option 
                    v-for="node in availableNodes" 
                    :key="node.id"
                    :label="node.name"
                    :value="node.id"
                  />
                </el-select>
                <el-button 
                  type="danger" 
                  size="small" 
                  text
                  @click="removeLoopNode(index)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
            </template>
          </draggable>

          <div v-if="config.bodyNodes.length === 0" class="empty-body">
            点击"添加节点"设置循环体
          </div>
        </div>
      </el-form-item>

      <el-divider />

      <!-- 循环控制选项 -->
      <el-form-item label="循环控制">
        <div class="control-options">
          <el-checkbox v-model="config.breakOnError" @change="emitChange">
            遇到错误时中断
          </el-checkbox>
          
          <el-checkbox v-model="config.continueOnEmpty" @change="emitChange">
            数据为空时继续
          </el-checkbox>

          <el-checkbox v-model="config.parallel" @change="emitChange">
            并行执行
          </el-checkbox>
        </div>
      </el-form-item>

      <!-- 并行配置 -->
      <template v-if="config.parallel">
        <el-form-item label="最大并发数">
          <el-input-number 
            v-model="config.maxConcurrency" 
            :min="1" 
            :max="20"
            @change="emitChange"
          />
        </el-form-item>
      </template>

      <!-- 结果聚合 -->
      <el-form-item label="结果聚合">
        <el-select v-model="config.aggregation" @change="emitChange">
          <el-option label="收集为列表" value="list" />
          <el-option label="仅保留最后一个" value="last" />
          <el-option label="合并为对象" value="merge" />
          <el-option label="不聚合" value="none" />
        </el-select>
      </el-form-item>

      <el-form-item label="结果变量名">
        <el-input
          v-model="config.resultVariable"
          placeholder="loop_result"
          @change="emitChange"
        />
      </el-form-item>

      <el-divider />

      <!-- 预览 -->
      <div class="loop-preview">
        <div class="preview-header">
          <el-icon><View /></el-icon>
          <span>循环预览</span>
        </div>
        <div class="preview-content">
          <div class="pseudo-code">
            <template v-if="config.loopType === 'count'">
              <span class="keyword">for</span> i = 1 <span class="keyword">to</span> {{ config.count }} <span class="keyword">do</span>
            </template>
            <template v-else-if="config.loopType === 'condition'">
              <span class="keyword">while</span> ({{ config.condition || '条件' }}) <span class="keyword">do</span>
            </template>
            <template v-else-if="config.loopType === 'foreach'">
              <span class="keyword">foreach</span> {{ config.iteratorVariable || 'item' }} <span class="keyword">in</span> {{ config.dataSource || '数据源' }} <span class="keyword">do</span>
            </template>
            <div class="indent">
              <template v-if="config.bodyNodes.length > 0">
                <div v-for="(node, index) in config.bodyNodes" :key="index">
                  → {{ getNodeName(node.nodeId) }}
                </div>
              </template>
              <template v-else>
                <span class="comment">// 循环体为空</span>
              </template>
            </div>
            <span class="keyword">end</span>
          </div>
        </div>
      </div>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { InfoFilled, Plus, Delete, Rank, View } from '@element-plus/icons-vue'
import draggable from 'vuedraggable'

interface LoopBodyNode {
  id: string
  nodeId: string
}

interface LoopConfig {
  loopType: 'count' | 'condition' | 'foreach'
  count: number
  condition: string
  maxIterations: number
  dataSource: string
  iteratorVariable: string
  indexVariable: string
  bodyNodes: LoopBodyNode[]
  breakOnError: boolean
  continueOnEmpty: boolean
  parallel: boolean
  maxConcurrency: number
  aggregation: 'list' | 'last' | 'merge' | 'none'
  resultVariable: string
}

const props = defineProps<{
  modelValue: Partial<LoopConfig>
  availableNodes: Array<{ id: string; name: string; type: string }>
  availableVariables: Array<{ name: string; type: string }>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: LoopConfig]
}>()

const config = reactive<LoopConfig>({
  loopType: 'count',
  count: 5,
  condition: '',
  maxIterations: 100,
  dataSource: '',
  iteratorVariable: 'item',
  indexVariable: '',
  bodyNodes: [],
  breakOnError: true,
  continueOnEmpty: false,
  parallel: false,
  maxConcurrency: 5,
  aggregation: 'list',
  resultVariable: 'loop_result',
  ...props.modelValue
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  Object.assign(config, newVal)
}, { deep: true })

// 发送变化
const emitChange = () => {
  emit('update:modelValue', { ...config })
}

// 处理循环类型变化
const handleLoopTypeChange = () => {
  emitChange()
}

// 添加循环节点
const addLoopNode = () => {
  config.bodyNodes.push({
    id: `node_${Date.now()}`,
    nodeId: ''
  })
  emitChange()
}

// 移除循环节点
const removeLoopNode = (index: number) => {
  config.bodyNodes.splice(index, 1)
  emitChange()
}

// 获取节点名称
const getNodeName = (nodeId: string) => {
  const node = props.availableNodes.find(n => n.id === nodeId)
  return node?.name || '未选择'
}
</script>

<style scoped lang="scss">
.loop-node-config {
  padding: 16px;
}

.form-tip {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.loop-body-config {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px;
}

.loop-body-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-weight: 500;
}

.loop-node-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  background: white;
  border-radius: 4px;
  margin-bottom: 8px;
  border: 1px solid #e4e7ed;

  .drag-handle {
    cursor: grab;
    color: #909399;
  }

  .node-index {
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #409eff;
    color: white;
    border-radius: 50%;
    font-size: 12px;
  }

  .el-select {
    flex: 1;
  }
}

.empty-body {
  text-align: center;
  color: #909399;
  padding: 20px;
}

.control-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.loop-preview {
  background: #1e1e1e;
  border-radius: 8px;
  overflow: hidden;

  .preview-header {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 12px;
    background: #2d2d2d;
    color: #dcdcdc;
    font-size: 12px;
  }

  .preview-content {
    padding: 12px;
  }

  .pseudo-code {
    font-family: 'Consolas', 'Monaco', monospace;
    font-size: 12px;
    color: #dcdcdc;
    line-height: 1.8;

    .keyword {
      color: #569cd6;
      font-weight: bold;
    }

    .comment {
      color: #6a9955;
    }

    .indent {
      padding-left: 24px;
    }
  }
}
</style>
