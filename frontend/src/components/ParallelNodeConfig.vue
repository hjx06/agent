<template>
  <div class="parallel-node-config">
    <el-form :model="config" label-width="100px" size="small">
      <!-- 并行分支 -->
      <div class="branches-section">
        <div class="section-header">
          <h4>并行分支</h4>
          <el-button size="small" type="primary" @click="addBranch">
            <el-icon><Plus /></el-icon>
            添加分支
          </el-button>
        </div>

        <div class="branches-list">
          <div
            v-for="(branch, index) in config.branches"
            :key="branch.id"
            class="branch-item"
          >
            <div class="branch-header">
              <el-input
                v-model="branch.name"
                size="small"
                placeholder="分支名称"
                class="branch-name"
              />
              <el-tag size="small" type="info">{{ branch.nodes?.length || 0 }} 个节点</el-tag>
              <el-button
                size="small"
                text
                type="danger"
                @click="removeBranch(index)"
                :disabled="config.branches.length <= 2"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>

            <div class="branch-content">
              <el-select
                v-model="branch.nodes"
                multiple
                filterable
                placeholder="选择节点"
              >
                <el-option
                  v-for="node in availableNodes"
                  :key="node.id"
                  :label="node.name"
                  :value="node.id"
                  :disabled="isNodeUsed(node.id, branch.id)"
                />
              </el-select>
            </div>

            <!-- 分支条件 (可选) -->
            <div class="branch-condition">
              <el-checkbox v-model="branch.has_condition">条件执行</el-checkbox>
              <el-input
                v-if="branch.has_condition"
                v-model="branch.condition"
                size="small"
                placeholder="输入条件表达式, 如: state.type == 'A'"
              />
            </div>
          </div>
        </div>
      </div>

      <el-divider />

      <!-- 执行配置 -->
      <el-form-item label="并发限制">
        <el-input-number v-model="config.max_concurrency" :min="1" :max="20" />
        <span class="hint">最大同时执行的分支数</span>
      </el-form-item>

      <el-form-item label="超时时间">
        <el-input-number v-model="config.timeout" :min="0" :max="3600" />
        <span class="hint">秒 (0表示无限制)</span>
      </el-form-item>

      <el-form-item label="失败策略">
        <el-radio-group v-model="config.failure_strategy">
          <el-radio label="fail_fast">快速失败</el-radio>
          <el-radio label="continue">继续执行</el-radio>
          <el-radio label="retry">自动重试</el-radio>
        </el-radio-group>
      </el-form-item>

      <el-form-item v-if="config.failure_strategy === 'retry'" label="重试次数">
        <el-input-number v-model="config.retry_count" :min="1" :max="5" />
      </el-form-item>

      <!-- 结果聚合 -->
      <el-divider content-position="left">结果聚合</el-divider>

      <el-form-item label="聚合方式">
        <el-select v-model="config.aggregation_type">
          <el-option label="合并所有结果" value="merge" />
          <el-option label="只取第一个完成" value="first" />
          <el-option label="等待全部完成" value="all" />
          <el-option label="自定义聚合" value="custom" />
        </el-select>
      </el-form-item>

      <el-form-item v-if="config.aggregation_type === 'custom'" label="聚合函数">
        <el-input
          v-model="config.custom_aggregator"
          type="textarea"
          :rows="5"
          placeholder="def aggregate(results):
    # results 是所有分支结果的列表
    return merged_result"
        />
      </el-form-item>

      <el-form-item label="结果命名">
        <el-switch v-model="config.named_results" />
        <span class="hint">使用分支名作为结果键名</span>
      </el-form-item>

      <!-- 同步点 -->
      <el-divider content-position="left">同步点</el-divider>

      <el-form-item label="等待策略">
        <el-radio-group v-model="config.wait_strategy">
          <el-radio label="all">等待所有分支</el-radio>
          <el-radio label="any">任一分支完成</el-radio>
          <el-radio label="majority">多数分支完成</el-radio>
          <el-radio label="custom">自定义数量</el-radio>
        </el-radio-group>
      </el-form-item>

      <el-form-item v-if="config.wait_strategy === 'custom'" label="等待数量">
        <el-input-number
          v-model="config.wait_count"
          :min="1"
          :max="config.branches.length"
        />
        <span class="hint">至少等待 N 个分支完成</span>
      </el-form-item>
    </el-form>

    <!-- 可视化预览 -->
    <div class="parallel-preview">
      <h4>执行流程预览</h4>
      <div class="flow-diagram">
        <div class="fork-point">
          <div class="point-icon">⧉</div>
          <span>并行开始</span>
        </div>
        
        <div class="branches-diagram">
          <div
            v-for="branch in config.branches"
            :key="branch.id"
            class="branch-diagram"
          >
            <div class="branch-line"></div>
            <div class="branch-label">
              {{ branch.name || '未命名分支' }}
              <span v-if="branch.has_condition" class="condition-badge">?</span>
            </div>
            <div class="branch-nodes">
              <span v-for="nodeId in branch.nodes" :key="nodeId" class="node-badge">
                {{ getNodeName(nodeId) }}
              </span>
              <span v-if="!branch.nodes?.length" class="empty-hint">无节点</span>
            </div>
          </div>
        </div>

        <div class="join-point">
          <div class="point-icon">⧊</div>
          <span>聚合 ({{ getWaitStrategyLabel() }})</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { Plus, Delete } from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  nodeId: string
  modelValue: any
  availableNodes: Array<{ id: string; name: string; type: string }>
}>()

