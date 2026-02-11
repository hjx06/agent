# Agent 平台架构设计（概要）

## 目标
提供一个可扩展的 AI 驱动 Agent 平台，覆盖插件管理、工作流引擎、提示词管理、RAG 知识库、MCP 服务集成与自动化评测。

## 高层模块
- API 层：`backend/open_agent/api/endpoints` 中路由，负责请求校验、鉴权与组合服务调用。
- 服务层：`backend/open_agent/services` 提供业务实现（插件、工作流、RAG、LLM、评测等）。
- 数据层：`backend/open_agent/db` 与 `backend/open_agent/models` 管理持久化与迁移。
- 脚本/模板：`backend/open_agent/scripts` 用于初始化行业模板与示例数据。

## 关键设计点
- 插件管理：支持插件注册、按 metadata 检索、MCP 自动发现（通过 manifest URL），运行时调用通过服务层统一接口（支持 async 调用）。
- 工作流引擎：基于已有 `workflow_engine`，支持节点类型扩展（LLM、HTTP/Plugin、Condition、Code、Knowledge、MCP、Loop、子工作流等），并支持流式执行与执行记录持久化。
- RAG：使用 `knowledge_chat` 与向量存储（PGVector/Chroma）实现构建与检索，支持文档处理管线与相似度命中测试。
- 评测：`evaluation_service` 提供 LLM-as-judge 的自动化打分能力，并支持批量任务。
- MCP 集成：MCP 插件可通过 `plugin_service.discover_mcp_services` 自动注册，工作流通过 `mcp` 节点调用。

## API 概览（新增）
- `POST /platform/plugins/discover`：发现远端 MCP 工具定义
- `GET /platform/plugins`：列出平台插件
- `POST /platform/workflows/{workflow_id}/execute`：执行指定工作流
- `POST /platform/rag/{kb_id}/search`：对知识库执行相似度检索（hit test）
- `POST /platform/eval/{agent_id}/run`：对 Agent 执行批量评测

## 扩展点
- 插件：在 `services/plugin_service.py` 中持久化并暴露运行接口；运行时可将调用委托给远端 MCP 或本地函数。
- 节点类型：在 `services/workflow_engine.py` 中以 `_execute_<type>_node` 的方式增加新逻辑。
- 向量存储：通过 `services/embedding_factory.py` 注入不同 embedding provider。

## 运行与调试建议
- 使用现有 FastAPI 启动脚本，加载路由后在 `/platform` 下测试新接口。
- 在开发新节点时，先在工作流定义中以简单节点模拟，然后实现 `_execute_*` 方法并编写单元测试。

## 下一步（优先级）
1. 暴露更多管理 API（提示词管理、插件鉴权、版本管理）。
2. 编写示例工作流与行业模板并集成入 `init_industry_templates.get_predefined_templates()`。
3. 添加端到端单元测试与 CI 配置。
