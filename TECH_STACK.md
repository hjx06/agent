# OpenAgent 技术栈文档

> 完整的技术选型、架构设计和实现路径说明

## 📋 目录

- [项目概述](#项目概述)
- [技术架构图](#技术架构图)
- [前端技术栈](#前端技术栈)
- [后端技术栈](#后端技术栈)
- [数据库技术栈](#数据库技术栈)
- [AI与机器学习](#ai与机器学习)
- [核心功能实现路径](#核心功能实现路径)
- [部署架构](#部署架构)
- [开发工具链](#开发工具链)

---

## 项目概述

**OpenAgent** 是一个企业级智能体应用平台，集成了智能问答、智能问数、知识库、工作流编排和智能体协作等功能。

### 核心特性
- 🎯 **完全开源**：MIT 许可证，可商用
- 🔒 **数据隔离**：用户级数据隔离，确保安全
- 🚀 **私有化部署**：支持本地部署和定制化
- 🔧 **灵活扩展**：模块化设计，易于二次开发

---

## 技术架构图

```
┌─────────────────────────────────────────────────────────────┐
│                        前端层 (Vue 3)                        │
├─────────────────────────────────────────────────────────────┤
│  Vue Router  │  Pinia  │  Element Plus  │  Axios  │  Canvas │
└────────────────────────┬────────────────────────────────────┘
                         │ RESTful API
┌────────────────────────┴────────────────────────────────────┐
│                      API 网关层 (FastAPI)                    │
├─────────────────────────────────────────────────────────────┤
│  认证鉴权  │  路由管理  │  请求验证  │  异常处理  │  CORS   │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────┴────────────────────────────────────┐
│                      业务服务层 (Services)                   │
├─────────────────────────────────────────────────────────────┤
│  对话服务  │  知识库  │  工作流  │  智能体  │  智能问数    │
├─────────────────────────────────────────────────────────────┤
│  LangChain │ LangGraph │ MCP 协议 │ RAG 检索 │ Pandas 分析 │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────┴────────────────────────────────────┐
│                  数据持久层 (PostgreSQL + pgvector)          │
├─────────────────────────────────────────────────────────────┤
│  关系数据  │  向量数据  │  会话记录  │  文档元数据  │  工作流 │
└─────────────────────────────────────────────────────────────┘
```

---

## 前端技术栈

### 核心框架与库

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Vue 3** | 3.3.8 | 前端框架 | Composition API，性能优异，生态成熟 |
| **TypeScript** | 5.2.0 | 类型系统 | 类型安全，提升代码质量和维护性 |
| **Vite** | 4.5.0 | 构建工具 | 极速开发服务器，优化的生产构建 |

### UI 组件与样式

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Element Plus** | 2.4.2 | UI 组件库 | 完整的企业级组件，中文友好，文档完善 |
| **@element-plus/icons-vue** | 2.3.2 | 图标库 | 与 Element Plus 配套，统一视觉风格 |
| **Sass** | 1.91.0 | CSS 预处理器 | 支持嵌套、变量、混合，提升样式开发效率 |

### 状态管理与路由

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Pinia** | 2.1.7 | 状态管理 | Vue 3 官方推荐，轻量级，TypeScript 支持好 |
| **Vue Router** | 4.2.5 | 路由管理 | Vue 官方路由，支持动态路由和导航守卫 |

### 网络请求与工具

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Axios** | 1.6.0 | HTTP 客户端 | 拦截器支持，请求/响应转换，取消请求 |
| **Day.js** | 1.11.10 | 日期处理 | 轻量级（2KB），API 简洁，国际化支持 |
| **Lodash-es** | 4.17.21 | 工具库 | 函数式编程工具集，ES 模块版本 |

### 富文本与可视化

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Markdown-it** | 13.0.2 | Markdown 渲染 | 可扩展的 Markdown 解析器 |
| **Highlight.js** | 11.9.0 | 代码高亮 | 支持多种语言，自动识别语法 |
| **ECharts** | 5.5.0 | 数据可视化 | 强大的图表库，支持多种图表类型 |

### 交互增强

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Vue Draggable** | 4.1.0 | 拖拽功能 | 基于 Sortable.js，支持 Vue 3 |
| **NProgress** | 0.2.0 | 进度条 | 页面加载进度提示，用户体验好 |

### 开发工具

| 技术 | 版本 | 用途 |
|------|------|------|
| **ESLint** | 8.53.0 | 代码检查 |
| **Prettier** | 3.0.3 | 代码格式化 |
| **Vue TSC** | 1.8.22 | 类型检查 |
| **unplugin-auto-import** | 0.16.7 | 自动导入 API |
| **unplugin-vue-components** | 0.25.2 | 组件自动导入 |

### 前端项目结构

```
frontend/
├── src/
│   ├── api/              # API 调用封装
│   │   ├── request.ts    # Axios 实例配置
│   │   ├── auth.ts       # 认证 API
│   │   ├── chat.ts       # 对话 API
│   │   ├── knowledge.ts  # 知识库 API
│   │   └── workflow.ts   # 工作流 API
│   ├── components/       # 公共组件
│   │   ├── ChatMessage.vue    # 消息组件
│   │   ├── WorkflowEditor.vue # 工作流编辑器
│   │   └── ...
│   ├── views/            # 页面组件
│   │   ├── Chat.vue      # 对话页面
│   │   ├── Knowledge.vue # 知识库页面
│   │   ├── Workflow.vue  # 工作流页面
│   │   └── Agent.vue     # 智能体页面
│   ├── stores/           # Pinia 状态管理
│   │   ├── user.ts       # 用户状态
│   │   ├── chat.ts       # 对话状态
│   │   └── knowledge.ts  # 知识库状态
│   ├── router/           # 路由配置
│   │   └── index.ts      # 路由定义
│   ├── types/            # TypeScript 类型定义
│   │   └── index.ts      # 全局类型
│   ├── utils/            # 工具函数
│   │   ├── request.ts    # 请求工具
│   │   └── format.ts     # 格式化工具
│   ├── styles/           # 全局样式
│   │   └── index.scss    # 主样式文件
│   ├── App.vue           # 根组件
│   └── main.ts           # 入口文件
├── package.json          # 依赖配置
├── vite.config.ts        # Vite 配置
└── tsconfig.json         # TypeScript 配置
```

---

## 后端技术栈

### Web 框架与核心

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **FastAPI** | 0.104.1+ | Web 框架 | 高性能，自动 API 文档，异步支持，类型提示 |
| **Uvicorn** | 0.24.0+ | ASGI 服务器 | 高性能异步服务器，支持 WebSocket |
| **Pydantic** | 2.5.0+ | 数据验证 | 自动验证和序列化，与 FastAPI 深度集成 |
| **Python-dotenv** | 1.0.0+ | 环境变量 | 便捷的环境配置管理 |

### 数据库与 ORM

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **SQLAlchemy** | 2.0.23+ | ORM 框架 | 成熟的 ORM，支持复杂查询，异步支持 |
| **Alembic** | 1.13.1+ | 数据库迁移 | 版本化的数据库 schema 管理 |
| **psycopg2-binary** | 2.9.7+ | PostgreSQL 驱动 | PostgreSQL 官方推荐驱动 |
| **PyMySQL** | 1.1.2+ | MySQL 驱动 | 纯 Python MySQL 客户端 |

### 向量数据库

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **pgvector** | 0.2.4+ | PostgreSQL 向量扩展 | 开源，与 PostgreSQL 集成，性能好 |
| **langchain-postgres** | 0.0.6+ | LangChain 向量存储 | LangChain 官方 PGVector 支持 |

### AI 框架与模型

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **LangChain** | 0.1.0+ | AI 应用框架 | 丰富的组件生态，社区活跃，易于集成 |
| **LangChain-Community** | 0.0.10+ | 社区组件 | 各种加载器、工具和集成 |
| **LangChain-OpenAI** | 0.0.5+ | OpenAI 集成 | 统一的 OpenAI API 调用接口 |
| **LangGraph** | 0.0.40+ | 工作流编排 | 状态图编排，支持循环和条件分支 |
| **LangChain-Experimental** | 0.0.50+ | 实验性功能 | Pandas 代理等高级功能 |

### AI 模型提供商 SDK

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **OpenAI** | 1.0.0+ | OpenAI API | GPT 系列模型官方 SDK |
| **Zhipuai** | 2.0.0+ | 智谱 AI | 国产大模型，中文能力强 |

### 文档处理

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **PyPDF2** | 3.0.0+ | PDF 处理 | 纯 Python，简单易用 |
| **pypdf** | 3.0.0+ | PDF 处理增强 | PyPDF2 的改进版本 |
| **pdfplumber** | 0.11.7+ | PDF 内容提取 | 精确的表格和文本提取 |
| **python-docx** | 0.8.11+ | Word 文档 | 读写 .docx 文件 |
| **docx2txt** | 0.8+ | Word 文本提取 | 提取 Word 文档纯文本 |
| **Markdown** | 3.5.0+ | Markdown 处理 | Markdown 解析和转换 |
| **chardet** | 5.2.0+ | 编码检测 | 自动检测文件编码 |

### 数据分析（智能问数）

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Pandas** | 2.1.0+ | 数据分析 | 强大的数据处理和分析库 |
| **NumPy** | 1.24.0+ | 数值计算 | 高性能数组计算 |
| **openpyxl** | 3.1.0+ | Excel 读写 | 读写 .xlsx 文件 |
| **xlrd** | 2.0.1+ | Excel 读取 | 读取旧版 .xls 文件 |

### 任务队列与调度

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **Celery** | 5.3.0+ | 异步任务队列 | 分布式任务处理 |
| **Redis** | 5.0.0+ | 缓存和消息队列 | 高性能键值存储 |
| **APScheduler** | 3.10.0+ | 定时任务 | 灵活的任务调度 |

### 文件处理与网络

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **aiofiles** | 23.2.0+ | 异步文件操作 | 异步文件 I/O |
| **python-multipart** | 0.0.6+ | 文件上传 | FastAPI 文件上传支持 |
| **requests** | 2.31.0+ | HTTP 客户端 | 同步 HTTP 请求 |
| **httpx** | 0.25.0+ | 异步 HTTP 客户端 | 异步 HTTP 请求 |
| **boto3** | 1.40.30+ | 云存储 | AWS S3 等云对象存储 |

### 安全与认证

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **python-jose** | 3.3.0+ | JWT 处理 | JWT token 生成和验证 |
| **passlib** | 1.7.4+ | 密码哈希 | 安全的密码存储 |
| **bcrypt** | 4.3.0 | 密码加密 | 强加密算法 |
| **cryptography** | 41.0.0+ | 加密库 | 各种加密算法支持 |

### 配置与日志

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **PyYAML** | 6.0+ | YAML 解析 | 配置文件管理 |
| **structlog** | 23.1.0+ | 结构化日志 | 机器可读的日志格式 |
| **prometheus-client** | 0.17.0+ | 监控指标 | Prometheus 集成 |

### 开发与测试

| 技术 | 版本 | 用途 |
|------|------|------|
| **pytest** | 7.4.0+ | 测试框架 |
| **pytest-asyncio** | 0.21.0+ | 异步测试 |
| **pytest-cov** | 4.1.0+ | 覆盖率统计 |
| **black** | 23.0.0+ | 代码格式化 |
| **isort** | 5.12.0+ | 导入排序 |
| **flake8** | 6.0.0+ | 代码检查 |
| **mypy** | 1.5.0+ | 类型检查 |
| **pre-commit** | 3.3.0+ | Git 钩子 |

### 性能优化

| 技术 | 版本 | 用途 |
|------|------|------|
| **orjson** | 3.9.0+ | 快速 JSON 序列化 |

### 后端项目结构

```
backend/
├── open_agent/
│   ├── api/                    # API 路由层
│   │   ├── endpoints/          # API 端点
│   │   │   ├── auth.py         # 认证相关
│   │   │   ├── chat.py         # 对话相关
│   │   │   ├── knowledge_base.py # 知识库相关
│   │   │   ├── workflow.py     # 工作流相关
│   │   │   ├── agent.py        # 智能体相关
│   │   │   └── ...
│   │   └── routes.py           # 路由注册
│   ├── core/                   # 核心配置
│   │   ├── config.py           # 配置管理
│   │   ├── app.py              # FastAPI 应用
│   │   ├── exceptions.py       # 异常处理
│   │   ├── middleware.py       # 中间件
│   │   ├── logging.py          # 日志配置
│   │   └── llm.py              # LLM 初始化
│   ├── db/                     # 数据库
│   │   ├── base.py             # 数据库基类
│   │   ├── database.py         # 数据库连接
│   │   └── migrations/         # Alembic 迁移
│   ├── models/                 # 数据模型
│   │   ├── user.py             # 用户模型
│   │   ├── conversation.py     # 对话模型
│   │   ├── knowledge_base.py   # 知识库模型
│   │   ├── workflow.py         # 工作流模型
│   │   └── ...
│   ├── services/               # 业务服务层
│   │   ├── auth.py             # 认证服务
│   │   ├── chat.py             # 对话服务
│   │   ├── knowledge_chat.py   # 知识库对话
│   │   ├── document_processor.py # 文档处理
│   │   ├── workflow_engine.py  # 工作流引擎
│   │   ├── agent_service.py    # 智能体服务
│   │   ├── smart_query.py      # 智能问数
│   │   └── ...
│   ├── skills/                 # LangGraph 技能
│   │   └── langgraph/          # LangGraph 实现
│   ├── mcpserver/              # MCP 服务
│   │   └── tools/              # MCP 工具
│   ├── utils/                  # 工具函数
│   │   ├── file_utils.py       # 文件工具
│   │   ├── schemas.py          # Pydantic 模型
│   │   └── logger.py           # 日志工具
│   └── main.py                 # 应用入口
├── tests/                      # 测试文件
├── requirements.txt            # Python 依赖
└── .env                        # 环境配置
```

---

## 数据库技术栈

### 关系型数据库

| 技术 | 版本 | 用途 | 选型原因 |
|------|------|------|----------|
| **PostgreSQL** | 16+ | 主数据库 | 开源，功能强大，支持 JSON、全文搜索 |
| **pgvector 扩展** | - | 向量存储 | 原生支持向量操作，高性能 |

### 数据库设计

#### 核心表结构

```sql
-- 用户表
users (
    id, username, email, password_hash,
    full_name, avatar_url, bio,
    is_active, is_admin, department_id,
    created_at, updated_at
)

-- 对话表
conversations (
    id, user_id, title, knowledge_base_id,
    system_prompt, model_name, temperature, max_tokens,
    is_archived, created_at, updated_at
)

-- 消息表
messages (
    id, conversation_id, role, content, message_type,
    metadata, context_documents,
    prompt_tokens, completion_tokens, total_tokens,
    created_at, updated_at
)

-- 知识库表
knowledge_bases (
    id, name, description,
    embedding_model, chunk_size, chunk_overlap,
    is_active, vector_db_type, collection_name,
    created_at, updated_at
)

-- 文档表
documents (
    id, knowledge_base_id, filename, original_filename,
    file_path, file_size, file_type, mime_type,
    is_processed, processing_error, chunk_count,
    created_at, updated_at
)

-- 知识库分块表
knowledge_chunks (
    id, knowledge_base_id, document_id,
    content, content_hash,
    chunk_index, chunk_size, chunk_strategy,
    start_position, end_position, overlap,
    embedding_model, embedding_dimension, vector_id,
    chunk_metadata, is_active,
    created_at, updated_at
)

-- 工作流表
workflows (
    id, name, description, definition,
    status, is_active,
    created_at, updated_at
)

-- 智能体配置表
agent_configs (
    id, name, description, agent_type,
    system_prompt, model_name, temperature,
    tools, knowledge_base_ids,
    created_at, updated_at
)
```

### 向量存储

```sql
-- 启用 pgvector 扩展
CREATE EXTENSION IF NOT EXISTS vector;

-- 向量数据表（通过 LangChain 管理）
langchain_pg_embedding (
    uuid, collection_id, embedding, document, cmetadata
)

-- 向量索引（提升检索性能）
CREATE INDEX ON langchain_pg_embedding
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

---

## AI 与机器学习

### LLM 模型提供商

| 提供商 | 支持模型 | 用途 |
|--------|---------|------|
| **OpenAI** | GPT-4, GPT-3.5 | 通用对话、代码生成 |
| **智谱 AI** | GLM-4, CharGLM | 中文对话、代码生成 |
| **DeepSeek** | DeepSeek-Chat | 高性价比对话模型 |
| **豆包** | Doubao Pro | 字节跳动大模型 |
| **Moonshot** | Moonshot-v1 | Kimi 大模型 |

### Embedding 模型

| 提供商 | 模型 | 维度 | 用途 |
|--------|------|------|------|
| **OpenAI** | text-embedding-ada-002 | 1536 | 英文向量化 |
| **智谱 AI** | embedding-3 | 1024 | 中文向量化 |
| **DeepSeek** | deepseek-embedding | 1536 | 通用向量化 |

### LangChain 架构

```
┌─────────────────────────────────────┐
│         用户查询 (User Query)         │
└────────────────┬────────────────────┘
                 │
┌────────────────▼────────────────────┐
│      LangChain Agent (智能体)        │
│  ┌───────────────────────────────┐  │
│  │  - 任务规划 (Planning)         │  │
│  │  - 工具选择 (Tool Selection)   │  │
│  │  - 执行监控 (Execution)        │  │
│  └───────────────────────────────┘  │
└────────────────┬────────────────────┘
                 │
    ┌────────────┴────────────┐
    │                         │
┌───▼────┐  ┌────▼────┐  ┌───▼────┐
│ 工具1   │  │ 工具2    │  │ 工具N  │
│ Search │  │ Weather │  │  ...   │
└────────┘  └─────────┘  └────────┘
```

### LangGraph 工作流

```python
# 状态定义
class State(TypedDict):
    messages: Annotated[list, add_messages]
    query: str
    retrieved_docs: list
    final_answer: str

# 图构建
workflow = StateGraph(State)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("generate", generate_node)
workflow.add_edge(START, "retrieve")
workflow.add_edge("retrieve", "generate")
workflow.add_edge("generate", END)

# 编译并运行
app = workflow.compile()
result = app.invoke({"query": "用户问题"})
```

### RAG 检索流程

```
1. 文档处理
   ├── 上传文档 (PDF/Word/Markdown)
   ├── 文本提取 (PyPDF2/python-docx)
   ├── 文本切分 (RecursiveCharacterTextSplitter)
   │   ├── recursive: 递归切分（推荐）
   │   ├── character: 按字符切分
   │   └── token: 按 Token 切分
   └── 向量化 (Embedding Model)

2. 向量存储
   ├── 生成向量 (1024/1536 维)
   ├── 存储到 pgvector
   └── 创建索引 (IVFFlat)

3. 检索查询
   ├── 查询向量化
   ├── 向量相似度搜索 (Cosine Similarity)
   ├── BM25 关键词检索
   ├── 混合排序 (Hybrid Ranking)
   └── 返回 Top-K 结果

4. 生成回答
   ├── 构建 Prompt (Query + Context)
   ├── 调用 LLM
   └── 流式返回结果
```

---

## 核心功能实现路径

### 1. 智能问答

#### 技术路径
```
用户输入 → FastAPI 接口 → ChatService
         ↓
     选择模式:
     ├─ 自由对话: 直接调用 LLM
     ├─ RAG 对话: 检索知识库 → 增强 Prompt → LLM
     └─ 智能体对话: LangGraph Agent → 工具调用 → LLM
         ↓
     流式响应 → WebSocket/SSE → 前端展示
```

#### 核心代码位置
- **服务**: `backend/open_agent/services/chat.py`
- **API**: `backend/open_agent/api/endpoints/chat.py`
- **前端**: `frontend/src/views/Chat.vue`

#### 关键实现
```python
# LangGraph Agent 实现
@graph.add_node("agent")
def agent_node(state: State):
    # 智能体决策
    tools = [search_tool, weather_tool, calculator_tool]
    agent = create_openai_functions_agent(llm, tools, prompt)
    result = agent.invoke(state)
    return {"messages": result}
```

### 2. 知识库管理

#### 技术路径
```
文档上传 → 存储服务 (Storage Service)
         ↓
     文档处理器 (Document Processor)
     ├─ 文件读取 (PyPDF2/python-docx)
     ├─ 文本切分 (Text Splitter)
     │   ├─ chunk_size: 分块大小 (200-4000)
     │   ├─ chunk_overlap: 重叠大小 (0-500)
     │   └─ strategy: 切片策略
     │       ├─ recursive: 递归切分
     │       ├─ character: 字符切分
     │       └─ token: Token 切分
     └─ 向量化 (Embedding)
         ↓
     向量存储 (PGVector)
     ├─ 存储向量
     ├─ 存储元数据
     └─ 创建索引
```

#### 核心代码位置
- **文档处理**: `backend/open_agent/services/document_processor.py`
- **知识库服务**: `backend/open_agent/services/knowledge_base.py`
- **检索服务**: `backend/open_agent/services/knowledge_chat.py`
- **API**: `backend/open_agent/api/endpoints/knowledge_base.py`
- **前端**: `frontend/src/views/Knowledge.vue`

#### 切片策略实现
```python
def split_documents(documents, strategy="recursive"):
    if strategy == "recursive":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
    elif strategy == "character":
        splitter = CharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separator="\n"
        )
    elif strategy == "token":
        splitter = TokenTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
    return splitter.split_documents(documents)
```

### 3. 智能问数

#### 技术路径

**Excel 模式**:
```
上传 Excel → Pandas DataFrame
           ↓
       LangChain Pandas Agent
       ├─ 理解查询意图
       ├─ 生成 Pandas 代码
       ├─ 执行代码
       └─ 返回结果
```

**数据库模式**:
```
用户查询 → MCP PostgreSQL Tool
         ↓
     提取表元数据
     ├─ 表结构
     ├─ 字段类型
     └─ 关系
         ↓
     生成 SQL 查询
     ├─ SELECT
     ├─ JOIN
     └─ WHERE
         ↓
     执行查询 → 返回结果
```

#### 核心代码位置
- **服务**: `backend/open_agent/services/smart_query.py`
- **MCP 工具**: `backend/open_agent/mcpserver/tools/postgresql_mcp.py`
- **API**: `backend/open_agent/api/endpoints/smart_query.py`
- **前端**: `frontend/src/views/SmartQuery.vue`

### 4. 工作流编排

#### 技术路径
```
可视化编辑器 (Canvas) → 节点定义 (JSON)
                     ↓
                 工作流引擎
                 ├─ 解析节点
                 ├─ 构建执行图
                 ├─ 验证流程
                 └─ 执行节点
                     ↓
                 节点类型:
                 ├─ LLM 节点
                 ├─ HTTP/Plugin 节点
                 ├─ Condition 节点
                 ├─ Code 节点
                 ├─ Knowledge 节点
                 └─ Loop 节点
```

#### 核心代码位置
- **工作流引擎**: `backend/open_agent/services/workflow_engine.py`
- **API**: `backend/open_agent/api/endpoints/workflow.py`
- **前端编辑器**: `frontend/src/components/WorkflowEditor.vue`
- **前端页面**: `frontend/src/views/Workflow.vue`

#### 节点执行示例
```python
def execute_workflow(workflow_id: int):
    workflow = get_workflow(workflow_id)
    nodes = workflow.definition["nodes"]
    connections = workflow.definition["connections"]
    
    # 构建执行图
    graph = build_execution_graph(nodes, connections)
    
    # 拓扑排序
    execution_order = topological_sort(graph)
    
    # 按顺序执行
    for node_id in execution_order:
        node = nodes[node_id]
        result = execute_node(node)
        # 传递到下一个节点
```

### 5. MCP 集成

#### 技术路径
```
MCP Server (Python) ← → MCP Client (Backend)
    ↓                        ↓
工具定义 (Tools)         工具调用 (Tool Calls)
├─ 搜索工具              ├─ 参数验证
├─ 天气工具              ├─ 异步调用
├─ 数据库工具            └─ 结果处理
└─ 浏览器工具
```

#### 核心代码位置
- **MCP 服务器**: `backend/mcpserver/`
- **MCP 工具**: `backend/open_agent/mcpserver/tools/`
- **API**: `backend/open_agent/api/endpoints/mcp.py`

---

## 部署架构

### 开发环境

```
┌─────────────────────────────────────────┐
│         开发者本地环境                    │
├─────────────────────────────────────────┤
│  Node.js 18+ (前端开发服务器)             │
│  Python 3.10+ (后端开发服务器)            │
│  PostgreSQL 16 (Docker)                 │
│  Redis (可选)                            │
└─────────────────────────────────────────┘
```

### 生产环境

```
┌─────────────────────────────────────────┐
│              Nginx (反向代理)             │
├─────────────────────────────────────────┤
│  ├─ 静态文件服务 (前端 Vue 构建产物)       │
│  └─ API 代理 (转发到后端)                 │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│         Uvicorn + FastAPI               │
├─────────────────────────────────────────┤
│  ├─ 多进程部署 (Gunicorn + Uvicorn)      │
│  └─ 负载均衡                             │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│         PostgreSQL 16 + pgvector        │
├─────────────────────────────────────────┤
│  ├─ 主从复制 (高可用)                     │
│  ├─ 定期备份                             │
│  └─ 连接池管理                           │
└─────────────────────────────────────────┘
```

### Docker 部署

```yaml
version: '3.8'

services:
  # PostgreSQL + pgvector
  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: myuser
      POSTGRES_PASSWORD: mypassword
      POSTGRES_DB: mydb
    volumes:
      - pgdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  # 后端服务
  backend:
    build: ./backend
    environment:
      DATABASE_URL: postgresql://myuser:mypassword@db:5432/mydb
    depends_on:
      - db
    ports:
      - "8000:8000"

  # 前端服务
  frontend:
    build: ./frontend
    ports:
      - "80:80"
    depends_on:
      - backend

volumes:
  pgdata:
```

---

## 开发工具链

### 版本控制
- **Git**: 代码版本管理
- **GitHub**: 代码托管和协作

### 代码质量
- **ESLint**: 前端代码检查
- **Prettier**: 前端代码格式化
- **Black**: 后端代码格式化
- **isort**: Python 导入排序
- **mypy**: Python 类型检查

### 测试
- **Pytest**: 后端单元测试
- **pytest-asyncio**: 异步测试支持
- **pytest-cov**: 代码覆盖率

### API 文档
- **Swagger UI**: 自动生成的 API 文档 (FastAPI 内置)
- **访问地址**: `http://localhost:8000/docs`

### 数据库工具
- **Alembic**: 数据库迁移管理
- **DBeaver**: 数据库可视化工具
- **pgAdmin**: PostgreSQL 管理工具

### 开发环境
- **VS Code**: 推荐的 IDE
  - 插件: Volar, ESLint, Python, Pylance
- **PyCharm**: Python 开发专用 IDE
- **WebStorm**: 前端开发专用 IDE

---

## 环境要求

### 最低配置
- **操作系统**: Windows 10/11, macOS 10.15+, Linux (Ubuntu 20.04+)
- **CPU**: 4 核
- **内存**: 8 GB
- **磁盘**: 20 GB 可用空间

### 推荐配置
- **CPU**: 8 核+
- **内存**: 16 GB+
- **磁盘**: SSD 50 GB+
- **GPU**: 可选，用于本地模型推理

### 软件版本
- **Node.js**: 18.0.0+
- **Python**: 3.10.0+
- **PostgreSQL**: 16.0+
- **Docker**: 20.10+ (可选)

---

## 总结

OpenAgent 采用现代化的技术栈，充分利用了开源生态的优势：

### 前端优势
✅ **Vue 3 生态成熟**：丰富的组件库和工具链  
✅ **TypeScript 类型安全**：提升代码质量和维护性  
✅ **Element Plus 企业级 UI**：专业的视觉体验  
✅ **模块化设计**：易于扩展和定制  

### 后端优势
✅ **FastAPI 高性能**：异步处理，自动文档  
✅ **LangChain 生态丰富**：AI 应用开发首选  
✅ **PostgreSQL 功能强大**：关系数据 + 向量存储  
✅ **微服务架构**：松耦合，易于扩展  

### AI 能力
✅ **多模型支持**：灵活切换不同 LLM  
✅ **RAG 增强**：知识库检索 + 生成  
✅ **智能体编排**：LangGraph 状态管理  
✅ **工具集成**：MCP 协议统一接口  

### 部署优势
✅ **Docker 一键部署**：简化环境配置  
✅ **私有化部署**：数据安全可控  
✅ **横向扩展**：支持负载均衡  
✅ **开源免费**：MIT 许可证  

---

## 更新日志

- **2026-02-04**: 初始版本，完整技术栈文档
- **2026-02-04**: 新增知识库切片策略配置（recursive/character/token）

---

## 相关文档

- [项目 README](./README.md)
- [快速开始指南](./QUICKSTART.md)
- [架构设计文档](./backend/open_agent/architectural_design.md)
- [API 文档](http://localhost:8000/docs)

---

**如有技术问题，欢迎提 Issue 或参与贡献！⭐️**
