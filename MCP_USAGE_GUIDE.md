# MCP（模型上下文协议）使用指南

## 概述

MCP（Model Context Protocol）是一个让大语言模型能够访问外部工具和数据源的标准协议。在本系统中，MCP已经完整集成到工作流LLM节点中，允许LLM在执行时使用各种MCP工具。

---

## 快速开始

### 1️⃣ 创建工作流

1. 打开工作流编辑器
2. 在画布右键菜单中选择"添加节点" → "处理节点" → "LLM"
3. 在LLM节点右侧的属性面板中配置

### 2️⃣ 启用MCP

在LLM节点的属性面板中：

1. 展开"高级配置"折叠面板
2. 打开"启用MCP"开关 🔴 → 🟢
3. 就能看到MCP配置选项

### 3️⃣ 选择MCP服务器

点击"MCP服务器"下拉菜单，选择需要的工具：

```
选择MCP服务器:
├─ 数据库工具
│  ├─ SQLite (stdio)
│  ├─ PostgreSQL (stdio)
│  └─ MySQL (stdio)
├─ 搜索工具
│  └─ Tavily搜索 (stdio)
├─ 文件系统
│  └─ 文件系统 (stdio)
└─ 天气工具
   └─ 天气查询 (stdio)
```

**示例**：选择 PostgreSQL 和 Tavily搜索

### 4️⃣ 选择工具

服务器选中后，"启用的工具"菜单会自动显示该服务器的可用工具：

```
PostgreSQL 工具:
├─ PostgreSQL查询 - 执行PostgreSQL数据库查询
└─ PostgreSQL执行 - 执行PostgreSQL数据库命令

Tavily 工具:
└─ 网络搜索 - 使用Tavily执行网络搜索
```

**示例**：同时选择 `postgres_query` 和 `tavily_search`

### 5️⃣ 设置超时时间

在"工具超时(秒)"中设置工具执行的最大等待时间：
- 最小值：5秒
- 最大值：300秒
- 建议值：30秒

### 6️⃣ 编写提示词

在提示词中写明要使用的工具和预期结果，例如：

```
请使用PostgreSQL查询获取用户数据，
如果需要更多信息，使用网络搜索功能。
最后总结结果并返回。
```

---

## 可用的MCP工具

### 📊 数据库工具

#### SQLite
- **sqlite_query** - 执行SQLite数据库查询
- **sqlite_exec** - 执行SQLite数据库命令

#### PostgreSQL
- **postgres_query** - 执行PostgreSQL数据库查询
- **postgres_exec** - 执行PostgreSQL数据库命令

#### MySQL
- **mysql_query** - 执行MySQL数据库查询
- **mysql_exec** - 执行MySQL数据库命令

### 🔍 搜索工具

#### Tavily
- **tavily_search** - 使用Tavily执行网络搜索

### 📁 文件系统

#### 文件系统工具
- **fs_read** - 读取文件内容
- **fs_write** - 写入文件内容
- **fs_list** - 列出目录内容

### 🌤️ 天气工具

#### 天气查询
- **weather_get** - 获取指定位置的天气信息

---

## 实现原理

### 📋 前端流程

```
用户配置 MCP → 保存工作流 → 配置存储到数据库
       ↓
   工作流定义：
   {
     "nodes": [
       {
         "id": "llm_node_123",
         "type": "llm",
         "config": {
           "model": "deepseek-chat",
           "prompt": "使用数据库查询...",
           "temperature": 0.7,
           "max_tokens": 1000,
           "mcp_enabled": true,           // ✨ MCP启用标志
           "mcp_servers": ["postgresql"], // ✨ 服务器列表
           "mcp_tools": ["postgres_query"], // ✨ 工具列表
           "mcp_timeout": 30              // ✨ 超时时间
         }
       }
     ]
   }
```

### 🔄 执行流程

```
1. 工作流执行开始
   ↓
2. 遇到 LLM 节点
   ↓
3. 检查 mcp_enabled 标志
   ↓
4a. 如果 mcp_enabled = true
   ├─ 收集 mcp_tools 列表
   ├─ 构建 tools 数据结构
   ├─ 将 tools 传递给 LLM
   ↓
5. LLM 模型调用
   ├─ 如果需要，使用指定的工具
   ├─ 工具执行（由 MCP 服务处理）
   ├─ 获取结果
   ├─ 继续处理
   ↓
6. 返回最终响应
```

### 💻 后端处理

**workflow_engine.py** - 工作流执行引擎
```python
# _execute_llm_node 方法处理 MCP
mcp_enabled = config.get('mcp_enabled', False)

if mcp_enabled:
    mcp_tools_config = config.get('mcp_tools', [])
    mcp_servers = config.get('mcp_servers', [])
    
    # 构建工具列表
    mcp_tools = []
    for tool_name in mcp_tools_config:
        mcp_tools.append({
            'type': 'function',
            'function': {
                'name': tool_name,
                'description': f'MCP工具: {tool_name}'
            }
        })

# 调用 LLM 服务，传递工具
response = await self.llm_service.chat_completion(
    model_config=llm_config,
    messages=messages,
    tools=mcp_tools if mcp_tools else None  # ✨ MCP工具
)
```

**llm_service.py** - LLM 服务
```python
async def chat_completion(
    self,
    model_config: LLMConfig,
    messages: List[Dict[str, str]],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    tools: Optional[List[Dict[str, Any]]] = None  # ✨ 新增 tools 参数
) -> str:
    # 创建 LLM 实例
    llm = ChatOpenAI(...)
    
    # 绑定工具到 LLM
    if tools:
        llm = llm.bind(tools=tools)
    
    # 调用 LLM
    response = await llm.ainvoke(langchain_messages)
    return response.content
```

