"""MCP Server Model - 自定义 MCP 服务器数据模型"""

from sqlalchemy import Column, Integer, String, Text, DateTime, JSON
from datetime import datetime
from ..db.base import BaseModel


class MCPServer(BaseModel):
    """MCP 服务器模型"""
    __tablename__ = "mcp_servers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), nullable=False, comment="服务器名称")
    url = Column(String(500), nullable=False, comment="服务器URL")
    description = Column(Text, nullable=True, comment="服务器描述")
    transport = Column(String(50), default="http", comment="传输协议: stdio, sse, http")
    auth_type = Column(String(50), nullable=True, comment="认证类型")
    auth_credentials = Column(Text, nullable=True, comment="认证凭据")
    tools = Column(JSON, nullable=True, comment="工具列表 JSON")
    status = Column(String(50), default="connected", comment="服务器状态")
    created_at = Column(DateTime, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "description": self.description,
            "transport": self.transport,
            "auth_type": self.auth_type,
            "status": self.status,
            "tools": self.tools or [],
            "tools_count": len(self.tools) if self.tools else 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
