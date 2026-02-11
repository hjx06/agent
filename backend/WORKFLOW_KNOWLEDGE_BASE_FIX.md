# 工作流知识库配置 - 改进总结

## 问题描述

用户在工作流编辑器中配置"知识库"节点时，问题包括：

1. **知识库列表硬编码** - 只显示"默认知识库"和"电商产品手册"两个硬编码值
2. **无法选择自定义知识库** - 前端列表是静态的，不会动态更新
3. **新建知识库后无法立即使用** - 需要刷新页面才能显示新的知识库

## 根本原因

前端 `WorkflowEditor.vue` 中的知识库列表是硬编码的：

```typescript
// ❌ 原始代码 - 硬编码知识库列表
const knowledgeBases = ref<any[]>([
  { id: 1, name: '默认知识库' },
  { id: 2, name: '电商产品手册' }
])
```

这导致：
- 前端显示的知识库与后端数据库中实际的知识库不同步
- 用户在知识库管理页面创建的新知识库无法立即在工作流中使用
- 无法访问用户上传文档到的自定义知识库

## 解决方案

### 1. 动态加载知识库列表

修改了 `WorkflowEditor.vue` 中的知识库初始化：

```typescript
// ✅ 改进后的代码 - 从后端动态加载
const knowledgeBases = ref<any[]>([])

// 从后端加载知识库列表
const loadKnowledgeBases = async () => {
  try {
    const response = await fetch('/api/knowledge-bases')
    if (response.ok) {
      const data = await response.json()
      knowledgeBases.value = data || []
      console.log('已加载知识库列表:', knowledgeBases.value)
    } else {
      console.error('加载知识库列表失败:', response.status)
      knowledgeBases.value = []
    }
  } catch (error) {
    console.error('加载知识库列表出错:', error)
    knowledgeBases.value = []
  }
}
```

### 2. 在组件初始化时加载知识库

在 `onMounted` 生命周期中调用：

```typescript
onMounted(async () => {
  // ... 其他初始化代码 ...
  
  // 加载知识库列表
  try {
    await loadKnowledgeBases()
  } catch (error) {
    console.error('加载知识库列表失败:', error)
  }
  
  // ... 继续其他初始化 ...
})
```

## 改进结果

### ✅ 知识库选择现在支持：

1. **动态列表** - 显示数据库中所有的知识库
2. **自动更新** - 每次打开工作流编辑器时自动加载最新的知识库列表
3. **完整功能** - 支持选择用户创建的任何知识库
4. **错误处理** - 如果API调用失败，显示空列表而不会崩溃

### 📊 使用流程

1. **创建知识库**
   - 在"知识库管理"页面创建新知识库
   - 上传文档到知识库

2. **配置工作流**
   - 打开工作流编辑器
   - 在知识库节点中，现在能看到刚创建的知识库
   - 选择该知识库进行配置

3. **运行工作流**
   - 工作流运行时会查询选定知识库中的文档
   - 实现知识库集成

## API 端点

后端提供的知识库API：

```
GET /api/knowledge-bases
  ├─ 返回所有知识库列表
  ├─ 返回格式: { id, name, description, document_count, ... }
  └─ 示例响应:
     [
       {
         "id": 1,
         "name": "电商产品手册",
         "description": "电商产品相关知识库",
         "document_count": 5,
         "created_at": "2026-02-01T10:00:00"
       },
       {
         "id": 2,
         "name": "用户常见问题",
         "description": "用户常见问题集合",
         "document_count": 12,
         "created_at": "2026-02-01T10:05:00"
       }
     ]
```

## 修改的文件

- **frontend/src/components/WorkflowEditor.vue**
  - 移除硬编码的知识库列表
  - 添加 `loadKnowledgeBases()` 函数
  - 在 `onMounted` 中调用加载函数

## 注意事项

1. **首次加载** - 工作流编辑器打开时会自动加载知识库列表
2. **刷新** - 如需更新知识库列表，刷新工作流编辑器即可
3. **API依赖** - 需要后端提供 `/api/knowledge-bases` 端点（已存在）

## 后续改进建议

1. **实时同步** - 在知识库管理页面创建新知识库后，自动通知编辑器更新
2. **缓存机制** - 缓存知识库列表，减少API调用
3. **搜索功能** - 在知识库选择框中添加搜索功能（当知识库很多时）
4. **预设选择** - 记住用户最后选择的知识库，下次打开工作流时默认选中

---

**修改时间**: 2026-02-01  
**状态**: ✅ 完成
