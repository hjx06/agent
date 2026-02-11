"""Enhanced Plugin Registry Service using LangGraph.

增强的插件注册管理服务：支持插件识别、检索及自主调用。
涵盖数据处理、搜索、模型调用等多类能力的灵活扩展。
"""

import json
import httpx
from typing import Dict, Any, List, Optional, Annotated, TypedDict
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_core.tools import BaseTool, tool
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session

from ..models.plugin import Plugin
from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("plugin_registry")


class PluginType(str, Enum):
    """插件类型枚举"""
    MCP = "mcp"  # Model Context Protocol
    CUSTOM_API = "custom_api"  # 自定义 REST API
    BUILTIN = "builtin"  # 内置插件
    LANGCHAIN = "langchain"  # LangChain 工具
    WEBHOOK = "webhook"  # Webhook 回调


class PluginCategory(str, Enum):
    """插件能力分类"""
    DATA_PROCESSING = "data_processing"  # 数据处理
    SEARCH = "search"  # 搜索能力
    MODEL = "model"  # 模型调用
    STORAGE = "storage"  # 存储服务
    NOTIFICATION = "notification"  # 通知服务
    INTEGRATION = "integration"  # 第三方集成
    UTILITY = "utility"  # 工具类
    CUSTOM = "custom"  # 自定义


class PluginConfig(BaseModel):
    """插件配置模型"""
    url: Optional[str] = None
    api_key: Optional[str] = None
    auth_type: str = "none"  # none, api_key, bearer, basic, oauth
    headers: Dict[str, str] = Field(default_factory=dict)
    timeout: int = 30
    retry_count: int = 3
    rate_limit: Optional[int] = None  # 每分钟请求限制


class ToolDefinition(BaseModel):
    """工具定义模型"""
    name: str
    description: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    returns: Optional[Dict[str, Any]] = None
    examples: List[Dict[str, Any]] = Field(default_factory=list)


class PluginRegistration(BaseModel):
    """插件注册信息"""
    name: str
    display_name: str
    description: str
    icon: Optional[str] = None
    version: str = "1.0.0"
    plugin_type: PluginType = PluginType.CUSTOM_API
    category: PluginCategory = PluginCategory.UTILITY
    config: PluginConfig = Field(default_factory=PluginConfig)
    tools: List[ToolDefinition] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    is_active: bool = True


class PluginSelectionState(TypedDict):
    """插件选择的状态定义"""
    messages: Annotated[List[BaseMessage], add_messages]
    user_query: str
    available_plugins: List[Dict[str, Any]]
    selected_plugins: List[str]
    tool_calls: List[Dict[str, Any]]
    execution_results: List[Dict[str, Any]]
    final_response: str


