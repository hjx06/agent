"""Opening Remarks and Suggested Questions Service using LangGraph.

开场白与推荐问题配置服务：实现自然语言交互的上下文引导。
支持智能化添加内容，增强对话体验与用户黏性。
"""

import json
from typing import Dict, Any, List, Optional, Annotated, TypedDict
from datetime import datetime
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session
from sqlalchemy import Column, Integer, String, Text, JSON, Boolean, ForeignKey

from ..models.knowledge_base import ConversationStarter
from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("conversation_starter")


# ==================== Pydantic 模型 ====================

class SuggestedQuestion(BaseModel):
    """推荐问题模型"""
    text: str
    category: Optional[str] = None
    priority: int = 0
    icon: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OpeningConfig(BaseModel):
    """开场白配置"""
    message: str
    style: str = "friendly"
    variables: Dict[str, str] = Field(default_factory=dict)


class StarterConfig(BaseModel):
    """完整的开场配置"""
    opening: OpeningConfig
    questions: List[SuggestedQuestion] = Field(default_factory=list)
    scene_tags: List[str] = Field(default_factory=list)
    auto_generate: bool = False


# ==================== 状态定义 ====================

class GenerationState(TypedDict):
    """智能生成状态"""
    messages: Annotated[List[BaseMessage], add_messages]
    agent_description: str
    agent_capabilities: List[str]
    target_audience: str
    tone: str
    opening_message: str
    suggested_questions: List[Dict[str, Any]]
    context_analysis: Dict[str, Any]


# ==================== 服务实现 ====================

