"""Intent Classification Node - High precision intent recognition."""

from typing import Dict, Any, List
from datetime import datetime

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class IntentClassificationNode(BaseNode):
    """意图分类节点 - 实现高精度的意图识别，支持快速扩展与自学习"""
    
    node_type = "intent"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行意图分类"""
        try:
            # 获取输入文本
            input_var = self.config.get("input_variable", "input")
            input_text = context.get_variable(input_var, "")
            
            if not input_text:
                return NodeResult(
                    success=False,
                    error="No input text provided for intent classification",
                    status=NodeStatus.FAILED
                )
            
            # 获取意图类别
            categories = self.config.get("categories", [])
            if not categories:
                return NodeResult(
                    success=False,
                    error="No intent categories defined",
                    status=NodeStatus.FAILED
                )
            
            # 获取示例（用于few-shot学习）
            examples = self.config.get("examples", [])
            
            # 构建分类提示词
            prompt = self._build_classification_prompt(input_text, categories, examples)
            
            # 调用LLM
            llm_config = self._get_llm_config(context)
            llm = ChatOpenAI(
                model=self.config.get("model", "gpt-3.5-turbo"),
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                temperature=0.1,  # 低温度以获得更确定的分类
            )
            
            start_time = datetime.now()
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            end_time = datetime.now()
            
            # 解析响应
            result = self._parse_classification_result(response.content, categories)
            
            # 保存结果
            output_var = self.config.get("output_variable", "intent")
            confidence_var = self.config.get("confidence_variable", "intent_confidence")
            
            context.add_debug_info({
                "type": "intent_classification",
                "input": input_text[:100],
                "result": result,
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            # 设置下一节点（基于意图路由）
            next_node = None
            routing_rules = self.config.get("routing_rules", {})
            if result["intent"] in routing_rules:
                next_node = routing_rules[result["intent"]]
            
            return NodeResult(
                success=True,
                output={
                    output_var: result["intent"],
                    confidence_var: result["confidence"],
                    f"{output_var}_details": result
                },
                status=NodeStatus.COMPLETED,
                next_node=next_node,
                metadata={"categories": categories}
            )
            
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _build_classification_prompt(self, input_text: str, categories: List[Dict], examples: List[Dict]) -> str:
        """构建分类提示词"""
        # 格式化类别描述
        category_desc = "\n".join([
            f"- {cat['name']}: {cat.get('description', '')}"
            for cat in categories
        ])
        
        # 格式化示例
        example_text = ""
        if examples:
            example_text = "\n\n示例:\n"
            for ex in examples[:5]:  # 最多5个示例
                example_text += f"输入: {ex['input']}\n意图: {ex['intent']}\n\n"
        
        prompt = f"""请分析以下用户输入的意图，并将其分类到最合适的类别。

可用意图类别:
{category_desc}
{example_text}
用户输入: {input_text}

请按以下JSON格式返回结果:
{{
    "intent": "意图名称",
    "confidence": 0.0到1.0之间的置信度,
    "reasoning": "分类理由"
}}

仅返回JSON，不要包含其他内容。"""
        
        return prompt
    
    def _parse_classification_result(self, response: str, categories: List[Dict]) -> Dict[str, Any]:
        """解析分类结果"""
        import json
        
        try:
            # 尝试解析JSON
            result = json.loads(response.strip())
            
            # 验证意图是否在类别列表中
            category_names = [c["name"] for c in categories]
            if result.get("intent") not in category_names:
                # 尝试模糊匹配
                intent = result.get("intent", "").lower()
                for name in category_names:
                    if name.lower() in intent or intent in name.lower():
                        result["intent"] = name
                        break
                else:
                    result["intent"] = categories[0]["name"]  # 默认第一个
                    result["confidence"] = 0.3
            
            return {
                "intent": result.get("intent"),
                "confidence": float(result.get("confidence", 0.5)),
                "reasoning": result.get("reasoning", "")
            }
            
        except json.JSONDecodeError:
            # 如果JSON解析失败，尝试简单匹配
            response_lower = response.lower()
            for cat in categories:
                if cat["name"].lower() in response_lower:
                    return {
                        "intent": cat["name"],
                        "confidence": 0.6,
                        "reasoning": "Extracted from text response"
                    }
            
            return {
                "intent": categories[0]["name"] if categories else "unknown",
                "confidence": 0.3,
                "reasoning": "Failed to parse response"
            }
    
    def _get_llm_config(self, context: NodeContext) -> Dict[str, Any]:
        """获取LLM配置"""
        if context.llm_service:
            return context.llm_service.get_config()
        
        import os
        return {
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        }
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        if not self.config.get("categories"):
            errors.append("意图分类节点需要配置categories")
        return errors


class MultiLabelIntentNode(IntentClassificationNode):
    """多标签意图分类节点 - 支持一个输入匹配多个意图"""
    
    node_type = "multi_intent"
    
    def _build_classification_prompt(self, input_text: str, categories: List[Dict], examples: List[Dict]) -> str:
        """构建多标签分类提示词"""
        category_desc = "\n".join([
            f"- {cat['name']}: {cat.get('description', '')}"
            for cat in categories
        ])
        
        prompt = f"""请分析以下用户输入，识别所有相关的意图。用户输入可能包含多个意图。

可用意图类别:
{category_desc}

用户输入: {input_text}

请按以下JSON格式返回结果:
{{
    "intents": [
        {{"name": "意图1", "confidence": 0.9}},
        {{"name": "意图2", "confidence": 0.7}}
    ],
    "primary_intent": "主要意图名称",
    "reasoning": "分类理由"
}}

仅返回JSON，不要包含其他内容。"""
        
        return prompt
    
    def _parse_classification_result(self, response: str, categories: List[Dict]) -> Dict[str, Any]:
        """解析多标签分类结果"""
        import json
        
        try:
            result = json.loads(response.strip())
            
            return {
                "intent": result.get("primary_intent"),
                "intents": result.get("intents", []),
                "confidence": max([i.get("confidence", 0) for i in result.get("intents", [])], default=0.5),
                "reasoning": result.get("reasoning", "")
            }
            
        except json.JSONDecodeError:
            return super()._parse_classification_result(response, categories)
