"""Agent Debug and Preview Service using LangGraph.

应用预览和调试服务：输出详细的调试信息，便于开发者快速定位与优化问题。
支持单步执行、断点调试、状态追踪等功能。
"""

import json
import time
import traceback
from typing import Dict, Any, List, Optional, Annotated, TypedDict, AsyncGenerator
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage, SystemMessage
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..utils.logger import get_logger
from ..models.agent_config import AgentConfig

logger = get_logger("agent_debugger")


class DebugLevel(str, Enum):
    """调试级别"""
    MINIMAL = "minimal"  # 仅基本信息
    NORMAL = "normal"  # 常规调试
    VERBOSE = "verbose"  # 详细调试
    TRACE = "trace"  # 完整追踪


class ExecutionPhase(str, Enum):
    """执行阶段"""
    INIT = "init"
    PREPROCESS = "preprocess"
    MODEL_CALL = "model_call"
    TOOL_EXECUTION = "tool_execution"
    POSTPROCESS = "postprocess"
    RESPONSE = "response"
    ERROR = "error"


class DebugEvent(BaseModel):
    """调试事件"""
    timestamp: datetime = Field(default_factory=datetime.now)
    phase: ExecutionPhase
    node_name: Optional[str] = None
    message: str
    data: Dict[str, Any] = Field(default_factory=dict)
    duration_ms: Optional[float] = None
    level: DebugLevel = DebugLevel.NORMAL


class DebugSession(BaseModel):
    """调试会话"""
    session_id: str
    agent_config_id: int
    started_at: datetime = Field(default_factory=datetime.now)
    events: List[DebugEvent] = Field(default_factory=list)
    state_snapshots: List[Dict[str, Any]] = Field(default_factory=list)
    final_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    total_duration_ms: Optional[float] = None
    token_usage: Dict[str, int] = Field(default_factory=dict)


class DebugState(TypedDict):
    """调试执行状态"""
    messages: Annotated[List[BaseMessage], add_messages]
    debug_events: List[Dict[str, Any]]
    current_phase: str
    step_count: int
    breakpoints: List[str]
    is_paused: bool
    pause_reason: str
    execution_trace: List[Dict[str, Any]]
    token_count: int
    start_time: float


