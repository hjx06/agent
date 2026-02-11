import asyncio
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from ..services.llm_service import LLMService

class EvaluationService:
    def __init__(self, db: Session):
        self.db = db
        self.llm_service = LLMService(db)

    async def run_batch_evaluation(self, agent_id: int, dataset: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """执行批量自动化评测"""
        results = []
        for item in dataset:
            query = item.get("query")
            expected_output = item.get("expected")
            
            # 1. 模拟 Agent 获取响应
            # actual_output = await agent_service.chat(agent_id, query)
            actual_output = f"这是模拟的响应内容，匹配输入: {query}"
            
            # 2. 调用评测模型 (LLM-as-a-judge)
            scores = await self._judge_response(query, actual_output, expected_output)
            results.append({
                "query": query,
                "actual": actual_output,
                "expected": expected_output,
                "scores": scores
            })
        return results

    async def _judge_response(self, query: str, actual: str, expected: str) -> Dict[str, Any]:
        """使用大模型 (LLM-as-a-judge) 对响应进行打分"""
        prompt = f"""
        你是一个专业的 AI 评测专家。请根据以下信息，对 AI 助手的回答进行评分。
        
        用户提问: {query}
        期望回答: {expected}
        助手回答: {actual}
        
        请从以下维度打分 (0.0 - 1.0):
        1. 准确性 (Accuracy): 回答是否事实正确并符合期望。
        2. 相关性 (Relevance): 回答是否直接解决用户问题。
        3. 完整性 (Completeness): 回答是否涵盖了所有关键点。
        
        输出格式必须为 JSON:
        {{"accuracy": 0.x, "relevance": 0.x, "completeness": 0.x, "reason": "打分理由"}}
        """
        
        try:
            response = await self.llm_service.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            # Access the content correctly based on LLMService structure
            import json
            result = json.loads(response.get("content", "{}"))
            return result
        except Exception as e:
            logger.error(f"Evaluation judging failed: {e}")
            return {"accuracy": 0, "relevance": 0, "completeness": 0, "reason": "评测过程出错"}
