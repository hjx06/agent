"""Multi-Agent Orchestrator using LangGraph - Production-grade agent coordination.

遵循 LangGraph skill 的最佳实践：
- 清晰的 supervisor 路由模式
- 状态管理和 Reducer
- 条件分支决策
- 防止无限循环
"""

from typing import Dict, Any, List, Optional, Annotated, TypedDict, Literal
from datetime import datetime
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain.chat_models import init_chat_model
from operator import add
import json

from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("multi_agent_orchestrator")


# ==================== 状态定义 ====================

class MultiAgentState(TypedDict):
    """多智能体协调状态
    
    遵循 LangGraph 最佳实践：
    - messages: add_messages reducer 自动追加
    - agent_outputs: 合并多个 Agent 的输出
    - routing_history: 记录路由决策
    """
    # 对话消息历史
    messages: Annotated[List[BaseMessage], add_messages]
    
    # Agent 执行输出 - 合并模式
    agent_outputs: Annotated[Dict[str, Any], lambda a, b: {**a, **b}]
    
    # 路由和协调信息
    next_agent: str
    routing_history: Annotated[List[Dict[str, Any]], add]
    
    # 元数据
    user_input: str
    user_id: Optional[int]
    iteration_count: int
    max_iterations: int
    status: str
    
    # 最终结果
    final_answer: Optional[str]


class Agent:
    """智能体包装类 - 用于多智能体系统"""
    
    def __init__(self, agent_id: int, name: str, description: str, service: Any):
        """
        参数：
            agent_id: Agent 唯一 ID
            name: Agent 名称
            description: Agent 功能描述
            service: Agent 实现服务（如 LangGraphAgentService）
        """
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.service = service
    
    async def run(self, messages: List[BaseMessage], context: Dict[str, Any] = None) -> str:
        """运行 Agent"""
        try:
            response = await self.service.run_chat(messages=messages)
            return response
        except Exception as e:
            logger.error(f"Error running agent {self.name}: {e}")
            return f"[Agent {self.name} 执行失败: {str(e)}]"


