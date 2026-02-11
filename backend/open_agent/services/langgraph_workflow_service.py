"""LangGraph workflow engine - Production-grade workflow execution with proper state management.

遵循 LangGraph 最佳实践：
- 显式的状态定义和 Reducer
- 条件分支和多路由
- 持久化检查点支持
- 人机交互 (HITL) 模式
- 防止无限循环的退出条件
"""

import asyncio
import json
import logging
import traceback
from typing import Dict, Any, List, Optional, Annotated, TypedDict
from datetime import datetime
from operator import add

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from ..models.workflow import Workflow, WorkflowExecution, ExecutionStatus, NodeType
from ..core.config import settings
from ..utils.logger import get_logger
from .llm_service import LLMService
from .document_processor import get_document_processor

logger = get_logger("langgraph_workflow_engine")


# ==================== 状态定义 ====================

class WorkflowState(TypedDict):
    """工作流状态 - 使用 Reducer 进行智能聚合
    
    遵循 LangGraph 最佳实践：
    - messages: add_messages reducer 自动追加，不覆盖
    - variables: 自定义 merge 函数，支持累积
    - history: 执行历史，自动累积
    - execution_context: 当前执行上下文（不使用 reducer，支持覆盖）
    """
    # 消息历史 - 自动追加
    messages: Annotated[List[BaseMessage], add_messages]
    
    # 变量聚合 - 使用自定义 Reducer 合并字典
    variables: Annotated[Dict[str, Any], lambda a, b: {**a, **b}]
    
    # 执行历史 - 自动追加节点执行记录
    history: Annotated[List[Dict[str, Any]], add]
    
    # 当前执行上下文 - 覆盖模式
    execution_context: Dict[str, Any]
    
    # 工作流元数据
    workflow_id: Optional[int]
    user_id: Optional[int]
    iteration_count: int
    max_iterations: int
    
    # 状态标记
    status: str  # "running", "completed", "waiting_for_input", "error"
    error_message: Optional[str]


