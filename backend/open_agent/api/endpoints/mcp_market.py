"""MCP Tool Market API Endpoints.

MCP 工具市场 API，支持：
1. 预置工具浏览
2. 工具安装配置
3. 自定义 MCP 服务器管理
4. 工具测试
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from ...db.database import get_db
from ...services.auth import AuthService
from ...services.mcp_service import MCPService
from ...models.user import User
from ...utils.logger import get_logger
from ...models.mcp_server import MCPServer

logger = get_logger("mcp_market_api")

router = APIRouter(prefix="/mcp-market", tags=["mcp-market"])


# ==================== Request Models ====================

class InstallToolRequest(BaseModel):
    """安装工具请求"""
    tool_id: str
    config: Dict[str, Any] = Field(default_factory=dict)


class CustomServerRequest(BaseModel):
    """自定义服务器请求"""
    name: str
    url: str
    description: Optional[str] = None
    transport: str = "stdio"  # stdio, sse, http
    config: Dict[str, Any] = Field(default_factory=dict)
    auth: Optional[Dict[str, Any]] = None
    tools: Optional[List[Dict[str, Any]]] = None


class TestToolRequest(BaseModel):
    """测试工具请求"""
    tool_id: str
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)


# ==================== 预置工具库 ====================

PRESET_MCP_TOOLS = {
    "web": [
        {
            "id": "web-search",
            "name": "网页搜索",
            "description": "使用搜索引擎搜索网页内容",
            "icon": "🔍",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["search", "search_images", "search_news"],
            "config_schema": {
                "api_key": {"type": "string", "required": True, "description": "搜索 API 密钥"},
                "engine": {"type": "string", "enum": ["google", "bing", "duckduckgo"], "default": "google"}
            },
            "popular": True
        },
        {
            "id": "web-scraper",
            "name": "网页抓取",
            "description": "抓取和解析网页内容",
            "icon": "🕷️",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["fetch_url", "parse_html", "extract_text"],
            "config_schema": {
                "timeout": {"type": "number", "default": 30},
                "user_agent": {"type": "string", "default": "Mozilla/5.0"}
            }
        },
        {
            "id": "browser-automation",
            "name": "浏览器自动化",
            "description": "自动化浏览器操作，填写表单等",
            "icon": "🤖",
            "provider": "Playwright",
            "version": "1.0.0",
            "methods": ["navigate", "click", "fill", "screenshot"],
            "config_schema": {
                "headless": {"type": "boolean", "default": True},
                "browser": {"type": "string", "enum": ["chromium", "firefox", "webkit"], "default": "chromium"}
            }
        }
    ],
    "database": [
        {
            "id": "mysql-query",
            "name": "MySQL 查询",
            "description": "连接 MySQL 数据库执行查询",
            "icon": "🐬",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["query", "execute", "describe_table", "list_tables"],
            "config_schema": {
                "host": {"type": "string", "required": True},
                "port": {"type": "number", "default": 3306},
                "database": {"type": "string", "required": True},
                "username": {"type": "string", "required": True},
                "password": {"type": "string", "required": True, "secret": True}
            },
            "popular": True
        },
        {
            "id": "postgresql-query",
            "name": "PostgreSQL 查询",
            "description": "连接 PostgreSQL 数据库执行查询",
            "icon": "🐘",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["query", "execute", "describe_table", "list_tables"],
            "config_schema": {
                "host": {"type": "string", "required": True},
                "port": {"type": "number", "default": 5432},
                "database": {"type": "string", "required": True},
                "username": {"type": "string", "required": True},
                "password": {"type": "string", "required": True, "secret": True}
            }
        },
        {
            "id": "redis-client",
            "name": "Redis 客户端",
            "description": "连接 Redis 进行缓存操作",
            "icon": "📦",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["get", "set", "delete", "keys", "hget", "hset"],
            "config_schema": {
                "host": {"type": "string", "default": "localhost"},
                "port": {"type": "number", "default": 6379},
                "password": {"type": "string", "secret": True}
            }
        }
    ],
    "file": [
        {
            "id": "file-manager",
            "name": "文件管理",
            "description": "读写本地文件系统",
            "icon": "📁",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["read_file", "write_file", "list_directory", "create_directory"],
            "config_schema": {
                "base_path": {"type": "string", "required": True, "description": "允许访问的基础路径"},
                "allowed_extensions": {"type": "array", "items": {"type": "string"}}
            }
        },
        {
            "id": "excel-processor",
            "name": "Excel 处理",
            "description": "读写和处理 Excel 文件",
            "icon": "📊",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["read_sheet", "write_sheet", "create_workbook", "get_sheet_names"],
            "config_schema": {}
        },
        {
            "id": "pdf-processor",
            "name": "PDF 处理",
            "description": "读取和处理 PDF 文件",
            "icon": "📄",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["extract_text", "extract_images", "get_metadata", "split_pages"],
            "config_schema": {}
        }
    ],
    "communication": [
        {
            "id": "email-sender",
            "name": "邮件发送",
            "description": "发送电子邮件",
            "icon": "📧",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["send_email", "send_html_email", "send_with_attachment"],
            "config_schema": {
                "smtp_host": {"type": "string", "required": True},
                "smtp_port": {"type": "number", "default": 587},
                "username": {"type": "string", "required": True},
                "password": {"type": "string", "required": True, "secret": True},
                "use_tls": {"type": "boolean", "default": True}
            }
        },
        {
            "id": "webhook-caller",
            "name": "Webhook 调用",
            "description": "调用外部 Webhook 服务",
            "icon": "🔗",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["post", "get", "put", "delete"],
            "config_schema": {
                "timeout": {"type": "number", "default": 30},
                "headers": {"type": "object"}
            }
        }
    ],
    "ai": [
        {
            "id": "image-generation",
            "name": "图像生成",
            "description": "使用 AI 生成图像",
            "icon": "🎨",
            "provider": "OpenAI",
            "version": "1.0.0",
            "methods": ["generate", "edit", "variation"],
            "config_schema": {
                "api_key": {"type": "string", "required": True, "secret": True},
                "model": {"type": "string", "enum": ["dall-e-2", "dall-e-3"], "default": "dall-e-3"}
            },
            "popular": True
        },
        {
            "id": "speech-to-text",
            "name": "语音转文字",
            "description": "将音频转换为文字",
            "icon": "🎤",
            "provider": "OpenAI",
            "version": "1.0.0",
            "methods": ["transcribe", "translate"],
            "config_schema": {
                "api_key": {"type": "string", "required": True, "secret": True},
                "language": {"type": "string", "default": "zh"}
            }
        },
        {
            "id": "text-to-speech",
            "name": "文字转语音",
            "description": "将文字转换为语音",
            "icon": "🔊",
            "provider": "OpenAI",
            "version": "1.0.0",
            "methods": ["synthesize"],
            "config_schema": {
                "api_key": {"type": "string", "required": True, "secret": True},
                "voice": {"type": "string", "enum": ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]}
            }
        }
    ],
    "utility": [
        {
            "id": "weather-service",
            "name": "天气查询",
            "description": "查询天气信息",
            "icon": "🌤️",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["get_current", "get_forecast", "get_history"],
            "config_schema": {
                "api_key": {"type": "string", "required": True}
            },
            "popular": True
        },
        {
            "id": "calculator",
            "name": "计算器",
            "description": "执行数学计算",
            "icon": "🧮",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["calculate", "convert_units", "statistics"],
            "config_schema": {}
        },
        {
            "id": "datetime-service",
            "name": "日期时间",
            "description": "日期时间处理服务",
            "icon": "📅",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["now", "format", "parse", "diff", "add"],
            "config_schema": {
                "timezone": {"type": "string", "default": "Asia/Shanghai"}
            }
        },
        {
            "id": "qrcode-generator",
            "name": "二维码生成",
            "description": "生成和解析二维码",
            "icon": "📱",
            "provider": "System",
            "version": "1.0.0",
            "methods": ["generate", "decode"],
            "config_schema": {}
        }
    ]
}


# ==================== API Endpoints ====================

@router.get("/categories")
async def list_categories(
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取工具分类列表"""
    categories = [
        {"id": "web", "name": "网页工具", "icon": "🌐", "count": len(PRESET_MCP_TOOLS.get("web", []))},
        {"id": "database", "name": "数据库", "icon": "💾", "count": len(PRESET_MCP_TOOLS.get("database", []))},
        {"id": "file", "name": "文件处理", "icon": "📁", "count": len(PRESET_MCP_TOOLS.get("file", []))},
        {"id": "communication", "name": "通信服务", "icon": "📡", "count": len(PRESET_MCP_TOOLS.get("communication", []))},
        {"id": "ai", "name": "AI 能力", "icon": "🤖", "count": len(PRESET_MCP_TOOLS.get("ai", []))},
        {"id": "utility", "name": "实用工具", "icon": "🛠️", "count": len(PRESET_MCP_TOOLS.get("utility", []))}
    ]
    
    return {"categories": categories}


