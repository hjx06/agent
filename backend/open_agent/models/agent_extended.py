"""Agent version and migration models."""

from sqlalchemy import Column, String, Text, Integer, JSON, ForeignKey, Boolean, Enum, Float
from sqlalchemy.orm import relationship
import enum

from ..db.base import BaseModel


class AssetType(enum.Enum):
    """资产类型"""
    AGENT = "agent"
    WORKFLOW = "workflow"
    PLUGIN = "plugin"
    PROMPT = "prompt"
    KNOWLEDGE_BASE = "knowledge_base"
    TEMPLATE = "template"


class MigrationStatus(enum.Enum):
    """迁移状态"""
    PENDING = "pending"
    EXPORTING = "exporting"
    EXPORTED = "exported"
    IMPORTING = "importing"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentVersion(BaseModel):
    """Agent版本模型"""
    
    __tablename__ = "agent_versions"
    
    agent_id = Column(Integer, ForeignKey("agent_configs.id"), nullable=False, comment="Agent ID")
    version = Column(Integer, nullable=False, comment="版本号")
    version_label = Column(String(50), nullable=True, comment="版本标签")
    
    # 版本快照
    snapshot = Column(JSON, nullable=False, comment="配置快照")
    
    # 变更说明
    change_log = Column(Text, nullable=True, comment="变更说明")
    
    # 是否发布版本
    is_published = Column(Boolean, default=False, comment="是否已发布")
    
    # 创建者
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="创建者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "agent_id": self.agent_id,
            "version": self.version,
            "version_label": self.version_label,
            "snapshot": self.snapshot,
            "change_log": self.change_log,
            "is_published": self.is_published,
            "created_by": self.created_by,
            "created_at": self.created_at
        }


class AssetMigration(BaseModel):
    """资产迁移记录模型"""
    
    __tablename__ = "asset_migrations"
    
    name = Column(String(100), nullable=False, comment="迁移名称")
    description = Column(Text, nullable=True, comment="迁移描述")
    
    # 迁移类型
    migration_type = Column(String(20), nullable=False, comment="迁移类型: export/import")
    
    # 迁移状态
    status = Column(Enum(MigrationStatus), default=MigrationStatus.PENDING, comment="迁移状态")
    
    # 资产列表
    assets = Column(JSON, nullable=False, default=[], comment="资产列表")
    
    # 迁移包信息
    package_path = Column(String(500), nullable=True, comment="包路径")
    package_size = Column(Integer, nullable=True, comment="包大小(bytes)")
    
    # 源/目标环境
    source_env = Column(String(100), nullable=True, comment="源环境")
    target_env = Column(String(100), nullable=True, comment="目标环境")
    
    # 迁移结果
    result = Column(JSON, default={}, comment="迁移结果")
    error_message = Column(Text, nullable=True, comment="错误信息")
    
    # 执行者
    executed_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="执行者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "migration_type": self.migration_type,
            "status": self.status.value if self.status else None,
            "assets": self.assets,
            "package_path": self.package_path,
            "package_size": self.package_size,
            "source_env": self.source_env,
            "target_env": self.target_env,
            "result": self.result,
            "error_message": self.error_message,
            "executed_by": self.executed_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class MultiAgentConfig(BaseModel):
    """多智能体协同配置"""
    
    __tablename__ = "multi_agent_configs"
    
    name = Column(String(100), nullable=False, comment="配置名称")
    description = Column(Text, nullable=True, comment="描述")
    
    # 控制器Agent
    controller_agent_id = Column(Integer, ForeignKey("agent_configs.id"), nullable=True, comment="控制器Agent ID")
    
    # 子Agent列表
    sub_agents = Column(JSON, nullable=False, default=[], comment="子Agent配置列表")
    
    # 协同策略
    coordination_strategy = Column(String(50), default="sequential", comment="协同策略: sequential/parallel/hierarchical")
    
    # 路由规则
    routing_rules = Column(JSON, default=[], comment="路由规则")
    
    # 通信配置
    communication_config = Column(JSON, default={}, comment="通信配置")
    
    # 共享上下文
    shared_context = Column(JSON, default={}, comment="共享上下文配置")
    
    # 所有者
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, comment="所有者ID")
    
    is_active = Column(Boolean, default=True, comment="是否激活")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "controller_agent_id": self.controller_agent_id,
            "sub_agents": self.sub_agents,
            "coordination_strategy": self.coordination_strategy,
            "routing_rules": self.routing_rules,
            "communication_config": self.communication_config,
            "shared_context": self.shared_context,
            "owner_id": self.owner_id,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class SmartGuardrail(BaseModel):
    """智能护栏配置"""
    
    __tablename__ = "smart_guardrails"
    
    name = Column(String(100), nullable=False, comment="护栏名称")
    description = Column(Text, nullable=True, comment="描述")
    
    # 护栏类型
    guardrail_type = Column(String(50), nullable=False, comment="护栏类型: input/output/both")
    
    # 检查规则
    rules = Column(JSON, nullable=False, default=[], comment="检查规则列表")
    
    # 修复策略
    repair_strategies = Column(JSON, default=[], comment="修复策略")
    
    # 参数提取配置
    parameter_extraction = Column(JSON, default={}, comment="参数提取配置")
    
    # 阈值配置
    thresholds = Column(JSON, default={}, comment="阈值配置")
    
    # 是否启用
    is_enabled = Column(Boolean, default=True, comment="是否启用")
    
    # 所有者
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="所有者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "guardrail_type": self.guardrail_type,
            "rules": self.rules,
            "repair_strategies": self.repair_strategies,
            "parameter_extraction": self.parameter_extraction,
            "thresholds": self.thresholds,
            "is_enabled": self.is_enabled,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
