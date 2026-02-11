# MCP 系统架构与实现细节

## 📐 系统架构图

```
┌─────────────────────────────────────────────────────────────┐
│                     用户界面层 (Frontend)                    │
├─────────────────────────────────────────────────────────────┤
│  WorkflowEditor.vue                                         │
│  ├─ LLM 节点属性面板                                        │
│  │  ├─ 基本配置: 模型、提示词                              │
│  │  └─ 高级配置                                             │
│  │     ├─ 温度、Token 数                                    │
│  │     └─ ⭐ MCP 配置                                       │
│  │        ├─ 启用MCP 开关 ←─────────────┐                 │
│  │        ├─ MCP服务器选择 ←──────────┐ │                 │
│  │        ├─ 启用的工具选择 ←──────┐  │ │                 │
│  │        └─ 工具超时设置 ←────┐   │  │ │                 │
│  └─ 保存工作流                 │   │  │ │                 │
│     └─ 发送 POST /api/workflows │   │  │ │                 │
│                                  ↓   ↓  ↓ ↓                 │
└─────────────────────────────────────────────────────────────┘
                           HTTP/REST
┌─────────────────────────────────────────────────────────────┐
│                     API 层 (Backend)                         │
├─────────────────────────────────────────────────────────────┤
│  api/routes.py                                              │
│  ├─ POST /workflows                                          │
│  │  └─ 保存工作流定义 (包含 MCP 配置)                      │
│  └─ POST /workflows/{id}/execute                             │
│     └─ 执行工作流                                            │
└─────────────────────────────────────────────────────────────┘
                           业务逻辑
┌─────────────────────────────────────────────────────────────┐
│                   服务层 (Services)                          │
├─────────────────────────────────────────────────────────────┤
│  workflow_engine.py                                         │
│  ├─ execute_workflow()                                       │
│  │  └─ _execute_llm_node()                                   │
│  │     ├─ 检查 mcp_enabled                                  │
│  │     ├─ 收集 mcp_tools ⭐                                 │
│  │     ├─ 构建 tools 数据结构                               │
│  │     └─ 调用 llm_service.chat_completion(tools=...)      │
│  │                                                           │
│  llm_service.py                                             │
│  └─ chat_completion(tools=...) ⭐                           │
│     ├─ 创建 ChatOpenAI 实例                                 │
│     ├─ 如果 tools 存在，绑定到 LLM                          │
│     └─ llm.bind(tools=tools) ⭐                             │
│                                                              │
│  mcp_service.py                                             │
│  └─ execute_mcp_tool()                                       │
│     ├─ 查找工具定义                                         │
│     └─ 执行工具并返回结果                                   │
└─────────────────────────────────────────────────────────────┘
                           模型调用
┌─────────────────────────────────────────────────────────────┐
│            LLM 模型 (OpenAI/DeepSeek/etc)                   │
├─────────────────────────────────────────────────────────────┤
│  模型接收:                                                   │
│  ├─ messages (用户提示词)                                    │
│  ├─ tools (可用工具定义) ⭐                                 │
│  └─ temperature, max_tokens                                 │
│                                                              │
│  模型处理:                                                   │
│  ├─ 理解提示词                                              │
│  ├─ 判断是否需要工具                                        │
│  ├─ 如果需要，选择合适工具                                  │
│  └─ 生成工具调用参数                                        │
└─────────────────────────────────────────────────────────────┘
                        工具层 (MCP)
┌─────────────────────────────────────────────────────────────┐
│                   MCP 工具执行                               │
├─────────────────────────────────────────────────────────────┤
│  ⭐ 数据库工具                                              │
│  ├─ PostgreSQL (postgres_query, postgres_exec)               │
│  ├─ MySQL (mysql_query, mysql_exec)                          │
│  └─ SQLite (sqlite_query, sqlite_exec)                       │
│                                                              │
│  ⭐ 搜索工具                                                │
│  └─ Tavily (tavily_search)                                   │
│                                                              │
│  ⭐ 文件系统                                                │
│  ├─ fs_read                                                  │
│  ├─ fs_write                                                 │
│  └─ fs_list                                                  │
│                                                              │
│  ⭐ 天气工具                                                │
│  └─ weather_get                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 💾 数据流详细说明

### 1️⃣ 前端配置阶段

**用户操作**：
```
工作流编辑器 
  → 选择 LLM 节点
  → 打开高级配置
  → 启用 MCP 开关 🔘
  → 选择服务器: PostgreSQL, Tavily
  → 选择工具: postgres_query, tavily_search
  → 设置超时: 30秒
```

**生成的配置对象**：
```javascript
{
  "type": "llm",
  "config": {
    "model": "deepseek-chat",
    "prompt": "请查询数据...",
    "temperature": 0.7,
    "max_tokens": 1000,
    
    // ⭐ MCP 配置部分
    "mcp_enabled": true,
    "mcp_servers": ["postgresql", "tavily"],
    "mcp_tools": ["postgres_query", "tavily_search"],
    "mcp_timeout": 30
  }
}
```

---

### 2️⃣ 保存工作流阶段

**API 调用**：
```bash
POST /api/workflows