class MultiAgentOrchestrator:
    """多智能体编制器 - 基于 LangGraph 的生产级协调系统"""
    
    def __init__(self, agents: List[Agent], model_name: str = "gpt-4"):
        """
        参数：
            agents: 智能体列表
            model_name: 用于 Supervisor 的 LLM 模型
        """
        self.agents = {agent.agent_id: agent for agent in agents}
        self.agent_list = agents
        self.model_name = model_name
        self.settings = get_settings()
        self._init_supervisor()
        self._build_graph()
    
    def _init_supervisor(self):
        """初始化 Supervisor LLM"""
        llm_config = self.settings.llm.get_current_config()
        self.supervisor = init_chat_model(
            model=self.model_name,
            model_provider="openai",
            temperature=0.0,  # 确定性路由
            max_tokens=256,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    def _build_graph(self):
        """构建多智能体协调图 - 基于 LangGraph Supervisor 模式"""
        
        # ==================== 定义节点 ====================
        
        def supervisor_node(state: MultiAgentState) -> Dict[str, Any]:
            """Supervisor - 决定下一步由哪个 Agent 处理
            
            遵循 LangGraph skill 示例：Conditional Branching
            """
            agents_info = "\n".join([
                f"- ID: {agent.agent_id}, Name: '{agent.name}', Description: '{agent.description}'"
                for agent in self.agent_list
            ])
            
            prompt = f"""你是一个多智能体协调员。你需要根据用户的问题选择最合适的智能体来处理。

可用的智能体：
{agents_info}

当前对话历史：
{state['messages'][-5:] if len(state['messages']) > 5 else state['messages']}

请以 JSON 格式返回你的决策：
{{
  "next_agent_id": <智能体ID>,
  "reasoning": "选择这个智能体的原因",
  "is_final_answer": false
}}

如果用户的问题已经解答完毕，设置 "is_final_answer": true，此时 next_agent_id 可以为 0。
"""
            
            response = self.supervisor.invoke([
                SystemMessage(content="You are a supervisor for multi-agent system routing."),
                *state["messages"],
                HumanMessage(content=prompt)
            ])
            
            try:
                # 解析响应
                content = response.content
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                decision = json.loads(content)
                
                # 记录路由决策
                routing_record = {
                    "timestamp": datetime.now().isoformat(),
                    "decision": decision,
                    "messages_count": len(state["messages"])
                }
                
                next_agent_id = decision.get("next_agent_id", 0)
                is_final = decision.get("is_final_answer", False)
                
                return {
                    "next_agent": f"agent_{next_agent_id}" if not is_final else END,
                    "routing_history": [routing_record],
                    "status": "routing"
                }
            except Exception as e:
                logger.error(f"Supervisor decision error: {e}")
                return {
                    "next_agent": END,
                    "routing_history": [{
                        "timestamp": datetime.now().isoformat(),
                        "error": str(e)
                    }],
                    "status": "routing_error"
                }
        
        # ==================== 为每个 Agent 创建节点 ====================
        
        async def create_agent_node(agent_id: int, agent: Agent):
            """创建 Agent 执行节点"""
            async def agent_node(state: MultiAgentState) -> Dict[str, Any]:
                logger.info(f"Executing agent {agent.name} (ID: {agent_id})")
                
                # 防止无限循环
                if state["iteration_count"] >= state["max_iterations"]:
                    return {
                        "next_agent": END,
                        "status": "max_iterations_reached",
                        "final_answer": f"达到最大迭代次数 ({state['max_iterations']})，停止执行。"
                    }
                
                try:
                    # 运行 Agent
                    response = await agent.run(
                        messages=state["messages"],
                        context={
                            "agent_id": agent_id,
                            "iteration": state["iteration_count"]
                        }
                    )
                    
                    # 更新状态
                    return {
                        "messages": [AIMessage(content=response, name=agent.name)],
                        "agent_outputs": {f"agent_{agent_id}_output": response},
                        "next_agent": "supervisor",  # 回到 Supervisor 决策
                        "iteration_count": state["iteration_count"] + 1,
                        "status": "agent_executed"
                    }
                except Exception as e:
                    logger.error(f"Error in agent {agent.name}: {e}")
                    return {
                        "messages": [AIMessage(content=f"[{agent.name} 执行错误: {str(e)}]")],
                        "next_agent": "supervisor",
                        "iteration_count": state["iteration_count"] + 1,
                        "status": "agent_error"
                    }
            
            return agent_node
        
        # ==================== 构建图 ====================
        
        graph = StateGraph(MultiAgentState)
        
        # 添加 Supervisor 节点
        graph.add_node("supervisor", supervisor_node)
        
        # 为每个 Agent 添加节点（异步处理）
        for agent_id, agent in self.agents.items():
            node_name = f"agent_{agent_id}"
            # 这里需要同步包装异步节点
            def make_sync_node(agent_id=agent_id, agent=agent):
                async def async_node(state: MultiAgentState) -> Dict[str, Any]:
                    return await create_agent_node(agent_id, agent)(state)
                
                def sync_wrapper(state: MultiAgentState) -> Dict[str, Any]:
                    import asyncio
                    try:
                        loop = asyncio.get_event_loop()
                    except RuntimeError:
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                    return loop.run_until_complete(async_node(state))
                
                return sync_wrapper
            
            graph.add_node(node_name, make_sync_node())
        
        # ==================== 定义边 ====================
        
        # 入口：START -> supervisor
        graph.add_edge(START, "supervisor")
        
        # 条件路由：supervisor 决定下一步
        def route_supervisor(state: MultiAgentState) -> str:
            """从 supervisor 的输出路由到适当的 Agent"""
            return state.get("next_agent", END)
        
        graph.add_conditional_edges(
            "supervisor",
            route_supervisor,
            {
                f"agent_{agent_id}": f"agent_{agent_id}"
                for agent_id in self.agents.keys()
            } | {END: END}
        )
        
        # 每个 Agent 执行后回到 supervisor
        for agent_id in self.agents.keys():
            graph.add_edge(f"agent_{agent_id}", "supervisor")
        
        # ==================== 编译图 ====================
        
        self.graph = graph.compile()
        logger.info(f"Multi-agent orchestration graph compiled with {len(self.agents)} agents")
    
    async def run(
        self,
        user_input: str,
        user_id: Optional[int] = None,
        max_iterations: int = 10
    ) -> Dict[str, Any]:
        """运行多智能体协调系统
        
        参数：
            user_input: 用户输入
            user_id: 用户 ID
            max_iterations: 最大迭代次数（防止无限循环）
        
        返回：
            最终答案和执行历史
        """
        initial_state: MultiAgentState = {
            "messages": [HumanMessage(content=user_input)],
            "agent_outputs": {},
            "routing_history": [],
            "next_agent": "supervisor",
            "user_input": user_input,
            "user_id": user_id,
            "iteration_count": 0,
            "max_iterations": max_iterations,
            "status": "running",
            "final_answer": None
        }
        
        # 同步运行
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        final_state = self.graph.invoke(initial_state)
        
        return {
            "user_input": user_input,
            "final_answer": final_state.get("final_answer") or final_state["messages"][-1].content if final_state["messages"] else None,
            "agent_outputs": final_state.get("agent_outputs", {}),
            "routing_history": final_state.get("routing_history", []),
            "iteration_count": final_state.get("iteration_count", 0),
            "messages": [msg.content if hasattr(msg, 'content') else str(msg) for msg in final_state.get("messages", [])]
        }
