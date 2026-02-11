"""Workflow Graph - LangGraph powered workflow execution engine."""

from typing import Dict, Any, List, Optional, Callable, AsyncGenerator
from datetime import datetime
import asyncio
import traceback

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from .base import (
    BaseNode, NodeContext, NodeResult, NodeStatus, WorkflowState,
    StartNode, EndNode, VariableNode, TextNode
)
from .llm_node import LLMNode, LLMWithToolsNode
from .intent_node import IntentClassificationNode, MultiLabelIntentNode
from .knowledge_node import KnowledgeRetrievalNode, HybridRetrievalNode
from .code_node import CodeExecutionNode, PythonFunctionNode, DataTransformNode
from .condition_node import ConditionNode, SwitchNode, RouterNode
from .loop_node import LoopNode, BatchProcessorNode
from .http_node import HTTPNode, WebhookNode, GraphQLNode
from .mcp_node import MCPNode, MCPDiscoveryNode, MCPBatchNode
from .aggregator_node import AggregatorNode, ParallelAggregatorNode, DataMergeNode
from .question_node import QuestionNode, FormNode, ConfirmNode, FeedbackNode
from .guardrail_node import GuardrailNode, ContentFilterNode, OutputValidatorNode
from .subworkflow_node import SubWorkflowNode, HumanReviewNode, AgentNode
from .iterator_node import IteratorNode

from ...utils.logger import get_logger

logger = get_logger("workflow_graph")


# 节点类型映射
NODE_TYPE_MAP: Dict[str, type] = {
    "start": StartNode,
    "end": EndNode,
    "variable": VariableNode,
    "text": TextNode,
    "llm": LLMNode,
    "llm_with_tools": LLMWithToolsNode,
    "intent": IntentClassificationNode,
    "multi_intent": MultiLabelIntentNode,
    "knowledge": KnowledgeRetrievalNode,
    "hybrid_knowledge": HybridRetrievalNode,
    "code": CodeExecutionNode,
    "python_function": PythonFunctionNode,
    "data_transform": DataTransformNode,
    "condition": ConditionNode,
    "switch": SwitchNode,
    "router": RouterNode,
    "loop": LoopNode,
    "iterator": IteratorNode,
    "batch_processor": BatchProcessorNode,
    "http": HTTPNode,
    "webhook": WebhookNode,
    "graphql": GraphQLNode,
    "mcp": MCPNode,
    "mcp_discovery": MCPDiscoveryNode,
    "mcp_batch": MCPBatchNode,
    "aggregator": AggregatorNode,
    "parallel_aggregator": ParallelAggregatorNode,
    "data_merge": DataMergeNode,
    "question": QuestionNode,
    "form": FormNode,
    "confirm": ConfirmNode,
    "feedback": FeedbackNode,
    "guardrail": GuardrailNode,
    "content_filter": ContentFilterNode,
    "output_validator": OutputValidatorNode,
    "subworkflow": SubWorkflowNode,
    "human": HumanReviewNode,
    "agent": AgentNode,
    "answer": LLMNode,  # 答复器节点使用LLM
    "search": HTTPNode,  # 搜索节点使用HTTP
    "image": LLMNode,    # 图像节点使用多模态LLM
    "wait": QuestionNode,  # 等待节点使用问题节点
}