Body:
{
  "name": "数据查询助手",
  "definition": {
    "nodes": [
      {
        "id": "llm_1",
        "type": "llm",
        "config": { ... } // 包含上面的 MCP 配置
      }
    ],
    "connections": [...]
  }
}
```

**后端处理**：
```python
# api/routes.py
@app.post("/workflows")
async def create_workflow(request: CreateWorkflowRequest):
    # 接收工作流定义，包含 MCP 配置
    workflow = await workflow_service.create(request.definition)
    # 保存到数据库
    return workflow
```

---

### 3️⃣ 执行工作流阶段

**工作流执行序列**：

```
user_input: "查询用户数据"
        ↓
工作流引擎开始执行
        ↓
遇到 LLM 节点 (llm_1)
        ↓
调用 _execute_llm_node(node_config)
        ↓
检查 mcp_enabled: TRUE
        ↓
读取 MCP 配置:
  - mcp_servers: ["postgresql", "tavily"]
  - mcp_tools: ["postgres_query", "tavily_search"]
        ↓
构建 tools 数组:
  [
    {
      "type": "function",
      "function": {
        "name": "postgres_query",
        "description": "MCP工具: postgres_query"
      }
    },
    {
      "type": "function",
      "function": {
        "name": "tavily_search",
        "description": "MCP工具: tavily_search"
      }
    }
  ]
        ↓
调用 llm_service.chat_completion(
  model_config=...,
  messages=[{"role": "user", "content": prompt}],
  tools=tools  // ⭐ 关键：传递 MCP 工具
)
```

**后端代码**：
```python
# workflow_engine.py - _execute_llm_node 方法
async def _execute_llm_node(self, node_config):
    # ... 提示词变量替换 ...
    
    # ⭐ MCP 处理逻辑
    mcp_enabled = node_config.get('mcp_enabled', False)
    mcp_tools = []
    
    if mcp_enabled:
        mcp_tools_config = node_config.get('mcp_tools', [])
        mcp_servers = node_config.get('mcp_servers', [])
        
        logger.info(f"启用MCP支持，配置的工具: {mcp_tools_config}")
        
        # 构建工具列表
        for tool_name in mcp_tools_config:
            mcp_tools.append({
                'type': 'function',
                'function': {
                    'name': tool_name,
                    'description': f'MCP工具: {tool_name}'
                }
            })
    
    # ⭐ 关键：将 tools 传递给 LLM 服务
    response = await self.llm_service.chat_completion(
        model_config=llm_config,
        messages=messages,
        temperature=node_config.get('temperature', 0.7),
        max_tokens=node_config.get('max_tokens'),
        tools=mcp_tools if mcp_tools else None  # ⭐ HERE
    )
    
    return {'success': True, 'response': response, ...}
```

---

### 4️⃣ LLM 服务处理阶段

**LLM 服务的 chat_completion 方法**：

```python
# llm_service.py
async def chat_completion(
    self,
    model_config: LLMConfig,
    messages: List[Dict[str, str]],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    tools: Optional[List[Dict[str, Any]]] = None  # ⭐ MCP 工具参数
) -> str:
    """调用大模型进行对话完成，支持MCP工具"""
    
    # 创建 LLM 实例
    llm = ChatOpenAI(
        model=model_config.model_name,
        api_key=model_config.api_key,
        base_url=model_config.base_url,
        temperature=temperature or model_config.temperature,
        max_tokens=max_tokens or model_config.max_tokens,
        streaming=False
    )
    
    # ⭐ 如果提供了工具，绑定到 LLM
    if tools:
        logger.info(f"使用MCP工具进行调用: {tools}")
        llm = llm.bind(tools=tools)  # ⭐ 关键步骤
    
    # 转换消息格式
    langchain_messages = [...]
    
    # 调用 LLM（工具已绑定）
    response = await llm.ainvoke(langchain_messages)
    
    return response.content
```

---

### 5️⃣ LLM 模型处理阶段

**模型收到的请求**：

```json
{
  "model": "deepseek-chat",
  "messages": [
    {
      "role": "user",
      "content": "请查询用户表中的活跃用户，然后搜索相关新闻"
    }
  ],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "postgres_query",
        "description": "MCP工具: postgres_query"
      }
    },
    {
      "type": "function",
      "function": {
        "name": "tavily_search",
        "description": "MCP工具: tavily_search"
      }
    }
  ],
  "temperature": 0.7,
  "max_tokens": 1000
}
```

**模型的处理逻辑**：

```
1. 阅读用户提示词
2. 理解任务: "查询用户表" + "搜索新闻"
3. 检查可用工具
4. 决定使用 postgres_query 工具
5. 生成工具调用:
   {
     "type": "function",
     "function": {
       "name": "postgres_query",
       "arguments": {"query": "SELECT * FROM users WHERE active=1"}
     }
   }