class LangGraphWorkflowService:
    """LangGraph 工作流引擎 - 生产级别的状态管理和执行引擎"""
    
    def __init__(self, db_session=None):
        self.db = db_session
        self.llm_service = LLMService()
        self.doc_processor = get_document_processor()

    def _get_llm(self, node_config: Dict[str, Any]):
        """Create LLM instance based on node configuration."""
        llm_config = settings.llm.get_current_config()
        # Override with node-specific settings if provided
        model = node_config.get("model", llm_config["model"])
        temp = node_config.get("temperature", llm_config["temperature"])
        
        return ChatOpenAI(
            model=model,
            api_key=llm_config["api_key"],
            base_url=llm_config["base_url"],
            temperature=temp,
            streaming=True
        )

    async def _execute_llm_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for LLM processing."""
        prompt_text = config.get("prompt", "{input}")
        # Format variables into prompt
        formatted_prompt = prompt_text.format(**state["variables"])
        
        llm = self._get_llm(config)
        response = await llm.ainvoke([HumanMessage(content=formatted_prompt)])
        
        # Save output to variables
        output_var = config.get("output_variable", f"output_{node_id}")
        return {
            "variables": {output_var: response.content},
            "messages": [response]
        }

    async def _execute_intent_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for Intent classification."""
        input_text = state["variables"].get(config.get("input_variable", "input"), "")
        categories = config.get("categories", [])
        
        prompt = f"分析以下用户输入的意图: '{input_text}'。将其分类为以下之一: {', '.join(categories)}。仅返回分类项的名称。"
        llm = self._get_llm(config)
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        
        intent = response.content.strip()
        output_var = config.get("output_variable", "intent")
        return {"variables": {output_var: intent}}

    async def _execute_knowledge_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for Knowledge base retrieval."""
        kb_id = config.get("knowledge_base_id")
        query_text = state["variables"].get(config.get("query_variable", "input"), "")
        
        from .knowledge_chat import KnowledgeChatService
        chat_service = KnowledgeChatService(self.db)
        
        # Use hit test / similarity search
        hits = await chat_service.similarity_hit_test(
            knowledge_base_id=kb_id,
            query=query_text,
            k=config.get("top_k", 5)
        )
        
        # Format hits as context
        context = "\n\n".join([h["content"] for h in hits])
        
        output_var = config.get("output_variable", f"context_{node_id}")
        return {
            "variables": {
                output_var: context,
                f"{output_var}_hits": hits
            }
        }

    async def _execute_questioner_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for Questioner (Human-Agent interaction)."""
        question = config.get("question", "请输入具体信息：")
        suggested_answers = config.get("suggested_answers", [])
        
        # This node triggers a state that requires human input
        logger.info(f"Questioner node {node_id} waiting for input: {question}")
        return {
            "status": "waiting_for_input",
            "current_node": node_id,
            "messages": [AIMessage(content=question)],
            "variables": {"last_question": question, "suggestions": suggested_answers}
        }

    async def _execute_plugin_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for Plugin execution (HTTP API)."""
        import httpx
        url = config.get("url")
        method = config.get("method", "GET").upper()
        headers = config.get("headers", {})
        payload = config.get("payload", {})
        
        # Resolve variables in payload
        def _resolve(d):
            if isinstance(d, dict):
                return {k: _resolve(v) for k, v in d.items()}
            elif isinstance(d, list):
                return [_resolve(v) for v in d]
            elif isinstance(d, str) and d.startswith("{") and d.endswith("}"):
                var_name = d[1:-1]
                return state["variables"].get(var_name, d)
            return d

        resolved_payload = _resolve(payload)
        
        async with httpx.AsyncClient() as client:
            try:
                if method == "GET":
                    resp = await client.get(url, params=resolved_payload, headers=headers)
                else:
                    resp = await client.request(method, url, json=resolved_payload, headers=headers)
                
                result = resp.json()
            except Exception as e:
                result = {"error": str(e)}
        
        output_var = config.get("output_variable", f"plugin_{node_id}")
        return {"variables": {output_var: result}}

    async def _execute_mcp_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for MCP tool execution."""
        from .mcp_service import MCPService
        mcp_service = MCPService(self.db)
        
        server_id = config.get("server_id")
        tool_name = config.get("tool_name")
        arguments = config.get("arguments", {})
        
        # Resolve variables in arguments
        resolved_args = {k: (state["variables"].get(v[1:-1]) if isinstance(v, str) and v.startswith("{") and v.endswith("}") else v) 
                         for k, v in arguments.items()}
        
        result = await mcp_service.execute_mcp_tool(server_id, tool_name, resolved_args)
        
        output_var = config.get("output_variable", f"mcp_{node_id}")
        return {"variables": {output_var: result}}

    async def _execute_guardrail_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for Agent Guardrails (parameter extraction & repair)."""
        input_text = state["variables"].get(config.get("input_variable", "output"), "")
        schema = config.get("schema", {})
        
        prompt = f"""从以下文本中提取符合Schema的信息。如果信息缺失或错误，请尝试修复或返回默认值。
