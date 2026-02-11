<template>
  <div class="output-formatter">
    <div class="formatter-toolbar">
      <el-radio-group v-model="displayFormat" @change="handleFormatChange">
        <el-radio-button label="json">JSON</el-radio-button>
        <el-radio-button label="markdown">Markdown</el-radio-button>
      </el-radio-group>
      <el-button 
        size="small" 
        text 
        @click="copyOutput"
        v-if="output"
      >
        <el-icon><DocumentCopy /></el-icon>
        复制
      </el-button>
    </div>
    
    <div class="formatter-content">
      <pre v-if="displayFormat === 'json'" class="json-output">{{ JSON.stringify(output, null, 2) }}</pre>
      <div v-else class="markdown-output" v-html="markdownHtml"></div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { DocumentCopy } from '@element-plus/icons-vue'
import { generateCodeExecutionMarkdown } from '@/utils/markdown-formatter'
import marked from 'marked'

interface Props {
  output: any
  title?: string
}

const props = withDefaults(defineProps<Props>(), {
  title: '代码执行结果'
})

const displayFormat = ref<'json' | 'markdown'>('json')

const markdownContent = computed(() => {
  if (!props.output) return ''
  
  // 如果是代码执行结果，使用特殊格式化
  if (props.output.success !== undefined && props.output.code) {
    return generateCodeExecutionMarkdown(props.output)
  }
  
  // 否则通用格式化
  return formatObjectToMarkdown(props.output)
})

const markdownHtml = computed(() => {
  if (!markdownContent.value) return ''
  return marked.parse(markdownContent.value)
})

function formatObjectToMarkdown(obj: any, level: number = 0): string {
  if (!obj) return ''
  
  let result = ''
  const indent = '  '.repeat(level)
  
  if (typeof obj === 'string') {
    return obj
  }
  
  if (typeof obj === 'object' && !Array.isArray(obj)) {
    for (const [key, value] of Object.entries(obj)) {
      result += `${indent}**${key}**: `
      
      if (value === null) {
        result += '`null`\n'
      } else if (typeof value === 'object') {
        result += '\n' + formatObjectToMarkdown(value, level + 1)
      } else if (typeof value === 'string' && value.length > 50) {
        result += `\n\`\`\`\n${value}\n\`\`\`\n`
      } else {
        result += `\`${JSON.stringify(value)}\`\n`
      }
    }
  }
  
  return result
}

function handleFormatChange() {
  // 格式切换时的逻辑
}

function copyOutput() {
  const content = displayFormat.value === 'json' 
    ? JSON.stringify(props.output, null, 2)
    : markdownContent.value
  
  navigator.clipboard.writeText(content).then(() => {
    ElMessage.success('已复制到剪贴板')
  })
}
</script>

<style scoped>
.output-formatter {
  border: 1px solid #dcdfe4;
  border-radius: 4px;
  overflow: hidden;
}

.formatter-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px;
  background-color: #f5f7fa;
  border-bottom: 1px solid #dcdfe4;
}

.formatter-content {
  max-height: 500px;
  overflow-y: auto;
  padding: 16px;
  background-color: #fff;
}

.json-output {
  margin: 0;
  padding: 12px;
  background-color: #f5f7fa;
  border: 1px solid #dcdfe4;
  border-radius: 4px;
  font-family: 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  color: #606266;
}

.markdown-output {
  font-size: 14px;
  line-height: 1.8;
}

.markdown-output :deep(h1),
.markdown-output :deep(h2),
.markdown-output :deep(h3) {
  margin: 12px 0 8px 0;
  padding-bottom: 4px;
  border-bottom: 1px solid #dcdfe4;
}

.markdown-output :deep(h1) {
  font-size: 20px;
}

.markdown-output :deep(h2) {
  font-size: 16px;
}

.markdown-output :deep(h3) {
  font-size: 14px;
}

.markdown-output :deep(code) {
  background-color: #f5f7fa;
  padding: 2px 6px;
  border-radius: 3px;
  font-family: 'Courier New', monospace;
  font-size: 12px;
  color: #e74c3c;
}

.markdown-output :deep(pre) {
  background-color: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  overflow-x: auto;
}

.markdown-output :deep(pre code) {
  color: #303133;
  background-color: transparent;
  padding: 0;
}

.markdown-output :deep(strong) {
  color: #303133;
  font-weight: 600;
}

.markdown-output :deep(ul),
.markdown-output :deep(ol) {
  margin: 8px 0;
  padding-left: 24px;
}

.markdown-output :deep(li) {
  margin: 4px 0;
}
</style>
