"""MCP API Endpoints - MCP service management."""

import asyncio
import logging
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime
from sqlalchemy.orm import Session
import requests

from ...services.mcp_common_tools import mcp_tool_registry
from ...db.database import get_db
from ...models.mcp_server import MCPServer
from ...utils.logger import get_logger

logger = get_logger("mcp_api")

router = APIRouter(prefix="/mcp", tags=["MCP Services"])


# ========== 请求/响应模型 ==========

class MCPToolExecuteRequest(BaseModel):
    tool_name: str
    params: Dict[str, Any]


class MCPServiceRegisterRequest(BaseModel):
    name: str
    description: str
    endpoint: str
    tools: List[Dict[str, Any]]
    auth_config: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class MCPToolResponse(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]


# ========== API端点 ==========

@router.get("/tools")
async def list_tools(db: Session = Depends(get_db)):
    """列出所有可用的MCP工具（从数据库加载）"""
    import logging
    
    custom_servers = db.query(MCPServer).all()
    logging.info(f"[MCP TOOLS] Custom servers count: {len(custom_servers)}")
    
    # 从自定义服务器中提取工具
    tools = []
    for server in custom_servers:
        server_dict = server.to_dict()
        server_tools = server_dict.get("tools", [])
        logging.info(f"[MCP TOOLS] Server '{server.name}' has {len(server_tools)} tools")
        for tool in server_tools:
            tools.append({
                "id": f"{server.id}_{tool.get('name', '')}",
                "name": tool.get("name", ""),
                "description": tool.get("description", ""),
                "server_name": server.name,
                "server_id": server.id,
                "category": "custom",
                "status": "available"
            })
    
    logging.info(f"[MCP TOOLS] Total tools: {len(tools)}")
    
    return {
        "tools": tools,
        "total": len(tools)
    }


@router.get("/tools/{tool_name}")
async def get_tool(tool_name: str):
    """获取工具详情"""
    tool = mcp_tool_registry.get(tool_name)
    
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    
    return tool.get_schema()


@router.post("/tools/execute")
async def execute_tool(data: MCPToolExecuteRequest):
    """执行MCP工具"""
    result = await mcp_tool_registry.execute(data.tool_name, data.params)
    return result


class ToolExecuteBody(BaseModel):
    params: Dict[str, Any] = {}


@router.post("/tools/{tool_name}/execute")
async def execute_specific_tool(
    tool_name: str,
    body: ToolExecuteBody,
    db: Session = Depends(get_db)
):
    """执行指定的MCP工具（支持自定义服务器工具）"""
    params = body.params
    # 支持自定义工具命名：{serverId}_{toolName}
    match = re.match(r"^(\d+)_([A-Za-z0-9_\-]+)$", tool_name)
    if match:
        server_id = int(match.group(1))
        real_tool_name = match.group(2)
        server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
        if not server:
            raise HTTPException(status_code=404, detail="MCP server not found")

        def _post():
            # 构建认证头
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"
            }
            
            # 根据认证类型传递凭证给 MCP 服务器
            if server.auth_type and server.auth_credentials:
                if server.auth_type.lower() == "bearer":
                    headers["Authorization"] = f"Bearer {server.auth_credentials}"
                elif server.auth_type.lower() == "api_key":
                    # API Key 通过 X-API-Key header 传递给 MCP 服务器
                    headers["X-API-Key"] = server.auth_credentials
                elif server.auth_type.lower() == "basic":
                    headers["Authorization"] = f"Basic {server.auth_credentials}"
            
            base = server.url.rstrip("/")
            
            # 对于 Jina AI 等远程 MCP 服务器，直接使用 JSON-RPC over Streamable HTTP
            rpc_payload = {
                "jsonrpc": "2.0",
                "id": "1",
                "method": "tools/call",
                "params": {"name": real_tool_name, "arguments": params}
            }
            
            # 尝试多个可能的端点
            rpc_urls = [base, f"{base}/execute", f"{base}/mcp", f"{base}/sse"]
            resp = None
            
            for rpc_url in rpc_urls:
                try:
                    logging.info(f"[MCP EXECUTE] Trying endpoint: {rpc_url}")
                    resp = requests.post(rpc_url, json=rpc_payload, headers=headers, timeout=30)
                    resp.encoding = 'utf-8'
                    logging.info(f"[MCP EXECUTE] Response status: {resp.status_code}")
                    logging.info(f"[MCP EXECUTE] Response headers: {dict(resp.headers)}")
                    logging.info(f"[MCP EXECUTE] Response body: {resp.text[:500]}")
                    if resp.status_code == 200:
                        logging.info(f"[MCP EXECUTE] Success at: {rpc_url}")
                        break
                except Exception as e:
                    logging.warning(f"[MCP EXECUTE] Failed at {rpc_url}: {e}")
                    continue
            
            if not resp or resp.status_code != 200:
                error_msg = f"All MCP endpoints failed. Last status: {resp.status_code if resp else 'No response'}"
                logging.error(f"[MCP EXECUTE] {error_msg}")
                raise HTTPException(status_code=500, detail=error_msg)
            
            resp.raise_for_status()
            
            # 确保使用 UTF-8 编码解析响应
            resp.encoding = 'utf-8'
            
            # 解析 SSE 格式响应（text/event-stream）
            if resp.headers.get('Content-Type', '').startswith('text/event-stream'):
                import json
                lines = resp.text.strip().split('\n')
                for line in lines:
                    if line.startswith('data: '):
                        try:
                            data = json.loads(line[6:])  # 去掉 "data: " 前缀
                            if isinstance(data, dict) and "result" in data:
                                return {"success": True, "result": data.get("result")}
                            if isinstance(data, dict) and "error" in data:
                                return {"success": False, "error": data.get("error")}
                            return {"success": True, "result": data}
                        except json.JSONDecodeError:
                            continue
                # 没找到有效数据
                return {"success": False, "error": "Invalid SSE response"}
            
            # 标准 JSON 响应
            data = resp.json()
            if isinstance(data, dict) and "result" in data and "success" not in data:
                return {"success": True, "result": data.get("result")}
            if isinstance(data, dict) and "error" in data and "success" not in data:
                return {"success": False, "error": data.get("error")}
            return data

        try:
            return await asyncio.to_thread(_post)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    # 默认走内置注册表
    result = await mcp_tool_registry.execute(tool_name, params)
    return result