文本: {input_text}
Schema: {json.dumps(schema, ensure_ascii=False)}
请仅返回JSON。"""
        
        llm = self._get_llm(config)
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        
        # Parse result
        try:
            from .instruction_optimizer import InstructionOptimizerService
            optimizer = InstructionOptimizerService()
            data = optimizer._parse_json_response(response.content, {})
        except:
            data = {"raw": response.content}
            
        output_var = config.get("output_variable", f"guarded_{node_id}")
        return {"variables": {output_var: data}}

    async def _execute_sub_workflow_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for nested sub-workflow execution."""
        sub_workflow_id = config.get("workflow_id")
        if not sub_workflow_id:
            return {"error": "Sub-workflow ID not provided"}
            
        # Recursive execution
        sub_result = await self.run(sub_workflow_id, state["variables"])
        
        output_var = config.get("output_variable", f"sub_wf_{node_id}")
        return {"variables": {output_var: sub_result.get("variables", {})}}

    async def _execute_loop_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for loop logic (iteration over collection)."""
        items = state["variables"].get(config.get("items_variable", []), [])
        current_index = state["variables"].get(f"{node_id}_index", 0)
        
        if current_index < len(items):
            item = items[current_index]
            return {
                "variables": {
                    config.get("item_variable", "item"): item,
                    f"{node_id}_index": current_index + 1
                },
                "status": "running"
            }
        else:
            return {"status": "completed"}

    async def _execute_code_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for safe Python code execution."""
        code = config.get("code", "")
        # Limited environment for safety
        ctx = {"variables": state["variables"], "result": None}
        try:
            # Note: In production, use a more secure Sandbox
            exec(code, {}, ctx)
            return {"variables": {"code_result": ctx.get("result")}}
        except Exception as e:
            logger.error(f"Code node {node_id} execution error: {e}")
            return {"variables": {"code_error": str(e)}}

    async def _execute_aggregator_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for aggregating multiple variables into one."""
        input_vars = config.get("input_variables", [])
        aggregated = {k: state["variables"].get(k) for k in input_vars}
        
        output_var = config.get("output_variable", f"aggregated_{node_id}")
        return {"variables": {output_var: aggregated}}

    async def _execute_wait_node(self, state: WorkflowState, node_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Node for human-in-the-loop (wait for input)."""
        # This node would typically return a special status that triggers a breakpoint
        logger.info(f"Node {node_id} waiting for human input")
        return {"status": "waiting_for_input", "current_node": node_id}

    def build_graph(self, workflow_definition: Dict[str, Any]):
        """构建 StateGraph - 遵循 LangGraph 最佳实践
        
        特点：
        1. 显式的节点和边定义
        2. 条件分支路由
        3. 防止无限循环的退出条件
        4. 支持持久化检查点
        """
        from langgraph.prebuilt import ToolNode
        
        builder = StateGraph(WorkflowState)
        
        nodes = workflow_definition.get("nodes", [])
        connections = workflow_definition.get("connections", [])
        
        # ==================== 节点注册 ====================
        
        for node in nodes:
            node_id = node["id"]
            node_type = node["type"]
            node_config = node.get("config", {})
            
            # 为每个节点创建异步包装器
            async def node_wrapper(state: WorkflowState, n_id=node_id, n_type=node_type, n_config=node_config):
                # 防止无限循环：检查迭代次数
                if state["iteration_count"] >= state["max_iterations"]:
                    logger.warning(f"Max iterations ({state['max_iterations']}) reached")
                    return {
                        "status": "error",
                        "error_message": "Max iterations exceeded",
                        "execution_context": {"failed_node": n_id}
                    }
                
                try:
                    logger.info(f"Executing node {n_id} ({n_type}) - Iteration {state['iteration_count']}")
                    
                    # 执行节点
                    if n_type == "llm":
                        result = await self._execute_llm_node(state, n_id, n_config)
                    elif n_type == "intent":
                        result = await self._execute_intent_node(state, n_id, n_config)
                    elif n_type == "knowledge":
                        result = await self._execute_knowledge_node(state, n_id, n_config)
                    elif n_type == "questioner":
                        result = await self._execute_questioner_node(state, n_id, n_config)
                    elif n_type == "plugin":
                        result = await self._execute_plugin_node(state, n_id, n_config)
                    elif n_type == "mcp":
                        result = await self._execute_mcp_node(state, n_id, n_config)
                    elif n_type == "guardrail":
                        result = await self._execute_guardrail_node(state, n_id, n_config)
                    elif n_type == "workflow":
                        result = await self._execute_sub_workflow_node(state, n_id, n_config)
                    elif n_type == "loop":
                        result = await self._execute_loop_node(state, n_id, n_config)
                    elif n_type == "code":
                        result = await self._execute_code_node(state, n_id, n_config)
                    elif n_type == "aggregator":
                        result = await self._execute_aggregator_node(state, n_id, n_config)
                    elif n_type == "wait":
                        result = await self._execute_wait_node(state, n_id, n_config)
                    elif n_type == "start":
                        result = {}
                    elif n_type == "end":
                        result = {"status": "completed"}
                    else:
                        logger.warning(f"Unsupported node type: {n_type}")
                        result = {}
                    
                    # 记录执行历史
                    execution_record = {
                        "node_id": n_id,
                        "node_type": n_type,
                        "timestamp": datetime.now().isoformat(),
                        "status": "success"
                    }
                    
                    return {
                        **result,
                        "history": [execution_record],  # add_messages reducer 会追加
                        "iteration_count": state["iteration_count"] + 1,
                        "execution_context": {"last_node": n_id, "last_node_type": n_type}
                    }
                    
                except Exception as e:
                    logger.error(f"Error in node {n_id}: {str(e)}", exc_info=True)
                    return {
                        "status": "error",
                        "error_message": str(e),
                        "history": [{
                            "node_id": n_id,
                            "node_type": n_type,
                            "timestamp": datetime.now().isoformat(),
                            "status": "error",
                            "error": str(e)
                        }],
                        "execution_context": {"failed_node": n_id, "error": str(e)}
                    }

            builder.add_node(node_id, node_wrapper)

        # ==================== 边和路由定义 ====================
        
        # 按源节点组织连接，支持条件分支
        from collections import defaultdict
        edges_out = defaultdict(list)
        for conn in connections:
            edges_out[conn.get("from")].append(conn)

        for from_node, conns in edges_out.items():
            if len(conns) > 1:
                # 多个出边：可能是条件分支或并行
                has_conditions = any(c.get("condition") for c in conns)
                
                if has_conditions:
                    # 条件路由 - 根据 LangGraph 最佳实践
                    def conditional_router(state: WorkflowState, node_conns=conns) -> str:
                        """条件分支路由函数"""
                        for conn in node_conns:
                            condition = conn.get("condition")
                            if not condition:
                                continue
                            
                            try:
                                # 安全地评估条件
                                if eval(condition, {"__builtins__": {}}, {"variables": state["variables"]}):
                                    return conn["to"]
                            except Exception as e:
                                logger.warning(f"Condition evaluation failed: {e}")
                                continue
                        
                        # 回退：返回第一个无条件边或 END
                        for conn in node_conns:
                            if not conn.get("condition"):
                                return conn["to"]
                        return END
                    
                    builder.add_conditional_edges(from_node, conditional_router)
                else:
                    # 并行执行：在 LangGraph 中需要通过多条边实现
                    for conn in conns:
                        builder.add_edge(from_node, conn["to"])
            else:
                # 单条出边
                conn = conns[0]
                builder.add_edge(from_node, conn["to"])
        
        # ==================== 图入口点 ====================
        
        # 找到 start 节点
        start_node = next((n["id"] for n in nodes if n["type"] == "start"), None)
        if start_node:
            builder.add_edge(START, start_node)
        
        # ==================== 持久化与编译 ====================
        
        # 使用 MemorySaver 支持检查点和人机交互恢复
        memory = MemorySaver()
        compiled_graph = builder.compile(checkpointer=memory)
        
        logger.info(f"Workflow graph compiled with {len(nodes)} nodes")
        return compiled_graph

    async def run(self, workflow_id: int, input_data: Dict[str, Any], user_id: Optional[int] = None, config: Optional[Dict[str, Any]] = None):
        """运行工作流
        
        参数：
            workflow_id: 工作流 ID
            input_data: 输入数据
            user_id: 用户 ID（用于审计）
            config: 运行配置（max_iterations 等）
        
        返回：
            最终状态和输出变量
        """
        # 从数据库加载工作流定义
        wf = self.db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not wf:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        # 编译工作流图
        app = self.build_graph(wf.definition)
        
        # 初始化状态
        run_config = config or {}
        initial_state: WorkflowState = {
            "messages": [HumanMessage(content=json.dumps(input_data))],
            "variables": input_data,
            "history": [],
            "execution_context": {
                "workflow_id": workflow_id,
                "user_id": user_id,
                "start_time": datetime.now().isoformat()
            },
            "workflow_id": workflow_id,
            "user_id": user_id,
            "iteration_count": 0,
            "max_iterations": run_config.get("max_iterations", 10),
            "status": "running",
            "error_message": None
        }
        
        # 执行工作流
        try:
            final_state = await app.ainvoke(initial_state)
            
            # 记录执行结果
            if self.db:
                execution = WorkflowExecution(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    status=ExecutionStatus.SUCCESS if final_state["status"] == "completed" else ExecutionStatus.FAILED,
                    input_data=input_data,
                    output_data=final_state.get("variables", {}),
                    execution_history=final_state.get("history", []),
                    error_message=final_state.get("error_message")
                )
                self.db.add(execution)
                self.db.commit()
            
            return final_state
            
        except Exception as e:
            logger.error(f"Workflow execution failed: {str(e)}", exc_info=True)
            
            if self.db:
                execution = WorkflowExecution(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    status=ExecutionStatus.FAILED,
                    input_data=input_data,
                    error_message=str(e)
                )
                self.db.add(execution)
                self.db.commit()
            
            raise
