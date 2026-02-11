"""MCP Common Tools - Collection of commonly used MCP tools."""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json
import asyncio
from abc import ABC, abstractmethod


class BaseMCPTool(ABC):
    """MCP工具基类"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """获取工具Schema"""
        pass
    
    @abstractmethod
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """执行工具"""
        pass


# ========== 邮件工具 ==========

class EmailSendTool(BaseMCPTool):
    """发送邮件工具"""
    
    def __init__(self):
        super().__init__(
            name="email_send",
            description="发送电子邮件"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "收件人邮箱列表"
                    },
                    "subject": {
                        "type": "string",
                        "description": "邮件主题"
                    },
                    "body": {
                        "type": "string",
                        "description": "邮件正文"
                    },
                    "cc": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "抄送邮箱列表"
                    },
                    "attachments": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "附件路径列表"
                    }
                },
                "required": ["to", "subject", "body"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        # 模拟发送邮件
        return {
            "success": True,
            "message_id": f"msg_{datetime.now().timestamp()}",
            "sent_to": params.get("to", []),
            "sent_at": datetime.now().isoformat()
        }


class EmailSearchTool(BaseMCPTool):
    """搜索邮件工具"""
    
    def __init__(self):
        super().__init__(
            name="email_search",
            description="搜索邮件"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词"
                    },
                    "folder": {
                        "type": "string",
                        "description": "邮件文件夹",
                        "enum": ["inbox", "sent", "drafts", "trash"]
                    },
                    "from_date": {
                        "type": "string",
                        "description": "开始日期 (YYYY-MM-DD)"
                    },
                    "to_date": {
                        "type": "string",
                        "description": "结束日期 (YYYY-MM-DD)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回数量限制"
                    }
                },
                "required": ["query"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        # 模拟搜索结果
        return {
            "success": True,
            "emails": [
                {
                    "id": "email_1",
                    "subject": f"关于 {params.get('query', '')} 的邮件",
                    "from": "sender@example.com",
                    "date": datetime.now().isoformat(),
                    "preview": "这是邮件内容预览..."
                }
            ],
            "total": 1
        }


# ========== 日历工具 ==========

class CalendarCreateEventTool(BaseMCPTool):
    """创建日历事件工具"""
    
    def __init__(self):
        super().__init__(
            name="calendar_create_event",
            description="创建日历事件/会议"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "事件标题"
                    },
                    "description": {
                        "type": "string",
                        "description": "事件描述"
                    },
                    "start_time": {
                        "type": "string",
                        "description": "开始时间 (ISO 8601格式)"
                    },
                    "end_time": {
                        "type": "string",
                        "description": "结束时间 (ISO 8601格式)"
                    },
                    "attendees": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "参与者邮箱列表"
                    },
                    "location": {
                        "type": "string",
                        "description": "地点"
                    },
                    "reminder_minutes": {
                        "type": "integer",
                        "description": "提前提醒分钟数"
                    }
                },
                "required": ["title", "start_time", "end_time"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "event_id": f"evt_{datetime.now().timestamp()}",
            "title": params.get("title"),
            "created_at": datetime.now().isoformat()
        }


class CalendarListEventsTool(BaseMCPTool):
    """列出日历事件工具"""
    
    def __init__(self):
        super().__init__(
            name="calendar_list_events",
            description="列出日历事件"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "开始日期 (YYYY-MM-DD)"
                    },
                    "end_date": {
                        "type": "string",
                        "description": "结束日期 (YYYY-MM-DD)"
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "日历ID"
                    }
                },
                "required": ["start_date", "end_date"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "events": [
                {
                    "id": "evt_1",
                    "title": "示例会议",
                    "start_time": params.get("start_date", "") + "T09:00:00",
                    "end_time": params.get("start_date", "") + "T10:00:00"
                }
            ]
        }


# ========== 数据库工具 ==========

class DatabaseQueryTool(BaseMCPTool):
    """数据库查询工具"""
    
    def __init__(self):
        super().__init__(
            name="database_query",
            description="执行数据库查询"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "SQL查询语句"
                    },
                    "database": {
                        "type": "string",
                        "description": "数据库名称"
                    },
                    "params": {
                        "type": "object",
                        "description": "查询参数"
                    }
                },
                "required": ["sql"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        # 安全检查
        sql = params.get("sql", "").upper()
        if any(kw in sql for kw in ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER"]):
            return {
                "success": False,
                "error": "Only SELECT queries are allowed"
            }
        
        return {
            "success": True,
            "rows": [
                {"id": 1, "name": "示例数据"},
                {"id": 2, "name": "示例数据2"}
            ],
            "row_count": 2
        }


class DatabaseExecuteTool(BaseMCPTool):
    """数据库执行工具"""
    
    def __init__(self):
        super().__init__(
            name="database_execute",
            description="执行数据库写入操作"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "description": "操作类型",
                        "enum": ["insert", "update", "delete"]
                    },
                    "table": {
                        "type": "string",
                        "description": "表名"
                    },
                    "data": {
                        "type": "object",
                        "description": "数据"
                    },
                    "where": {
                        "type": "object",
                        "description": "条件"
                    }
                },
                "required": ["operation", "table"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "affected_rows": 1,
            "operation": params.get("operation")
        }


# ========== 文件工具 ==========

class FileReadTool(BaseMCPTool):
    """读取文件工具"""
    
    def __init__(self):
        super().__init__(
            name="file_read",
            description="读取文件内容"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件路径"
                    },
                    "encoding": {
                        "type": "string",
                        "description": "文件编码",
                        "default": "utf-8"
                    }
                },
                "required": ["path"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path", "")
            encoding = params.get("encoding", "utf-8")
            
            with open(path, "r", encoding=encoding) as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "size": len(content)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class FileWriteTool(BaseMCPTool):
    """写入文件工具"""
    
    def __init__(self):
        super().__init__(
            name="file_write",
            description="写入文件内容"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件路径"
                    },
                    "content": {
                        "type": "string",
                        "description": "文件内容"
                    },
                    "mode": {
                        "type": "string",
                        "description": "写入模式",
                        "enum": ["overwrite", "append"],
                        "default": "overwrite"
                    }
                },
                "required": ["path", "content"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            path = params.get("path", "")
            content = params.get("content", "")
            mode = "a" if params.get("mode") == "append" else "w"
            
            with open(path, mode, encoding="utf-8") as f:
                f.write(content)
            
            return {
                "success": True,
                "path": path,
                "bytes_written": len(content)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class FileListTool(BaseMCPTool):
    """列出文件工具"""
    
    def __init__(self):
        super().__init__(
            name="file_list",
            description="列出目录中的文件"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "目录路径"
                    },
                    "pattern": {
                        "type": "string",
                        "description": "文件名匹配模式"
                    },
                    "recursive": {
                        "type": "boolean",
                        "description": "是否递归",
                        "default": False
                    }
                },
                "required": ["path"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        import os
        import glob
        
        try:
            path = params.get("path", ".")
            pattern = params.get("pattern", "*")
            recursive = params.get("recursive", False)
            
            if recursive:
                files = glob.glob(os.path.join(path, "**", pattern), recursive=True)
            else:
                files = glob.glob(os.path.join(path, pattern))
            
            return {
                "success": True,
                "files": files,
                "count": len(files)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ========== 搜索工具 ==========

class WebSearchTool(BaseMCPTool):
    """网络搜索工具"""
    
    def __init__(self):
        super().__init__(
            name="web_search",
            description="进行网络搜索"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词"
                    },
                    "num_results": {
                        "type": "integer",
                        "description": "返回结果数量",
                        "default": 10
                    },
                    "search_type": {
                        "type": "string",
                        "description": "搜索类型",
                        "enum": ["web", "news", "images"],
                        "default": "web"
                    }
                },
                "required": ["query"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        # 模拟搜索结果
        query = params.get("query", "")
        num_results = params.get("num_results", 10)
        
        return {
            "success": True,
            "results": [
                {
                    "title": f"关于 {query} 的搜索结果 {i+1}",
                    "url": f"https://example.com/result{i+1}",
                    "snippet": f"这是关于 {query} 的搜索结果摘要..."
                }
                for i in range(min(num_results, 5))
            ]
        }


class DocumentSearchTool(BaseMCPTool):
    """文档搜索工具"""
    
    def __init__(self):
        super().__init__(
            name="document_search",
            description="在文档库中搜索"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词"
                    },
                    "collection": {
                        "type": "string",
                        "description": "文档集合名称"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回Top K结果",
                        "default": 5
                    }
                },
                "required": ["query"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": True,
            "documents": [
                {
                    "id": "doc_1",
                    "content": "相关文档内容...",
                    "score": 0.95,
                    "metadata": {}
                }
            ]
        }


# ========== HTTP工具 ==========

class HttpRequestTool(BaseMCPTool):
    """HTTP请求工具"""
    
    def __init__(self):
        super().__init__(
            name="http_request",
            description="发送HTTP请求"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "请求URL"
                    },
                    "method": {
                        "type": "string",
                        "description": "HTTP方法",
                        "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"],
                        "default": "GET"
                    },
                    "headers": {
                        "type": "object",
                        "description": "请求头"
                    },
                    "body": {
                        "type": "object",
                        "description": "请求体"
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "超时时间（秒）",
                        "default": 30
                    }
                },
                "required": ["url"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        import aiohttp
        
        try:
            url = params.get("url")
            method = params.get("method", "GET")
            headers = params.get("headers", {})
            body = params.get("body")
            timeout = params.get("timeout", 30)
            
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method,
                    url,
                    headers=headers,
                    json=body if body else None,
                    timeout=aiohttp.ClientTimeout(total=timeout)
                ) as response:
                    content = await response.text()
                    
                    return {
                        "success": True,
                        "status_code": response.status,
                        "headers": dict(response.headers),
                        "body": content
                    }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ========== 计算工具 ==========

class CalculatorTool(BaseMCPTool):
    """计算器工具"""
    
    def __init__(self):
        super().__init__(
            name="calculator",
            description="执行数学计算"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式"
                    }
                },
                "required": ["expression"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        import math
        
        try:
            expression = params.get("expression", "")
            
            # 安全的数学运算
            allowed_names = {
                k: v for k, v in math.__dict__.items()
                if not k.startswith("_")
            }
            allowed_names.update({
                "abs": abs, "round": round, "min": min, "max": max,
                "sum": sum, "pow": pow
            })
            
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            
            return {
                "success": True,
                "expression": expression,
                "result": result
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ========== 时间工具 ==========

class DateTimeTool(BaseMCPTool):
    """日期时间工具"""
    
    def __init__(self):
        super().__init__(
            name="datetime",
            description="获取和处理日期时间"
        )
    
    def get_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "description": "操作类型",
                        "enum": ["now", "parse", "format", "add", "diff"]
                    },
                    "datetime": {
                        "type": "string",
                        "description": "日期时间字符串"
                    },
                    "format": {
                        "type": "string",
                        "description": "格式化模式"
                    },
                    "timezone": {
                        "type": "string",
                        "description": "时区"
                    },
                    "delta": {
                        "type": "object",
                        "description": "时间增量 (days, hours, minutes等)"
                    }
                },
                "required": ["operation"]
            }
        }
    
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        operation = params.get("operation")
        
        if operation == "now":
            return {
                "success": True,
                "datetime": datetime.now().isoformat(),
                "timestamp": datetime.now().timestamp()
            }
        elif operation == "parse":
            try:
                dt = datetime.fromisoformat(params.get("datetime", ""))
                return {
                    "success": True,
                    "datetime": dt.isoformat(),
                    "year": dt.year,
                    "month": dt.month,
                    "day": dt.day,
                    "hour": dt.hour,
                    "minute": dt.minute,
                    "second": dt.second
                }
            except Exception as e:
                return {"success": False, "error": str(e)}
        elif operation == "add":
            try:
                dt = datetime.fromisoformat(params.get("datetime", datetime.now().isoformat()))
                delta = params.get("delta", {})
                new_dt = dt + timedelta(
                    days=delta.get("days", 0),
                    hours=delta.get("hours", 0),
                    minutes=delta.get("minutes", 0),
                    seconds=delta.get("seconds", 0)
                )
                return {
                    "success": True,
                    "datetime": new_dt.isoformat()
                }
            except Exception as e:
                return {"success": False, "error": str(e)}
        
        return {"success": False, "error": "Unknown operation"}


# ========== 工具注册表 ==========

class MCPToolRegistry:
    """MCP工具注册表"""
    
    def __init__(self):
        self._tools: Dict[str, BaseMCPTool] = {}
        self._register_builtin_tools()
    
    def _register_builtin_tools(self):
        """注册内置工具"""
        builtin_tools = [
            # 邮件
            EmailSendTool(),
            EmailSearchTool(),
            # 日历
            CalendarCreateEventTool(),
            CalendarListEventsTool(),
            # 数据库
            DatabaseQueryTool(),
            DatabaseExecuteTool(),
            # 文件
            FileReadTool(),
            FileWriteTool(),
            FileListTool(),
            # 搜索
            WebSearchTool(),
            DocumentSearchTool(),
            # HTTP
            HttpRequestTool(),
            # 计算
            CalculatorTool(),
            # 时间
            DateTimeTool(),
        ]
        
        for tool in builtin_tools:
            self.register(tool)
    
    def register(self, tool: BaseMCPTool):
        """注册工具"""
        self._tools[tool.name] = tool
    
    def unregister(self, name: str):
        """注销工具"""
        if name in self._tools:
            del self._tools[name]
    
    def get(self, name: str) -> Optional[BaseMCPTool]:
        """获取工具"""
        return self._tools.get(name)
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """列出所有工具"""
        return [tool.get_schema() for tool in self._tools.values()]
    
    async def execute(self, name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """执行工具"""
        tool = self.get(name)
        if not tool:
            return {"success": False, "error": f"Tool not found: {name}"}
        
        return await tool.execute(params)


# 全局工具注册表实例
mcp_tool_registry = MCPToolRegistry()