@router.get("/tools/categories")
async def get_tool_categories():
    """获取工具分类"""
    tools = mcp_tool_registry.list_tools()
    
    categories = {
        "email": [],
        "calendar": [],
        "database": [],
        "file": [],
        "search": [],
        "http": [],
        "utility": []
    }
    
    for tool in tools:
        name = tool.get("name", "")
        if name.startswith("email"):
            categories["email"].append(tool)
        elif name.startswith("calendar"):
            categories["calendar"].append(tool)
        elif name.startswith("database"):
            categories["database"].append(tool)
        elif name.startswith("file"):
            categories["file"].append(tool)
        elif name.startswith("web") or name.startswith("document"):
            categories["search"].append(tool)
        elif name.startswith("http"):
            categories["http"].append(tool)
        else:
            categories["utility"].append(tool)
    
    return {
        "categories": [
            {
                "id": cat_id,
                "name": cat_id.title(),
                "tools": cat_tools,
                "count": len(cat_tools)
            }
            for cat_id, cat_tools in categories.items()
        ]
    }


# ========== MCP服务管理 ==========

# 存储注册的MCP服务
_mcp_services: Dict[str, Dict[str, Any]] = {}


@router.post("/services")
async def register_service(data: MCPServiceRegisterRequest):
    """注册MCP服务"""
    service_id = f"mcp_{data.name}_{datetime.now().timestamp()}"
    
    _mcp_services[service_id] = {
        "id": service_id,
        "name": data.name,
        "description": data.description,
        "endpoint": data.endpoint,
        "tools": data.tools,
        "auth_config": data.auth_config,
        "metadata": data.metadata,
        "status": "active",
        "registered_at": datetime.now().isoformat()
    }
    
    return {
        "success": True,
        "service_id": service_id
    }


@router.get("/services")
async def list_services():
    """列出所有MCP服务"""
    return {
        "services": list(_mcp_services.values()),
        "total": len(_mcp_services)
    }


@router.get("/services/{service_id}")
async def get_service(service_id: str):
    """获取MCP服务详情"""
    service = _mcp_services.get(service_id)
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    return service


@router.delete("/services/{service_id}")
async def unregister_service(service_id: str):
    """注销MCP服务"""
    if service_id not in _mcp_services:
        raise HTTPException(status_code=404, detail="Service not found")
    
    del _mcp_services[service_id]
    
    return {"success": True, "message": "Service unregistered"}


@router.post("/services/{service_id}/test")
async def test_service(service_id: str):
    """测试MCP服务连接"""
    service = _mcp_services.get(service_id)
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # 模拟测试
    return {
        "success": True,
        "latency_ms": 50,
        "status": "healthy"
    }


