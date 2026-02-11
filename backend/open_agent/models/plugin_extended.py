"""Extended plugin model with full lifecycle management."""

from sqlalchemy import Column, String, Text, Boolean, JSON, Integer, Float, Enum, ForeignKey, DateTime
from sqlalchemy.orm import relationship
import enum
from datetime import datetime

from ..db.base import BaseModel


class PluginStatus(enum.Enum):
    """插件状态"""
    DRAFT = "draft"            # 草稿
    ACTIVE = "active"          # 激活
    INACTIVE = "inactive"      # 停用
    PUBLISHED = "published"    # 已发布
    DEPRECATED = "deprecated"  # 已废弃
    DISABLED = "disabled"      # 已禁用


class PluginCategory(enum.Enum):
    """插件分类"""
    TOOLS = "tools"
    SEARCH = "search"
    DATABASE = "database"
    COMMUNICATION = "communication"
    UTILITIES = "utilities"
    SOCIAL = "social"
    FINANCE = "finance"
    AI = "ai"
    OTHER = "other"


class PluginType(enum.Enum):
    """插件类型"""
    MCP = "mcp"                  # MCP服务
    HTTP_API = "http_api"        # HTTP API
    BUILTIN = "builtin"          # 内置插件
    CUSTOM = "custom"            # 自定义插件
    LANGCHAIN_TOOL = "langchain_tool"  # LangChain工具


class AuthType(enum.Enum):
    """鉴权类型"""
    NONE = "none"              # 无鉴权
    API_KEY = "api_key"        # API Key
    OAUTH2 = "oauth2"          # OAuth2
    BASIC = "basic"            # Basic Auth
    BEARER = "bearer"          # Bearer Token
    CUSTOM = "custom"          # 自定义


class PluginExtended(BaseModel):
    """增强型插件模型，支持完整生命周期管理"""
    
    __tablename__ = "plugins_extended"
    
    # 基本信息
    name = Column(String(100), unique=True, index=True, nullable=False, comment="插件名称")
    display_name = Column(String(100), nullable=True, comment="显示名称")
    description = Column(Text, nullable=True, comment="插件描述")
    icon = Column(String(255), nullable=True, comment="图标URL")
    category = Column(String(50), nullable=True, comment="分类")
    
    # 状态和版本
    status = Column(String(20), default="draft", comment="状态")
    version = Column(String(20), default="1.0.0", comment="版本号")
    is_active = Column(Boolean, default=True, comment="是否激活")
    
    # 配置
    config = Column(JSON, default={}, comment="配置快照")
    tools = Column(JSON, default=[], comment="工具列表")
    
    # 鉴权
    auth_type = Column(String(20), default="none", comment="鉴权类型")
    auth_config = Column(JSON, default={}, comment="鉴权配置")
    
    # 限制
    rate_limit = Column(JSON, default={}, comment="速率限制")
    
    # 统计
    execution_count = Column(Integer, default=0, comment="执行次数")
    success_count = Column(Integer, default=0, comment="成功次数")
    avg_latency_ms = Column(Float, default=0.0, comment="平均延迟")
    
    # 生命周期时间
    published_at = Column(DateTime, nullable=True, comment="发布时间")
    deprecated_at = Column(DateTime, nullable=True, comment="废弃时间")
    deprecated_reason = Column(Text, nullable=True, comment="废弃原因")
    
    # 所有者
    created_by = Column(String(50), nullable=True, comment="创建者")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="主要所有者ID")
    
    # 原有字段兼容 (如有必要)
    call_count = Column(Integer, default=0, comment="调用次数(兼容)")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "icon": self.icon,
            "category": self.category,
            "version": self.version,
            "status": self.status,
            "is_active": self.is_active,
            "config": self.config,
            "tools": self.tools,
            "auth_type": self.auth_type,
            "auth_config": self.auth_config,
            "rate_limit": self.rate_limit,
            "execution_count": self.execution_count,
            "success_count": self.success_count,
            "avg_latency_ms": self.avg_latency_ms,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "deprecated_at": self.deprecated_at.isoformat() if self.deprecated_at else None,
            "deprecated_reason": self.deprecated_reason,
            "created_by": self.created_by,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class PluginExecution(BaseModel):
    """插件调用记录"""
    
    __tablename__ = "plugin_executions"
    
    plugin_id = Column(String(50), nullable=False, comment="插件ID")
    tool_name = Column(String(100), nullable=False, comment="工具名称")
    
    # 调用信息
    input_data = Column(JSON, default={}, comment="输入参数")
    output_data = Column(JSON, default={}, comment="输出结果")
    
    # 执行状态
    success = Column(Boolean, default=True, comment="是否成功")
    error = Column(Text, nullable=True, comment="错误信息")
    
    # 性能数据
    latency_ms = Column(Float, nullable=True, comment="响应时间(ms)")
    
    # 调用者
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="调用者ID")
    agent_id = Column(String(50), nullable=True, comment="调用的Agent ID")
    workflow_id = Column(String(50), nullable=True, comment="调用的工作流ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "plugin_id": self.plugin_id,
            "tool_name": self.tool_name,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "success": self.success,
            "error": self.error,
            "latency_ms": self.latency_ms,
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "workflow_id": self.workflow_id,
            "created_at": self.created_at
        }


class PluginVersion(BaseModel):
    """插件版本历史"""
    
    __tablename__ = "plugin_versions"
    
    plugin_id = Column(String(50), nullable=False, comment="插件ID")
    version = Column(String(50), nullable=False, comment="版本号")
    
    # 配置快照
    config_snapshot = Column(JSON, nullable=False, default={}, comment="配置快照")
    tools_snapshot = Column(JSON, nullable=False, default=[], comment="工具快照")
    
    # 版本说明
    notes = Column(Text, nullable=True, comment="版本说明")
    
    # 创建者
    created_by = Column(String(50), nullable=True, comment="创建者")
    
    def to_dict(self):
        return {
            "id": self.id,
            "plugin_id": self.plugin_id,
            "version": self.version,
            "config_snapshot": self.config_snapshot,
            "tools_snapshot": self.tools_snapshot,
            "notes": self.notes,
            "created_by": self.created_by,
            "created_at": self.created_at
        }