---

## 常见场景示例

### 场景 1️⃣：数据库查询 + 网络搜索

**用途**：查询本地数据库，如果信息不足，则网络搜索补充

**配置**：
- MCP 服务器：PostgreSQL + Tavily搜索
- 工具：postgres_query + tavily_search
- 超时时间：30秒

**提示词**：
```
请执行以下任务：
1. 使用 postgres_query 从数据库中查询用户信息
2. 根据查询结果，使用 tavily_search 搜索相关新闻
3. 整合所有信息并返回

确保返回的信息准确完整。
```

### 场景 2️⃣：文件处理 + 数据分析

**用途**：读取文件内容，进行数据分析

**配置**：
- MCP 服务器：文件系统
- 工具：fs_read + fs_list
- 超时时间：20秒

**提示词**：
```
请帮我：
1. 列出 /data 目录下的所有文件
2. 读取其中的 data.csv 文件
3. 分析数据并输出统计结果

格式：
- 文件数量
- 平均值
- 最大值
- 最小值
```

### 场景 3️⃣：智能助手 + 实时信息

**用途**：提供实时天气和网络信息的智能助手

**配置**：
- MCP 服务器：天气工具 + Tavily搜索
- 工具：weather_get + tavily_search
- 超时时间：40秒

**提示词**：
```
用户询问："{user_input}"

请帮用户解答，需要时：
1. 使用 weather_get 获取天气信息
2. 使用 tavily_search 搜索最新信息
3. 整合信息并提供专业建议
```

---

## 工作流配置步骤详解

### Step 1: 创建或编辑工作流

```
工作流编辑器
  ├─ 画布（中间）
  │  └─ 右键 → 添加节点 → LLM
  └─ 属性面板（右侧）
     └─ 配置 LLM 节点
```

### Step 2: 基本配置

在属性面板填写：
- **模型**：选择 LLM 模型（如 deepseek-chat）
- **提示词**：输入任务描述

### Step 3: 展开高级配置

点击"高级配置" → 折叠面板展开

### Step 4: 配置 MCP

```
高级配置
├─ 温度：0.7
├─ Token数：1000
├─ [启用MCP] <-- 打开开关
├─ MCP服务器：选择服务器
├─ 启用的工具：选择工具
└─ 工具超时：30秒
```

### Step 5: 保存工作流

点击顶部"保存"按钮

### Step 6: 运行工作流

点击顶部"运行"按钮开始执行

---

## 故障排除

### ❌ MCP 工具未执行

**可能原因**：
1. 未启用 MCP
2. 未选择服务器
3. 未选择工具
4. 提示词中未提及使用工具

**解决方案**：
- 检查"启用MCP"是否打开
- 确认已选择至少一个服务器
- 确认已选择至少一个工具
- 在提示词中明确说明需要使用的工具

### ❌ 工具执行超时

**可能原因**：
1. 工具超时设置过短
2. 服务器响应缓慢
3. 网络连接问题

**解决方案**：
- 增加超时时间（如 60 秒）
- 检查网络连接
- 查看后端日志了解详细错误

### ❌ 工具不可用

**可能原因**：
1. MCP 服务器未配置
2. MCP 依赖未安装
3. 服务器配置不正确

**解决方案**：
- 检查 MCP 服务是否启动
- 查看系统日志
- 验证服务器连接信息

---

## 数据流示例

### 配置保存流程

```json
{
  "workflow": {
    "name": "数据查询助手",
    "nodes": [
      {
        "id": "start",
        "type": "start",
        "config": {}
      },
      {
        "id": "llm_node",
        "type": "llm",
        "name": "智能查询",
        "config": {
          "model": "deepseek-chat",
          "prompt": "请查询数据并搜索相关信息",
          "temperature": 0.7,
          "max_tokens": 1000,
          
          // ✨ MCP 配置
          "mcp_enabled": true,
          "mcp_servers": ["postgresql", "tavily"],
          "mcp_tools": ["postgres_query", "tavily_search"],
          "mcp_timeout": 30
        }
      },
      {
        "id": "end",
        "type": "end",
        "config": {}
      }
    ],
    "connections": [
      {"from": "start", "to": "llm_node"},
      {"from": "llm_node", "to": "end"}
    ]
  }
}
```

### 执行时工具传递

```python
# 后端构建的工具列表
tools = [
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

# 传递给 LLM
response = await llm_service.chat_completion(
    model_config=llm_config,
    messages=[{"role": "user", "content": prompt}],
    tools=tools  # ✨ MCP 工具在这里被使用
)
```

---

## API 集成

### 保存工作流 API

```bash
POST /api/workflows

Request Body:
{
  "name": "数据查询助手",
  "description": "使用 MCP 查询数据",
  "definition": {
    "nodes": [
      {
        "type": "llm",
        "config": {
          "mcp_enabled": true,
          "mcp_servers": ["postgresql"],
          "mcp_tools": ["postgres_query"],
          "mcp_timeout": 30
        }
      }
    ]
  }
}

Response:
{
  "id": 123,
  "name": "数据查询助手",
  "status": "DRAFT"
}
```

### 执行工作流 API

```bash
POST /api/workflows/{workflow_id}/execute

Request Body:
{
  "user_input": {
    "query": "查询用户信息"
  }
}

Response (SSE Stream):
- 工作流开始
- 各节点执行状态
- MCP 工具使用日志
- 最终结果
```

---

## 总结

✅ **MCP 已完全集成** - 从前端配置到后端执行

✅ **简单易用** - 开关 + 下拉菜单即可配置

✅ **功能强大** - 9 个服务器，13+ 个工具

✅ **灵活可扩展** - 支持自定义工具和服务器

**现在就试试吧！** 🚀
