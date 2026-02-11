# AI Agent 平台 - 系统架构文档

## 概述

本项目是一个基于 LangGraph 的 AI 驱动 Agent 平台，支持可视化工作流编排、插件管理、提示词工程、自动化评测等功能。

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (Vue.js)                         │
├─────────────────────────────────────────────────────────────────┤
│  WorkflowEditor │ PluginManagement │ PromptManagement │ ...     │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API
┌────────────────────────────▼────────────────────────────────────┐
│                     Backend (FastAPI)                            │
├─────────────────────────────────────────────────────────────────┤
│                        API Endpoints                             │
│  /plugins │ /prompts │ /evaluations │ /templates │ /mcp │ ...   │
├─────────────────────────────────────────────────────────────────┤
│                       Service Layer                              │
│  EnhancedPluginService │ EnhancedPromptService │ ...            │
├─────────────────────────────────────────────────────────────────┤
│                   LangGraph Skills Engine                        │
│  WorkflowGraph │ WorkflowMemory │ ParallelExecutor              │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    Node Types (30+)                         ││
│  │ LLM │ Intent │ Knowledge │ Code │ Condition │ Loop │ ...   ││
│  └─────────────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────────────┤
│                      Data Models                                 │
│  Workflow │ Plugin │ Prompt │ Evaluation │ Template │ ...       │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                   PostgreSQL Database                            │
└─────────────────────────────────────────────────────────────────┘
```

## 核心模块

### 1. LangGraph 工作流引擎

位置: `backend/open_agent/skills/langgraph/`

#### 节点类型

| 类别 | 节点类型 | 描述 |
|------|---------|------|
| 流程控制 | `start`, `end` | 工作流入口和出口 |
| 流程控制 | `condition`, `switch`, `router` | 条件分支和路由 |
| 流程控制 | `loop`, `batch` | 循环和批处理 |
| 流程控制 | `parallel` | 并行执行 |
| AI能力 | `llm`, `llm_with_tools` | LLM对话和工具调用 |
| AI能力 | `intent`, `multi_intent` | 意图识别 |
| AI能力 | `knowledge`, `hybrid_knowledge` | 知识库检索 |
| 数据处理 | `code`, `python_function` | 代码执行 |
| 数据处理 | `variable`, `aggregator` | 变量操作和聚合 |
| 外部集成 | `http`, `webhook`, `graphql` | HTTP请求 |
| 外部集成 | `mcp`, `mcp_batch` | MCP工具调用 |
| 外部集成 | `subworkflow` | 子工作流调用 |
| 人机交互 | `question`, `form`, `confirm` | 用户输入 |
| 人机交互 | `human_review` | 人工审核 |
| 安全控制 | `guardrail`, `content_filter` | 内容安全过滤 |
| 安全控制 | `output_validator` | 输出格式验证 |

#### 核心组件

- **WorkflowGraph**: 工作流图构建和执行引擎
- **WorkflowMemory**: 多类型记忆管理 (对话/实体/缓存)
- **ParallelExecutor**: 并行分支执行器

### 2. 插件管理系统

位置: `backend/open_agent/services/enhanced_plugin_service.py`

功能:
- 插件 CRUD 操作
- 生命周期管理 (草稿/发布/弃用/禁用)
- 版本管理和回滚
- 执行监控和统计
- 速率限制

### 3. 提示词工程系统

位置: `backend/open_agent/services/enhanced_prompt_service.py`

功能:
- 提示词模板管理
- 变量自动提取
- 版本历史对比
- 测试用例管理
- AI 优化建议

### 4. MCP 工具集

位置: `backend/open_agent/services/mcp_common_tools.py`

内置工具 (14+):
- `email_send`, `email_search` - 邮件服务
- `calendar_create_event`, `calendar_list_events` - 日历服务
- `database_query`, `database_execute` - 数据库操作
- `file_read`, `file_write`, `file_list` - 文件操作
- `web_search`, `document_search` - 搜索服务
- `http_request` - HTTP请求
- `calculator` - 计算器
- `datetime` - 日期时间操作

### 5. 自动化评测系统

位置: `backend/open_agent/services/enhanced_evaluation_service.py`

功能:
- 评测数据集管理
- 多维度评分 (准确率/相关性/连贯性/流畅度/安全性)
- LLM 作为评判者
- A/B 测试
- 提示词版本对比

### 6. 行业模板系统

位置: `backend/open_agent/services/industry_template_service.py`

预置模板:
- 智能客服
- 销售顾问
- 教育助教
- 健康咨询
- 理财顾问
- IT技术支持
- 通用对话

## 数据模型

### 核心模型

| 模型 | 描述 |
|------|------|
| `Workflow` | 工作流定义 |
| `WorkflowExecution` | 工作流执行记录 |
| `PluginExtended` | 扩展插件 |
| `PromptTemplateExtended` | 扩展提示词模板 |
| `IndustryTemplate` | 行业模板 |
| `Evaluation` | 评测任务 |
| `EvaluationDataset` | 评测数据集 |

## API 端点

### 插件管理 `/plugins`
- `GET /plugins` - 列表
- `POST /plugins` - 创建
- `POST /plugins/{id}/publish` - 发布
- `POST /plugins/{id}/test` - 测试

### 提示词管理 `/prompts`
- `GET /prompts` - 列表
- `POST /prompts/{id}/render` - 渲染
- `POST /prompts/{id}/optimize` - AI优化

### 评测管理 `/evaluations`
- `POST /evaluations` - 创建评测
- `POST /evaluations/{id}/run` - 运行评测
- `GET /evaluations/{id}/results` - 获取结果

### 模板管理 `/templates`
- `GET /templates/industries` - 行业列表
- `POST /templates/{id}/apply` - 应用模板

### MCP工具 `/mcp`
- `GET /mcp/tools` - 工具列表
- `POST /mcp/execute` - 执行工具

### 工作流执行 `/workflows`
- `POST /workflows/{id}/run` - 运行工作流
- `GET /workflows/{id}/run/stream` - 流式执行

## 前端组件

| 组件 | 描述 |
|------|------|
| `WorkflowEditor.vue` | 可视化工作流编辑器 |
| `PluginManagement.vue` | 插件管理界面 |
| `PromptManagement.vue` | 提示词管理界面 |
| `TemplateCenter.vue` | 模板中心 |
| `EvaluationView.vue` | 评测管理界面 |
| `MCPToolsPanel.vue` | MCP工具面板 |

## 前端 API 服务

位置: `frontend/src/api/`

- `plugins.ts` - 插件 API
- `prompts.ts` - 提示词 API
- `evaluations.ts` - 评测 API
- `templates.ts` - 模板 API
- `mcp.ts` - MCP API
- `workflow-enhanced.ts` - 工作流执行 API

## 类型定义

位置: `frontend/src/types/workflow-nodes.ts`

包含所有节点类型的 TypeScript 定义和配置。

## 初始化

运行以下命令初始化系统数据:

```bash
cd backend
python -m open_agent.scripts.init_enhanced_system
```

使用 `--force` 参数强制重新初始化:

```bash
python -m open_agent.scripts.init_enhanced_system --force
```

## 开发指南

### 添加新节点类型

1. 在 `skills/langgraph/` 创建节点文件
2. 继承 `BaseNode` 类
3. 实现 `execute` 方法
4. 在 `workflow_graph.py` 的 `NODE_TYPE_MAP` 注册
5. 更新 `__init__.py` 导出
6. 在前端 `workflow-nodes.ts` 添加类型定义

### 添加新 MCP 工具

1. 在 `mcp_common_tools.py` 创建工具类
2. 继承 `BaseMCPTool`
3. 实现 `execute` 方法
4. 在 `MCPToolRegistry` 注册

## 技术栈

- **后端**: Python, FastAPI, SQLAlchemy, LangGraph, LangChain
- **前端**: Vue.js 3, TypeScript, Element Plus, Vite
- **数据库**: PostgreSQL
- **AI**: OpenAI API, LangChain
