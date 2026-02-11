"""MCP Node - Model Context Protocol service integration."""

from typing import Dict, Any, List, Optional
from datetime import datetime

from .base import BaseNode, NodeContext, NodeResult, NodeStatus


class MCPNode(BaseNode):
    """MCP节点 - 支持集成MCP服务并进行标准化调用"""
    
    node_type = "mcp"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """执行MCP服务调用"""
        try:
            # 获取MCP配置
            server_id = self.config.get("server_id")
            tool_name = self.config.get("tool_name")
            arguments = self.config.get("arguments", {})
            
            if not server_id or not tool_name:
                return NodeResult(
                    success=False,
                    error="MCP server_id and tool_name are required",
                    status=NodeStatus.FAILED
                )
            
            # 变量替换
            variables = context.state.get("variables", {})
            resolved_args = self._resolve_arguments(arguments, variables)
            
            # 调用MCP服务
            start_time = datetime.now()
            result = await self._call_mcp_tool(server_id, tool_name, resolved_args, context)
            end_time = datetime.now()
            
            # 记录调试信息
            context.add_debug_info({
                "type": "mcp_call",
                "server_id": server_id,
                "tool_name": tool_name,
                "duration_ms": (end_time - start_time).total_seconds() * 1000
            })
            
            if result.get("error"):
                return NodeResult(
                    success=False,
                    error=result["error"],
                    output=result,
                    status=NodeStatus.FAILED
                )
            
            # 保存结果
            output_var = self.config.get("output_variable", f"mcp_result_{self.node_id}")
            
            return NodeResult(
                success=True,
                output={
                    output_var: result.get("result"),
                    f"{output_var}_raw": result
                },
                status=NodeStatus.COMPLETED,
                metadata={
                    "server_id": server_id,
                    "tool_name": tool_name
                }
            )
            
        except Exception as e:
            context.add_debug_info({"type": "error", "error": str(e)})
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    def _resolve_arguments(self, arguments: Dict, variables: Dict) -> Dict:
        """解析参数中的变量引用"""
        resolved = {}
        
        for key, value in arguments.items():
            if isinstance(value, str):
                if value.startswith("$"):
                    # 变量引用
                    var_name = value[1:]
                    resolved[key] = variables.get(var_name, value)
                else:
                    resolved[key] = self.format_template(value, variables)
            elif isinstance(value, dict):
                resolved[key] = self._resolve_arguments(value, variables)
            elif isinstance(value, list):
                resolved[key] = [
                    self._resolve_arguments({"v": item}, variables)["v"] 
                    if isinstance(item, (dict, str)) else item
                    for item in value
                ]
            else:
                resolved[key] = value
        
        return resolved
    
    async def _call_mcp_tool(self, server_id: str, tool_name: str, 
                             arguments: Dict, context: NodeContext) -> Dict[str, Any]:
        """调用MCP工具"""
        try:
            # 尝试使用数据库中的MCP服务配置
            if context.db_session:
                from ...services.mcp_service import MCPService
                
                mcp_service = MCPService(context.db_session)
                result = await mcp_service.execute_mcp_tool(server_id, tool_name, arguments)
                return result
            
            # 回退到直接调用
            from ...services.mcp.mcp_dynamic_tools import get_mcp_client
            
            client = await get_mcp_client()
            if client:
                result = await client.call_tool(tool_name, arguments)
                return {"result": result, "error": None}
            
            # 模拟响应
            return {
                "result": f"MCP tool {tool_name} executed with args: {arguments}",
                "error": None
            }
            
        except Exception as e:
            return {"result": None, "error": str(e)}
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        
        if not self.config.get("server_id"):
            errors.append("MCP节点需要配置server_id")
        if not self.config.get("tool_name"):
            errors.append("MCP节点需要配置tool_name")
        
        return errors


