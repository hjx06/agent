"""Enhanced Agent Orchestration Service - LangGraph-based multi-agent coordination.

Based on langgraph-agents skill:
- Supervisor pattern for hierarchical control
- Swarm pattern for peer collaboration
- State management with proper reducers
- Multi-provider LLM routing
"""

from typing import Dict, Any, List, Optional, Annotated, TypedDict, Literal
from datetime import datetime
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain.chat_models import init_chat_model
from operator import add
import json
import asyncio
import logging

logger = logging.getLogger(__name__)


# ==================== State Definitions ====================

class MultiAgentState(TypedDict):
    """Multi-agent coordination state.
    
    Following LangGraph best practices:
    - messages: add_messages reducer for auto-append
    - agent_outputs: merge for collecting outputs
    - routing_history: track decisions
    """
    messages: Annotated[List[BaseMessage], add_messages]
    agent_outputs: Annotated[Dict[str, Any], lambda a, b: {**a, **b}]
    routing_history: Annotated[List[Dict[str, Any]], add]
    
    # Current state
    next_agent: str
    current_agent: Optional[str]
    user_input: str
    user_id: Optional[int]
    
    # Control
    iteration_count: int
    max_iterations: int
    status: str
    
    # Results
    final_answer: Optional[str]
    error_message: Optional[str]


class AgentDescriptor:
    """Descriptor for an agent in multi-agent system."""
    
    def __init__(
        self,
        agent_id: int,
        name: str,
        description: str,
        capabilities: List[str] = None,
        model_config: Dict[str, Any] = None
    ):
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.capabilities = capabilities or []
        self.model_config = model_config or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "capabilities": self.capabilities
        }