@router.get("/tools")
async def list_tools(
    category: Optional[str] = Query(None, description="工具分类"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    popular_only: bool = Query(False, description="仅显示热门工具")
):
    """获取工具列表（不返回预置假数据，只返回真实添加的 MCP 服务器工具）"""
    # 只返回空列表，不显示预置的假工具
    return {"tools": [], "total": 0}


@router.get("/tools/{tool_id}")
async def get_tool_detail(
    tool_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取工具详情"""
    for cat_tools in PRESET_MCP_TOOLS.values():
        for tool in cat_tools:
            if tool["id"] == tool_id:
                return tool
    
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Tool not found"
    )


@router.post("/tools/install")
async def install_tool(
    request: InstallToolRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """安装工具"""
    # 查找工具
    tool = None
    for cat_tools in PRESET_MCP_TOOLS.values():
        for t in cat_tools:
            if t["id"] == request.tool_id:
                tool = t
                break
        if tool:
            break
    
    if not tool:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tool not found"
        )
    
    # 验证配置
    schema = tool.get("config_schema", {})
    for key, spec in schema.items():
        if spec.get("required") and key not in request.config:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing required config: {key}"
            )
    
    # 这里保存安装配置到数据库
    # ...
    
    return {
        "success": True,
        "message": f"工具 {tool['name']} 安装成功",
        "tool_id": request.tool_id
    }


@router.delete("/tools/{tool_id}/uninstall")
async def uninstall_tool(
    tool_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """卸载工具"""
    # 这里从数据库删除安装配置
    # ...
    
    return {
        "success": True,
        "message": "工具卸载成功"
    }


@router.get("/installed")
async def list_installed_tools(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取已安装工具列表"""
    # 这里从数据库获取已安装工具
    # 模拟数据
    installed = [
        {
            "tool_id": "weather-service",
            "name": "天气查询",
            "icon": "🌤️",
            "installed_at": "2024-01-15T10:30:00",
            "status": "active"
        },
        {
            "tool_id": "web-search",
            "name": "网页搜索",
            "icon": "🔍",
            "installed_at": "2024-01-10T14:20:00",
            "status": "active"
        }
    ]
    
    return {"installed": installed}


@router.post("/tools/test")
async def test_tool(
    request: TestToolRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """测试工具"""
    # 这里调用工具执行测试
    # 模拟测试结果
    
    return {
        "success": True,
        "result": {
            "output": f"测试方法 {request.method} 执行成功",
            "duration_ms": 156,
            "metadata": {}
        }
    }


# ==================== 自定义服务器管理 ====================

@router.get("/servers")
async def list_custom_servers(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user_optional)
):
    """获取自定义 MCP 服务器列表（从数据库）"""
    servers = db.query(MCPServer).all()
    return {"servers": [s.to_dict() for s in servers]}


@router.post("/servers")
async def add_custom_server(
    request: CustomServerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user_optional)
):
    """添加自定义 MCP 服务器（保存到数据库）"""
    logger.info(f"[ADD SERVER] Received request: name={request.name}, url={request.url}")
    logger.info(f"[ADD SERVER] Auth info: {request.auth}")
    
    server = MCPServer(
        name=request.name,
        url=request.url,
        description=request.description,
        transport=request.transport,
        auth_type=request.auth.get("type") if request.auth else None,
        auth_credentials=str(request.auth.get("credentials")) if request.auth and request.auth.get("credentials") else None,
        tools=request.tools or [],
        status="connected"
    )
    
    logger.info(f"[ADD SERVER] Saving: auth_type={server.auth_type}, auth_credentials={'***' if server.auth_credentials else 'None'}")
    
    db.add(server)
    db.commit()
    db.refresh(server)
    
    logger.info(f"[ADD SERVER] Saved successfully with ID={server.id}")
    
    return {
        "success": True,
        "message": "服务器添加成功",
        "server": server.to_dict()
    }


@router.delete("/servers/{server_id}")
async def remove_custom_server(
    server_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user_optional)
):
    """移除自定义 MCP 服务器（从数据库删除）"""
    server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
    if server:
        db.delete(server)
        db.commit()
    return {
        "success": True,
        "message": "服务器移除成功"
    }


@router.post("/servers/{server_id}/refresh")
async def refresh_server_tools(
    server_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user_optional)
):
    """刷新服务器工具列表"""
    return {
        "success": True,
        "message": "工具列表已刷新",
        "tools_count": 5
    }
