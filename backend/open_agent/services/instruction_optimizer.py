"""Instruction Optimizer Service using LangGraph.

智能指令优化服务：根据用户输入动态生成更完整、精准的执行指令。
基于 LangGraph 的 StateGraph 实现多阶段指令优化流程。
"""

import json
from typing import Dict, Any, List, Optional, Annotated, TypedDict
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("instruction_optimizer")


class OptimizationState(TypedDict):
    """指令优化的状态定义"""
    messages: Annotated[List[BaseMessage], add_messages]
    original_instruction: str
    user_context: str
    analysis_result: Dict[str, Any]
    optimized_instruction: str
    enhancement_suggestions: List[str]
    validation_result: Dict[str, Any]
    iteration_count: int
    max_iterations: int
    final_instruction: str


class InstructionOptimizerService:
    """智能指令优化服务
    
    功能：
    1. 分析原始指令的结构和意图
    2. 识别指令中的模糊点和可改进之处
    3. 结合用户上下文生成增强建议
    4. 迭代优化直到指令足够精准
    5. 验证优化后指令的完整性
    """
    
    def __init__(self, db_session=None):
        self.db = db_session
        self.settings = get_settings()
        self._init_model()
        self._build_optimization_graph()
    
    def _init_model(self):
        """初始化 LLM 模型"""
        llm_config = self.settings.llm.get_current_config()
        self.model = init_chat_model(
            model=llm_config['model'],
            model_provider='openai',
            temperature=0.3,  # 低温度保证稳定输出
            max_tokens=2048,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    def _parse_json_response(self, content: str, default_value: Any) -> Any:
        """解析 LLM 返回的 JSON 响应，处理 Markdown 标记"""
        if not content:
            return default_value
            
        content = content.strip()
        
        # 处理可能的 Markdown 代码块
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content
            
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON: {e}. Raw content: {content[:200]}")
            return default_value

    def _build_optimization_graph(self):
        """构建指令优化的 LangGraph 工作流"""
        
        def analyze_instruction(state: OptimizationState) -> Dict[str, Any]:
            """分析原始指令的结构 and 意图"""
            original = state.get("original_instruction", "")
            context = state.get("user_context", "")
            
            analysis_prompt = f"""你是一个指令分析专家。请分析以下智能体系统指令：

原始指令：
{original}

用户提供的背景信息：
{context}

请以 JSON 格式返回分析结果，包含以下字段：
{{
    "intent": "指令的核心意图",
    "target_audience": "目标用户群体",
    "key_capabilities": ["核心能力列表"],
    "ambiguous_points": ["模糊不清的点"],
    "missing_elements": ["缺失的重要元素"],
    "tone": "语气风格",
    "structure_score": 1-10,
    "completeness_score": 1-10,
    "clarity_score": 1-10
}}

仅返回 JSON，不要包含其他内容。"""
            
            response = self.model.invoke([HumanMessage(content=analysis_prompt)])
            analysis = self._parse_json_response(response.content, {
                "intent": "未能解析",
                "ambiguous_points": [],
                "missing_elements": [],
                "structure_score": 5,
                "completeness_score": 5,
                "clarity_score": 5
            })
            
            return {
                "analysis_result": analysis,
                "messages": [response]
            }
        
        def generate_enhancements(state: OptimizationState) -> Dict[str, Any]:
            """生成指令增强建议"""
            analysis = state.get("analysis_result", {})
            original = state.get("original_instruction", "")
            context = state.get("user_context", "")
            
            enhancement_prompt = f"""基于以下分析结果，生成具体的指令增强建议：

分析结果：
{json.dumps(analysis, ensure_ascii=False, indent=2)}

原始指令：
{original}

用户背景：
{context}

请提供 5-8 条具体可执行的增强建议，每条建议要：
1. 针对分析中发现的问题
2. 提供具体的改进文本或结构建议
3. 说明为什么这样改进

以 JSON 数组格式返回：
[
    {{"suggestion": "建议内容", "reason": "原因", "priority": "high/medium/low"}}
]"""
            
            response = self.model.invoke([HumanMessage(content=enhancement_prompt)])
            suggestions = self._parse_json_response(response.content, [{"suggestion": response.content, "reason": "原始建议", "priority": "medium"}])
            
            return {
                "enhancement_suggestions": suggestions,
                "messages": [response]
            }
        
        def optimize_instruction(state: OptimizationState) -> Dict[str, Any]:
            """根据建议优化指令"""
            original = state.get("original_instruction", "")
            suggestions = state.get("enhancement_suggestions", [])
            context = state.get("user_context", "")
            analysis = state.get("analysis_result", {})
            iteration = state.get("iteration_count", 0)
            
            optimize_prompt = f"""你是一个专业的 AI 指令工程师。请根据以下信息优化系统指令：

原始指令：
{original}

分析结果：
{json.dumps(analysis, ensure_ascii=False, indent=2)}

增强建议：
{json.dumps(suggestions, ensure_ascii=False, indent=2)}

用户背景：
{context}

当前优化迭代：第 {iteration + 1} 次

请生成优化后的完整指令，要求：
1. 保留原始指令的核心意图
2. 融入所有高优先级建议
3. 结构清晰，使用适当的分段和标记
4. 指令要具体可执行，避免模糊表述
5. 考虑边界情况和异常处理
6. 添加必要的约束条件和输出格式要求

直接输出优化后的完整指令，不需要解释。"""
            
            response = self.model.invoke([HumanMessage(content=optimize_prompt)])
            
            return {
                "optimized_instruction": response.content,
                "iteration_count": iteration + 1,
                "messages": [response]
            }
        
        def validate_instruction(state: OptimizationState) -> Dict[str, Any]:
            """验证优化后的指令质量"""
            optimized = state.get("optimized_instruction", "")
            original = state.get("original_instruction", "")
            
            validate_prompt = f"""请评估以下优化后的指令质量：

原始指令：
{original}

优化后指令：
{optimized}

请以 JSON 格式返回评估结果：
{{
    "completeness_score": 1-10,
    "clarity_score": 1-10,
    "actionability_score": 1-10,
    "improvement_percentage": 0-100,
    "remaining_issues": ["剩余问题列表"],
    "is_acceptable": true/false,
    "overall_score": 1-10
}}

仅返回 JSON。"""
            
            response = self.model.invoke([HumanMessage(content=validate_prompt)])
            validation = self._parse_json_response(response.content, {
                "overall_score": 7,
                "is_acceptable": True,
                "remaining_issues": []
            })
            
            return {
                "validation_result": validation,
                "messages": [response]
            }
        
        def finalize_instruction(state: OptimizationState) -> Dict[str, Any]:
            """最终确定指令"""
            optimized = state.get("optimized_instruction", "")
            validation = state.get("validation_result", {})
            
            # 如果验证通过或达到最大迭代次数，使用当前优化版本
            return {
                "final_instruction": optimized
            }
        
        def should_continue_optimizing(state: OptimizationState) -> str:
            """决定是否继续优化"""
            validation = state.get("validation_result", {})
            iteration = state.get("iteration_count", 0)
            max_iter = state.get("max_iterations", 3)
            
            is_acceptable = validation.get("is_acceptable", True)
            overall_score = validation.get("overall_score", 8)
            
            # 如果质量足够好或达到最大迭代次数，结束优化
            if is_acceptable and overall_score >= 8:
                return "finalize"
            if iteration >= max_iter:
                return "finalize"
            
            # 否则继续优化
            return "optimize"
        
        # 构建状态图
        graph = StateGraph(OptimizationState)
        
        # 添加节点
        graph.add_node("analyze", analyze_instruction)
        graph.add_node("enhance", generate_enhancements)
        graph.add_node("optimize", optimize_instruction)
        graph.add_node("validate", validate_instruction)
        graph.add_node("finalize", finalize_instruction)
        
        # 添加边
        graph.add_edge(START, "analyze")
        graph.add_edge("analyze", "enhance")
        graph.add_edge("enhance", "optimize")
        graph.add_edge("optimize", "validate")
        graph.add_conditional_edges(
            "validate",
            should_continue_optimizing,
            {"optimize": "enhance", "finalize": "finalize"}
        )
        graph.add_edge("finalize", END)
        
        # 编译图
        self.optimization_graph = graph.compile()
        logger.info("Instruction optimization graph built successfully")
    
    async def optimize(
        self, 
        original_instruction: str, 
        user_context: str = "",
        max_iterations: int = 3
    ) -> Dict[str, Any]:
        """执行指令优化
        
        Args:
            original_instruction: 原始指令
            user_context: 用户提供的上下文信息
            max_iterations: 最大优化迭代次数
            
        Returns:
            包含优化结果的字典
        """
        try:
            initial_state = {
                "messages": [],
                "original_instruction": original_instruction,
                "user_context": user_context,
                "analysis_result": {},
                "optimized_instruction": "",
                "enhancement_suggestions": [],
                "validation_result": {},
                "iteration_count": 0,
                "max_iterations": max_iterations,
                "final_instruction": ""
            }
            
            result = await self.optimization_graph.ainvoke(initial_state)
            
            return {
                "success": True,
                "original_instruction": original_instruction,
                "optimized_instruction": result.get("final_instruction", ""),
                "analysis": result.get("analysis_result", {}),
                "suggestions": result.get("enhancement_suggestions", []),
                "validation": result.get("validation_result", {}),
                "iterations": result.get("iteration_count", 0)
            }
            
        except Exception as e:
            logger.error(f"Instruction optimization failed: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "original_instruction": original_instruction,
                "optimized_instruction": original_instruction  # 失败时返回原始指令
            }
    
    async def quick_optimize(
        self, 
        instruction: str, 
        context: str = ""
    ) -> str:
        """快速优化指令（单次调用，不迭代）
        
        Args:
            instruction: 原始指令
            context: 上下文信息
            
        Returns:
            优化后的指令文本
        """
        prompt = f"""请优化以下 AI 智能体的系统指令，使其更加完整、精准、可执行：

原始指令：
{instruction}

背景信息：
{context if context else "无"}

要求：
1. 保留原始意图
2. 增强结构清晰度
3. 添加必要的约束和边界条件
4. 明确输出格式要求
5. 考虑异常情况处理

直接输出优化后的完整指令："""
        
        try:
            response = await self.model.ainvoke([HumanMessage(content=prompt)])
            return response.content
        except Exception as e:
            logger.error(f"Quick optimization failed: {e}")
            return instruction
    
    async def analyze_instruction(self, instruction: str) -> Dict[str, Any]:
        """仅分析指令质量，不进行优化
        
        Args:
            instruction: 待分析的指令
            
        Returns:
            分析结果字典
        """
        prompt = f"""分析以下 AI 系统指令的质量：

指令：
{instruction}

请以 JSON 格式返回分析结果：
{{
    "intent": "核心意图",
    "strengths": ["优点列表"],
    "weaknesses": ["不足之处"],
    "clarity_score": 1-10,
    "completeness_score": 1-10,
    "actionability_score": 1-10,
    "overall_score": 1-10,
    "recommendations": ["改进建议"]
}}

仅返回 JSON，不要包含任何其他文本。"""
        
        try:
            response = await self.model.ainvoke([HumanMessage(content=prompt)])
            return self._parse_json_response(response.content, self._get_default_analysis(instruction))
            
        except Exception as e:
            logger.error(f"Instruction analysis failed: {e}")
            return self._get_default_analysis(instruction)
    
    def _get_default_analysis(self, instruction: str) -> Dict[str, Any]:
        """获取默认的分析结果"""
        return {
            "intent": "指令分析中",
            "strengths": [],
            "weaknesses": [],
            "clarity_score": 5,
            "completeness_score": 5,
            "actionability_score": 5,
            "overall_score": 5,
            "recommendations": ["使用完整的系统指令获得更好的分析结果"]
        }


# 全局服务实例
_optimizer_service: Optional[InstructionOptimizerService] = None


def get_instruction_optimizer(db_session: Optional[Session] = None, agent_id: Optional[int] = None) -> InstructionOptimizerService:
    """获取或创建指令优化服务实例"""
    global _optimizer_service
    if _optimizer_service is None:
        _optimizer_service = InstructionOptimizerService(db_session)
    return _optimizer_service