@router.get("/services/{service_id}/tools")
async def get_service_tools(service_id: str):
    """获取服务的工具列表"""
    service = _mcp_services.get(service_id)
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    return {
        "tools": service.get("tools", [])
    }


@router.post("/services/{service_id}/tools/{tool_name}/execute")
async def execute_service_tool(
    service_id: str,
    tool_name: str,
    params: Dict[str, Any]
):
    """执行服务中的工具"""
    service = _mcp_services.get(service_id)
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    # 查找工具
    tool = None
    for t in service.get("tools", []):
        if t.get("name") == tool_name:
            tool = t
            break
    
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    
    # 模拟执行
    return {
        "success": True,
        "result": {"message": f"Executed {tool_name} with params: {params}"}
    }


# ========== 内置工具快捷端点 ==========

@router.post("/email/send")
async def send_email(
    to: List[str],
    subject: str,
    body: str,
    cc: Optional[List[str]] = None,
    attachments: Optional[List[str]] = None
):
    """发送邮件"""
    result = await mcp_tool_registry.execute("email_send", {
        "to": to,
        "subject": subject,
        "body": body,
        "cc": cc,
        "attachments": attachments
    })
    return result


@router.post("/email/search")
async def search_email(
    query: str,
    folder: Optional[str] = "inbox",
    limit: int = 10
):
    """搜索邮件"""
    result = await mcp_tool_registry.execute("email_search", {
        "query": query,
        "folder": folder,
        "limit": limit
    })
    return result


@router.post("/calendar/event")
async def create_calendar_event(
    title: str,
    start_time: str,
    end_time: str,
    description: Optional[str] = None,
    attendees: Optional[List[str]] = None,
    location: Optional[str] = None
):
    """创建日历事件"""
    result = await mcp_tool_registry.execute("calendar_create_event", {
        "title": title,
        "start_time": start_time,
        "end_time": end_time,
        "description": description,
        "attendees": attendees,
        "location": location
    })
    return result


@router.get("/calendar/events")
async def list_calendar_events(
    start_date: str,
    end_date: str
):
    """列出日历事件"""
    result = await mcp_tool_registry.execute("calendar_list_events", {
        "start_date": start_date,
        "end_date": end_date
    })
    return result


@router.post("/database/query")
async def execute_database_query(
    sql: str,
    database: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None
):
    """执行数据库查询"""
    result = await mcp_tool_registry.execute("database_query", {
        "sql": sql,
        "database": database,
        "params": params
    })
    return result


@router.post("/file/read")
async def read_file(
    path: str,
    encoding: str = "utf-8"
):
    """读取文件"""
    result = await mcp_tool_registry.execute("file_read", {
        "path": path,
        "encoding": encoding
    })
    return result


@router.post("/file/write")
async def write_file(
    path: str,
    content: str,
    mode: str = "overwrite"
):
    """写入文件"""
    result = await mcp_tool_registry.execute("file_write", {
        "path": path,
        "content": content,
        "mode": mode
    })
    return result


@router.get("/file/list")
async def list_files(
    path: str,
    pattern: str = "*",
    recursive: bool = False
):
    """列出文件"""
    result = await mcp_tool_registry.execute("file_list", {
        "path": path,
        "pattern": pattern,
        "recursive": recursive
    })
    return result


@router.post("/search/web")
async def web_search(
    query: str,
    num_results: int = 10
):
    """网络搜索"""
    result = await mcp_tool_registry.execute("web_search", {
        "query": query,
        "num_results": num_results
    })
    return result


@router.post("/search/documents")
async def document_search(
    query: str,
    collection: Optional[str] = None,
    top_k: int = 5
):
    """文档搜索"""
    result = await mcp_tool_registry.execute("document_search", {
        "query": query,
        "collection": collection,
        "top_k": top_k
    })
    return result


@router.post("/http/request")
async def http_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 30
):
    """HTTP请求"""
    result = await mcp_tool_registry.execute("http_request", {
        "url": url,
        "method": method,
        "headers": headers,
        "body": body,
        "timeout": timeout
    })
    return result


@router.post("/calculate")
async def calculate(expression: str):
    """数学计算"""
    result = await mcp_tool_registry.execute("calculator", {
        "expression": expression
    })
    return result


@router.get("/datetime")
async def get_datetime(
    operation: str = "now",
    datetime_str: Optional[str] = None,
    delta: Optional[Dict[str, int]] = None
):
    """日期时间操作"""
    result = await mcp_tool_registry.execute("datetime", {
        "operation": operation,
        "datetime": datetime_str,
        "delta": delta
    })
    return result