class EnhancedMultiAgentOrchestrator:
    """Enhanced multi-agent orchestrator using LangGraph patterns.
    
    Supports:
    - Supervisor pattern (centralized control)
    - Swarm pattern (distributed handoffs)
    - Hierarchical pattern (multi-level)
    """
    
    def __init__(
        self,
        agents: List[AgentDescriptor],
        pattern: str = "supervisor",
        db_session=None
    ):
        """Initialize orchestrator.
        
        Args:
            agents: List of agent descriptors
            pattern: Coordination pattern ('supervisor', 'swarm', 'hierarchical')
            db_session: Database session
        """
        self.agents = {agent.agent_id: agent for agent in agents}
        self.agent_list = agents
        self.pattern = pattern
        self.db = db_session
        
        self._init_supervisor()
        self._build_graph()
    
    def _init_supervisor(self):
        """Initialize supervisor LLM."""
        from ..core.config import get_settings
        settings = get_settings()
        llm_config = settings.llm.get_current_config()
        
        self.supervisor = init_chat_model(
            model=llm_config.get("model", "gpt-4"),
            model_provider="openai",
            temperature=0.0,  # Deterministic routing
            max_tokens=512,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    def _build_graph(self):
        """Build coordination graph based on pattern."""
        if self.pattern == "supervisor":
            self.graph = self._build_supervisor_graph()
        elif self.pattern == "swarm":
            self.graph = self._build_swarm_graph()
        else:
            self.graph = self._build_supervisor_graph()
    
    def _build_supervisor_graph(self):
        """Build supervisor pattern graph.
        
        Pattern: Supervisor decides which agent handles each step.
        """
        builder = StateGraph(MultiAgentState)
        
        # Add supervisor node
        builder.add_node("supervisor", self._supervisor_node)
        
        # Add agent nodes
        for agent in self.agent_list:
            node_name = f"agent_{agent.agent_id}"
            
            async def agent_node(state: MultiAgentState, a=agent):
                return await self._execute_agent(state, a)
            
            builder.add_node(node_name, agent_node)
        
        # Add routing from supervisor
        def route_to_agent(state: MultiAgentState) -> str:
            next_agent = state.get("next_agent", "end")
            if next_agent == "FINISH":
                return END
            return next_agent
        
        # Edges
        builder.add_edge(START, "supervisor")
        
        # Conditional routing from supervisor
        route_map = {f"agent_{a.agent_id}": f"agent_{a.agent_id}" for a in self.agent_list}
        route_map[END] = END
        
        builder.add_conditional_edges("supervisor", route_to_agent, route_map)
        
        # All agents return to supervisor
        for agent in self.agent_list:
            builder.add_edge(f"agent_{agent.agent_id}", "supervisor")
        
        # Compile with checkpointer
        memory = MemorySaver()
        return builder.compile(checkpointer=memory)
    
    def _build_swarm_graph(self):
        """Build swarm pattern graph.
        
        Pattern: Agents hand off directly to each other.
        """
        builder = StateGraph(MultiAgentState)
        
        # Entry point - determine first agent
        builder.add_node("entry", self._entry_node)
        
        # Add agent nodes
        for agent in self.agent_list:
            node_name = f"agent_{agent.agent_id}"
            
            async def agent_node(state: MultiAgentState, a=agent):
                return await self._execute_agent_with_handoff(state, a)
            
            builder.add_node(node_name, agent_node)
        
        # Entry routes to first agent
        builder.add_edge(START, "entry")
        
        # Entry conditional routing
        def entry_route(state: MultiAgentState) -> str:
            return state.get("next_agent", f"agent_{self.agent_list[0].agent_id}")
        
        route_map = {f"agent_{a.agent_id}": f"agent_{a.agent_id}" for a in self.agent_list}
        builder.add_conditional_edges("entry", entry_route, route_map)
        
        # Agent-to-agent routing
        for agent in self.agent_list:
            def agent_route(state: MultiAgentState) -> str:
                next_agent = state.get("next_agent", "")
                if next_agent == "FINISH" or not next_agent:
                    return END
                return next_agent
            
            route_map = {f"agent_{a.agent_id}": f"agent_{a.agent_id}" for a in self.agent_list}
            route_map[END] = END
            
            builder.add_conditional_edges(f"agent_{agent.agent_id}", agent_route, route_map)
        
        memory = MemorySaver()
        return builder.compile(checkpointer=memory)
    
    async def _supervisor_node(self, state: MultiAgentState) -> Dict[str, Any]:
        """Supervisor node - decides which agent handles next."""
        # Check iteration limit
        if state["iteration_count"] >= state["max_iterations"]:
            return {
                "next_agent": END,
                "status": "max_iterations_reached",
                "final_answer": self._compile_final_answer(state)
            }
        
        # Build agent info
        agents_info = "\n".join([
            f"- agent_{a.agent_id}: {a.name} - {a.description}"
            for a in self.agent_list
        ])
        
        # Get recent messages for context
        recent_messages = state["messages"][-5:] if len(state["messages"]) > 5 else state["messages"]
        messages_text = "\n".join([
            f"[{type(m).__name__}]: {m.content[:200]}..."
            for m in recent_messages
        ])
        
        prompt = f"""你是多智能体系统的协调员。根据对话历史，决定下一步由哪个智能体处理，或是否完成任务。

可用智能体:
{agents_info}

对话历史:
{messages_text}

当前用户问题: {state['user_input']}
已完成轮次: {state['iteration_count']}

返回JSON格式:
{{
    "next_agent": "agent_<id>",  // 或 "FINISH" 表示任务完成
    "reasoning": "选择原因",
    "is_complete": false
}}

如果任务已完成或问题已解答，设置 is_complete=true 和 next_agent="FINISH"。
"""
        
        try:
            response = await self.supervisor.ainvoke([
                SystemMessage(content="You are a multi-agent coordinator."),
                *recent_messages,
                HumanMessage(content=prompt)
            ])
            
            # Parse response
            import re
            json_match = re.search(r'\{[\s\S]*\}', response.content)
            if json_match:
                decision = json.loads(json_match.group())
            else:
                decision = {"next_agent": "FINISH", "is_complete": True}
            
            next_agent = decision.get("next_agent", "FINISH")
            is_complete = decision.get("is_complete", False)
            
            if is_complete or next_agent == "FINISH":
                return {
                    "next_agent": END,
                    "status": "completed",
                    "final_answer": self._compile_final_answer(state),
                    "routing_history": [{
                        "step": state["iteration_count"],
                        "decision": "FINISH",
                        "reasoning": decision.get("reasoning", "")
                    }]
                }
            
            return {
                "next_agent": next_agent,
                "iteration_count": state["iteration_count"] + 1,
                "routing_history": [{
                    "step": state["iteration_count"],
                    "decision": next_agent,
                    "reasoning": decision.get("reasoning", "")
                }]
            }
            
        except Exception as e:
            logger.error(f"Supervisor error: {e}")
            return {
                "next_agent": END,
                "status": "error",
                "error_message": str(e)
            }
    
    async def _entry_node(self, state: MultiAgentState) -> Dict[str, Any]:
        """Entry node for swarm pattern - determine first agent."""
        # Use supervisor logic to pick initial agent
        result = await self._supervisor_node(state)
        return result
    
    async def _execute_agent(
        self, 
        state: MultiAgentState, 
        agent: AgentDescriptor
    ) -> Dict[str, Any]:
        """Execute a single agent."""
        try:
            from .agent_manager import AgentManager
            
            agent_manager = AgentManager(self.db)
            
            # Run agent with current messages
            response = await agent_manager.run_agent(
                agent_id=agent.agent_id,
                messages=state["messages"],
                user_id=state.get("user_id")
            )
            
            return {
                "messages": [AIMessage(content=response, name=agent.name)],
                "agent_outputs": {
                    f"agent_{agent.agent_id}": {
                        "response": response,
                        "timestamp": datetime.now().isoformat()
                    }
                },
                "current_agent": agent.name
            }
            
        except Exception as e:
            logger.error(f"Agent {agent.name} error: {e}")
            return {
                "messages": [AIMessage(content=f"[Agent {agent.name} 执行出错: {str(e)}]")],
                "agent_outputs": {
                    f"agent_{agent.agent_id}": {"error": str(e)}
                }
            }
    
    async def _execute_agent_with_handoff(
        self, 
        state: MultiAgentState, 
        agent: AgentDescriptor
    ) -> Dict[str, Any]:
        """Execute agent with handoff decision (swarm pattern)."""
        # Execute agent
        result = await self._execute_agent(state, agent)
        
        # Determine handoff
        response = result.get("agent_outputs", {}).get(f"agent_{agent.agent_id}", {}).get("response", "")
        
        # Use LLM to determine if handoff is needed
        handoff_prompt = f"""基于智能体的回复，判断是否需要交给另一个智能体处理。

当前智能体: {agent.name}
回复: {response[:500]}

其他可用智能体:
{chr(10).join([f"- agent_{a.agent_id}: {a.name}" for a in self.agent_list if a.agent_id != agent.agent_id])}

返回JSON: {{"handoff_to": "agent_<id>" 或 "FINISH", "reason": "原因"}}
"""
        
        try:
            handoff_response = await self.supervisor.ainvoke([
                HumanMessage(content=handoff_prompt)
            ])
            
            import re
            json_match = re.search(r'\{[\s\S]*\}', handoff_response.content)
            if json_match:
                handoff = json.loads(json_match.group())
                result["next_agent"] = handoff.get("handoff_to", "FINISH")
            else:
                result["next_agent"] = "FINISH"
                
        except:
            result["next_agent"] = "FINISH"
        
        return result
    
    def _compile_final_answer(self, state: MultiAgentState) -> str:
        """Compile final answer from agent outputs."""
        outputs = state.get("agent_outputs", {})
        
        if not outputs:
            # Return last AI message
            for msg in reversed(state.get("messages", [])):
                if isinstance(msg, AIMessage):
                    return msg.content
            return "未能生成回答。"
        
        # Combine outputs
        answer_parts = []
        for agent_key, output in outputs.items():
            if isinstance(output, dict) and "response" in output:
                answer_parts.append(output["response"])
            elif isinstance(output, str):
                answer_parts.append(output)
        
        return "\n\n".join(answer_parts) if answer_parts else "未能生成回答。"
    
    async def run(
        self,
        user_input: str,
        user_id: Optional[int] = None,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Run multi-agent orchestration.
        
        Args:
            user_input: User's input message
            user_id: User ID
            config: Runtime configuration
            
        Returns:
            Final state with answer
        """
        run_config = config or {}
        
        initial_state: MultiAgentState = {
            "messages": [HumanMessage(content=user_input)],
            "agent_outputs": {},
            "routing_history": [],
            "next_agent": "",
            "current_agent": None,
            "user_input": user_input,
            "user_id": user_id,
            "iteration_count": 0,
            "max_iterations": run_config.get("max_iterations", 10),
            "status": "running",
            "final_answer": None,
            "error_message": None
        }
        
        try:
            thread_id = f"multi_agent_{user_id}_{datetime.now().timestamp()}"
            final_state = await self.graph.ainvoke(
                initial_state,
                config={"configurable": {"thread_id": thread_id}}
            )
            
            return {
                "success": True,
                "answer": final_state.get("final_answer", ""),
                "status": final_state.get("status", "completed"),
                "routing_history": final_state.get("routing_history", []),
                "agent_outputs": final_state.get("agent_outputs", {}),
                "iterations": final_state.get("iteration_count", 0)
            }
            
        except Exception as e:
            logger.error(f"Multi-agent orchestration failed: {e}")
            return {
                "success": False,
                "answer": "",
                "error": str(e),
                "status": "failed"
            }


# ==================== Service Functions ====================

def get_multi_agent_orchestrator(
    agent_ids: List[int],
    pattern: str = "supervisor",
    db_session=None
) -> EnhancedMultiAgentOrchestrator:
    """Create multi-agent orchestrator from agent IDs.
    
    Args:
        agent_ids: List of agent config IDs
        pattern: Coordination pattern
        db_session: Database session
        
    Returns:
        Configured orchestrator
    """
    from ..models.agent_config import AgentConfig
    
    agents = []
    for agent_id in agent_ids:
        config = db_session.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if config:
            agents.append(AgentDescriptor(
                agent_id=config.id,
                name=config.name,
                description=config.description or "",
                capabilities=config.enabled_tools or [],
                model_config={
                    "model": config.model_name,
                    "temperature": config.temperature
                }
            ))
    
    return EnhancedMultiAgentOrchestrator(
        agents=agents,
        pattern=pattern,
        db_session=db_session
    )


# ==================== Service Wrapper ====================

class EnhancedMultiAgentService:
    """Service wrapper for multi-agent orchestration API.
    
    Provides a simplified interface for API endpoints.
    """
    
    def __init__(self, db_session=None):
        """Initialize service.
        
        Args:
            db_session: Database session
        """
        self.db = db_session
    
    def create_orchestrator(
        self,
        agent_ids: List[int],
        pattern: str = "supervisor"
    ) -> EnhancedMultiAgentOrchestrator:
        """Create orchestrator from agent IDs.
        
        Args:
            agent_ids: List of agent config IDs
            pattern: Coordination pattern
            
        Returns:
            Configured orchestrator
        """
        return get_multi_agent_orchestrator(agent_ids, pattern, self.db)
    
    def get_available_agents(self) -> List[Dict[str, Any]]:
        """Get list of available agents.
        
        Returns:
            List of agent info dicts
        """
        from ..models.agent_config import AgentConfig
        
        agents = self.db.query(AgentConfig).filter(
            AgentConfig.is_active == True
        ).all()
        
        return [
            {
                "id": agent.id,
                "name": agent.name,
                "description": agent.description,
                "capabilities": agent.enabled_tools or []
            }
            for agent in agents
        ]

    # -------------------- Persistence & CRUD --------------------
    async def list_orchestrations(
        self,
        user_id: Optional[int] = None,
        mode: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        from ..models import Orchestration

        query = self.db.query(Orchestration)
        if user_id is not None:
            query = query.filter(Orchestration.owner_id == user_id)
        if mode:
            query = query.filter(Orchestration.mode == mode)
        if status:
            query = query.filter(Orchestration.status == status)

        total = query.count()
        items = query.order_by(Orchestration.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

        return {"total": total, "orchestrations": [o.to_dict() for o in items]}

    async def get_orchestration(self, orchestration_id: int) -> Optional[Dict[str, Any]]:
        from ..models import Orchestration

        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        return orch.to_dict() if orch else None

    async def create_orchestration(
        self,
        name: str,
        description: Optional[str],
        mode: str,
        nodes: List[Dict[str, Any]],
        connections: List[Dict[str, Any]],
        config: Dict[str, Any],
        user_id: int,
    ) -> Dict[str, Any]:
        from ..models import Orchestration
        definition = {"nodes": nodes, "connections": connections}

        orch = Orchestration(
            name=name,
            description=description,
            mode=mode,
            definition=definition,
            config=config,
            owner_id=user_id
        )

        self.db.add(orch)
        self.db.commit()
        self.db.refresh(orch)

        return orch.to_dict()

    async def update_orchestration(self, orchestration_id: int, **update_data) -> Optional[Dict[str, Any]]:
        from ..models import Orchestration

        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        if not orch:
            return None

        for k, v in update_data.items():
            if hasattr(orch, k):
                setattr(orch, k, v)

        orch.set_audit_fields(is_update=True)
        self.db.add(orch)
        self.db.commit()
        self.db.refresh(orch)
        return orch.to_dict()

    async def delete_orchestration(self, orchestration_id: int) -> bool:
        from ..models import Orchestration

        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        if not orch:
            return False
        self.db.delete(orch)
        self.db.commit()
        return True

    async def copy_orchestration(self, orchestration_id: int, new_name: str, user_id: int) -> Optional[Dict[str, Any]]:
        from ..models import Orchestration
        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        if not orch:
            return None

        copy = Orchestration(
            name=new_name,
            description=orch.description,
            mode=orch.mode,
            definition=orch.definition,
            config=orch.config,
            owner_id=user_id
        )
        self.db.add(copy)
        self.db.commit()
        self.db.refresh(copy)
        return copy.to_dict()

    async def create_from_template(self, template_id: str, name: str, user_id: int) -> Optional[Dict[str, Any]]:
        # Minimal template instantiation; templates are lightweight and defined in API layer as preview
        templates = {
            "supervisor_basic": {
                "nodes": [
                    {"id": "supervisor", "name": "监督者", "type": "supervisor", "config": {}},
                    {"id": "worker1", "name": "研究员", "type": "worker", "config": {}},
                    {"id": "worker2", "name": "写作者", "type": "worker", "config": {}},
                ],
                "connections": []
            }
        }

        tpl = templates.get(template_id)
        if not tpl:
            return None

        return await self.create_orchestration(
            name=name,
            description=f"基于模板 {template_id}",
            mode=tpl.get("mode", "supervisor"),
            nodes=tpl["nodes"],
            connections=tpl["connections"],
            config={},
            user_id=user_id
        )

    async def validate_orchestration(self, mode: str, nodes: List[Dict[str, Any]], connections: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
        errors = []
        if not isinstance(nodes, list):
            errors.append("nodes must be a list")
        if not isinstance(connections, list):
            errors.append("connections must be a list")
        if mode not in ("supervisor", "swarm"):
            errors.append("unsupported mode")

        return {"valid": len(errors) == 0, "errors": errors}

    async def export_orchestration(self, orchestration_id: int) -> Optional[Dict[str, Any]]:
        orch = self.db.query(__import__("..models", fromlist=["Orchestration"]).Orchestration).filter(
            __import__("..models", fromlist=["Orchestration"]).Orchestration.id == orchestration_id
        ).first()
        return orch.to_dict() if orch else None

    async def import_orchestration(self, data: Dict[str, Any], user_id: int) -> Dict[str, Any]:
        # Expect data to contain name, nodes, connections, mode, config
        name = data.get("name", data.get("title", "imported_orchestration"))
        nodes = data.get("nodes", data.get("definition", {}).get("nodes", []))
        connections = data.get("connections", data.get("definition", {}).get("connections", []))
        mode = data.get("mode", "supervisor")
        config = data.get("config", {})

        return await self.create_orchestration(
            name=name,
            description=data.get("description"),
            mode=mode,
            nodes=nodes,
            connections=connections,
            config=config,
            user_id=user_id
        )

    async def get_orchestration_stats(self, orchestration_id: int, start_date: Optional[str] = None, end_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        from ..models import OrchestrationExecution
        q = self.db.query(OrchestrationExecution).filter(OrchestrationExecution.orchestration_id == orchestration_id)
        total = q.count()
        completed = q.filter(OrchestrationExecution.status == __import__("..models", fromlist=["OrchestrationExecution"]).OrchestrationExecution.status.type.python_type.COMPLETED).count() if total > 0 else 0
        return {"total_executions": total, "completed": completed}

    # -------------------- Execution --------------------
    async def execute(self, orchestration_id: int, input_data: Any, context: Optional[Dict[str, Any]], user_id: int) -> Dict[str, Any]:
        import time
        from ..models import Orchestration, OrchestrationExecution

        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        if not orch:
            return {"success": False, "error": "orchestration_not_found"}

        exec_id = f"exec_{int(time.time()*1000)}"
        exec_record = OrchestrationExecution(
            orchestration_id=orch.id,
            execution_id=exec_id,
            input_data=input_data,
            status=OrchestrationExecution.status.type.python_type.RUNNING
        )
        self.db.add(exec_record)
        self.db.commit()
        self.db.refresh(exec_record)

        # Determine agent ids: try config.agent_ids -> nodes config -> fallback to all available
        agent_ids = []
        try:
            cfg = orch.config or {}
            if isinstance(cfg, dict) and cfg.get("agent_ids"):
                agent_ids = cfg.get("agent_ids")
            else:
                nodes = orch.definition.get("nodes", []) if orch.definition else []
                for n in nodes:
                    c = n.get("config", {})
                    if isinstance(c, dict) and c.get("agent_id"):
                        agent_ids.append(int(c.get("agent_id")))
        except Exception:
            agent_ids = []

        if not agent_ids:
            # fallback: use all active agents
            from ..models.agent_config import AgentConfig
            agent_ids = [a.id for a in self.db.query(AgentConfig).filter(AgentConfig.is_active == True).all()]

        orchestrator = get_multi_agent_orchestrator(agent_ids=agent_ids, pattern=orch.mode, db_session=self.db)

        try:
            result = await orchestrator.run(user_input=input_data, user_id=user_id, config=orch.config or {})
            # Update execution
            exec_record.output_data = result
            exec_record.status = OrchestrationExecution.status.type.python_type.COMPLETED
            exec_record.finished_at = str(result.get("status", "")) if isinstance(result, dict) else None
            self.db.add(exec_record)
            self.db.commit()

            return {"success": True, "result": result, "execution_id": exec_id}
        except Exception as e:
            exec_record.status = OrchestrationExecution.status.type.python_type.FAILED
            exec_record.error_message = str(e)
            self.db.add(exec_record)
            self.db.commit()
            return {"success": False, "error": str(e), "execution_id": exec_id}

    async def stream_execute(self, orchestration_id: int, input_data: Any, context: Optional[Dict[str, Any]], user_id: int):
        """Async generator that yields events for SSE streaming."""
        import time
        from ..models import Orchestration, OrchestrationExecution

        orch = self.db.query(Orchestration).filter(Orchestration.id == orchestration_id).first()
        if not orch:
            yield {"type": "error", "message": "orchestration_not_found"}
            return

        exec_id = f"exec_{int(time.time()*1000)}"
        exec_record = OrchestrationExecution(
            orchestration_id=orch.id,
            execution_id=exec_id,
            input_data=input_data,
            status=OrchestrationExecution.status.type.python_type.RUNNING,
            started_at=str(time.time())
        )
        self.db.add(exec_record)
        self.db.commit()
        self.db.refresh(exec_record)

        yield {"type": "started", "execution_id": exec_id}

        # Run orchestrator and yield final
        try:
            # reuse execute to avoid duplication
            result = await self.execute(orchestration_id, input_data, context, user_id)
            yield {"type": "result", "data": result}
        except Exception as e:
            yield {"type": "error", "message": str(e)}

    async def list_executions(self, orchestration_id: int, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        from ..models import OrchestrationExecution
        q = self.db.query(OrchestrationExecution).filter(OrchestrationExecution.orchestration_id == orchestration_id)
        total = q.count()
        items = q.order_by(OrchestrationExecution.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return {"total": total, "executions": [e.to_dict() for e in items]}

    async def get_execution_detail(self, execution_id: str) -> Optional[Dict[str, Any]]:
        from ..models import OrchestrationExecution
        e = self.db.query(OrchestrationExecution).filter(OrchestrationExecution.execution_id == execution_id).first()
        return e.to_dict() if e else None

    async def stop_execution(self, execution_id: str) -> bool:
        from ..models import OrchestrationExecution
        e = self.db.query(OrchestrationExecution).filter(OrchestrationExecution.execution_id == execution_id).first()
        if not e:
            return False
        # best-effort cancel
        e.status = OrchestrationExecution.status.type.python_type.CANCELLED
        self.db.add(e)
        self.db.commit()
        return True
