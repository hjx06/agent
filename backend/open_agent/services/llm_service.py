"""LLM service for workflow execution."""

import asyncio
import json
from typing import List, Dict, Any, Optional, AsyncGenerator
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage

from ..models.llm_config import LLMConfig
from ..utils.logger import get_logger

logger = get_logger("llm_service")


class LLMService:
    """LLM服务，用于工作流中的大模型调用"""
    
    def __init__(self):
        pass
    
    async def chat_completion(
        self,
        model_config: LLMConfig,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        mcp_tool_defs: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """调用大模型进行对话完成，支持MCP工具"""
        try:
            # 创建LangChain ChatOpenAI实例
            llm = ChatOpenAI(
                model=model_config.model_name,
                api_key=model_config.api_key,
                base_url=model_config.base_url,
                temperature=temperature or model_config.temperature,
                max_tokens=max_tokens or model_config.max_tokens,
                streaming=False
            )
            
            # 转换消息格式
            langchain_messages = []
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                
                if role == "system":
                    langchain_messages.append(SystemMessage(content=content))
                elif role == "user":
                    langchain_messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    langchain_messages.append(AIMessage(content=content))
            
            # 如果提供了工具，绑定工具到LLM
            if tools:
                logger.info(f"使用MCP工具进行调用: {[t.get('function', {}).get('name') for t in tools]}")
                llm = llm.bind(tools=tools)
            
            # 调用LLM
            response = await llm.ainvoke(langchain_messages)

            # 处理工具调用（最多两轮）
            if tools and mcp_tool_defs:
                tool_def_map = {t.get("name"): t for t in mcp_tool_defs}

                for _ in range(2):
                    tool_calls = getattr(response, "tool_calls", None)
                    if not tool_calls:
                        tool_calls = response.additional_kwargs.get("tool_calls") if hasattr(response, "additional_kwargs") else None
                    if not tool_calls:
                        break

                    tool_messages: List[ToolMessage] = []
                    for call in tool_calls:
                        # 兼容 dict / ToolCall
                        call_id = call.get("id") if isinstance(call, dict) else getattr(call, "id", None)
                        name = call.get("name") if isinstance(call, dict) else getattr(call, "name", None)
                        args = call.get("args") if isinstance(call, dict) else getattr(call, "args", None)
                        if args is None and isinstance(call, dict) and call.get("arguments"):
                            try:
                                args = json.loads(call.get("arguments"))
                            except Exception:
                                args = {}

                        tool_def = tool_def_map.get(name)
                        if not tool_def:
                            tool_messages.append(ToolMessage(content=json.dumps({"error": f"tool not configured: {name}"}, ensure_ascii=False), tool_call_id=call_id))
                            continue

                        server_url = tool_def.get("server_url")
                        auth_type = tool_def.get("auth_type")
                        auth_credentials = tool_def.get("auth_credentials")
                        result = await self._execute_mcp_tool(server_url, name, args or {}, auth_type=auth_type, auth_credentials=auth_credentials)
                        tool_messages.append(ToolMessage(content=json.dumps(result, ensure_ascii=False), tool_call_id=call_id))

                    # 将工具结果注入对话
                    langchain_messages.append(response)
                    langchain_messages.extend(tool_messages)
                    response = await llm.ainvoke(langchain_messages)

            # 返回响应内容
            return response.content
            
        except Exception as e:
            logger.error(f"LLM调用失败: {str(e)}")
            raise Exception(f"LLM调用失败: {str(e)}")

    async def _execute_mcp_tool(self, server_url: Optional[str], tool_name: str, arguments: Dict[str, Any], auth_type: Optional[str] = None, auth_credentials: Optional[str] = None) -> Dict[str, Any]:
        """转发调用 MCP 服务器工具"""
        if not server_url:
            return {"success": False, "error": "MCP server_url missing"}

        import requests

        def _post():
            # 构建认证头 - 支持JSON和SSE响应
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"
            }
            
            # 根据认证类型传递凭证给 MCP 服务器
            if auth_type and auth_credentials:
                if auth_type.lower() == "bearer":
                    headers["Authorization"] = f"Bearer {auth_credentials}"
                elif auth_type.lower() == "api_key":
                    # Smithery 需要使用 Authorization: Bearer 格式
                    # 同时也设置 X-API-Key 以兼容其他 MCP 服务
                    headers["Authorization"] = f"Bearer {auth_credentials}"
                    headers["X-API-Key"] = auth_credentials
                elif auth_type.lower() == "basic":
                    headers["Authorization"] = f"Basic {auth_credentials}"
            
            logger.info(f"[LLM-MCP] Calling tool: {tool_name} on {server_url}")
            
            # 准备JSON-RPC payload
            base = server_url.rstrip("/")
            rpc_payload = {
                "jsonrpc": "2.0",
                "id": "1",
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments}
            }
            
            # Try multiple endpoints with detailed logging
            rpc_urls = [base, f"{base}/execute", f"{base}/mcp", f"{base}/sse"]
            resp = None
            
            for rpc_url in rpc_urls:
                logger.info(f"[LLM-MCP] Trying endpoint: {rpc_url}")
                try:
                    resp = requests.post(rpc_url, json=rpc_payload, headers=headers, timeout=30)
                    logger.info(f"[LLM-MCP] Response status: {resp.status_code}")
                    if resp.status_code == 200:
                        logger.info(f"[LLM-MCP] Success at: {rpc_url}")
                        break
                except Exception as e:
                    logger.warning(f"[LLM-MCP] Failed at {rpc_url}: {e}")
                    continue
            
            if not resp or resp.status_code != 200:
                error_msg = f"All endpoints failed for {tool_name}"
                logger.error(f"[LLM-MCP] {error_msg}")
                if resp:
                    resp.raise_for_status()
                return {"success": False, "error": error_msg}
            
            # Parse response - handle both JSON and SSE formats
            content_type = resp.headers.get('Content-Type', '')
            logger.info(f"[LLM-MCP] Response Content-Type: {content_type}")
            
            if content_type.startswith('text/event-stream'):
                # Parse SSE response
                logger.info(f"[LLM-MCP] Parsing SSE response")
                lines = resp.text.strip().split('\n')
                for line in lines:
                    if line.startswith('data: '):
                        try:
                            data = json.loads(line[6:])  # Remove "data: " prefix
                            logger.info(f"[LLM-MCP] Parsed SSE data")
                            # Check for JSON-RPC result
                            if "result" in data:
                                return {"success": True, "result": data.get("result")}
                            if "error" in data:
                                return {"success": False, "error": data.get("error")}
                        except json.JSONDecodeError as e:
                            logger.error(f"[LLM-MCP] JSON decode error in SSE: {e}")
                            continue
                return {"success": False, "error": "No valid data in SSE response"}
            else:
                # Parse JSON response
                try:
                    data = resp.json()
                    logger.info(f"[LLM-MCP] Parsed JSON response")
                    # Normalize JSON-RPC response
                    if isinstance(data, dict) and "result" in data and "success" not in data:
                        return {"success": True, "result": data.get("result")}
                    if isinstance(data, dict) and "error" in data and "success" not in data:
                        return {"success": False, "error": data.get("error")}
                    return data
                except json.JSONDecodeError as e:
                    logger.error(f"[LLM-MCP] JSON decode error: {e}")
                    return {"success": False, "error": f"Invalid JSON response: {e}"}

        try:
            return await asyncio.to_thread(_post)
        except Exception as e:
            logger.error(f"[LLM-MCP] Tool execution failed: {tool_name} - {e}")
            return {"success": False, "error": str(e)}
    
    async def chat_completion_stream(
        self,
        model_config: LLMConfig,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> AsyncGenerator[str, None]:
        """调用大模型进行流式对话完成"""
        try:
            # 创建LangChain ChatOpenAI实例（流式）
            llm = ChatOpenAI(
                model=model_config.model_name,
                api_key=model_config.api_key,
                base_url=model_config.base_url,
                temperature=temperature or model_config.temperature,
                max_tokens=max_tokens or model_config.max_tokens,
                streaming=True
            )
            
            # 转换消息格式
            langchain_messages = []
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                
                if role == "system":
                    langchain_messages.append(SystemMessage(content=content))
                elif role == "user":
                    langchain_messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    langchain_messages.append(AIMessage(content=content))
            
            # 流式调用LLM
            async for chunk in llm.astream(langchain_messages):
                if hasattr(chunk, 'content') and chunk.content:
                    yield chunk.content
            
        except Exception as e:
            logger.error(f"LLM流式调用失败: {str(e)}")
            raise Exception(f"LLM流式调用失败: {str(e)}")
    
    def get_model_info(self, model_config: LLMConfig) -> Dict[str, Any]:
        """获取模型信息"""
        return {
            "id": model_config.id,
            "name": model_config.model_name,
            "provider": model_config.provider,
            "base_url": model_config.base_url,
            "temperature": model_config.temperature,
            "max_tokens": model_config.max_tokens,
            "is_active": model_config.is_active
        }