class ConversationStarterService:
    """开场白与推荐问题服务
    
    功能：
    1. 配置开场白消息
    2. 管理推荐问题列表
    3. 基于 Agent 能力智能生成开场内容
    4. 支持上下文变量替换
    5. 场景化推荐
    """
    
    def __init__(self, db: Session, agent_id: Optional[int] = None):
        self.db = db
        self.agent_id = agent_id
        self.settings = get_settings()
        self._init_model()
        self._build_generation_graph()
    
    def _init_model(self):
        """初始化 LLM"""
        llm_config = self.settings.llm.get_current_config()
        self.model = init_chat_model(
            model=llm_config['model'],
            model_provider='openai',
            temperature=0.7,
            max_tokens=1024,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    # ==================== CRUD 操作 ====================
    
    def create_starter(self, agent_config_id: int, config: StarterConfig) -> ConversationStarter:
        """创建开场配置"""
        starter = ConversationStarter(
            agent_config_id=agent_config_id,
            opening_message=config.opening.message,
            opening_style=config.opening.style,
            suggested_questions=[q.dict() for q in config.questions],
            context_variables=config.opening.variables,
            scene_tags=config.scene_tags,
            auto_generate=config.auto_generate,
            is_active=True
        )
        
        self.db.add(starter)
        self.db.commit()
        self.db.refresh(starter)
        
        return starter
    
    def update_starter(
        self, 
        opening_message: Optional[str] = None,
        suggested_questions: Optional[List[str]] = None,
        scene_tags: Optional[List[str]] = None,
        opening_style: Optional[str] = None
    ) -> Dict[str, Any]:
        """更新开场配置（API 调用）"""
        if not self.agent_id:
            raise ValueError("Agent ID not set")
            
        starter = self.get_starter_by_agent(self.agent_id)
        if not starter:
            starter = ConversationStarter(agent_config_id=self.agent_id)
            self.db.add(starter)
        
        if opening_message is not None:
            starter.opening_message = opening_message
        if suggested_questions is not None:
            # 兼容格式转换
            formatted_questions = []
            for q in suggested_questions:
                if isinstance(q, str):
                    formatted_questions.append({"text": q, "priority": 5})
                else:
                    formatted_questions.append(q)
            starter.suggested_questions = formatted_questions
        if scene_tags is not None:
            starter.scene_tags = scene_tags
        if opening_style is not None:
            starter.opening_style = opening_style
            
        self.db.commit()
        self.db.refresh(starter)
        return starter.to_dict()

    def get_starter(self, starter_id: int) -> Optional[ConversationStarter]:
        """获取开场配置"""
        return self.db.query(ConversationStarter).filter(
            ConversationStarter.id == starter_id
        ).first()
    
    def get_starter_by_agent(self, agent_config_id: int) -> Optional[ConversationStarter]:
        """根据 Agent 配置获取开场配置"""
        return self.db.query(ConversationStarter).filter(
            ConversationStarter.agent_config_id == agent_config_id,
            ConversationStarter.is_active == True
        ).first()
    
    def delete_starter(self, starter_id: int) -> bool:
        """删除开场配置"""
        starter = self.get_starter(starter_id)
        if starter:
            self.db.delete(starter)
            self.db.commit()
            return True
        return False
    
    def get_starter_config(self) -> Dict[str, Any]:
        """获取当前 Agent 的开场配置（API 调用）"""
        if not self.agent_id:
            raise ValueError("Agent ID not set for this service instance")
            
        starter = self.get_starter_by_agent(self.agent_id)
        if not starter:
            return {
                "opening_message": "你好！有什么可以帮助你的吗？",
                "suggested_questions": [],
                "scene_tags": [],
                "auto_generate": False
            }
        return starter.to_dict()
    
    async def generate_starter(self) -> Dict[str, Any]:
        """为当前 Agent 自动生成并更新开场内容"""
        if not self.agent_id:
            raise ValueError("Agent ID not set")
            
        # 获取 Agent 详情
        from ..models.agent_config import AgentConfig
        agent = self.db.query(AgentConfig).filter(AgentConfig.id == self.agent_id).first()
        if not agent:
            raise ValueError(f"Agent {self.agent_id} not found")
            
        capabilities = agent.enabled_tools or []
        
        result = await self.generate_starter_content(
            agent_description=agent.description or agent.name,
            agent_capabilities=capabilities,
            tone="friendly"
        )
        
        if result.get("success"):
            # 更新或创建
            starter = self.get_starter_by_agent(self.agent_id)
            if not starter:
                starter = ConversationStarter(agent_config_id=self.agent_id)
                self.db.add(starter)
            
            starter.opening_message = result.get("opening_message")
            starter.suggested_questions = result.get("suggested_questions")
            starter.auto_generate = True
            
            self.db.commit()
            self.db.refresh(starter)
            return starter.to_dict()
        
        return result
    
    async def generate_starter_from_prompt(
        self, 
        system_prompt: str,
        description: Optional[str] = None,
        capabilities: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """基于系统指令生成开场内容（不需要 agent_id）
        
        用于新建智能体时预览生成效果
        
        Args:
            system_prompt: 系统指令
            description: 智能体描述
            capabilities: 能力列表
            
        Returns:
            生成的开场内容
        """
        agent_description = description or system_prompt[:200]
        
        result = await self.generate_starter_content(
            agent_description=agent_description,
            agent_capabilities=capabilities or [],
            tone="friendly"
        )
        
        return result

    # ==================== 开场白处理 ====================
    
    def get_opening_message(
        self, 
        agent_config_id: int,
        context: Optional[Dict[str, str]] = None
    ) -> str:
        """获取处理后的开场白消息
        
        Args:
            agent_config_id: Agent 配置 ID
            context: 上下文变量（用于替换模板变量）
            
        Returns:
            处理后的开场白消息
        """
        starter = self.get_starter_by_agent(agent_config_id)
        
        if not starter or not starter.opening_message:
            return "你好！有什么可以帮助你的吗？"
        
        message = starter.opening_message
        
        # 合并上下文变量
        variables = starter.context_variables or {}
        if context:
            variables.update(context)
        
        # 替换变量
        for key, value in variables.items():
            message = message.replace(f"{{{key}}}", str(value))
        
        return message
    
    def get_suggested_questions(
        self, 
        agent_config_id: int,
        limit: int = 5,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """获取推荐问题列表
        
        Args:
            agent_config_id: Agent 配置 ID
            limit: 返回数量限制
            category: 筛选分类
            
        Returns:
            推荐问题列表
        """
        starter = self.get_starter_by_agent(agent_config_id)
        
        if not starter or not starter.suggested_questions:
            return []
        
        questions = starter.suggested_questions
        
        # 按分类筛选
        if category:
            questions = [q for q in questions if q.get("category") == category]
        
        # 按优先级排序
        questions = sorted(questions, key=lambda x: x.get("priority", 0), reverse=True)
        
        return questions[:limit]
    
    def add_suggested_question(
        self, 
        agent_config_id: int,
        question: SuggestedQuestion
    ) -> ConversationStarter:
        """添加推荐问题"""
        starter = self.get_starter_by_agent(agent_config_id)
        
        if not starter:
            # 如果不存在，创建新的
            config = StarterConfig(
                opening=OpeningConfig(message="你好！有什么可以帮助你的吗？"),
                questions=[question]
            )
            return self.create_starter(agent_config_id, config)
        
        questions = starter.suggested_questions or []
        questions.append(question.dict())
        starter.suggested_questions = questions
        
        self.db.commit()
        self.db.refresh(starter)
        
        return starter
    
    def remove_suggested_question(
        self, 
        agent_config_id: int,
        question_text: str
    ) -> ConversationStarter:
        """移除推荐问题"""
        starter = self.get_starter_by_agent(agent_config_id)
        
        if not starter:
            raise ValueError("Starter not found")
        
        questions = starter.suggested_questions or []
        questions = [q for q in questions if q.get("text") != question_text]
        starter.suggested_questions = questions
        
        self.db.commit()
        self.db.refresh(starter)
        
        return starter
    
    # ==================== 智能生成 ====================
    
    def _build_generation_graph(self):
        """构建智能生成的 LangGraph 工作流"""
        
        def analyze_agent(state: GenerationState) -> Dict[str, Any]:
            """分析 Agent 特点"""
            description = state.get("agent_description", "")
            capabilities = state.get("agent_capabilities", [])
            audience = state.get("target_audience", "")
            
            prompt = f"""分析以下 AI 助手的特点：

描述：{description}
核心能力：{', '.join(capabilities)}
目标用户：{audience}

请以 JSON 格式返回分析结果：
{{
    "personality_traits": ["性格特点列表"],
    "key_strengths": ["核心优势"],
    "use_cases": ["典型使用场景"],
    "communication_style": "推荐的沟通风格"
}}"""
            
            response = self.model.invoke([HumanMessage(content=prompt)])
            
            try:
                analysis = json.loads(response.content)
            except json.JSONDecodeError:
                analysis = {"personality_traits": [], "key_strengths": [], "use_cases": []}
            
            return {
                "context_analysis": analysis,
                "messages": [response]
            }
        
        def generate_opening(state: GenerationState) -> Dict[str, Any]:
            """生成开场白"""
            analysis = state.get("context_analysis", {})
            tone = state.get("tone", "friendly")
            description = state.get("agent_description", "")
            
            prompt = f"""基于以下分析，生成一段温暖自然的开场白：

AI 助手描述：{description}
性格特点：{analysis.get('personality_traits', [])}
核心优势：{analysis.get('key_strengths', [])}
期望语气：{tone}

要求：
1. 简洁友好，不超过 100 字
2. 体现 AI 助手的特点和能力
3. 让用户感到亲切，愿意开始对话
4. 避免过于正式或生硬

直接输出开场白内容："""
            
            response = self.model.invoke([HumanMessage(content=prompt)])
            
            return {
                "opening_message": response.content,
                "messages": [response]
            }
        
        def generate_questions(state: GenerationState) -> Dict[str, Any]:
            """生成推荐问题"""
            analysis = state.get("context_analysis", {})
            capabilities = state.get("agent_capabilities", [])
            use_cases = analysis.get("use_cases", [])
            
            prompt = f"""基于以下信息，生成 5-8 个用户可能会问的推荐问题：

AI 能力：{', '.join(capabilities)}
典型使用场景：{use_cases}

要求：
1. 问题要自然，像真实用户会问的
2. 覆盖不同的使用场景
3. 从简单到复杂排序
4. 避免过于宽泛或过于具体

以 JSON 数组格式返回：
[
    {{"text": "问题内容", "category": "分类", "priority": 1-10}}
]"""
            
            response = self.model.invoke([HumanMessage(content=prompt)])
            
            try:
                questions = json.loads(response.content)
            except json.JSONDecodeError:
                questions = []
            
            return {
                "suggested_questions": questions,
                "messages": [response]
            }
        
        # 构建图
        graph = StateGraph(GenerationState)
        
        graph.add_node("analyze", analyze_agent)
        graph.add_node("opening", generate_opening)
        graph.add_node("questions", generate_questions)
        
        graph.add_edge(START, "analyze")
        graph.add_edge("analyze", "opening")
        graph.add_edge("opening", "questions")
        graph.add_edge("questions", END)
        
        self.generation_graph = graph.compile()
    
    async def generate_starter_content(
        self,
        agent_description: str,
        agent_capabilities: List[str],
        target_audience: str = "通用用户",
        tone: str = "friendly"
    ) -> Dict[str, Any]:
        """智能生成开场内容
        
        Args:
            agent_description: Agent 描述
            agent_capabilities: Agent 能力列表
            target_audience: 目标用户群体
            tone: 语气风格
            
        Returns:
            生成的开场白和推荐问题
        """
        initial_state = {
            "messages": [],
            "agent_description": agent_description,
            "agent_capabilities": agent_capabilities,
            "target_audience": target_audience,
            "tone": tone,
            "opening_message": "",
            "suggested_questions": [],
            "context_analysis": {}
        }
        
        try:
            result = await self.generation_graph.ainvoke(initial_state)
            
            return {
                "success": True,
                "opening_message": result.get("opening_message", ""),
                "suggested_questions": result.get("suggested_questions", []),
                "analysis": result.get("context_analysis", {})
            }
        except Exception as e:
            logger.error(f"Generation failed: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e)
            }
    
    async def smart_add_questions(
        self,
        agent_config_id: int,
        user_feedback: str
    ) -> List[Dict[str, Any]]:
        """根据用户反馈智能添加推荐问题
        
        Args:
            agent_config_id: Agent 配置 ID
            user_feedback: 用户反馈或需求描述
            
        Returns:
            新增的推荐问题列表
        """
        # 获取现有问题
        starter = self.get_starter_by_agent(agent_config_id)
        existing = starter.suggested_questions if starter else []
        
        prompt = f"""基于用户反馈，生成新的推荐问题：

用户反馈：{user_feedback}

现有问题：
{json.dumps(existing, ensure_ascii=False, indent=2)}

请生成 2-3 个新问题，要求：
1. 与用户反馈相关
2. 不与现有问题重复
3. 自然、实用

以 JSON 数组格式返回：
[{{"text": "问题", "category": "分类", "priority": 5}}]"""
        
        try:
            response = await self.model.ainvoke([HumanMessage(content=prompt)])
            new_questions = json.loads(response.content)
            
            # 添加到配置
            for q in new_questions:
                self.add_suggested_question(
                    agent_config_id,
                    SuggestedQuestion(**q)
                )
            
            return new_questions
        except Exception as e:
            logger.error(f"Smart add questions failed: {e}")
            return []
    
    # ==================== 场景化推荐 ====================
    
    def get_scene_based_content(
        self,
        agent_config_id: int,
        scene: str
    ) -> Dict[str, Any]:
        """根据场景获取定制化内容
        
        Args:
            agent_config_id: Agent 配置 ID
            scene: 场景标签（如 "morning", "first_visit", "returning_user"）
            
        Returns:
            场景化的开场白和推荐问题
        """
        starter = self.get_starter_by_agent(agent_config_id)
        
        if not starter:
            return {
                "opening": "你好！有什么可以帮助你的吗？",
                "questions": []
            }
        
        # 基础内容
        opening = starter.opening_message
        questions = starter.suggested_questions or []
        
        # 根据场景调整
        scene_adjustments = {
            "morning": {"prefix": "早上好！", "filter": lambda q: True},
            "afternoon": {"prefix": "下午好！", "filter": lambda q: True},
            "evening": {"prefix": "晚上好！", "filter": lambda q: True},
            "first_visit": {"prefix": "欢迎！", "filter": lambda q: q.get("priority", 0) >= 5},
            "returning_user": {"prefix": "欢迎回来！", "filter": lambda q: True}
        }
        
        adjustment = scene_adjustments.get(scene, {})
        
        if adjustment.get("prefix"):
            opening = adjustment["prefix"] + opening
        
        if adjustment.get("filter"):
            questions = [q for q in questions if adjustment["filter"](q)]
        
        return {
            "opening": opening,
            "questions": questions[:5]
        }


def get_conversation_starter_service(db: Session, agent_id: Optional[int] = None) -> ConversationStarterService:
    """获取开场白服务实例"""
    return ConversationStarterService(db, agent_id)
