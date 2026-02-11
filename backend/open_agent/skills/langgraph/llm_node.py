"""LLM Node - Large Language Model processing node."""

from typing import Dict, Any, Optional, List
from datetime import datetime

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class LLMNode(BaseNode):
    """大模型节点 - 支持在工作流中配置大模型并实现智能化任务处理"""
    
    node_type = "llm"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行LLM调用"""
        try:
            # 获取配置
            model = self.config.get("model", "gpt-3.5-turbo")
            temperature = self.config.get("temperature", 0.7)
            max_tokens = self.config.get("max_tokens", 2048)
            
            # 构建提示词
            system_prompt = self.config.get("system_prompt", "")
            user_prompt = self.config.get("prompt", "")
            
            # 变量替换
            variables = context.state.get("variables", {})
            formatted_system = self.format_template(system_prompt, variables)
            formatted_user = self.format_template(user_prompt, variables)
            
            # 输入变量支持
            input_var = self.config.get("input_variable")
            if input_var and input_var in variables:
                formatted_user = formatted_user.replace("{input}", str(variables[input_var]))
            
            # 构建消息
            messages = []
            if formatted_system:
                messages.append(SystemMessage(content=formatted_system))
            
            # 添加历史消息（如果启用上下文）
            if self.config.get("include_history", False):
                for msg in context.state.get("messages", [])[-10:]:  # 最多10条历史
                    messages.append(msg)
            
            messages.append(HumanMessage(content=formatted_user))
            
            # 获取LLM配置
            llm_config = self._get_llm_config(context)
            
            # 创建LLM实例
            llm = ChatOpenAI(
                model=model,
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                temperature=temperature,
                max_tokens=max_tokens,
            )
            
            # 调用模型
            start_time = datetime.now()
            response = await llm.ainvoke(messages)
            end_time = datetime.now()
            
            # 提取输出
            output_content = response.content
            
            # 后处理
            if self.config.get("json_output", False):
                import json
                try:
                    output_content = json.loads(output_content)
                except:
                    pass
            
            # 保存到变量
            output_var = self.config.get("output_variable", f"llm_output_{self.node_id}")
            
            # 添加调试信息
            context.add_debug_info({
                "type": "llm_call",
                "model": model,
                "input_tokens": len(formatted_user.split()),
                "output_tokens": len(str(output_content).split()),
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            return NodeResult(
                success=True,
                output={output_var: output_content},
                status=NodeStatus.COMPLETED,
                metadata={
                    "model": model,
                    "tokens_used": response.usage_metadata if hasattr(response, "usage_metadata") else None
                }
            )
            
        except Exception as e:
            context.add_debug_info({
                "type": "error",
                "error": str(e)
            })
            return NodeResult(
                success=False,
                error=str(e),
                status=NodeStatus.FAILED
            )
    
    def _get_llm_config(self, context: NodeContext) -> Dict[str, Any]:
        """获取LLM配置"""
        # 优先使用节点配置
        if self.config.get("api_key") and self.config.get("base_url"):
            return {
                "api_key": self.config["api_key"],
                "base_url": self.config["base_url"]
            }
        
        # 使用服务默认配置
        if context.llm_service:
            return context.llm_service.get_config()
        
        # 回退到环境变量
        import os
        return {
            "api_key": os.getenv("OPENAI_API_KEY", ""),
            "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        }
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        if not self.config.get("prompt"):
            errors.append("LLM节点需要配置prompt")
        return errors


class LLMWithToolsNode(LLMNode):
    """带工具调用能力的LLM节点"""
    
    node_type = "llm_with_tools"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行带工具的LLM调用"""
        try:
            tools = self.config.get("tools", [])
            
            if not tools:
                # 没有工具，退化为普通LLM调用
                return await super().execute(context)
            
            # 构建工具定义
            tool_definitions = self._build_tool_definitions(tools, context)
            
            # 获取LLM配置
            model = self.config.get("model", "gpt-3.5-turbo")
            llm_config = self._get_llm_config(context)
            
            llm = ChatOpenAI(
                model=model,
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                temperature=self.config.get("temperature", 0.7),
            )
            
            # 绑定工具
            if tool_definitions:
                llm = llm.bind_tools(tool_definitions)
            
            # 构建消息
            variables = context.state.get("variables", {})
            prompt = self.format_template(self.config.get("prompt", ""), variables)
            messages = [HumanMessage(content=prompt)]
            
            # 调用
            response = await llm.ainvoke(messages)
            
            # 处理工具调用
            if hasattr(response, "tool_calls") and response.tool_calls:
                tool_results = []
                for tool_call in response.tool_calls:
                    result = await self._execute_tool(tool_call, context)
                    tool_results.append(result)
                
                output_var = self.config.get("output_variable", f"tool_output_{self.node_id}")
                return NodeResult(
                    success=True,
                    output={
                        output_var: tool_results,
                        "tool_calls": [tc.model_dump() for tc in response.tool_calls]
                    }
                )
            
            # 普通文本响应
            output_var = self.config.get("output_variable", f"llm_output_{self.node_id}")
            return NodeResult(
                success=True,
                output={output_var: response.content}
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _build_tool_definitions(self, tools: List[Dict], context: NodeContext) -> List:
        """构建工具定义"""
        from langchain_core.tools import StructuredTool
        
        definitions = []
        for tool in tools:
            # 这里可以从插件系统加载工具
            pass
        return definitions
    
    async def _execute_tool(self, tool_call, context: NodeContext) -> Dict[str, Any]:
        """执行工具调用"""
        tool_name = tool_call.get("name")
        args = tool_call.get("args", {})
        
        # 通过插件系统执行工具
        # 这里需要集成插件服务
        return {"tool": tool_name, "result": "executed", "args": args}
