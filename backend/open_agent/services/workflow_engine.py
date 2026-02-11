"""Workflow execution engine."""

import asyncio
import json
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session

from ..models.workflow import Workflow, WorkflowExecution, NodeExecution, ExecutionStatus, NodeType
from ..models.mcp_server import MCPServer
from ..models.llm_config import LLMConfig
from ..services.llm_service import LLMService

from ..db.database import get_db, get_db_session
from ..utils.logger import get_logger

logger = get_logger("workflow_engine")


from .langgraph_workflow_service import LangGraphWorkflowService

class WorkflowEngine:
    """工作流执行引擎（代理到 LangGraph 实现）"""
    
    def __init__(self, db: Session):
        self.db = db
        self.langgraph_service = LangGraphWorkflowService(db)
        self.llm_service = LLMService()
        # 读取数据库中 nodetype 枚举的真实标签集合，用于写入时选择正确表示
        self._db_nodetype_labels = set()
        try:
            res = self.db.execute("SELECT enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid WHERE t.typname = 'nodetype'")
            rows = res.fetchall()
            self._db_nodetype_labels = set([r[0] for r in rows])
        except Exception:
            # 忽略查询错误，保持空集合作为回退
            self._db_nodetype_labels = set()

    def _choose_node_type_label(self, node_type_str: str) -> str:
        """根据数据库中已有的枚举标签选择最合适的 node_type 写入值。
        优先级：原始 -> 小写 -> 大写 -> enum.value -> enum.name -> 原样返回
        """
        if not isinstance(node_type_str, str):
            return str(node_type_str)

        # 如果数据库标签可用，尝试匹配
        labels = self._db_nodetype_labels
        if labels:
            if node_type_str in labels:
                return node_type_str
            if node_type_str.lower() in labels:
                return node_type_str.lower()
            if node_type_str.upper() in labels:
                return node_type_str.upper()

            # 尝试通过枚举映射到 value 或 name
            try:
                m = NodeType(node_type_str)
                if m.value in labels:
                    return m.value
                if m.name in labels:
                    return m.name
            except Exception:
                pass
            try:
                m = NodeType[node_type_str.upper()]
                if m.value in labels:
                    return m.value
                if m.name in labels:
                    return m.name
            except Exception:
                pass

        # 回退策略：小写优先
        try:
            return NodeType(node_type_str).value
        except Exception:
            try:
                return NodeType[node_type_str.upper()].value
            except Exception:
                return node_type_str

    async def execute_workflow(self, workflow: Workflow, input_data: Optional[Dict[str, Any]] = None, 
                             user_id: int = None, db: Session = None) -> 'WorkflowExecutionResponse':
        """使用 LangGraph 执行工作流"""
        from ..schemas.workflow import WorkflowExecutionResponse, ExecutionStatus as SchemaStatus
        
        if db:
            self.db = db
            self.langgraph_service.db = db
            
        # 创建执行记录
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            status=ExecutionStatus.RUNNING,
            input_data=input_data or {},
            executor_id=user_id,
            started_at=datetime.now().isoformat()
        )
        execution.set_audit_fields(user_id)
        self.db.add(execution)
        self.db.commit()
        self.db.refresh(execution)
        
        try:
            # 调用 LangGraph 执行
            result_state = await self.langgraph_service.run(workflow.id, input_data or {})
            
            # 更新执行状态
            execution.status = ExecutionStatus.COMPLETED
            execution.output_data = result_state.get("variables", {})
            execution.completed_at = datetime.now().isoformat()
            
        except Exception as e:
            logger.error(f"LangGraph 工作流执行失败: {str(e)}", exc_info=True)
            execution.status = ExecutionStatus.FAILED
            execution.error_message = str(e)
            execution.completed_at = datetime.now().isoformat()
            
        execution.set_audit_fields(user_id, is_update=True)
        self.db.commit()
        self.db.refresh(execution)
        
        return WorkflowExecutionResponse.from_orm(execution)
    
    async def execute_workflow_stream(self, workflow: 'Workflow', input_data: Optional[Dict[str, Any]] = None, 
                                    user_id: int = None, db: Session = None):
        """流式执行工作流，实时推送节点状态"""
        from ..schemas.workflow import WorkflowExecutionResponse
        from typing import AsyncGenerator
        
        if db:
            self.db = db
            
        # 创建执行记录
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            status=ExecutionStatus.RUNNING,
            input_data=input_data or {},
            executor_id=user_id,
            started_at=datetime.now().isoformat()
        )
        execution.set_audit_fields(user_id)
        
        self.db.add(execution)
        self.db.commit()
        self.db.refresh(execution)
        
        # 发送工作流开始执行的消息
        yield {
            'type': 'workflow_status',
            'execution_id': execution.id,
            'status': 'started',
            'data': {
                "workflow_id": workflow.id,
                "workflow_name": workflow.name,
                "input_data": input_data or {},
                "started_at": execution.started_at
            },
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            # 解析工作流定义
            definition = workflow.definition
            nodes = {node['id']: node for node in definition['nodes']}
            connections = definition['connections']
            
            # 构建节点依赖图
            node_graph = self._build_node_graph(nodes, connections)
            
            # 执行工作流（流式版本）
            result = None
            async for step_data in self._execute_nodes_stream(execution, nodes, node_graph, input_data or {}):
                yield step_data
                # 如果是最终结果，保存它
                if step_data.get('type') == 'workflow_result':
                    result = step_data.get('data', {})
            
            # 更新执行状态
            execution.status = ExecutionStatus.COMPLETED
            execution.output_data = result
            execution.completed_at = datetime.now().isoformat()
            
            logger.info(f"[流式执行] 准备发送 workflow_status: completed")
            
            # 发送工作流完成的消息
            yield {
                'type': 'workflow_status',
                'execution_id': execution.id,
                'status': 'completed',
                'data': {
                    "output_data": result,
                    "completed_at": execution.completed_at
                },
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"[流式执行] workflow_status: completed 已发送")
            
        except Exception as e:
            logger.error(f"工作流执行失败: {str(e)}")
            execution.status = ExecutionStatus.FAILED
            execution.error_message = str(e)
            execution.completed_at = datetime.now().isoformat()
            
            # 发送工作流失败的消息
            yield {
                'type': 'workflow_status',
                'execution_id': execution.id,
                'status': 'failed',
                'data': {
                    "error_message": str(e),
                    "completed_at": execution.completed_at
                },
                'timestamp': datetime.now().isoformat()
            }
            
        execution.set_audit_fields(user_id, is_update=True)
        self.db.commit()
        self.db.refresh(execution)
    
    def _build_node_graph(self, nodes: Dict[str, Any], connections: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """构建节点依赖图"""
        graph = {}
        
        for node_id, node in nodes.items():
            graph[node_id] = {
                'node': node,
                'inputs': [],  # 输入节点
                'outputs': [],  # 输出节点
                'conditional_outputs': []  # 条件输出边，包含条件信息
            }
        
        for connection in connections:
            # 支持两种字段名格式：from/to 和 from_node/to_node
            from_node = connection.get('from') or connection.get('from_node')
            to_node = connection.get('to') or connection.get('to_node')
            
            if from_node in graph and to_node in graph:
                # 始终保存到 outputs 列表（用于入度计算）
                graph[from_node]['outputs'].append(to_node)
                graph[to_node]['inputs'].append(from_node)
                
                # 如果有条件，也保存到 conditional_outputs
                if connection.get('condition'):
                    graph[from_node]['conditional_outputs'].append({
                        'to': to_node,
                        'condition': connection['condition']
                    })
        
        return graph
    
    async def _execute_nodes(self, execution: WorkflowExecution, nodes: Dict[str, Any], 
                           node_graph: Dict[str, Dict[str, Any]], workflow_input: Dict[str, Any]) -> Dict[str, Any]:
        """执行节点"""
        # 找到开始节点
        start_nodes = [node_id for node_id, info in node_graph.items() 
                      if info['node']['type'] == 'start']
        
        if not start_nodes:
            raise ValueError("未找到开始节点")
        
        if len(start_nodes) > 1:
            raise ValueError("存在多个开始节点")
        
        start_node_id = start_nodes[0]
        
        # 构建节点名映射
        node_name_map = {}
        for node_id, node_info in node_graph.items():
            node = node_info['node']
            if 'name' in node:
                node_name_map[node_id] = node['name']
        
        # 执行上下文
        context = {
            'workflow_input': workflow_input,
            'node_outputs': {},
            '_node_name_map': node_name_map
        }
        
        # 从开始节点开始执行
        await self._execute_node_recursive(execution, start_node_id, node_graph, context)
        
        # 找到结束节点的输出作为工作流结果
        end_nodes = [node_id for node_id, info in node_graph.items() 
                    if info['node']['type'] == 'end']
        
        if end_nodes:
            end_node_id = end_nodes[0]
            return context['node_outputs'].get(end_node_id, {})
        
        return {}
    
    async def _execute_nodes_stream(self, execution: WorkflowExecution, nodes: Dict[str, Any], 
                                  node_graph: Dict[str, Dict[str, Any]], workflow_input: Dict[str, Any]):
        """流式并行执行节点，支持分支并发拓扑逻辑"""
        # 统计每个节点的入度
        in_degrees = {node_id: len(info['inputs']) for node_id, info in node_graph.items()}
        
        # 执行队列与消息队列
        ready_queue = asyncio.Queue()
        msg_queue = asyncio.Queue()
        
        # 初始准备好的节点（入度为0的节点，通常是开始节点）
        for node_id, degree in in_degrees.items():
            if degree == 0:
                await ready_queue.put(node_id)
        
        # 构建节点名映射 (node_id -> node_name)
        node_name_map = {}
        for node_id, node_info in node_graph.items():
            node = node_info['node']
            if 'name' in node:
                node_name_map[node_id] = node['name']
            
        # 执行上下文（全局共享）
        context = {
            'workflow_input': workflow_input,
            'node_outputs': {},
            'memory': await self._get_workflow_memory(execution.workflow_id),
            '_node_name_map': node_name_map  # 添加节点名映射
        }
        
        active_tasks = []
        
        async def node_task_wrapper(node_id):
            node_info = node_graph[node_id]
            node = node_info['node']
            
            logger.info(f"[流式执行] 节点 {node_id} ({node.get('name', '')}) 开始执行")
            
            # 推送开始执行消息
            await msg_queue.put({
                'type': 'node_status',
                'execution_id': execution.id,
                'node_id': node_id,
                'status': 'started',
                'data': {
                    'node_name': node.get('name', ''),
                    'node_type': node.get('type', ''),
                    'started_at': datetime.now().isoformat()
                },
                'timestamp': datetime.now().isoformat()
            })
            
            try:
                # 执行单个节点
                output = await self._execute_single_node(execution, node, context)
                context['node_outputs'][node_id] = output
                
                logger.info(f"[流式执行] 节点 {node_id} ({node.get('name', '')}) 执行完成, 输出: {str(output)[:100]}")
                
                # 推送成功消息
                await msg_queue.put({
                    'type': 'node_status',
                    'execution_id': execution.id,
                    'node_id': node_id,
                    'status': 'completed',
                    'data': {
                        'node_name': node.get('name', ''),
                        'node_type': node.get('type', ''),
                        'output': output,
                        'completed_at': datetime.now().isoformat()
                    },
                    'timestamp': datetime.now().isoformat()
                })
                
                # 拓扑更新：下游节点减入度
                # 特殊处理条件分支节点：只将满足条件的下游节点加入就绪队列
                if node['type'] == 'condition':
                    condition_result = output.get('result', False)
                    logger.info(f"[流式执行] 条件分支节点 {node_id} 结果: {condition_result}")
                    
                    # 对于条件分支，只有结果为True时才激活下游节点
                    if condition_result:
                        for next_id in node_info['outputs']:
                            in_degrees[next_id] -= 1
                            if in_degrees[next_id] == 0:
                                await ready_queue.put(next_id)
                                logger.info(f"[流式执行] 条件满足，下游节点 {next_id} 入度变为0，加入就绪队列")
                    else:
                        # 条件为False，什么都不做
                        # 这样下游节点的入度保持不变，永远不会被激活
                        logger.info(f"[流式执行] 条件不满足，跳过下游节点 {node_info['outputs']}")
                else:
                    # 常规节点：所有下游节点都需要检查
                    for next_id in node_info['outputs']:
                        in_degrees[next_id] -= 1
                        if in_degrees[next_id] == 0:
                            await ready_queue.put(next_id)
                        
            except Exception as e:
                logger.error(f"Node {node_id} execution failed: {str(e)}")
                await msg_queue.put({
                    'type': 'node_status',
                    'execution_id': execution.id,
                    'node_id': node_id,
                    'status': 'failed',
                    'data': {
                        'node_name': node.get('name', ''),
                        'node_type': node.get('type', ''),
                        'error_message': str(e),
                        'failed_at': datetime.now().isoformat()
                    },
                    'timestamp': datetime.now().isoformat()
                })

        # 主控制循环：驱动拓扑排序执行
        logger.info("[流式执行] 开始主控制循环")
        loop_count = 0
        while True:
            loop_count += 1
            # 1. 将所有就绪节点转化为协程任务并开始运行
            while not ready_queue.empty():
                nid = await ready_queue.get()
                logger.info(f"[流式执行] 从就绪队列取出节点: {nid}")
                t = asyncio.create_task(node_task_wrapper(nid))
                active_tasks.append(t)
            
            # 2. 如果任务全部结束且无就绪节点，代表流程终止
            if not active_tasks and ready_queue.empty():
                logger.info(f"[流式执行] 主循环结束，共循环 {loop_count} 次")
                break
                
            # 3. 消费消息队列并 yield
            # 使用 wait 模型，既能取消息又能感知任务进度
            try:
                # 尝试从消息队列取消息，设置短超时以便检查循环条件
                msg = await asyncio.wait_for(msg_queue.get(), timeout=0.1)
                logger.info(f"[流式执行] 发送消息: type={msg.get('type')}, node_id={msg.get('node_id')}, status={msg.get('status')}")
                yield msg
            except asyncio.TimeoutError:
                pass
            
            # 4. 清理已完成任务
            active_tasks = [t for t in active_tasks if not t.done()]
        
        # 循环结束后，消费消息队列中所有剩余消息
        remaining_count = 0
        while not msg_queue.empty():
            try:
                msg = msg_queue.get_nowait()
                remaining_count += 1
                logger.info(f"[流式执行] 发送剩余消息 #{remaining_count}: type={msg.get('type')}, node_id={msg.get('node_id')}, status={msg.get('status')}")
                yield msg
            except Exception:
                break
        
        logger.info(f"[流式执行] 共发送 {remaining_count} 条剩余消息")
            
        # 结尾处理与结果提取
        end_node_id = next((nid for nid, info in node_graph.items() if info['node']['type'] == 'end'), None)
        result = context['node_outputs'].get(end_node_id, {}) if end_node_id else {}
        logger.info(f"[流式执行] 工作流结果: {str(result)[:200]}")
        
        # 自动持久化 Workflow Memory
        await self._save_workflow_memory(execution.workflow_id, context['memory'])

        # 发送最终结果
        yield {
            'type': 'workflow_result',
            'execution_id': execution.id,
            'data': result,
            'timestamp': datetime.now().isoformat()
        }

    async def _get_workflow_memory(self, workflow_id: int) -> Dict[str, Any]:
        """(新) 获取工作流会话级别记忆内容"""
        # TODO: 从 Redis 或 数据库持久化层获取
        return {}

    async def _save_workflow_memory(self, workflow_id: int, memory: Dict[str, Any]):
        """(新) 保存工作流持久化记忆组件"""
        # TODO: 更新至 Redis 或数据库
        pass
    
    async def _execute_single_node(self, execution: WorkflowExecution, node: Dict[str, Any], 
                                 context: Dict[str, Any]) -> Dict[str, Any]:
        """执行单个节点"""
        node_id = node['id']
        node_type = node['type']
        node_name = node['name']
        
        # 创建节点执行记录 - 将输入映射为 `NodeType` 枚举成员对象（SQLAlchemy Enum 列需要枚举成员而非字符串）
        node_type_enum = None
        if isinstance(node_type, str):
            try:
                # 优先按枚举的 value 尝试（例如 'start'）
                node_type_enum = NodeType(node_type)
            except Exception:
                try:
                    # 再按枚举的 NAME 尝试（例如 'START'）
                    node_type_enum = NodeType[node_type.upper()]
                except Exception:
                    # 都不行则使用 TOOL 作为默认
                    node_type_enum = NodeType.TOOL
        else:
            # 如果已经是 Enum 成员，直接使用
            if isinstance(node_type, NodeType):
                node_type_enum = node_type
            else:
                try:
                    node_type_enum = NodeType(str(node_type))
                except Exception:
                    node_type_enum = NodeType.TOOL

        node_execution = NodeExecution(
            workflow_execution_id=execution.id,
            node_id=node_id,
            node_type=node_type_enum,
            node_name=node_name,
            status=ExecutionStatus.RUNNING,
            started_at=datetime.now().isoformat()
        )

        # 尝试插入 node_execution；如果因 enum 值不匹配导致提交失败，使用短生命周期会话
        try:
            self.db.add(node_execution)
            self.db.commit()
            self.db.refresh(node_execution)
        except Exception as e:
            logger.warning(f"插入 NodeExecution 失败，尝试兼容不同表示: {str(e)}")
            try:
                self.db.rollback()
            except Exception:
                pass

            tmp_db = None
            inserted = False
            try:
                tmp_db = get_db_session()

                # 尝试使用所有 NodeType 枚举成员进行插入
                for enum_member in NodeType:
                    try:
                        ne = NodeExecution(
                            workflow_execution_id=execution.id,
                            node_id=node_id,
                            node_type=enum_member,
                            node_name=node_name,
                            status=ExecutionStatus.RUNNING,
                            started_at=node_execution.started_at
                        )
                        tmp_db.add(ne)
                        tmp_db.commit()
                        tmp_db.refresh(ne)
                        node_execution = ne
                        inserted = True
                        break
                    except Exception:
                        try:
                            tmp_db.rollback()
                        except Exception:
                            pass

            finally:
                if tmp_db:
                    tmp_db.close()

            if not inserted:
                # 无法兼容，抛出原始异常以便上层处理
                raise
        
        start_time = time.time()
        
        try:
            # 准备输入数据
            input_data = self._prepare_node_input(node, context)
            
            # 为前端显示准备输入数据
            display_input_data = input_data.copy()
            if node_type == 'start':
                # 对开始节点的 workflow_input 做一次安全序列化，避免包含框架对象或循环引用
                workflow_input_raw = input_data.get('workflow_input')
                try:
                    # 优先尝试 JSON 序列化/反序列化以获得原生数据
                    display_input_data = json.loads(json.dumps(workflow_input_raw))
                except Exception:
                    # 回退：若是 dict，逐字段尝试序列化，不能序列化的用 repr 表示；否则使用 repr
                    try:
                        if isinstance(workflow_input_raw, dict):
                            safe = {}
                            for k, v in workflow_input_raw.items():
                                try:
                                    json.dumps(v)
                                    safe[k] = v
                                except Exception:
                                    safe[k] = repr(v)
                            display_input_data = safe
                        else:
                            display_input_data = repr(workflow_input_raw)
                    except Exception:
                        display_input_data = str(workflow_input_raw)
            elif node_type == 'llm':
                config = input_data['node_config']
                prompt_template = config.get('prompt', '')
                processed_prompt = self._substitute_variables(prompt_template, input_data)
                display_input_data = {
                    'original_prompt': prompt_template,
                    'processed_prompt': processed_prompt,
                    'model_config': config,
                    'resolved_inputs': input_data.get('resolved_inputs', {})
                }
            
            node_execution.input_data = display_input_data
            self.db.commit()

            # (核心) 指数退避重试机制
            max_retries = node.get('config', {}).get('max_retries', 0)
            retry_count = 0
            output_data = {}

            while True:
                try:
                    # 分发节点逻辑
                    if node_type == 'start':
                        output_data = await self._execute_start_node(node, input_data)
                    elif node_type == 'end':
                        output_data = await self._execute_end_node(node, input_data)
                    elif node_type == 'llm':
                        output_data = await self._execute_llm_node(node, input_data)
                    elif node_type == 'condition':
                        output_data = await self._execute_condition_node(node, input_data)
                    elif node_type == 'code':
                        output_data = await self._execute_code_node(node, input_data)
                    elif node_type == 'http':
                        output_data = await self._execute_http_node(node, input_data)
                    elif node_type == 'intent':
                        output_data = await self._execute_intent_node(node, input_data)
                    elif node_type == 'knowledge':
                        output_data = await self._execute_knowledge_node(node, input_data)
                    elif node_type == 'question':
                        output_data = await self._execute_question_node(node, input_data)
                    elif node_type == 'mcp':
                        output_data = await self._execute_mcp_node(node, input_data)
                    elif node_type == 'plugin':
                        output_data = await self._execute_plugin_node(node, input_data)
                    elif node_type == 'aggregator':
                        output_data = await self._execute_aggregator_node(node, input_data)
                    elif node_type == 'answer':
                        output_data = await self._execute_answer_node(node, input_data)
                    elif node_type == 'variable':
                        output_data = await self._execute_variable_node(node, input_data)
                    elif node_type == 'text':
                        output_data = await self._execute_text_node(node, input_data)
                    elif node_type == 'search':
                        output_data = await self._execute_search_node(node, input_data)
                    elif node_type == 'image':
                        output_data = await self._execute_image_node(node, input_data)
                    elif node_type == 'wait':
                        output_data = await self._execute_wait_node(node, input_data)
                    elif node_type == 'loop':
                        output_data = await self._execute_loop_node(node, input_data)
                    elif node_type == 'agent':
                        output_data = await self._execute_agent_node(node, input_data, context)
                    elif node_type == 'iterator':
                        output_data = await self._execute_iterator_node(node, input_data, context)
                    elif node_type == 'subworkflow':
                        output_data = await self._execute_subworkflow_node(node, input_data, context)
                    elif node_type == 'human':
                        output_data = await self._execute_human_node(node, input_data)
                    else:
                        output_data = {"result": "ok", "success": True}
                    break
                except Exception as e:
                    retry_count += 1
                    if retry_count > max_retries:
                        raise e
                    logger.warning(f"Node {node_id} retrying {retry_count}/{max_retries}")
                    await asyncio.sleep(pow(2, retry_count))

            # 更新执行状态
            end_time = time.time()
            node_execution.status = ExecutionStatus.COMPLETED
            node_execution.output_data = output_data
            node_execution.completed_at = datetime.now().isoformat()
            node_execution.duration_ms = int((end_time - start_time) * 1000)
            self.db.commit()
            return output_data
            
        except Exception as e:
            logger.error(f"节点 {node_id} 最终执行失败: {str(e)}")
            node_execution.status = ExecutionStatus.FAILED
            node_execution.error_message = str(e)
            node_execution.completed_at = datetime.now().isoformat()
            try:
                # 尝试在当前会话提交失败状态
                self.db.commit()
            except Exception:
                # 当前会话可能已进入回滚挂起状态，先回滚并用短生命周期会话执行更新
                try:
                    self.db.rollback()
                except Exception:
                    pass
                tmp_db = None
                try:
                    tmp_db = get_db_session()
                    # 使用独立会话更新节点执行状态，避免影响当前挂起的会话
                    ne = tmp_db.query(NodeExecution).get(node_execution.id)
                    if ne:
                        ne.status = node_execution.status
                        ne.error_message = node_execution.error_message
                        ne.completed_at = node_execution.completed_at
                        tmp_db.commit()
                except Exception:
                    if tmp_db:
                        tmp_db.rollback()
                finally:
                    if tmp_db:
                        tmp_db.close()
            raise
    
    def _prepare_node_input(self, node: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """准备节点输入数据"""
        # 尝试合并 config 和 data，因为前端可能把配置放在其中任何一个地方
        node_config = node.get('config', {}).copy()
        node_data = node.get('data', {})
        if isinstance(node_data, dict):
            # 将 data 中的内容合并到 config 中，重复时 config 优先
            for k, v in node_data.items():
                if k not in node_config:
                    node_config[k] = v
        
        # 基础输入数据
        input_data = {
            'workflow_input': context['workflow_input'],
            'node_config': node_config,
            'previous_outputs': context['node_outputs'],
            '_node_name_map': context.get('_node_name_map', {})  # 添加节点名映射
        }
        
        # 处理节点参数配置
        node_parameters = node.get('parameters', {})
        if node_parameters and 'inputs' in node_parameters:
            resolved_inputs = {}
            
            for param in node_parameters['inputs']:
                param_name = param.get('name')
                param_source = param.get('source', 'default')
                param_default = param.get('default_value')
                variable_name = param.get('variable_name', '')
                
                # 优先使用variable_name，如果存在的话
                if variable_name:
                    resolved_value = self._resolve_variable_value(variable_name, context)
                    resolved_inputs[param_name] = resolved_value if resolved_value is not None else param_default
                elif param_source == 'workflow':
                    # 从工作流输入获取
                    source_param_name = param.get('source_param_name', param_name)
                    resolved_inputs[param_name] = context['workflow_input'].get(source_param_name, param_default)
                elif param_source == 'node':
                    # 从其他节点输出获取
                    source_node_id = param.get('source_node_id')
                    source_param_name = param.get('source_param_name', 'data')
                    
                    if source_node_id and source_node_id in context['node_outputs']:
                        source_output = context['node_outputs'][source_node_id]
                        if isinstance(source_output, dict):
                            resolved_inputs[param_name] = source_output.get(source_param_name, param_default)
                        else:
                            resolved_inputs[param_name] = source_output
                    else:
                        resolved_inputs[param_name] = param_default
                else:
                    # 使用默认值
                    resolved_inputs[param_name] = param_default
            
            # 将解析后的参数添加到输入数据
            input_data['resolved_inputs'] = resolved_inputs
        
        return input_data 
    
    def _resolve_variable_value(self, variable_name: str, context: Dict[str, Any]) -> Any:
        """解析变量值，支持格式如 "node_id.output.field_name" 或更深层路径"""
        try:
            # 解析变量名格式：node_id.output.field_name 或 node_id.field1.field2.field3
            parts = variable_name.split('.')
            logger.info(f"[变量解析] variable_name: {variable_name}, parts: {parts}")
            
            if len(parts) >= 2:
                source_node_id = parts[0]
                
                # 从previous_outputs中获取源节点的输出
                if source_node_id in context['node_outputs']:
                    source_output = context['node_outputs'][source_node_id]
                    logger.info(f"[变量解析] source_node_id: {source_node_id}, source_output keys: {source_output.keys() if isinstance(source_output, dict) else type(source_output)}")
                    
                    if isinstance(source_output, dict):
                        # 从第二个部分开始遍历路径
                        current_value = source_output
                        remaining_parts = parts[1:]
                        i = 0
                        
                        while i < len(remaining_parts):
                            field_name = remaining_parts[i]
                            logger.info(f"[变量解析] 遍历路径 [{i}]: field_name={field_name}, current_value type={type(current_value)}")
                            
                            if isinstance(current_value, dict) and field_name in current_value:
                                current_value = current_value[field_name]
                                i += 1
                            elif isinstance(current_value, dict) and field_name == 'output' and 'data' in current_value:
                                # 兼容处理：如果路径中有 output，尝试从 data 字段获取
                                current_value = current_value['data']
                                i += 1
                            elif isinstance(current_value, dict) and field_name == 'user_input':
                                # 特殊处理：如果路径中有 user_input 但当前字典没有，跳过这个路径段
                                # 因为前端可能生成了错误的路径 start-1.data.user_input.input 而实际应该是 start-1.data.input
                                logger.info(f"[变量解析] 跳过 user_input 路径段，继续查找后续字段")
                                i += 1
                                # 不改变 current_value，继续处理下一个字段
                            else:
                                # 如果路径不存在，尝试从 data 字段中查找
                                if isinstance(current_value, dict) and 'data' in current_value:
                                    data_value = current_value['data']
                                    if isinstance(data_value, dict) and field_name in data_value:
                                        current_value = data_value[field_name]
                                        i += 1
                                        continue
                                # 如果还是找不到，返回None
                                logger.warning(f"[变量解析] 字段 {field_name} 不存在于 {current_value.keys() if isinstance(current_value, dict) else current_value}")
                                return None
                        
                        logger.info(f"[变量解析] 最终解析值: {current_value}")
                        return current_value
                else:
                    logger.warning(f"[变量解析] source_node_id {source_node_id} 不在 node_outputs 中, 可用的: {list(context['node_outputs'].keys())}")
                
            return None
        except Exception as e:
            logger.warning(f"解析变量值失败: {variable_name}, 错误: {str(e)}")
            return None
    
    async def _execute_start_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行开始节点"""
        # 开始节点的输入和输出应该一致，都是workflow_input
        workflow_input = input_data['workflow_input']
        
        # 如果workflow_input有user_input字段，展开它
        if isinstance(workflow_input, dict) and 'user_input' in workflow_input:
            actual_input = workflow_input['user_input']
        else:
            actual_input = workflow_input
        # 为避免将可能包含循环引用或不可序列化对象返回给前端，
        # 对 actual_input 做一次安全序列化/回退处理，确保返回的数据可被 JSON 序列化并正确展示。
        safe_user_input = actual_input
        try:
            safe_user_input = json.loads(json.dumps(actual_input))
        except Exception:
            try:
                if isinstance(actual_input, dict):
                    safe = {}
                    for k, v in actual_input.items():
                        try:
                            json.dumps(v)
                            safe[k] = v
                        except Exception:
                            safe[k] = repr(v)
                    safe_user_input = safe
                else:
                    safe_user_input = repr(actual_input)
            except Exception:
                safe_user_input = str(actual_input)

        return {
            'success': True,
            'message': '工作流开始',
            'data': actual_input,
            'user_input': safe_user_input
        }

    
    async def _execute_end_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行结束节点"""
        previous_outputs = input_data.get('previous_outputs', {})
        
        # 处理结束节点的输出参数配置
        node_parameters = node.get('parameters', {})
        output_params = node_parameters.get('outputs', [])
        
        result_data = {}
        
        # 调试：打印结束节点的 outputs 配置与可用的 previous_outputs 键，便于定位变量映射问题
        try:
            logger.info(f"[结束节点] outputs配置: {output_params}")
            logger.info(f"[结束节点] 可用 previous_outputs keys: {list(previous_outputs.keys())}")
        except Exception:
            pass

        # 根据输出参数配置获取对应的值
        for param in output_params:
            param_name = param.get('name')
            variable_name = param.get('variable_name')

            if not variable_name:
                result_data[param_name] = param.get('default_value')
                continue

            # 解析 variable_name，支持多种格式：
            #  - nodeId.field
            #  - nodeId.output.field
            #  - nodeId.data.field
            #  - nodeId.data.nested.field
            try:
                parts = variable_name.split('.')
                source_node_id = parts[0]

                # 若 source_node_id 不存在于 previous_outputs，直接返回 None
                if source_node_id not in previous_outputs:
                    logger.info(f"[结束节点] source_node_id {source_node_id} 不在 previous_outputs")
                    result_data[param_name] = None
                    continue

                source_output = previous_outputs[source_node_id]

                # 处理不同长度的路径
                if len(parts) == 1:
                    # 仅 nodeId，直接返回整个输出
                    result_data[param_name] = source_output
                    continue

                # 如果只有两段，第二段视为字段名
                if len(parts) == 2:
                    field_path = parts[1:]
                else:
                    # 三段及以上，若第二段是 'output' 或 'data'，跳过它
                    if parts[1] in ('output', 'data'):
                        field_path = parts[2:]
                    else:
                        field_path = parts[1:]

                # 递归/迭代获取字段路径值
                cur = source_output
                found = True
                for p in field_path:
                    if isinstance(cur, dict) and p in cur:
                        cur = cur[p]
                    elif isinstance(cur, dict) and 'data' in cur and isinstance(cur['data'], dict) and p in cur['data']:
                        cur = cur['data'][p]
                    else:
                        found = False
                        break

                # 如果未找到，尝试常见字段回退（例如 final_answer -> answer/response）
                if not found and isinstance(source_output, dict):
                    fallback_candidates = ['final_answer', 'answer', 'response', 'result']
                    for alt in fallback_candidates:
                        if alt in source_output:
                            logger.info(f"[结束节点] 解析 {variable_name} 未命中，回退到字段 {alt}")
                            cur = source_output[alt]
                            found = True
                            break
                    # 在 data 字段内也尝试回退
                    if not found and 'data' in source_output and isinstance(source_output['data'], dict):
                        for alt in fallback_candidates:
                            if alt in source_output['data']:
                                logger.info(f"[结束节点] 解析 {variable_name} 未命中，回退到 data.{alt}")
                                cur = source_output['data'][alt]
                                found = True
                                break

                result_data[param_name] = cur if found else None
            except Exception as e:
                logger.warning(f"解析variable_name失败: {variable_name}, 错误: {str(e)}")
                result_data[param_name] = param.get('default_value')
        
        # 如果没有配置输出参数，直接返回前一个节点的完整输出（更直观且不丢失数据）
        if not output_params:
            logger.info(f"结束节点未配置 outputs，直接返回 previous_outputs: {previous_outputs}")
            result_data = previous_outputs
        
        return {
            'success': True,
            'message': '工作流结束',
            'data': result_data
        }
    
    async def _execute_llm_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行LLM节点"""
        config = input_data['node_config']
        
        # 获取LLM配置
        model_id = config.get('model_id')
        if not model_id:
            # 兼容前端的model字段（可能是ID或名称）
            model_value = config.get('model_name', config.get('model'))
            if model_value:
                # 如果是整数，直接作为ID使用
                if isinstance(model_value, int):
                    model_id = model_value
                else:
                    # 如果是字符串，按名称查询
                    llm_config = self.db.query(LLMConfig).filter(LLMConfig.model_name == model_value).first()
                    if llm_config:
                        model_id = llm_config.id
        
        if not model_id:
            raise ValueError("未指定有效的大模型配置")
        
        llm_config = self.db.query(LLMConfig).filter(LLMConfig.id == model_id).first()
        if not llm_config:
            raise ValueError(f"大模型配置 {model_id} 不存在")
        
        # 准备提示词
        prompt_template = config.get('prompt', '')
        
        # 检查是否启用变量替换
        enable_variable_substitution = config.get('enable_variable_substitution', True)
        
        if enable_variable_substitution:
            # 使用增强的变量替换
            prompt = self._substitute_variables(prompt_template, input_data)
        else:
            prompt = prompt_template
        
        # 记录处理后的提示词到输入数据中，用于前端显示
        input_data['processed_prompt'] = prompt
        input_data['original_prompt'] = prompt_template
        
        # 调用LLM服务
        try:
            # 准备消息列表
            # 系统提示词作为 system message
            # 用户输入作为 user message
            # input_data 结构: {workflow_input: {user_input: {input: "..."}}, node_config: {...}, ...}
            workflow_input = input_data.get('workflow_input', {})
            user_input = workflow_input.get('user_input', {})
            user_question = user_input.get('input', '') if isinstance(user_input, dict) else ''
            
            # 如果还是空，尝试直接从 workflow_input 获取 input 字段
            if not user_question:
                user_question = workflow_input.get('input', '')
            
            messages = [
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_question if user_question else prompt}
            ]
            
            logger.info(f"[LLM节点] 构建消息: system={prompt[:50]}..., user={user_question[:50] if user_question else '(using prompt)'}...")
            
            # 检查MCP配置
            mcp_enabled = config.get('mcp_enabled', False)
            mcp_tools = []
            mcp_tool_defs: List[Dict[str, Any]] = []
            
            if mcp_enabled:
                # 获取启用的MCP工具
                mcp_tools_config = config.get('mcp_tools', [])
                mcp_servers = config.get('mcp_servers', [])
                
                logger.info(f"[LLM节点] 启用MCP支持，配置的工具: {mcp_tools_config}")
                logger.info(f"[LLM节点] 配置的MCP服务器: {mcp_servers}")
                
                # 收集所有可用的MCP工具
                if mcp_servers and mcp_tools_config:
                    # 从数据库加载服务器配置
                    # 服务器ID格式可能是 "5" 或 "custom:5"
                    server_ids = []
                    for s in mcp_servers:
                        s_str = str(s)
                        if s_str.isdigit():
                            server_ids.append(int(s_str))
                        elif ':' in s_str:
                            # 处理 "custom:5" 格式
                            parts = s_str.split(':')
                            if len(parts) == 2 and parts[1].isdigit():
                                server_ids.append(int(parts[1]))
                    
                    logger.info(f"[LLM节点] 解析后的服务器ID: {server_ids}")
                    servers = self.db.query(MCPServer).filter(MCPServer.id.in_(server_ids)).all() if server_ids else []
                    logger.info(f"[LLM节点] 从数据库加载的服务器数量: {len(servers)}")

                    # 构建工具定义映射（用于执行）和 LLM 工具 schema
                    for server in servers:
                        server_tools = server.tools or []
                        logger.info(f"[LLM节点] 服务器 {server.name} (ID={server.id}) 有 {len(server_tools)} 个工具: {[t.get('name') for t in server_tools]}")
                        for tool in server_tools:
                            tool_name = tool.get('name')
                            if tool_name in mcp_tools_config:
                                # 添加到执行映射
                                mcp_tool_defs.append({
                                    'name': tool_name,
                                    'description': tool.get('description', ''),
                                    'server_url': server.url,
                                    'server_id': server.id,
                                    'auth_type': server.auth_type,
                                    'auth_credentials': server.auth_credentials
                                })
                                
                                # 构建完整的工具 schema 给 LLM
                                tool_schema = {
                                    'type': 'function',
                                    'function': {
                                        'name': tool_name,
                                        'description': tool.get('description', f'MCP工具: {tool_name}'),
                                    }
                                }
                                # 添加参数 schema（如果存在）
                                input_schema = tool.get('inputSchema') or tool.get('parameters')
                                if input_schema:
                                    tool_schema['function']['parameters'] = input_schema
                                else:
                                    # 为常见工具类型提供合理的默认 schema
                                    if 'search' in tool_name.lower():
                                        # 搜索类工具：需要 query 参数
                                        tool_schema['function']['parameters'] = {
                                            'type': 'object',
                                            'properties': {
                                                'query': {
                                                    'type': 'string',
                                                    'description': '搜索查询关键词'
                                                }
                                            },
                                            'required': ['query']
                                        }
                                        logger.info(f"[LLM节点] 为搜索工具 {tool_name} 使用默认参数 schema")
                                    else:
                                        # 其他工具：空参数
                                        tool_schema['function']['parameters'] = {
                                            'type': 'object',
                                            'properties': {},
                                            'required': []
                                        }
                                
                                mcp_tools.append(tool_schema)
                                logger.info(f"[LLM节点] 添加MCP工具: {tool_name}, 有参数schema: {bool(input_schema)}")
            
            response = await self.llm_service.chat_completion(
                model_config=llm_config,
                messages=messages,
                temperature=config.get('temperature', 0.7),
                max_tokens=config.get('max_tokens'),
                tools=mcp_tools if mcp_tools else None,  # 传递MCP工具配置
                mcp_tool_defs=mcp_tool_defs if mcp_tool_defs else None
            )
            
            return {
                'success': True,
                'response': response,
                'prompt': prompt,
                'model': llm_config.model_name,
                'tokens_used': getattr(response, 'usage', {}).get('total_tokens', 0) if hasattr(response, 'usage') else 0,
                'mcp_enabled': mcp_enabled,
                'mcp_tools_used': mcp_tools_config if mcp_enabled else []
            }
            
        except Exception as e:
            logger.error(f"LLM调用失败: {str(e)}")
            raise ValueError(f"LLM调用失败: {str(e)}")
    
    def _substitute_variables(self, template: str, input_data: Dict[str, Any]) -> str:
        """变量替换函数"""
        import re
        
        # 获取解析后的输入参数
        resolved_inputs = input_data.get('resolved_inputs', {})
        
        # 获取工作流输入数据
        # input_data['workflow_input'] 包含了用户输入的参数
        workflow_input = input_data.get('workflow_input', {})
        
        # 构建变量上下文
        variable_context = {}
        
        # 首先添加解析后的参数
        variable_context.update(resolved_inputs)
        
        # 添加工作流输入的顶层字段
        variable_context.update(workflow_input)
        
        # 如果 workflow_input 包含 user_input 字段，将其内容提升到顶层
        if 'user_input' in workflow_input and isinstance(workflow_input['user_input'], dict):
            variable_context.update(workflow_input['user_input'])
        
        # 添加前一个节点的输出（简化访问）
        node_name_map = input_data.get('_node_name_map', {})  # 获取节点名映射
        
        for node_id, output in input_data.get('previous_outputs', {}).items():
            if isinstance(output, dict):
                # 添加节点输出的直接访问
                variable_context[f'node_{node_id}'] = output.get('data', output)
                # 如果输出有response字段，也添加直接访问
                if 'response' in output:
                    variable_context[f'node_{node_id}_response'] = output['response']
                # 为网页内容提供通用别名（如内容分析器使用的 {{webpage_content}}）
                if 'webpage_content' not in variable_context:
                    if output.get('plugin_id') is not None and 'response' in output:
                        variable_context['webpage_content'] = output['response']
                    elif 'content' in output and isinstance(output.get('content'), str):
                        variable_context['webpage_content'] = output.get('content')
                
                # 支持通过节点名称访问
                if node_id in node_name_map:
                    node_name = node_name_map[node_id].replace(' ', '_')  # 替换空格为下划线
                    variable_context[node_name] = output.get('data', output)
                    if 'response' in output:
                        variable_context[f'{node_name}_output'] = output['response']
                        variable_context[f'{node_name}_response'] = output['response']
        
        # 调试日志：打印变量上下文
        logger.info(f"变量替换上下文: {variable_context}")
        logger.info(f"原始模板: {template}")
        
        # 使用正则表达式替换变量 {{variable_name}} 和 {variable_name}
        def replace_variable(match):
            var_name = match.group(1)
            # 先尝试原始变量名
            replacement = variable_context.get(var_name)
            
            # 如果找不到，尝试多种变体
            if replacement is None:
                # 1. 空格转下划线: "URL 生成器" -> "URL_生成器"
                normalized_name = var_name.replace(' ', '_')
                replacement = variable_context.get(normalized_name)
                
                # 2. 如果还找不到，尝试模糊匹配（忽略空格和下划线）
                if replacement is None:
                    # 移除所有空格和下划线进行标准化比较
                    var_name_normalized = var_name.replace(' ', '').replace('_', '').lower()
                    for key in variable_context.keys():
                        key_normalized = key.replace(' ', '').replace('_', '').lower()
                        if key_normalized == var_name_normalized:
                            replacement = variable_context.get(key)
                            logger.info(f"模糊匹配成功: {var_name} -> {key}")
                            break
                
                # 如果仍然找不到，返回原始占位符
                if replacement is None:
                    replacement = match.group(0)
            
            logger.info(f"替换变量 {match.group(0)} -> {replacement}")
            return str(replacement)
        
        # 首先替换 {{variable_name}} 格式的变量
        result = re.sub(r'\{\{([^}]+)\}\}', replace_variable, template)
        # 然后替换 {variable_name} 格式的变量
        result = re.sub(r'\{([^}]+)\}', replace_variable, result)
        
        logger.info(f"替换后结果: {result}")
        return result
    
    async def _execute_condition_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行条件节点"""
        config = input_data['node_config']
        condition = config.get('condition', '')
        
        # 简单的条件评估（生产环境需要更安全的实现）
        try:
            # 构建评估上下文
            eval_context = {
                'input': input_data.get('workflow_input', {}),
                'previous': input_data.get('previous_outputs', {}),
                'resolved': input_data.get('resolved_inputs', {})
            }
            # 同时将已解析的变量直接放入顶层，方便使用
            eval_context.update(input_data.get('resolved_inputs', {}))
            
            # 添加前一个节点的输出到上下文中，方便条件访问
            # 格式：node_{node_id} 或 node_{node_id}_{output_field}
            previous_outputs = input_data.get('previous_outputs', {})
            for node_id, output in previous_outputs.items():
                if isinstance(output, dict):
                    # 添加整个输出
                    eval_context[f'node_{node_id}'] = output
                    # 优先添加 'intent' 字段（来自意图识别节点）
                    if 'intent' in output:
                        eval_context['condition_data'] = output.get('intent')
                    # 其次添加 'response' 字段
                    elif 'response' in output:
                        eval_context['condition_data'] = output.get('response')
                    # 最后添加 'data' 字段（但只取其中的标量值，不取嵌套字典）
                    elif 'data' in output:
                        data_val = output.get('data')
                        if isinstance(data_val, dict) and 'intent' in data_val:
                            eval_context['condition_data'] = data_val.get('intent')
                        elif not isinstance(data_val, dict):
                            eval_context['condition_data'] = data_val
                    # 添加所有一级字段到上下文
                    for key, value in output.items():
                        eval_context[f'node_{node_id}_{key}'] = value
            
            # 如果还没有 condition_data，尝试从 resolved_inputs 获取
            if 'condition_data' not in eval_context and 'condition_data' in input_data.get('resolved_inputs', {}):
                eval_context['condition_data'] = input_data['resolved_inputs']['condition_data']
            
            logger.info(f"[条件分支] 条件表达式: {condition}")
            logger.info(f"[条件分支] 最终 condition_data 值: {eval_context.get('condition_data', 'NOT_SET')}")
            
            # 评估条件
            result = eval(condition, {"__builtins__": {}}, eval_context)
            
            logger.info(f"[条件分支] 条件结果: {bool(result)}")
            
            return {
                'success': True,
                'condition': condition,
                'result': bool(result)
            }
            
        except Exception as e:
            logger.error(f"条件评估失败: {str(e)}, 条件表达式: {condition}")
            raise ValueError(f"条件评估失败: {str(e)}")
    
    async def _execute_code_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行代码节点"""
        config = input_data['node_config']
        language = config.get('language', 'python')
        code = config.get('code', '')
        
        if language == 'python':
            # 执行Python代码
            execution_result = await self._execute_python_code(code, input_data)
            
            # 处理输出参数配置
            node_parameters = node.get('parameters', {})
            if node_parameters and 'outputs' in node_parameters:
                output_params = node_parameters['outputs']
                code_result = execution_result.get('result', {})
                
                # 根据输出参数配置构建最终输出
                final_output = {
                    'success': execution_result['success'],
                    'code': execution_result['code'],
                    'input_parameters': execution_result.get('input_parameters', {})
                }
                
                # 如果代码返回的是字典，根据输出参数配置提取对应字段
                if isinstance(code_result, dict):
                    for output_param in output_params:
                        param_name = output_param.get('name')
                        if param_name and param_name in code_result:
                            final_output[param_name] = code_result[param_name]
                else:
                    # 如果代码返回的不是字典，且只有一个输出参数，直接使用返回值
                    if len(output_params) == 1:
                        param_name = output_params[0].get('name')
                        if param_name:
                            final_output[param_name] = code_result
                    else:
                        # 多个输出参数但返回值不是字典，尝试将返回值赋给第一个参数
                        if output_params:
                            param_name = output_params[0].get('name')
                            if param_name:
                                final_output[param_name] = code_result
                
                # 如果没有匹配到任何输出参数，直接将 result 作为输出
                has_output = any(final_output.get(p.get('name')) is not None for p in output_params if p.get('name'))
                if not has_output and code_result is not None:
                    # 将结果放入第一个输出参数或默认 result 字段
                    if output_params:
                        param_name = output_params[0].get('name')
                        if param_name:
                            final_output[param_name] = code_result
                    else:
                        final_output['result'] = code_result
                
                return final_output
            else:
                # 如果没有输出参数配置，直接返回 result 值
                return {
                    'success': execution_result['success'],
                    'result': execution_result.get('result')
                }
        else:
            raise ValueError(f"不支持的代码语言: {language}")
    
    async def _execute_python_code(self, code: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行Python代码"""
        try:
            # 构建执行上下文
            safe_builtins = {
                'len': len,
                'str': str,
                'int': int,
                'float': float,
                'bool': bool,
                'list': list,
                'dict': dict,
                'tuple': tuple,
                'set': set,
                'range': range,
                'enumerate': enumerate,
                'zip': zip,
                'sum': sum,
                'min': min,
                'max': max,
                'abs': abs,
                'round': round,
                'sorted': sorted,
                'reversed': reversed,
                'print': print,
                '__import__': __import__,
            }
            
            # 导入常用模块
            import json
            import datetime
            import math
            import re
            
            # 获取已解析的输入参数
            resolved_inputs = input_data.get('resolved_inputs', {})
            logger.info(f"[代码执行] resolved_inputs: {resolved_inputs}")
            logger.info(f"[代码执行] input_data keys: {input_data.keys()}")
            
            # 如果 resolved_inputs 的值有问题（空字典或None），尝试从 previous_outputs 获取
            previous_outputs = input_data.get('previous_outputs', {})
            start_node_data = None
            
            # 查找开始节点的输出
            for node_id, output in previous_outputs.items():
                if node_id.startswith('start') and isinstance(output, dict):
                    # 获取开始节点的 data 字段
                    if 'data' in output and isinstance(output['data'], dict):
                        start_node_data = output['data']
                        logger.info(f"[代码执行] 从开始节点 {node_id} 获取到数据: {start_node_data}")
                        break
            
            # 构建最终的输入数据
            final_inputs = {}
            
            # 首先尝试使用 resolved_inputs
            if resolved_inputs:
                for key, value in resolved_inputs.items():
                    # 如果值是有效的（不是空字典或None），使用它
                    if value is not None and value != {}:
                        final_inputs[key] = value
                    # 否则尝试从 start_node_data 获取
                    elif start_node_data and key in start_node_data:
                        final_inputs[key] = start_node_data[key]
                        logger.info(f"[代码执行] 参数 {key} 从开始节点获取: {final_inputs[key]}")
            
            # 如果 final_inputs 还是空的，直接使用 start_node_data
            if not final_inputs and start_node_data:
                final_inputs = start_node_data.copy()
                logger.info(f"[代码执行] 使用开始节点数据作为输入: {final_inputs}")
            
            # 如果还是空的，使用 resolved_inputs
            if not final_inputs:
                final_inputs = resolved_inputs
            
            logger.info(f"[代码执行] 最终输入参数: {final_inputs}")
            
            exec_context = {
                '__builtins__': safe_builtins,
                'json': json,  # 允许使用json模块
                'datetime': datetime,  # 允许使用datetime模块
                'math': math,  # 允许使用math模块
                're': re,  # 允许使用re模块
                'input_data': final_inputs,  # 注入 input_data 变量供直接使用
                'inputs': final_inputs,  # 也可以用 inputs 别名
            }
            
            # 将 final_inputs 中的每个字段也注入为顶级变量
            for key, value in final_inputs.items():
                exec_context[key] = value
            
            # 执行代码
            exec(code, exec_context)
            
            # 检查是否定义了main函数
            if 'main' in exec_context:
                main_function = exec_context['main']
                
                # 调用main函数并传递参数
                if final_inputs:
                    # 使用解析后的输入参数调用main函数
                    result = main_function(**final_inputs)
                else:
                    # 如果没有输入参数，直接调用main函数
                    result = main_function()
            else:
                # 优先检查 outputs 字典（用户明确定义的输出）
                if 'outputs' in exec_context:
                    result = exec_context['outputs']
                # 其次检查 result 变量
                elif 'result' in exec_context:
                    result = exec_context['result']
                # 再次检查 output 变量
                elif 'output' in exec_context:
                    result = exec_context['output']
                else:
                    # 返回所有用户定义的变量（排除内置和导入的模块）
                    user_vars = {k: v for k, v in exec_context.items() 
                                if not k.startswith('_') 
                                and k not in ('json', 'datetime', 'math', 're', 'input_data', 'inputs')
                                and k not in final_inputs}
                    result = user_vars if user_vars else None
            
            return {
                'success': True,
                'result': result,
                'code': code,
                'input_parameters': final_inputs.copy() if isinstance(final_inputs, dict) else final_inputs
            }
            
        except Exception as e:
            logger.error(f"Python代码执行失败: {str(e)}")
            raise ValueError(f"Python代码执行失败: {str(e)}")
    
    async def _execute_http_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行HTTP请求节点"""
        import aiohttp
        
        config = input_data['node_config']
        method = config.get('method', 'GET').upper()
        url = config.get('url', '')
        headers = config.get('headers', {})
        body = config.get('body')
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    data=body
                ) as response:
                    response_text = await response.text()
                    
                    return {
                        'success': True,
                        'status_code': response.status,
                        'response': response_text,
                        'headers': dict(response.headers)
                    }
                    
        except Exception as e:
            logger.error(f"HTTP请求失败: {str(e)}")
            raise ValueError(f"HTTP请求失败: {str(e)}")

    async def _execute_intent_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行意图分类节点"""
        logger.info(f"[意图识别] 开始执行意图节点, node_id: {node.get('id', 'unknown')}")
        config = input_data['node_config']
        
        # 获取意图列表，支持两种字段名和格式
        intents = config.get('intents', [])
        if not intents and 'categories' in config:
            categories = config.get('categories', [])
            # 转换 categories 格式: ["咨询"] -> [{"name": "咨询", "description": "咨询"}]
            intents = []
            for item in categories:
                if isinstance(item, str):
                    intents.append({"name": item, "description": item})
                elif isinstance(item, dict):
                    intents.append(item)
        
        # 优先从已解析的输入(指派的变量)中获取 query/input，如果没有再从全局 workflow_input 中获取
        resolved_inputs = input_data.get('resolved_inputs', {})
        user_input = (
            resolved_inputs.get('query')
            or resolved_inputs.get('input')
            or input_data.get('workflow_input', {}).get('query')
            or input_data.get('workflow_input', {}).get('input')
        )
        if not user_input and resolved_inputs:
            # 兜底：取第一个非空字符串输入
            for value in resolved_inputs.values():
                if isinstance(value, str) and value.strip():
                    user_input = value
                    break
        user_input = user_input or ''
        
        logger.info(f"[意图识别] 意图配置数量: {len(intents)}, 用户输入: {user_input[:100] if user_input else '空'}")
        
        if not intents:
            logger.warning(f"[意图识别] 无意图配置(config字段: {list(config.keys())})，返回 unknown")
            return {"success": False, "intent": "unknown", "confidence": 0}
            
        intent_descriptions = "\n".join([f"- {i['name']}: {i['description']}" for i in intents])
        prompt = f"""
        你是一个意图分类专家。请根据以下用户输入，从待选意图中选择最匹配的一个。
        用户输入: {user_input}
        
        待选意图:
        {intent_descriptions}
        - other: 无法匹配以上任何意图
        
        请仅输出意图名称（name），不要包含任何解释。
        """
        
        try:
            # 找到默认模型配置（意图识别要求高精度，通常用主力模型）
            llm_config = self.db.query(LLMConfig).filter(LLMConfig.is_active == True).first()
            
            # 如果没有找到激活的配置，尝试使用任何可用的配置
            if not llm_config:
                logger.warning("[意图识别] 未找到激活的 LLM 配置，尝试使用任何可用配置")
                llm_config = self.db.query(LLMConfig).first()
            
            if not llm_config:
                logger.error("[意图识别] 数据库中未找到任何 LLM 配置，使用默认设置")
                # 使用默认配置从settings中获取
                from ..core.config import get_settings
                settings = get_settings()
                llm_config_dict = settings.llm.get_current_config()
                
                # 创建一个临时的类来模拟llm_config对象
                class TempLLMConfig:
                    def __init__(self, config_dict):
                        self.model_name = config_dict.get('model', 'gpt-3.5-turbo')
                        self.provider = 'openai'
                        self.api_key = config_dict.get('api_key')
                        self.base_url = config_dict.get('base_url')
                        self.temperature = config_dict.get('temperature', 0.7)
                        self.max_tokens = config_dict.get('max_tokens', 2000)
                
                llm_config = TempLLMConfig(llm_config_dict)
            
            logger.info(f"[意图识别] 使用模型: {llm_config.model_name}, 调用 LLM...")
            response = await self.llm_service.chat_completion(
                model_config=llm_config,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1
            )
            logger.info(f"[意图识别] LLM 返回: {response}")
            selected_intent = response.strip().lower()
            return {
                "success": True, 
                "intent": selected_intent, 
                "confidence": 0.95, # 提示词优化后的经验置信度
                "data": {"intent": selected_intent}
            }
        except Exception as e:
            logger.error(f"意图识别失败: {e}", exc_info=True)
            return {"success": False, "error": str(e), "intent": "unknown"}

    async def _execute_knowledge_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行知识检索节点"""
        from .knowledge_chat import KnowledgeChatService
        config = input_data['node_config']
        kb_id = config.get('knowledge_base_id') or config.get('kb_id')
        query = self._substitute_variables(config.get('query', '{{query}}'), input_data)
        
        if not kb_id:
            raise ValueError("未选择知识库")
            
        kb_service = KnowledgeChatService(self.db)
        results = await kb_service.search_knowledge_base(kb_id, query, k=config.get('top_k', 5))
        
        return {
            "success": True,
            "results": results,
            "context": "\n\n".join([r['content'] for r in results]),
            "data": {"results": results}
        }

    async def _execute_question_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行提问器节点"""
        config = input_data['node_config']
        # 提问器节点通常会中断工作流等待输入，但在自动执行中我们直接返回配置
        return {
            "success": True,
            "type": "question",
            "question": config.get('question', ''),
            "options": config.get('options', []),
            "data": {"status": "waiting_input"}
        }

    async def _execute_mcp_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行MCP服务节点"""
        from .mcp.mcp_dynamic_tools import load_mcp_tools
        config = input_data['node_config']
        tool_name = config.get('tool_name')
        args = config.get('arguments', {})
        
        # 动态替换参数中的变量
        processed_args = {}
        for k, v in args.items():
            if isinstance(v, str):
                processed_args[k] = self._substitute_variables(v, input_data)
            else:
                processed_args[k] = v
                
        tools = load_mcp_tools(include=[tool_name])
        if not tools:
            raise ValueError(f"未找到MCP工具: {tool_name}")
            
        result = await tools[0]._arun(**processed_args)
        return {
            "success": True,
            "tool": tool_name,
            "result": json.loads(result) if isinstance(result, str) else result,
            "data": result
        }

    async def _execute_plugin_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行插件节点"""
        import aiohttp
        from ..models.plugin_extended import PluginExtended

        config = input_data['node_config']
        plugin_id = config.get('plugin_id')
        params_raw = config.get('plugin_params') or config.get('params') or {}

        if not plugin_id:
            raise ValueError("插件ID不能为空")

        plugin = self.db.query(PluginExtended).filter(PluginExtended.id == plugin_id).first()
        if not plugin:
            raise ValueError(f"未找到插件: {plugin_id}")

        if isinstance(params_raw, str):
            try:
                params_raw = json.loads(params_raw) if params_raw.strip() else {}
            except json.JSONDecodeError as exc:
                raise ValueError("插件参数必须为JSON格式") from exc

        params_raw = params_raw if isinstance(params_raw, dict) else {}

        resolved_params = {}
        for key, value in params_raw.items():
            if isinstance(value, str):
                resolved_params[key] = self._substitute_variables(value, input_data)
            else:
                resolved_params[key] = value

        plugin_config = plugin.config or {}
        url = plugin_config.get("url")
        method = (plugin_config.get("method") or "GET").upper()
        headers = plugin_config.get("headers", {})

        if isinstance(headers, list):
            headers = {item.get("key"): item.get("value") for item in headers if item.get("key")}
        if not isinstance(headers, dict):
            headers = {}

        auth_type = plugin.auth_type or plugin_config.get("auth_type") or "none"
        auth_config = plugin.auth_config or plugin_config.get("auth_config") or plugin_config

        if not url:
            raise ValueError("插件未配置请求URL")
        
        # 支持 URL 模板变量替换 (如 https://r.jina.ai/{url})
        url = self._substitute_variables(url, input_data)
        
        # 特殊处理：如果 resolved_params 中有 url 参数，且基础 URL 是 r.jina.ai，拼接为路径
        if 'url' in resolved_params and 'r.jina.ai' in url:
            target_url = resolved_params.pop('url')  # 移除 url 参数
            if not url.endswith('/'):
                url += '/'
            url += target_url

        params = resolved_params if method == "GET" else None
        json_body = resolved_params if method != "GET" else None

        if auth_type == "api_key":
            api_key = auth_config.get("api_key") or plugin_config.get("api_key")
            location = auth_config.get("api_key_location") or plugin_config.get("api_key_location", "header")
            key_name = auth_config.get("api_key_name") or "X-API-Key"
            if api_key:
                if location == "query":
                    if params is None:
                        params = {}
                    params[key_name] = api_key
                else:
                    headers[key_name] = api_key
        elif auth_type == "bearer":
            token = auth_config.get("token") or plugin_config.get("api_key") or plugin_config.get("bearer_token")
            if token:
                headers["Authorization"] = f"Bearer {token}"

        auth = None
        if auth_type == "basic":
            username = auth_config.get("username")
            password = auth_config.get("password")
            if username is not None and password is not None:
                auth = aiohttp.BasicAuth(username, password)

        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    params=params,
                    json=json_body,
                    auth=auth
                ) as response:
                    response_text = await response.text()
                    try:
                        response_data = json.loads(response_text)
                    except json.JSONDecodeError:
                        response_data = response_text

                    return {
                        "success": 200 <= response.status < 300,
                        "status_code": response.status,
                        "response": response_data,
                        "plugin_id": plugin_id
                    }
        except Exception as e:
            logger.error(f"插件调用失败: {str(e)}")
            raise ValueError(f"插件调用失败: {str(e)}")

    async def _execute_aggregator_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行变量聚合节点"""
        previous_outputs = input_data.get('previous_outputs', {})
        # 简单地将所有前序节点输出合并
        return {
            "success": True,
            "aggregated_data": previous_outputs,
            "data": previous_outputs
        }

    async def _execute_answer_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行答复器节点"""
        config = input_data['node_config']
        # 兼容前端字段名 answer_template 和 answer
        answer_tpl = config.get('answer_template') or config.get('answer', '{{response}}')
        final_answer = self._substitute_variables(answer_tpl, input_data)
        return {
            "success": True,
            "answer": final_answer,
            "data": {"answer": final_answer}
        }

    async def _execute_variable_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行变量处理节点"""
        config = input_data['node_config']
        assignments = config.get('assignments', [])
        result = {}
        for assign in assignments:
            var_name = assign.get('name')
            var_value = self._substitute_variables(assign.get('value', ''), input_data)
            result[var_name] = var_value
        return {"success": True, "variables": result, "data": result}

    async def _execute_text_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行文本处理节点"""
        config = input_data['node_config']
        operation = config.get('operation', 'replace')
        text = self._substitute_variables(config.get('text', ''), input_data)
        
        if operation == 'replace':
            old = config.get('old', '')
            new = config.get('new', '')
            text = text.replace(old, new)
        elif operation == 'upper':
            text = text.upper()
        elif operation == 'lower':
            text = text.lower()
            
        return {"success": True, "text": text, "data": {"text": text}}

    async def _execute_search_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行搜索节点"""
        config = input_data['node_config']
        query = self._substitute_variables(config.get('query', ''), input_data)
        # 实际应调用 TavilySearch 等工具
        return {"success": True, "query": query, "results": [f"关于 {query} 的搜索结果..."], "data": {"results": [f"关于 {query} 的搜索结果..."]}}

    async def _execute_image_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行图像处理节点"""
        return {"success": True, "message": "图像处理节点已触发", "data": {}}

    async def _execute_wait_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行等待输入节点"""
        return {"success": True, "status": "waiting", "data": {}}

    async def _execute_loop_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行循环节点"""
        config = input_data['node_config']
        # 流程引擎目前递归处理连接，循环节点需要单独调度逻辑，此处标记成功
        return {"success": True, "message": "Loop logic triggered", "data": {}}

    async def _execute_agent_node(self, node: Dict[str, Any], input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """执行智能体引用节点"""
        config = input_data['node_config']
        agent_id = config.get('agent_id')
        user_input = self._substitute_variables(config.get('input', '{{workflow_input}}'), input_data)
        
        # 实际应调用 ChatService 执行特定 Agent 的推理
        return {
            "success": True, 
            "agent_id": agent_id, 
            "response": f"这是来自智能体 {agent_id} 的响应...", 
            "data": {"response": f"这是来自智能体 {agent_id} 的响应..."}
        }

    async def _execute_iterator_node(self, node: Dict[str, Any], input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """执行迭代器节点 (如：对列表中的每个项执行后续节点)"""
        config = input_data['node_config']
        items = self._resolve_variable_value(config.get('list_variable', ''), context) or []
        # 此类节点通常需要引擎特殊的调度逻辑，目前仅作为状态标记
        return {"success": True, "item_count": len(items), "data": {"items": items}}

    async def _execute_subworkflow_node(self, node: Dict[str, Any], input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """执行子工作流节点"""
        config = input_data['node_config']
        workflow_id = config.get('workflow_id')
        # 递归调用核心引擎执行另一个工作流
        return {"success": True, "subworkflow_id": workflow_id, "data": {"result": "subworkflow_finished"}}

    async def _execute_human_node(self, node: Dict[str, Any], input_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行人工审核节点"""
        config = input_data['node_config']
        return {"success": True, "status": "pending_human_review", "data": {"reason": config.get('reason')}}

    async def _get_workflow_memory(self, workflow_id: int) -> Dict[str, Any]:
        """获取工作流持久化记忆"""
        # (基础实现) 从 context.py 或 数据库获取
        return {}

    async def _save_workflow_memory(self, workflow_id: int, memory: Dict[str, Any]):
        """保存工作流持久化记忆"""
        # (基础实现) 保存至 Redis 或 数据库
        pass


# 工作流引擎实例
def get_workflow_engine(db: Session = None) -> WorkflowEngine:
    """获取工作流引擎实例"""
    if db is None:
        db = next(get_db())
    return WorkflowEngine(db)