class AgentDebuggerService:
    """Agent 调试服务
    
    功能：
    1. 实时调试输出
    2. 状态快照与追踪
    3. 断点支持
    4. 性能分析
    5. Token 使用统计
    6. 错误诊断
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.active_sessions: Dict[str, DebugSession] = {}
        self._init_model()
    
    def _init_model(self):
        """初始化 LLM"""
        llm_config = self.settings.llm.get_current_config()
        self.model = init_chat_model(
            model=llm_config['model'],
            model_provider='openai',
            temperature=0.7,
            max_tokens=2048,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    def create_session(self, agent_config_id: int) -> DebugSession:
        """创建调试会话"""
        session_id = f"debug_{agent_config_id}_{int(time.time() * 1000)}"
        session = DebugSession(
            session_id=session_id,
            agent_config_id=agent_config_id
        )
        self.active_sessions[session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[DebugSession]:
        """获取调试会话"""
        return self.active_sessions.get(session_id)
    
    def close_session(self, session_id: str) -> Optional[DebugSession]:
        """关闭调试会话"""
        session = self.active_sessions.pop(session_id, None)
        if session:
            session.total_duration_ms = (
                datetime.now() - session.started_at
            ).total_seconds() * 1000
        return session
    
    def add_event(
        self,
        session_id: str,
        phase: ExecutionPhase,
        message: str,
        data: Dict[str, Any] = None,
        node_name: str = None,
        duration_ms: float = None,
        level: DebugLevel = DebugLevel.NORMAL
    ):
        """添加调试事件"""
        session = self.get_session(session_id)
        if not session:
            return
        
        event = DebugEvent(
            phase=phase,
            node_name=node_name,
            message=message,
            data=data or {},
            duration_ms=duration_ms,
            level=level
        )
        session.events.append(event)
    
    def add_state_snapshot(self, session_id: str, state: Dict[str, Any]):
        """添加状态快照"""
        session = self.get_session(session_id)
        if not session:
            return
        
        # 创建可序列化的快照
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "step": len(session.state_snapshots) + 1,
            "state": self._serialize_state(state)
        }
        session.state_snapshots.append(snapshot)
    
    def _serialize_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """将状态序列化为可存储的格式"""
        serialized = {}
        for key, value in state.items():
            if key == "messages":
                serialized[key] = [
                    {
                        "type": msg.__class__.__name__,
                        "content": msg.content[:500] if hasattr(msg, 'content') else str(msg)[:500]
                    }
                    for msg in (value or [])
                ]
            elif isinstance(value, (str, int, float, bool, type(None))):
                serialized[key] = value
            elif isinstance(value, (list, dict)):
                try:
                    serialized[key] = json.loads(json.dumps(value, default=str))
                except:
                    serialized[key] = str(value)[:500]
            else:
                serialized[key] = str(value)[:500]
        return serialized
    
    def build_debug_graph(self, agent_config: AgentConfig):
        """构建带调试功能的执行图"""
        
        def init_node(state: DebugState) -> Dict[str, Any]:
            """初始化节点"""
            return {
                "current_phase": ExecutionPhase.INIT.value,
                "step_count": 0,
                "start_time": time.time(),
                "debug_events": [{
                    "phase": ExecutionPhase.INIT.value,
                    "message": "调试会话初始化",
                    "timestamp": datetime.now().isoformat()
                }],
                "execution_trace": []
            }
        
        def preprocess_node(state: DebugState) -> Dict[str, Any]:
            """预处理节点"""
            start = time.time()
            
            # 记录输入消息
            messages = state.get("messages", [])
            last_msg = messages[-1] if messages else None
            
            event = {
                "phase": ExecutionPhase.PREPROCESS.value,
                "message": f"处理输入消息: {last_msg.content[:100] if last_msg else 'N/A'}...",
                "timestamp": datetime.now().isoformat(),
                "duration_ms": (time.time() - start) * 1000,
                "data": {
                    "message_count": len(messages),
                    "last_message_type": last_msg.__class__.__name__ if last_msg else None
                }
            }
            
            return {
                "current_phase": ExecutionPhase.PREPROCESS.value,
                "debug_events": [event],
                "execution_trace": [{
                    "node": "preprocess",
                    "timestamp": datetime.now().isoformat(),
                    "input_size": len(str(last_msg.content)) if last_msg else 0
                }]
            }
        
        def model_call_node(state: DebugState) -> Dict[str, Any]:
            """模型调用节点"""
            start = time.time()
            messages = state.get("messages", [])
            
            # 检查断点
            breakpoints = state.get("breakpoints", [])
            if "before_model_call" in breakpoints:
                return {
                    "is_paused": True,
                    "pause_reason": "断点: before_model_call",
                    "current_phase": ExecutionPhase.MODEL_CALL.value
                }
            
            try:
                # 添加系统消息（如果有配置）
                all_messages = []
                if agent_config.system_message:
                    all_messages.append(SystemMessage(content=agent_config.system_message))
                all_messages.extend(messages)
                
                # 调用模型
                response = self.model.invoke(all_messages)
                
                duration = (time.time() - start) * 1000
                
                # 估算 token 使用
                input_tokens = sum(len(m.content.split()) for m in all_messages)
                output_tokens = len(response.content.split()) if hasattr(response, 'content') else 0
                
                event = {
                    "phase": ExecutionPhase.MODEL_CALL.value,
                    "message": f"模型调用完成 ({duration:.2f}ms)",
                    "timestamp": datetime.now().isoformat(),
                    "duration_ms": duration,
                    "data": {
                        "model": agent_config.model_name,
                        "input_tokens_est": input_tokens,
                        "output_tokens_est": output_tokens,
                        "response_preview": response.content[:200] if hasattr(response, 'content') else ""
                    }
                }
                
                return {
                    "messages": [response],
                    "current_phase": ExecutionPhase.MODEL_CALL.value,
                    "debug_events": [event],
                    "token_count": input_tokens + output_tokens,
                    "execution_trace": [{
                        "node": "model_call",
                        "timestamp": datetime.now().isoformat(),
                        "duration_ms": duration,
                        "success": True
                    }]
                }
                
            except Exception as e:
                duration = (time.time() - start) * 1000
                error_event = {
                    "phase": ExecutionPhase.ERROR.value,
                    "message": f"模型调用失败: {str(e)}",
                    "timestamp": datetime.now().isoformat(),
                    "duration_ms": duration,
                    "data": {
                        "error_type": type(e).__name__,
                        "error_detail": str(e),
                        "traceback": traceback.format_exc()
                    }
                }
                
                return {
                    "current_phase": ExecutionPhase.ERROR.value,
                    "debug_events": [error_event],
                    "execution_trace": [{
                        "node": "model_call",
                        "timestamp": datetime.now().isoformat(),
                        "duration_ms": duration,
                        "success": False,
                        "error": str(e)
                    }]
                }
        
        def postprocess_node(state: DebugState) -> Dict[str, Any]:
            """后处理节点"""
            start = time.time()
            
            messages = state.get("messages", [])
            last_msg = messages[-1] if messages else None
            
            # 检查断点
            breakpoints = state.get("breakpoints", [])
            if "after_model_call" in breakpoints:
                return {
                    "is_paused": True,
                    "pause_reason": "断点: after_model_call",
                    "current_phase": ExecutionPhase.POSTPROCESS.value
                }
            
            duration = (time.time() - start) * 1000
            
            event = {
                "phase": ExecutionPhase.POSTPROCESS.value,
                "message": "后处理完成",
                "timestamp": datetime.now().isoformat(),
                "duration_ms": duration,
                "data": {
                    "response_length": len(last_msg.content) if last_msg and hasattr(last_msg, 'content') else 0
                }
            }
            
            return {
                "current_phase": ExecutionPhase.POSTPROCESS.value,
                "step_count": state.get("step_count", 0) + 1,
                "debug_events": [event]
            }
        
        def response_node(state: DebugState) -> Dict[str, Any]:
            """响应节点"""
            total_duration = (time.time() - state.get("start_time", time.time())) * 1000
            
            event = {
                "phase": ExecutionPhase.RESPONSE.value,
                "message": f"执行完成，总耗时 {total_duration:.2f}ms",
                "timestamp": datetime.now().isoformat(),
                "data": {
                    "total_steps": state.get("step_count", 0),
                    "total_tokens": state.get("token_count", 0),
                    "total_duration_ms": total_duration
                }
            }
            
            return {
                "current_phase": ExecutionPhase.RESPONSE.value,
                "debug_events": [event]
            }
        
        def should_continue(state: DebugState) -> str:
            """决定是否继续执行"""
            if state.get("is_paused"):
                return END
            if state.get("current_phase") == ExecutionPhase.ERROR.value:
                return END
            return "postprocess"
        
        # 构建图
        graph = StateGraph(DebugState)
        
        graph.add_node("init", init_node)
        graph.add_node("preprocess", preprocess_node)
        graph.add_node("model_call", model_call_node)
        graph.add_node("postprocess", postprocess_node)
        graph.add_node("response", response_node)
        
        graph.add_edge(START, "init")
        graph.add_edge("init", "preprocess")
        graph.add_edge("preprocess", "model_call")
        graph.add_conditional_edges("model_call", should_continue, {
            "postprocess": "postprocess",
            END: END
        })
        graph.add_edge("postprocess", "response")
        graph.add_edge("response", END)
        
        return graph.compile()
    
    async def preview_agent(
        self,
        agent_config_id: int,
        test_message: str,
        debug_level: DebugLevel = DebugLevel.NORMAL,
        breakpoints: List[str] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """预览 Agent 执行（流式输出调试信息）
        
        Args:
            agent_config_id: Agent 配置 ID
            test_message: 测试消息
            debug_level: 调试级别
            breakpoints: 断点列表
            
        Yields:
            调试事件和执行结果
        """
        # 获取 Agent 配置
        agent_config = self.db.query(AgentConfig).filter(
            AgentConfig.id == agent_config_id
        ).first()
        
        if not agent_config:
            yield {
                "type": "error",
                "message": f"Agent 配置 {agent_config_id} 不存在",
                "done": True
            }
            return
        
        # 创建调试会话
        session = self.create_session(agent_config_id)
        
        yield {
            "type": "session_start",
            "session_id": session.session_id,
            "agent_name": agent_config.name,
            "message": "调试会话已创建",
            "done": False
        }
        
        try:
            # 构建调试图
            debug_graph = self.build_debug_graph(agent_config)
            
            # 初始状态
            initial_state = {
                "messages": [HumanMessage(content=test_message)],
                "debug_events": [],
                "current_phase": "",
                "step_count": 0,
                "breakpoints": breakpoints or [],
                "is_paused": False,
                "pause_reason": "",
                "execution_trace": [],
                "token_count": 0,
                "start_time": time.time()
            }
            
            # 流式执行
            async for event in debug_graph.astream(initial_state):
                for node_name, node_output in event.items():
                    # 添加状态快照
                    self.add_state_snapshot(session.session_id, node_output)
                    
                    # 处理调试事件
                    debug_events = node_output.get("debug_events", [])
                    for debug_event in debug_events:
                        # 根据调试级别过滤
                        if debug_level == DebugLevel.MINIMAL and debug_event.get("phase") not in [
                            ExecutionPhase.ERROR.value, ExecutionPhase.RESPONSE.value
                        ]:
                            continue
                        
                        yield {
                            "type": "debug_event",
                            "node": node_name,
                            "event": debug_event,
                            "done": False
                        }
                    
                    # 检查是否暂停
                    if node_output.get("is_paused"):
                        yield {
                            "type": "paused",
                            "reason": node_output.get("pause_reason"),
                            "state": self._serialize_state(node_output),
                            "done": False
                        }
                    
                    # 输出最终响应
                    if node_name == "response":
                        messages = node_output.get("messages", [])
                        response_content = ""
                        if messages:
                            last = messages[-1]
                            if hasattr(last, 'content'):
                                response_content = last.content
                        
                        yield {
                            "type": "response",
                            "content": response_content,
                            "done": False
                        }
            
            # 生成调试报告
            report = self.generate_debug_report(session.session_id)
            
            yield {
                "type": "debug_report",
                "report": report,
                "done": False
            }
            
            yield {
                "type": "complete",
                "session_id": session.session_id,
                "message": "调试执行完成",
                "done": True
            }
            
        except Exception as e:
            logger.error(f"Debug execution failed: {e}", exc_info=True)
            
            self.add_event(
                session.session_id,
                ExecutionPhase.ERROR,
                f"执行异常: {str(e)}",
                data={"traceback": traceback.format_exc()}
            )
            
            yield {
                "type": "error",
                "message": str(e),
                "traceback": traceback.format_exc(),
                "done": True
            }
        
        finally:
            self.close_session(session.session_id)
    
    def generate_debug_report(self, session_id: str) -> Dict[str, Any]:
        """生成调试报告"""
        session = self.get_session(session_id)
        if not session:
            return {"error": "Session not found"}
        
        # 统计信息
        events = session.events
        error_events = [e for e in events if e.phase == ExecutionPhase.ERROR]
        
        total_duration = sum(e.duration_ms or 0 for e in events)
        
        # 按阶段分组耗时
        phase_durations = {}
        for event in events:
            phase = event.phase.value
            if phase not in phase_durations:
                phase_durations[phase] = 0
            phase_durations[phase] += event.duration_ms or 0
        
        return {
            "session_id": session_id,
            "agent_config_id": session.agent_config_id,
            "started_at": session.started_at.isoformat(),
            "total_events": len(events),
            "error_count": len(error_events),
            "total_duration_ms": total_duration,
            "phase_durations": phase_durations,
            "token_usage": session.token_usage,
            "state_snapshots_count": len(session.state_snapshots),
            "errors": [
                {
                    "phase": e.phase.value,
                    "message": e.message,
                    "data": e.data
                }
                for e in error_events
            ],
            "performance_summary": {
                "slowest_phase": max(phase_durations.items(), key=lambda x: x[1])[0] if phase_durations else None,
                "avg_event_duration_ms": total_duration / len(events) if events else 0
            }
        }
    
    async def debug_query(
        self,
        agent_config_id: int,
        query: str,
        debug_level: str = "normal",
        include_state_snapshots: bool = True
    ) -> Dict[str, Any]:
        """调试查询，返回完整追踪信息"""
        events = []
        final_response = ""
        report = {}
        trace = []
        
        # 转换调试级别
        try:
            level = DebugLevel(debug_level)
        except ValueError:
            level = DebugLevel.NORMAL
            
        async for event in self.preview_agent(
            agent_config_id=agent_config_id,
            test_message=query,
            debug_level=level
        ):
            if event["type"] == "debug_event":
                events.append(event["event"])
            elif event["type"] == "response":
                final_response = event["content"]
            elif event["type"] == "debug_report":
                report = event["report"]
            elif event["type"] == "error":
                return {
                    "success": False,
                    "error": event["message"],
                    "traceback": event.get("traceback")
                }
        
        # 如果需要快照，从报告中获取会话 ID
        session_id = report.get("session_id")
        if include_state_snapshots and session_id:
            trace = self.get_execution_trace(session_id)
            
        return {
            "success": True,
            "agent_id": agent_config_id,
            "query": query,
            "response": final_response,
            "events": events,
            "report": report,
            "trace": events  # 将 events 作为 trace 返回，兼容前端展示
        }

    async def diagnose_issue(
        self,
        agent_config_id: int,
        error_message: str,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """诊断问题并提供建议
        
        Args:
            agent_config_id: Agent 配置 ID
            error_message: 错误信息
            context: 上下文信息
            
        Returns:
            诊断结果和建议
        """
        agent_config = self.db.query(AgentConfig).filter(
            AgentConfig.id == agent_config_id
        ).first()
        
        prompt = f"""作为 AI Agent 调试专家，请分析以下问题并提供解决方案：