class WorkflowGraph:
    """LangGraph工作流图引擎"""
    
    def __init__(self, db_session=None, llm_service=None):
        self.db_session = db_session
        self.llm_service = llm_service
        self.checkpointer = MemorySaver()
        
    def build_graph(self, workflow_definition: Dict[str, Any]) -> StateGraph:
        """从工作流定义构建状态图"""
        builder = StateGraph(WorkflowState)
        
        nodes = workflow_definition.get("nodes", [])
        connections = workflow_definition.get("connections", [])
        
        # 构建节点ID到配置的映射
        node_configs = {node["id"]: node for node in nodes}
        
        # 添加节点
        for node in nodes:
            node_id = node["id"]
            node_type = node.get("type", "llm")
            node_config = node.get("config", node.get("data", {}))
            
            # 创建节点包装函数
            node_func = self._create_node_function(node_id, node_type, node_config)
            builder.add_node(node_id, node_func)
        
        # 构建边
        self._add_edges(builder, nodes, connections)
        
        # 编译图
        return builder.compile(checkpointer=self.checkpointer)
    
    def _create_node_function(self, node_id: str, node_type: str, config: Dict[str, Any]) -> Callable:
        """创建节点执行函数"""
        
        async def node_func(state: WorkflowState) -> Dict[str, Any]:
            logger.info(f"Executing node: {node_id} (type: {node_type})")
            
            try:
                # 获取节点类
                node_class = NODE_TYPE_MAP.get(node_type, LLMNode)
                node_instance = node_class(node_id, config)
                
                # 创建上下文
                context = NodeContext(
                    node_id=node_id,
                    node_type=node_type,
                    config=config,
                    state=state,
                    db_session=self.db_session,
                    llm_service=self.llm_service,
                    debug_mode=state.get("debug_mode", False)
                )
                
                # 执行节点
                result = await node_instance.execute(context)
                
                # 处理结果
                updates = {}
                
                # 更新变量
                if result.output:
                    current_vars = state.get("variables", {})
                    current_vars.update(result.output)
                    updates["variables"] = current_vars
                
                # 更新历史
                history = state.get("history", [])
                history.append({
                    "node_id": node_id,
                    "node_type": node_type,
                    "status": result.status.value,
                    "output": result.output,
                    "error": result.error,
                    "timestamp": datetime.now().isoformat()
                })
                updates["history"] = history
                
                # 更新当前节点
                updates["current_node"] = node_id
                
                # 更新状态
                if result.status == NodeStatus.WAITING:
                    updates["waiting_for_input"] = True
                    updates["input_request"] = state.get("input_request")
                elif result.status == NodeStatus.FAILED:
                    updates["status"] = "failed"
                else:
                    updates["waiting_for_input"] = False
                
                # 更新调试信息
                if state.get("debug_mode"):
                    debug_info = state.get("debug_info", [])
                    updates["debug_info"] = debug_info
                
                logger.info(f"Node {node_id} completed with status: {result.status.value}")
                
                return updates
                
            except Exception as e:
                logger.error(f"Node {node_id} execution error: {str(e)}")
                logger.error(traceback.format_exc())
                
                return {
                    "status": "error",
                    "history": state.get("history", []) + [{
                        "node_id": node_id,
                        "status": "error",
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    }]
                }
        
        return node_func
    
    def _add_edges(self, builder: StateGraph, nodes: List[Dict], connections: List[Dict]):
        """添加边"""
        from collections import defaultdict
        
        # 构建出边映射
        edges_out = defaultdict(list)
        for conn in connections:
            from_node = conn.get("from") or conn.get("from_node") or conn.get("source")
            edges_out[from_node].append(conn)
        
        # 查找起始节点
        start_nodes = []
        for node in nodes:
            node_id = node["id"]
            node_type = node.get("type", "")
            
            # 检查是否有入边
            has_incoming = any(
                (c.get("to") or c.get("to_node") or c.get("target")) == node_id
                for c in connections
            )
            
            if not has_incoming or node_type == "start":
                start_nodes.append(node_id)
        
        # 添加从START到起始节点的边
        for start_node in start_nodes:
            builder.add_edge(START, start_node)
        
        # 处理每个节点的出边
        for node in nodes:
            from_node = node["id"]
            node_type = node.get("type", "")
            conns = edges_out.get(from_node, [])
            
            if not conns:
                # 没有出边，如果是结束节点则连接到END
                if node_type in ["end", "answer"]:
                    builder.add_edge(from_node, END)
                continue
            
            if len(conns) == 1:
                # 单一出边
                conn = conns[0]
                to_node = conn.get("to") or conn.get("to_node") or conn.get("target")
                
                if to_node:
                    builder.add_edge(from_node, to_node)
                else:
                    builder.add_edge(from_node, END)
                    
            else:
                # 多个出边 - 条件路由
                has_conditions = any(c.get("condition") for c in conns)
                
                if has_conditions:
                    # 条件路由
                    def create_router(node_conns):
                        def router(state: WorkflowState) -> str:
                            variables = state.get("variables", {})
                            
                            for conn in node_conns:
                                condition = conn.get("condition")
                                to_node = conn.get("to") or conn.get("to_node") or conn.get("target")
                                
                                if condition:
                                    try:
                                        if self._evaluate_condition(condition, variables):
                                            return to_node
                                    except:
                                        pass
                                elif not condition:
                                    # 默认路由
                                    return to_node
                            
                            # 返回第一个无条件的或第一个
                            for conn in node_conns:
                                if not conn.get("condition"):
                                    return conn.get("to") or conn.get("to_node") or conn.get("target")
                            
                            return node_conns[0].get("to") or node_conns[0].get("to_node") or END
                        
                        return router
                    
                    # 获取所有可能的目标节点
                    possible_targets = list(set(
                        c.get("to") or c.get("to_node") or c.get("target") or END
                        for c in conns
                    ))
                    
                    builder.add_conditional_edges(
                        from_node,
                        create_router(conns),
                        {target: target for target in possible_targets}
                    )
                else:
                    # 并行分支 - 连接到第一个目标
                    # LangGraph原生不支持真正的并行，这里简化处理
                    first_target = conns[0].get("to") or conns[0].get("to_node") or conns[0].get("target")
                    if first_target:
                        builder.add_edge(from_node, first_target)
    
    def _evaluate_condition(self, condition: str, variables: Dict[str, Any]) -> bool:
        """评估条件表达式"""
        import re
        
        try:
            # 替换变量
            def replace_var(match):
                var_name = match.group(1) or match.group(2)
                value = variables.get(var_name)
                if value is None:
                    return "None"
                elif isinstance(value, str):
                    return f"'{value}'"
                return str(value)
            
            processed = re.sub(r'\$\{(\w+)\}', replace_var, condition)
            processed = re.sub(r'\$(\w+)', replace_var, processed)
            
            return bool(eval(processed, {"__builtins__": {}}, {"variables": variables}))
        except:
            return False
    
    async def run(self, workflow_definition: Dict[str, Any], 
                  input_data: Dict[str, Any] = None,
                  config: Dict[str, Any] = None) -> WorkflowState:
        """运行工作流"""
        graph = self.build_graph(workflow_definition)
        
        # 初始状态
        initial_state: WorkflowState = {
            "messages": [],
            "variables": input_data or {},
            "current_node": "",
            "history": [],
            "status": "running",
            "memory": {},
            "debug_info": [],
            "iteration_data": {},
            "waiting_for_input": False,
            "input_request": None
        }
        
        # 运行配置
        run_config = config or {}
        thread_id = run_config.get("thread_id", "default")
        
        # 执行图
        final_state = await graph.ainvoke(
            initial_state,
            config={"configurable": {"thread_id": thread_id}}
        )
        
        return final_state
    
    async def run_stream(self, workflow_definition: Dict[str, Any],
                         input_data: Dict[str, Any] = None,
                         config: Dict[str, Any] = None) -> AsyncGenerator[Dict[str, Any], None]:
        """流式运行工作流"""
        graph = self.build_graph(workflow_definition)
        
        initial_state: WorkflowState = {
            "messages": [],
            "variables": input_data or {},
            "current_node": "",
            "history": [],
            "status": "running",
            "memory": {},
            "debug_info": [],
            "iteration_data": {},
            "waiting_for_input": False,
            "input_request": None
        }
        
        run_config = config or {}
        thread_id = run_config.get("thread_id", "default")
        
        # 流式执行
        async for event in graph.astream(
            initial_state,
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates"
        ):
            yield {
                "type": "node_update",
                "data": event,
                "timestamp": datetime.now().isoformat()
            }
    
    async def resume(self, workflow_definition: Dict[str, Any],
                     thread_id: str,
                     user_input: Dict[str, Any]) -> WorkflowState:
        """恢复等待中的工作流"""
        graph = self.build_graph(workflow_definition)
        
        # 获取当前状态
        config = {"configurable": {"thread_id": thread_id}}
        current_state = await graph.aget_state(config)
        
        if current_state and current_state.values:
            state = current_state.values
            
            # 更新用户输入
            input_request = state.get("input_request", {})
            input_variable = input_request.get("input_variable", "user_input")
            
            state["variables"][input_variable] = user_input
            state["waiting_for_input"] = False
            state["input_request"] = None
            
            # 继续执行
            final_state = await graph.ainvoke(
                state,
                config=config
            )
            
            return final_state
        
        return None
    
    def validate_workflow(self, workflow_definition: Dict[str, Any]) -> Dict[str, Any]:
        """验证工作流定义"""
        errors = []
        warnings = []
        
        nodes = workflow_definition.get("nodes", [])
        connections = workflow_definition.get("connections", [])
        
        if not nodes:
            errors.append("工作流没有定义任何节点")
        
        # 检查节点
        node_ids = set()
        for node in nodes:
            node_id = node.get("id")
            node_type = node.get("type")
            
            if not node_id:
                errors.append("存在没有ID的节点")
                continue
            
            if node_id in node_ids:
                errors.append(f"节点ID重复: {node_id}")
            node_ids.add(node_id)
            
            if not node_type:
                warnings.append(f"节点 {node_id} 没有指定类型，将使用默认类型")
            
            # 验证节点配置
            node_class = NODE_TYPE_MAP.get(node_type, BaseNode)
            if hasattr(node_class, 'validate_config'):
                try:
                    node_instance = node_class(node_id, node.get("config", {}))
                    node_errors = node_instance.validate_config()
                    errors.extend([f"节点 {node_id}: {e}" for e in node_errors])
                except:
                    pass
        
        # 检查连接
        for conn in connections:
            from_node = conn.get("from") or conn.get("from_node") or conn.get("source")
            to_node = conn.get("to") or conn.get("to_node") or conn.get("target")
            
            if from_node and from_node not in node_ids:
                errors.append(f"连接引用了不存在的源节点: {from_node}")
            if to_node and to_node not in node_ids:
                errors.append(f"连接引用了不存在的目标节点: {to_node}")
        
        # 检查是否有起始节点
        has_start = any(n.get("type") == "start" for n in nodes)
        if not has_start:
            warnings.append("工作流没有显式的起始节点")
        
        # 检查是否有结束节点
        has_end = any(n.get("type") in ["end", "answer"] for n in nodes)
        if not has_end:
            warnings.append("工作流没有显式的结束节点")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