6. 等待工具结果
7. 收到结果后，继续处理
8. 决定使用 tavily_search 工具
9. 生成搜索查询
10. 收到搜索结果
11. 整合所有信息
12. 生成最终回应
```

---

### 6️⃣ 工具执行阶段

**PostgreSQL 查询执行**：

```python
# mcp_service.py 或 LLM 框架中处理

tool_call = {
    "name": "postgres_query",
    "arguments": {"query": "SELECT COUNT(*) FROM users WHERE active=1"}
}

result = await execute_mcp_tool(
    server_id="postgresql",
    tool_name="postgres_query",
    arguments=tool_call["arguments"]
)

# 返回结果
{
    "success": True,
    "result": {"count": 1523}
}
```

**Tavily 搜索执行**：

```python
tool_call = {
    "name": "tavily_search",
    "arguments": {"query": "活跃用户趋势 2026"}
}

result = await execute_mcp_tool(
    server_id="tavily",
    tool_name="tavily_search",
    arguments=tool_call["arguments"]
)

# 返回结果
{
    "success": True,
    "result": {
        "results": [
            {"title": "...", "url": "...", "content": "..."},
            ...
        ]
    }
}
```

---

### 7️⃣ 最终输出阶段

**模型生成最终回应**：

```
基于查询和搜索结果：

活跃用户统计：
- 总活跃用户: 1523 人
- 本月新增: 234 人
- 留存率: 89.2%

最新趋势：
根据网络搜索，当前用户活跃度指标显示：
- 社交媒体互动增加 15%
- 应用使用频率提升
- 用户满意度上升

综合建议：
继续优化用户体验，关注新兴用户需求...
```

**返回给前端**：

```json
{
  "success": true,
  "response": "基于查询和搜索结果：\n活跃用户统计：...",
  "mcp_enabled": true,
  "mcp_tools_used": ["postgres_query", "tavily_search"],
  "tokens_used": 1234
}
```

---

## 🔄 完整时序图

```
┌─────────────────────────────────────────────────────────────────┐
│                         时间轴                                    │
└─────────────────────────────────────────────────────────────────┘

用户配置       工作流保存      执行开始      工具调用      结果返回
   │               │             │            │              │
   ▼               ▼             ▼            ▼              ▼

 UI 层          API 层        Engine        Service        Output
┌──────┐       ┌──────┐      ┌──────┐     ┌──────┐        ┌──────┐
│配置  │──────>│保存  │─────>│执行  │────>│工具1 │──┐    │返回  │
│MCP  │       │工作  │      │LLM   │     │调用  │  │    │结果  │
└──────┘       │流   │      │节点  │     └──────┘  │    └──────┘
               └──────┘      │      │              │
                             │      │     ┌──────┐ │
                             │      │────>│工具2 │─┤
                             │      │     │调用  │ │
                             │      │     └──────┘ │
                             │      │              │
                             │      │<─────────────┘
                             └──────┘
```

---

## 📊 配置对应关系

| 前端字段 | 数据库字段 | 后端使用 | LLM 接收 | 最终执行 |
|---------|---------|--------|--------|--------|
| 启用MCP | mcp_enabled | 条件判断 | - | 决定是否使用工具 |
| MCP服务器 | mcp_servers | 工具分类 | - | 工具来源 |
| 启用的工具 | mcp_tools | tools 构建 | tools 数组 | 工具调用 |
| 工具超时 | mcp_timeout | 超时控制 | - | 超时管理 |

---

## 🛠️ 开发者参考

### 添加新的 MCP 工具

1. **定义工具**：在 `mcp_service.py` 中定义
2. **注册工具**：在 `mcpToolsList` 中添加
3. **前端更新**：在 `WorkflowEditor.vue` 中添加到列表

### 修改 LLM 服务

确保保留 `tools` 参数：
```python
async def chat_completion(
    ...,
    tools: Optional[List[Dict[str, Any]]] = None  # ⭐ 重要
) -> str:
```

### 监控和调试

```python
# 启用详细日志
logger.info(f"MCP 配置: {node_config}")
logger.info(f"构建的 tools: {mcp_tools}")
logger.info(f"LLM 工具调用: {response}")
```

---

## ✅ 检查清单

- [ ] 前端 MCP 配置 UI 已添加
- [ ] 后端 MCP 处理逻辑已实现
- [ ] LLM 服务支持 tools 参数
- [ ] 工作流定义包含 MCP 配置
- [ ] 工具列表已定义
- [ ] 日志记录已添加
- [ ] 测试通过

---

## 🚀 下一步

1. **测试工作流** - 创建实际工作流并执行
2. **扩展工具** - 根据需要添加更多 MCP 工具
3. **优化性能** - 监控和优化工具执行时间
4. **用户培训** - 教用户如何配置和使用 MCP