Agent 配置：
- 名称: {agent_config.name if agent_config else 'N/A'}
- 模型: {agent_config.model_name if agent_config else 'N/A'}
- 系统指令: {agent_config.system_message[:200] if agent_config and agent_config.system_message else 'N/A'}...

错误信息：
{error_message}

上下文信息：
{json.dumps(context or {}, ensure_ascii=False, indent=2)}

请以 JSON 格式返回诊断结果：
{{
    "issue_type": "问题类型",
    "root_cause": "根本原因分析",
    "severity": "high/medium/low",
    "suggestions": ["解决建议列表"],
    "quick_fixes": ["快速修复步骤"],
    "related_settings": ["相关配置项"]
}}"""
        
        try:
            response = await self.model.ainvoke([HumanMessage(content=prompt)])
            result = json.loads(response.content)
            return {
                "success": True,
                "diagnosis": result
            }
        except Exception as e:
            logger.error(f"Diagnosis failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_execution_trace(self, session_id: str) -> List[Dict[str, Any]]:
        """获取执行追踪"""
        session = self.get_session(session_id)
        if not session:
            return []
        
        trace = []
        for snapshot in session.state_snapshots:
            trace.append({
                "step": snapshot["step"],
                "timestamp": snapshot["timestamp"],
                "state_summary": {
                    k: str(v)[:100] + "..." if len(str(v)) > 100 else v
                    for k, v in snapshot.get("state", {}).items()
                }
            })
        
        return trace


def get_agent_debugger(db: Session) -> AgentDebuggerService:
    """获取调试服务实例"""
    return AgentDebuggerService(db)