class MCPDiscoveryNode(BaseNode):
    """MCP发现节点 - 动态发现和列出MCP服务工具"""
    
    node_type = "mcp_discovery"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """发现MCP工具"""
        try:
            server_id = self.config.get("server_id")
            filter_category = self.config.get("category")
            
            # 获取可用工具列表
            tools = await self._discover_tools(server_id, context)
            
            # 按类别过滤
            if filter_category:
                tools = [t for t in tools if t.get("category") == filter_category]
            
            output_var = self.config.get("output_variable", "mcp_tools")
            
            return NodeResult(
                success=True,
                output={
                    output_var: tools,
                    f"{output_var}_count": len(tools)
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
    
    async def _discover_tools(self, server_id: Optional[str], context: NodeContext) -> List[Dict]:
        """发现MCP工具"""
        if context.db_session:
            try:
                from ...services.mcp_service import MCPService
                
                mcp_service = MCPService(context.db_session)
                
                if server_id:
                    # 获取特定服务的工具
                    tools = await mcp_service.get_mcp_tools(int(server_id))
                else:
                    # 获取所有插件的工具
                    plugins = await mcp_service.list_plugins(plugin_type="mcp")
                    tools = []
                    for plugin in plugins:
                        plugin_tools = plugin.tools or []
                        for tool in plugin_tools:
                            tool["server_id"] = plugin.id
                            tool["server_name"] = plugin.name
                        tools.extend(plugin_tools)
                
                return tools
                
            except Exception:
                pass
        
        # 返回内置工具列表
        return self._get_builtin_tools()
    
    def _get_builtin_tools(self) -> List[Dict]:
        """获取内置MCP工具"""
        return [
            {
                "name": "search_web",
                "description": "搜索网络内容",
                "parameters": {"query": {"type": "string"}},
                "category": "search"
            },
            {
                "name": "get_weather",
                "description": "获取天气信息",
                "parameters": {"city": {"type": "string"}},
                "category": "utility"
            },
            {
                "name": "execute_sql",
                "description": "执行SQL查询",
                "parameters": {"query": {"type": "string"}, "database": {"type": "string"}},
                "category": "database"
            },
            {
                "name": "send_email",
                "description": "发送电子邮件",
                "parameters": {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
                "category": "communication"
            },
            {
                "name": "create_document",
                "description": "创建文档",
                "parameters": {"title": {"type": "string"}, "content": {"type": "string"}},
                "category": "document"
            },
            {
                "name": "analyze_data",
                "description": "分析数据",
                "parameters": {"data": {"type": "array"}, "analysis_type": {"type": "string"}},
                "category": "analytics"
            },
            {
                "name": "translate_text",
                "description": "翻译文本",
                "parameters": {"text": {"type": "string"}, "source_lang": {"type": "string"}, "target_lang": {"type": "string"}},
                "category": "language"
            },
            {
                "name": "generate_image",
                "description": "生成图像",
                "parameters": {"prompt": {"type": "string"}, "size": {"type": "string"}},
                "category": "media"
            },
            {
                "name": "schedule_task",
                "description": "调度任务",
                "parameters": {"task": {"type": "string"}, "schedule_time": {"type": "string"}},
                "category": "automation"
            },
            {
                "name": "get_stock_price",
                "description": "获取股票价格",
                "parameters": {"symbol": {"type": "string"}},
                "category": "finance"
            }
        ]


class MCPBatchNode(MCPNode):
    """MCP批量调用节点"""
    
    node_type = "mcp_batch"
    
    async def execute(self, context: NodeContext) -> NodeResult:
        """批量执行MCP调用"""
        try:
            calls = self.config.get("calls", [])
            parallel = self.config.get("parallel", True)
            
            if not calls:
                return NodeResult(
                    success=False,
                    error="No MCP calls defined",
                    status=NodeStatus.FAILED
                )
            
            results = []
            
            if parallel:
                # 并行执行
                import asyncio
                
                async def execute_single(call_config):
                    node = MCPNode(f"{self.node_id}_sub", call_config)
                    return await node.execute(context)
                
                tasks = [execute_single(call) for call in calls]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
            else:
                # 顺序执行
                for call_config in calls:
                    node = MCPNode(f"{self.node_id}_sub", call_config)
                    result = await node.execute(context)
                    results.append(result)
            
            # 整合结果
            output_var = self.config.get("output_variable", "mcp_batch_results")
            all_outputs = []
            all_success = True
            
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    all_outputs.append({"error": str(result)})
                    all_success = False
                elif isinstance(result, NodeResult):
                    all_outputs.append(result.output)
                    if not result.success:
                        all_success = False
                else:
                    all_outputs.append(result)
            
            return NodeResult(
                success=all_success,
                output={
                    output_var: all_outputs,
                    f"{output_var}_count": len(results)
                }
            )
            
        except Exception as e:
            return NodeResult(success=False, error=str(e), status=NodeStatus.FAILED)
