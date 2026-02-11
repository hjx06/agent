# 快速启动指南 - AI Agent 平台

## 🚀 5分钟快速体验

### 1. **环境设置**
```bash
# 进入项目目录
cd d:\桌面\openagent\chat-agent

# 安装后端依赖
cd backend
pip install -r requirements.txt
pip install langgraph langchain-openai

# 安装前端依赖
cd ../frontend
npm install
```

### 2. **启动服务**
```bash
# 终端1 - 启动后端
cd backend/open_agent
python main.py
# 服务运行在 http://localhost:8000

# 终端2 - 启动前端
cd frontend
npm run dev
# 前端运行在 http://localhost:5173
```

### 3. **测试工作流执行**
```bash
# 使用 curl 执行工作流
curl -X POST http://localhost:8000/api/workflows/1/execute \
  -H "Content-Type: application/json" \
  -d '{
    "input_data": {
      "user_query": "帮我推荐一个产品"
    },
    "max_iterations": 10
  }'
```

---

## 📚 核心模块速览

### 工作流执行 (LangGraph)
**位置**: `backend/open_agent/services/langgraph_workflow_service.py`

```python
# 创建并执行工作流
from backend.open_agent.services.langgraph_workflow_service import LangGraphWorkflowService

service = LangGraphWorkflowService(db)
result = await service.run(
    workflow_id=1,
    input_data={"user_query": "..."},
    user_id=1,
    config={"max_iterations": 10}
)
```

### 多智能体协调
**位置**: `backend/open_agent/services/multi_agent_orchestrator.py`

```python
from backend.open_agent.services.multi_agent_orchestrator import MultiAgentOrchestrator, Agent

# 创建多个智能体
agents = [
    Agent(1, "客服助手", "处理客户问题", service1),
    Agent(2, "技术支持", "处理技术问题", service2)
]

# 创建协调器
orchestrator = MultiAgentOrchestrator(agents)

# 运行多智能体协调
result = await orchestrator.run(
    user_input="这是什么问题？",
    user_id=1,
    max_iterations=10
)
```

### 提示词管理
**位置**: `backend/open_agent/services/enhanced_prompt_service.py`

```python
from backend.open_agent.services.enhanced_prompt_service import EnhancedPromptService

service = EnhancedPromptService(db)

# 创建提示词
prompt = service.create_prompt(
    name="客服提示词",
    content="你是一个专业的客服代表...",
    category="system",
    variables=[{"name": "context", "type": "string"}]
)

# 比较提示词
comparison = service.compare_versions(prompt_id1, prompt_id2)

# 评测提示词
evaluation = await service.evaluate_prompt(prompt_id, test_cases)
```

### 知识库检索 (RAG)
**位置**: `backend/open_agent/services/enhanced_rag_service.py`

```python
from backend.open_agent.services.enhanced_rag_service import EnhancedRAGService

service = EnhancedRAGService(db)

# 创建知识库
kb = service.create_knowledge_base(
    name="产品文档",
    description="所有产品文档"
)

# 上传文档
result = await service.process_document(
    kb_id=kb.id,
    file_path="docs/product.pdf"
)

# 检索相关文档
hits = await service.similarity_hit_test(
    kb_id=kb.id,
    query="如何使用这个功能？",
    k=5
)
```

### 自动化评测
**位置**: `backend/open_agent/services/enhanced_evaluation_service.py`

```python
from backend.open_agent.services.enhanced_evaluation_service import EnhancedEvaluationService

service = EnhancedEvaluationService(db)

# 创建评测数据集
dataset = service.create_dataset(
    name="客服回复质量测试",
    samples=[
        {"input": "如何退货？", "expected": "..."},
        {"input": "价格如何？", "expected": "..."}
    ]
)

# 运行批量评测
evaluation = await service.evaluate_agent(
    agent_id=1,
    test_cases=dataset.samples,
    dimensions=["accuracy", "relevance", "coherence"]
)

# A/B 测试
ab_result = await service.run_ab_test(
    name="版本对比",
    variant_a={"prompt": "提示词A"},
    variant_b={"prompt": "提示词B"},
    dataset_id=dataset.id
)
```

---

## 🔌 API 端点快速参考

### 工作流 API

| 方法 | 端点 | 功能 |
|-----|------|------|
| POST | `/api/workflows` | 创建工作流 |
| GET | `/api/workflows` | 列出工作流 |
| GET | `/api/workflows/{id}` | 获取工作流详情 |
| PUT | `/api/workflows/{id}` | 更新工作流 |
| DELETE | `/api/workflows/{id}` | 删除工作流 |
| POST | `/api/workflows/{id}/execute` | 执行工作流 |
| GET | `/api/workflows/{id}/executions` | 执行历史 |
| POST | `/api/workflows/multi-agent/run` | 多智能体协调 |

### Agent API

| 方法 | 端点 | 功能 |
|-----|------|------|
| POST | `/api/agents` | 创建 Agent |
| GET | `/api/agents` | 列出 Agent |
| POST | `/api/agents/{id}/optimize` | 优化指令 |
| POST | `/api/agents/{id}/copy` | 复制 Agent |
| POST | `/api/agents/{id}/versions` | 创建版本 |
| POST | `/api/agents/{id}/rollback/{ver}` | 回滚版本 |

### 提示词 API