class PluginRegistryService:
    """增强的插件注册管理服务
    
    功能：
    1. 插件注册与管理（CRUD）
    2. 自动发现 MCP 服务的工具定义
    3. 基于用户意图智能选择插件
    4. 动态生成 LangChain 工具
    5. 插件健康检查与状态监控
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self._plugin_cache: Dict[str, Any] = {}
        self._tool_instances: Dict[str, BaseTool] = {}
        self._init_model()
        self._build_selection_graph()
    
    def _init_model(self):
        """初始化 LLM 模型"""
        llm_config = self.settings.llm.get_current_config()
        self.model = init_chat_model(
            model=llm_config['model'],
            model_provider='openai',
            temperature=0.1,
            max_tokens=1024,
            base_url=llm_config['base_url'],
            api_key=llm_config['api_key']
        )
    
    # ==================== 插件 CRUD ====================
    
    def register_plugin(self, registration: PluginRegistration) -> Plugin:
        """注册新插件"""
        # 检查是否已存在
        existing = self.db.query(Plugin).filter(Plugin.name == registration.name).first()
        if existing:
            # 更新现有插件
            return self.update_plugin(existing.id, registration.dict())
        
        plugin = Plugin(
            name=registration.name,
            display_name=registration.display_name,
            description=registration.description,
            icon=registration.icon,
            version=registration.version,
            plugin_type=registration.plugin_type.value,
            config=registration.config.dict(),
            tools=[t.dict() for t in registration.tools],
            is_active=registration.is_active
        )
        
        self.db.add(plugin)
        self.db.commit()
        self.db.refresh(plugin)
        
        # 清除缓存
        self._invalidate_cache()
        
        logger.info(f"Plugin registered: {registration.name}")
        return plugin
    
    def update_plugin(self, plugin_id: int, data: Dict[str, Any]) -> Plugin:
        """更新插件信息"""
        plugin = self.db.query(Plugin).filter(Plugin.id == plugin_id).first()
        if not plugin:
            raise ValueError(f"Plugin {plugin_id} not found")
        
        for key, value in data.items():
            if hasattr(plugin, key) and key not in ['id', 'created_at']:
                setattr(plugin, key, value)
        
        self.db.commit()
        self.db.refresh(plugin)
        self._invalidate_cache()
        
        return plugin
    
    def delete_plugin(self, plugin_id: int) -> bool:
        """删除插件"""
        plugin = self.db.query(Plugin).filter(Plugin.id == plugin_id).first()
        if plugin:
            self.db.delete(plugin)
            self.db.commit()
            self._invalidate_cache()
            return True
        return False
    
    def get_plugin(self, plugin_id: int) -> Optional[Plugin]:
        """获取单个插件"""
        return self.db.query(Plugin).filter(Plugin.id == plugin_id).first()
    
    def get_plugin_by_name(self, name: str) -> Optional[Plugin]:
        """根据名称获取插件"""
        return self.db.query(Plugin).filter(Plugin.name == name).first()
    
    def list_plugins(
        self, 
        plugin_type: Optional[str] = None,
        category: Optional[str] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None
    ) -> List[Plugin]:
        """列出插件（支持筛选）"""
        query = self.db.query(Plugin)
        
        if plugin_type:
            query = query.filter(Plugin.plugin_type == plugin_type)
        if is_active is not None:
            query = query.filter(Plugin.is_active == is_active)
        if search:
            query = query.filter(
                Plugin.name.ilike(f"%{search}%") | 
                Plugin.description.ilike(f"%{search}%")
            )
        
        return query.all()
    
    def toggle_plugin(self, plugin_id: int, is_active: bool) -> Plugin:
        """启用/禁用插件"""
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            raise ValueError(f"Plugin {plugin_id} not found")
        
        plugin.is_active = is_active
        self.db.commit()
        self._invalidate_cache()
        
        return plugin
    
    # ==================== MCP 服务发现 ====================
    
    async def discover_mcp_service(self, url: str) -> Dict[str, Any]:
        """从 MCP 服务 URL 自动发现工具定义"""
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                # 尝试获取 manifest
                manifest_url = f"{url.rstrip('/')}/manifest"
                response = await client.get(manifest_url)
                
                if response.status_code == 200:
                    manifest = response.json()
                    return {
                        "success": True,
                        "name": manifest.get("name", "Unknown MCP Service"),
                        "description": manifest.get("description", ""),
                        "version": manifest.get("version", "1.0.0"),
                        "tools": manifest.get("tools", []),
                        "url": url
                    }
                
                # 尝试 OpenAPI 规范
                openapi_url = f"{url.rstrip('/')}/openapi.json"
                response = await client.get(openapi_url)
                
                if response.status_code == 200:
                    spec = response.json()
                    tools = self._parse_openapi_spec(spec)
                    return {
                        "success": True,
                        "name": spec.get("info", {}).get("title", "API Service"),
                        "description": spec.get("info", {}).get("description", ""),
                        "version": spec.get("info", {}).get("version", "1.0.0"),
                        "tools": tools,
                        "url": url
                    }
                
                return {
                    "success": False,
                    "error": "无法发现服务的工具定义",
                    "url": url
                }
                
        except Exception as e:
            logger.error(f"MCP discovery failed for {url}: {e}")
            return {
                "success": False,
                "error": str(e),
                "url": url
            }
    
    def _parse_openapi_spec(self, spec: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析 OpenAPI 规范为工具定义"""
        tools = []
        paths = spec.get("paths", {})
        
        for path, methods in paths.items():
            for method, operation in methods.items():
                if method.lower() not in ['get', 'post', 'put', 'delete']:
                    continue
                
                tool_name = operation.get("operationId", f"{method}_{path.replace('/', '_')}")
                tool_def = {
                    "name": tool_name,
                    "description": operation.get("summary", operation.get("description", "")),
                    "parameters": self._extract_parameters(operation),
                    "method": method.upper(),
                    "path": path
                }
                tools.append(tool_def)
        
        return tools
    
    def _extract_parameters(self, operation: Dict[str, Any]) -> Dict[str, Any]:
        """从 OpenAPI operation 提取参数定义"""
        params = {"type": "object", "properties": {}, "required": []}
        
        for param in operation.get("parameters", []):
            name = param.get("name")
            schema = param.get("schema", {"type": "string"})
            params["properties"][name] = {
                "type": schema.get("type", "string"),
                "description": param.get("description", "")
            }
            if param.get("required"):
                params["required"].append(name)
        
        # 处理 requestBody
        request_body = operation.get("requestBody", {})
        content = request_body.get("content", {}).get("application/json", {})
        body_schema = content.get("schema", {})
        
        if body_schema.get("properties"):
            params["properties"].update(body_schema["properties"])
            params["required"].extend(body_schema.get("required", []))
        
        return params
    
    async def register_from_mcp(self, url: str, auto_activate: bool = True) -> Plugin:
        """从 MCP 服务自动注册插件"""
        discovery = await self.discover_mcp_service(url)
        
        if not discovery.get("success"):
            raise ValueError(discovery.get("error", "Discovery failed"))
        
        registration = PluginRegistration(
            name=discovery["name"].lower().replace(" ", "_"),
            display_name=discovery["name"],
            description=discovery.get("description", ""),
            version=discovery.get("version", "1.0.0"),
            plugin_type=PluginType.MCP,
            config=PluginConfig(url=url),
            tools=[ToolDefinition(**t) for t in discovery.get("tools", [])],
            is_active=auto_activate
        )
        
        return self.register_plugin(registration)
    
    # ==================== 智能插件选择 ====================
    
    def _build_selection_graph(self):
        """构建智能插件选择的 LangGraph 工作流"""
        
        def analyze_intent(state: PluginSelectionState) -> Dict[str, Any]:
            """分析用户意图，确定需要的能力"""
            query = state.get("user_query", "")
            plugins = state.get("available_plugins", [])
            
            plugins_info = "\n".join([
                f"- {p['name']}: {p['description']} (工具: {', '.join([t['name'] for t in p.get('tools', [])])})"
                for p in plugins
            ])
            
            prompt = f"""分析用户请求，选择最合适的插件和工具：

用户请求：{query}

可用插件：
{plugins_info}

请以 JSON 格式返回选择结果：
{{
    "intent": "用户意图描述",
    "selected_plugins": ["插件名称列表"],
    "tool_calls": [
        {{"plugin": "插件名", "tool": "工具名", "args": {{}}, "reason": "选择原因"}}
    ]
}}

仅返回 JSON。"""
            
            response = self.model.invoke([HumanMessage(content=prompt)])
            
            try:
                result = json.loads(response.content)
                return {
                    "selected_plugins": result.get("selected_plugins", []),
                    "tool_calls": result.get("tool_calls", []),
                    "messages": [response]
                }
            except json.JSONDecodeError:
                return {
                    "selected_plugins": [],
                    "tool_calls": [],
                    "messages": [response]
                }
        
        def execute_tools(state: PluginSelectionState) -> Dict[str, Any]:
            """执行选中的工具调用"""
            tool_calls = state.get("tool_calls", [])
            results = []
            
            for call in tool_calls:
                plugin_name = call.get("plugin")
                tool_name = call.get("tool")
                args = call.get("args", {})
                
                try:
                    # 获取工具实例并执行
                    tool_instance = self._get_tool_instance(plugin_name, tool_name)
                    if tool_instance:
                        result = tool_instance.invoke(args)
                        results.append({
                            "plugin": plugin_name,
                            "tool": tool_name,
                            "success": True,
                            "result": result
                        })
                    else:
                        results.append({
                            "plugin": plugin_name,
                            "tool": tool_name,
                            "success": False,
                            "error": "Tool not found"
                        })
                except Exception as e:
                    results.append({
                        "plugin": plugin_name,
                        "tool": tool_name,
                        "success": False,
                        "error": str(e)
                    })
            
            return {"execution_results": results}
        
        def generate_response(state: PluginSelectionState) -> Dict[str, Any]:
            """根据执行结果生成最终响应"""
            query = state.get("user_query", "")
            results = state.get("execution_results", [])
            
            if not results:
                return {"final_response": "未找到合适的插件来处理您的请求。"}
            
            results_text = json.dumps(results, ensure_ascii=False, indent=2)
            
            prompt = f"""根据插件执行结果，生成用户友好的响应：

用户请求：{query}

执行结果：
{results_text}

请生成简洁、有用的响应："""
            
            response = self.model.invoke([HumanMessage(content=prompt)])
            
            return {
                "final_response": response.content,
                "messages": [response]
            }
        
        def should_execute(state: PluginSelectionState) -> str:
            """决定是否需要执行工具"""
            tool_calls = state.get("tool_calls", [])
            if tool_calls:
                return "execute"
            return "respond"
        
        # 构建状态图
        graph = StateGraph(PluginSelectionState)
        
        graph.add_node("analyze", analyze_intent)
        graph.add_node("execute", execute_tools)
        graph.add_node("respond", generate_response)
        
        graph.add_edge(START, "analyze")
        graph.add_conditional_edges(
            "analyze",
            should_execute,
            {"execute": "execute", "respond": "respond"}
        )
        graph.add_edge("execute", "respond")
        graph.add_edge("respond", END)
        
        self.selection_graph = graph.compile()
    
    async def smart_select_and_execute(
        self, 
        user_query: str,
        plugin_filter: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """智能选择插件并执行
        
        Args:
            user_query: 用户查询
            plugin_filter: 限定的插件名称列表（可选）
            
        Returns:
            执行结果
        """
        # 获取可用插件
        plugins = self.list_plugins(is_active=True)
        
        if plugin_filter:
            plugins = [p for p in plugins if p.name in plugin_filter]
        
        available = [
            {
                "name": p.name,
                "description": p.description,
                "tools": p.tools or []
            }
            for p in plugins
        ]
        
        initial_state = {
            "messages": [],
            "user_query": user_query,
            "available_plugins": available,
            "selected_plugins": [],
            "tool_calls": [],
            "execution_results": [],
            "final_response": ""
        }
        
        try:
            result = await self.selection_graph.ainvoke(initial_state)
            return {
                "success": True,
                "query": user_query,
                "selected_plugins": result.get("selected_plugins", []),
                "execution_results": result.get("execution_results", []),
                "response": result.get("final_response", "")
            }
        except Exception as e:
            logger.error(f"Smart selection failed: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "query": user_query
            }
    
    # ==================== 动态工具生成 ====================
    
    def _get_tool_instance(self, plugin_name: str, tool_name: str) -> Optional[BaseTool]:
        """获取或创建工具实例"""
        cache_key = f"{plugin_name}:{tool_name}"
        
        if cache_key in self._tool_instances:
            return self._tool_instances[cache_key]
        
        plugin = self.get_plugin_by_name(plugin_name)
        if not plugin:
            return None
        
        tool_def = None
        for t in (plugin.tools or []):
            if t.get("name") == tool_name:
                tool_def = t
                break
        
        if not tool_def:
            return None
        
        # 动态创建工具
        tool_instance = self._create_dynamic_tool(plugin, tool_def)
        self._tool_instances[cache_key] = tool_instance
        
        return tool_instance
    
    def _create_dynamic_tool(self, plugin: Plugin, tool_def: Dict[str, Any]) -> BaseTool:
        """动态创建 LangChain 工具"""
        config = plugin.config or {}
        base_url = config.get("url", "")
        headers = config.get("headers", {})
        api_key = config.get("api_key")
        
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        
        tool_name = tool_def.get("name", "unknown_tool")
        tool_description = tool_def.get("description", "")
        
        @tool(tool_name)
        async def dynamic_tool(**kwargs) -> str:
            """动态生成的工具"""
            try:
                method = tool_def.get("method", "POST").upper()
                path = tool_def.get("path", "")
                url = f"{base_url.rstrip('/')}{path}"
                
                async with httpx.AsyncClient(timeout=30) as client:
                    if method == "GET":
                        response = await client.get(url, params=kwargs, headers=headers)
                    else:
                        response = await client.post(url, json=kwargs, headers=headers)
                    
                    return response.text
            except Exception as e:
                return f"Tool execution error: {e}"
        
        dynamic_tool.__doc__ = tool_description
        return dynamic_tool
    
    def get_all_tools(self) -> List[BaseTool]:
        """获取所有活跃插件的工具实例"""
        tools = []
        plugins = self.list_plugins(is_active=True)
        
        for plugin in plugins:
            for tool_def in (plugin.tools or []):
                tool_instance = self._get_tool_instance(plugin.name, tool_def.get("name"))
                if tool_instance:
                    tools.append(tool_instance)
        
        return tools
    
    # ==================== 健康检查 ====================
    
    async def check_plugin_health(self, plugin_id: int) -> Dict[str, Any]:
        """检查插件健康状态"""
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return {"healthy": False, "error": "Plugin not found"}
        
        config = plugin.config or {}
        url = config.get("url")
        
        if not url:
            return {"healthy": True, "status": "no_url", "message": "No URL to check"}
        
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                start = datetime.now()
                response = await client.get(url)
                latency = (datetime.now() - start).total_seconds()
                
                return {
                    "healthy": response.status_code < 500,
                    "status_code": response.status_code,
                    "latency_ms": latency * 1000,
                    "checked_at": datetime.now().isoformat()
                }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "checked_at": datetime.now().isoformat()
            }
    
    async def check_all_plugins_health(self) -> List[Dict[str, Any]]:
        """检查所有插件的健康状态"""
        plugins = self.list_plugins(is_active=True)
        results = []
        
        for plugin in plugins:
            health = await self.check_plugin_health(plugin.id)
            results.append({
                "plugin_id": plugin.id,
                "plugin_name": plugin.name,
                **health
            })
        
        return results
    
    # ==================== 缓存管理 ====================
    
    def _invalidate_cache(self):
        """清除缓存"""
        self._plugin_cache.clear()
        self._tool_instances.clear()


def get_plugin_registry(db: Session) -> PluginRegistryService:
    """获取插件注册服务实例"""
    return PluginRegistryService(db)
