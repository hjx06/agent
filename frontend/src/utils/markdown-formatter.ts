/**
 * 将 JSON 对象转换为 Markdown 格式
 */
export function formatAsMarkdown(data: any, indent: number = 0): string {
  const indentStr = '  '.repeat(indent)
  
  if (data === null) {
    return '`null`'
  }
  
  if (data === undefined) {
    return '`undefined`'
  }
  
  if (typeof data === 'string') {
    // 如果包含换行，用代码块显示
    if (data.includes('\n')) {
      return `\`\`\`\n${data}\n\`\`\``
    }
    return `\`"${data}"\``
  }
  
  if (typeof data === 'number' || typeof data === 'boolean') {
    return `\`${data}\``
  }
  
  if (Array.isArray(data)) {
    if (data.length === 0) {
      return '`[]`'
    }
    
    // 如果数组只有简单值，用行内格式
    if (data.every(item => typeof item !== 'object')) {
      return `\`[${data.join(', ')}]\``
    }
    
    // 复杂数组用列表显示
    let result = '\n'
    data.forEach((item, index) => {
      result += `${indentStr}- ${formatAsMarkdown(item, indent + 1)}\n`
    })
    return result
  }
  
  if (typeof data === 'object') {
    const keys = Object.keys(data)
    if (keys.length === 0) {
      return '`{}`'
    }
    
    let result = ''
    keys.forEach((key, index) => {
      const value = data[key]
      result += `${indentStr}**${key}**: ${formatAsMarkdown(value, indent + 1)}`
      if (index < keys.length - 1) {
        result += '\n'
      }
    })
    return result
  }
  
  return String(data)
}

/**
 * 为代码执行结果生成 Markdown 报告
 */
export function generateCodeExecutionMarkdown(result: any): string {
  if (!result) return ''
  
  let markdown = '## 代码执行结果\n\n'
  
  if (result.success !== undefined) {
    markdown += `**执行状态**: ${result.success ? '✅ 成功' : '❌ 失败'}\n\n`
  }
  
  if (result.code) {
    markdown += '### 执行代码\n\n'
    markdown += `\`\`\`python\n${result.code}\n\`\`\`\n\n`
  }
  
  if (result.input_parameters && Object.keys(result.input_parameters).length > 0) {
    markdown += '### 输入参数\n\n'
    markdown += formatAsMarkdown(result.input_parameters, 0) + '\n\n'
  }
  
  if (result.result !== undefined && result.result !== null) {
    markdown += '### 执行结果\n\n'
    markdown += formatAsMarkdown(result.result, 0) + '\n\n'
  }
  
  return markdown.trim()
}

/**
 * 转换任何对象为 Markdown
 */
export function toMarkdown(data: any, title?: string): string {
  let result = ''
  
  if (title) {
    result += `# ${title}\n\n`
  }
  
  result += formatAsMarkdown(data, 0)
  
  return result
}