| 方法 | 端点 | 功能 |
|-----|------|------|
| POST | `/api/prompts` | 创建提示词 |
| GET | `/api/prompts` | 列出提示词 |
| GET | `/api/prompts/{id}` | 获取详情 |
| POST | `/api/prompts/{id}/evaluate` | 评测提示词 |
| POST | `/api/prompts/compare` | 对比提示词 |

### 知识库 API

| 方法 | 端点 | 功能 |
|-----|------|------|
| POST | `/api/knowledge-bases` | 创建知识库 |
| POST | `/api/knowledge-bases/{id}/upload` | 上传文档 |
| POST | `/api/knowledge-bases/{id}/search` | 搜索 |
| GET | `/api/knowledge-bases/{id}/documents` | 文档列表 |

### 评测 API

| 方法 | 端点 | 功能 |
|-----|------|------|
| POST | `/api/evaluations/datasets` | 创建数据集 |
| POST | `/api/evaluations/{agent_id}/run` | 运行评测 |
| POST | `/api/evaluations/ab-test` | A/B 测试 |
| GET | `/api/evaluations/{id}/results` | 获取结果 |

---

## 🎯 实际场景示例

### 场景1: 创建和运行电商客服工作流

```python
# 1. 创建工作流定义
workflow_def = {
    "nodes": [
        {"id": "start", "type": "start"},
        {"id": "intent", "type": "intent", "config": {
            "categories": ["咨询", "投诉", "订单"]
        }},
        {"id": "kb", "type": "knowledge", "config": {
            "knowledge_base_id": 1,
            "top_k": 5
        }},
        {"id": "response", "type": "llm", "config": {
            "prompt": "基于知识库内容生成回复：{context_kb}"
        }},
        {"id": "end", "type": "end"}
    ],
    "connections": [
        {"from": "start", "to": "intent"},
        {"from": "intent", "to": "kb"},
        {"from": "kb", "to": "response"},
        {"from": "response", "to": "end"}
    ]
}

# 2. 创建工作流
response = requests.post(
    "http://localhost:8000/api/workflows/",
    json={
        "name": "电商客服工作流",
        "description": "处理客户咨询",
        "definition": workflow_def
    }
)
workflow_id = response.json()["id"]

# 3. 执行工作流
result = requests.post(
    f"http://localhost:8000/api/workflows/{workflow_id}/execute",
    json={
        "input_data": {
            "user_query": "我想退货"
        }
    }
)

print(result.json()["final_answer"])
```

### 场景2: 多智能体协调

```python
# 执行多智能体协调
result = requests.post(
    "http://localhost:8000/api/workflows/multi-agent/run",
    json={
        "agents": [1, 2, 3],  # 客服、技术、销售
        "query": "这个产品能用在 Linux 系统吗？",
        "max_iterations": 10
    }
)

# 系统会自动：
# 1. Supervisor 分析问题属于"技术"
# 2. 路由到技术支持智能体
# 3. 技术支持给出详细答案
# 4. 返回结果
```

### 场景3: 提示词优化

```python
# 优化客服指令
result = requests.post(
    "http://localhost:8000/api/agents/1/optimize",
    json={
        "context": "电商平台的B2C客服场景，日均1000+咨询"
    }
)

# 返回优化后的完整指令
```

---

## 🐛 故障排除

### 问题1: LangGraph 导入错误
```bash
# 解决: 确保安装最新版本
pip install --upgrade langgraph langchain
```

### 问题2: 数据库连接失败
```bash
# 检查 settings.yaml 中的数据库配置
cat backend/open_agent/configs/settings.yaml
```

### 问题3: 工作流超时
```bash
# 增加 max_iterations
{
    "input_data": {...},
    "max_iterations": 20  # 从 10 增加到 20
}
```

### 问题4: MCP 工具不可用
```bash
# 检查 MCP 服务是否运行
python backend/mcpserver/start_server.py
```

---

## 📊 监控和调试

### 查看工作流执行历史
```bash
curl http://localhost:8000/api/workflows/1/executions
```

### 查看详细执行日志
```bash
curl http://localhost:8000/api/workflows/1/executions/123
```

### 实时流式输出 (开发中)
```bash
curl http://localhost:8000/api/workflows/1/execute/stream \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"input_data": {"user_query": "..."}}'
```

---

## 📖 进阶话题

### 自定义节点类型
在 `langgraph_workflow_service.py` 中添加：
```python
async def _execute_custom_node(self, state, node_id, config):
    # 自定义逻辑
    return {"variables": {output_var: result}}

# 在 node_wrapper 中注册
elif n_type == "custom":
    return await self._execute_custom_node(state, n_id, n_config)
```

### 创建插件
```python
from backend.open_agent.services.enhanced_plugin_service import EnhancedPluginService

service = EnhancedPluginService(db)
plugin = service.create_plugin(
    name="天气查询",
    category="query",
    tools=[{"name": "get_weather", "description": "..."}]
)
```

### 构建行业模板
修改 `industry_templates_data.py` 添加新行业模板

---

## 🔗 相关资源

- **LangGraph 文档**: https://langchain-ai.github.io/langgraph/
- **LangChain 文档**: https://python.langchain.com/
- **项目文档**: `IMPLEMENTATION_GUIDE.md`
- **集成报告**: `LANGGRAPH_SKILL_INTEGRATION.md`

---

**准备好了？现在就开始构建你的 AI Agent 吧！** 🚀
