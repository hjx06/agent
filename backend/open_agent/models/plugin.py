from sqlalchemy import Column, String, Text, Boolean, JSON, ForeignKey
from ..db.base import BaseModel

class Plugin(BaseModel):
    """插件模型，存储自定义工具/MCP 服务信息"""
    __tablename__ = "plugins"

    name = Column(String(100), unique=True, index=True)
    display_name = Column(String(100))
    description = Column(Text)
    icon = Column(String(255))
    version = Column(String(20), default="1.0.0")
    
    # 插件类型：mcp, custom_api, builtin
    plugin_type = Column(String(50), default="mcp")
    
    # 连接配置 (URL, API Key, Auth Type 等)
    config = Column(JSON, default={})
    
    # 工具定义 (JSON Schema 格式)
    tools = Column(JSON, default=[])
    
    is_active = Column(Boolean, default=True)
    is_public = Column(Boolean, default=False)