// Emits
const emit = defineEmits<{
  (e: 'update:modelValue', value: any): void
}>()

// State
const config = reactive({
  branches: [
    { id: 'branch_1', name: '分支 1', nodes: [], has_condition: false, condition: '' },
    { id: 'branch_2', name: '分支 2', nodes: [], has_condition: false, condition: '' }
  ] as any[],
  max_concurrency: 10,
  timeout: 60,
  failure_strategy: 'continue',
  retry_count: 3,
  aggregation_type: 'merge',
  custom_aggregator: '',
  named_results: true,
  wait_strategy: 'all',
  wait_count: 1
})

// Watch config changes
watch(config, (newConfig) => {
  emit('update:modelValue', { ...newConfig })
}, { deep: true })

// Initialize from props
watch(() => props.modelValue, (value) => {
  if (value) {
    Object.assign(config, value)
  }
}, { immediate: true })

// Methods
const addBranch = () => {
  const newId = `branch_${Date.now()}`
  config.branches.push({
    id: newId,
    name: `分支 ${config.branches.length + 1}`,
    nodes: [],
    has_condition: false,
    condition: ''
  })
}

const removeBranch = (index: number) => {
  config.branches.splice(index, 1)
}

const isNodeUsed = (nodeId: string, currentBranchId: string) => {
  return config.branches.some(
    branch => branch.id !== currentBranchId && branch.nodes?.includes(nodeId)
  )
}

const getNodeName = (nodeId: string) => {
  return props.availableNodes?.find(n => n.id === nodeId)?.name || nodeId
}

const getWaitStrategyLabel = () => {
  const labels: Record<string, string> = {
    all: '全部完成',
    any: '任一完成',
    majority: '多数完成',
    custom: `${config.wait_count}个完成`
  }
  return labels[config.wait_strategy] || config.wait_strategy
}
</script>

<style scoped lang="scss">
.parallel-node-config {
  padding: 16px;
  
  .hint {
    margin-left: 12px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
  
  .branches-section {
    .section-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      
      h4 {
        margin: 0;
        font-size: 14px;
      }
    }
    
    .branches-list {
      .branch-item {
        padding: 12px;
        margin-bottom: 12px;
        background: var(--el-bg-color-page);
        border-radius: 8px;
        border: 1px solid var(--el-border-color-light);
        
        .branch-header {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 12px;
          
          .branch-name {
            width: 150px;
          }
        }
        
        .branch-content {
          margin-bottom: 12px;
          
          .el-select {
            width: 100%;
          }
        }
        
        .branch-condition {
          display: flex;
          align-items: center;
          gap: 12px;
          
          .el-input {
            flex: 1;
          }
        }
      }
    }
  }
  
  .parallel-preview {
    margin-top: 24px;
    padding: 16px;
    background: var(--el-bg-color-page);
    border-radius: 8px;
    
    h4 {
      margin: 0 0 16px;
      font-size: 14px;
    }
    
    .flow-diagram {
      display: flex;
      flex-direction: column;
      align-items: center;
      
      .fork-point,
      .join-point {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 4px;
        
        .point-icon {
          width: 32px;
          height: 32px;
          border-radius: 50%;
          background: var(--el-color-primary);
          color: white;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 16px;
        }
        
        span {
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
      
      .branches-diagram {
        display: flex;
        gap: 24px;
        margin: 16px 0;
        padding: 16px 0;
        position: relative;
        
        &::before {
          content: '';
          position: absolute;
          top: 0;
          left: 50%;
          width: 80%;
          height: 2px;
          background: var(--el-border-color);
          transform: translateX(-50%);
        }
        
        &::after {
          content: '';
          position: absolute;
          bottom: 0;
          left: 50%;
          width: 80%;
          height: 2px;
          background: var(--el-border-color);
          transform: translateX(-50%);
        }
        
        .branch-diagram {
          display: flex;
          flex-direction: column;
          align-items: center;
          min-width: 120px;
          
          .branch-line {
            width: 2px;
            height: 16px;
            background: var(--el-border-color);
          }
          
          .branch-label {
            font-size: 12px;
            font-weight: 500;
            margin-bottom: 8px;
            
            .condition-badge {
              display: inline-block;
              width: 14px;
              height: 14px;
              line-height: 14px;
              text-align: center;
              background: var(--el-color-warning);
              color: white;
              border-radius: 50%;
              font-size: 10px;
              margin-left: 4px;
            }
          }
          
          .branch-nodes {
            display: flex;
            flex-direction: column;
            gap: 4px;
            
            .node-badge {
              padding: 2px 8px;
              background: var(--el-color-primary-light-8);
              color: var(--el-color-primary);
              border-radius: 4px;
              font-size: 11px;
            }
            
            .empty-hint {
              font-size: 11px;
              color: var(--el-text-color-placeholder);
            }
          }
        }
      }
    }
  }
}
</style>
