"""Enhanced prompt template model with evaluation support."""

from sqlalchemy import Column, String, Text, Integer, JSON, ForeignKey, Boolean, Float, Enum
from sqlalchemy.orm import relationship
import enum

from ..db.base import BaseModel


class PromptCategory(enum.Enum):
    """提示词分类"""
    GENERAL = "general"        # 通用
    SYSTEM = "system"          # 系统提示词
    TASK = "task"              # 任务提示词
    PERSONA = "persona"        # 角色设定
    INSTRUCTION = "instruction"  # 指令
    EXAMPLE = "example"        # 示例
    CHAIN = "chain"            # 链式提示词


class PromptStatus(enum.Enum):
    """提示词状态"""
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class PromptTemplateExtended(BaseModel):
    """增强型提示词模板模型"""
    
    __tablename__ = "prompt_templates_extended"
    
    # 基本信息
    name = Column(String(100), index=True, nullable=False, comment="模板名称")
    display_name = Column(String(100), nullable=True, comment="显示名称")
    description = Column(Text, nullable=True, comment="模板描述")
    
    # 内容
    content = Column(Text, nullable=False, comment="提示词内容")
    
    # 分类和标签
    category = Column(Enum(PromptCategory), default=PromptCategory.TASK, comment="分类")
    tags = Column(JSON, default=[], comment="标签列表")
    
    # 变量定义
    variables = Column(JSON, default=[], comment="变量定义列表")
    
    # 版本控制
    version = Column(Integer, default=1, comment="版本号")
    parent_id = Column(Integer, ForeignKey("prompt_templates_extended.id"), nullable=True, comment="父版本ID")
    is_latest = Column(Boolean, default=True, comment="是否最新版本")
    
    # 状态
    status = Column(Enum(PromptStatus), default=PromptStatus.DRAFT, comment="状态")
    
    # 评估指标
    avg_score = Column(Float, nullable=True, comment="平均评分")
    avg_rating = Column(Float, default=0.0, comment="平均星级")
    usage_count = Column(Integer, default=0, comment="使用次数")
    success_rate = Column(Float, nullable=True, comment="成功率")
    
    # 优化历史
    optimization_history = Column(JSON, default=[], comment="优化历史")
    
    # 关联信息
    agent_id = Column(Integer, ForeignKey("agent_configs.id"), nullable=True, comment="关联Agent ID")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="创建者ID")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="所有者ID")
    
    # 是否公开
    is_public = Column(Boolean, default=False, comment="是否公开")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "content": self.content,
            "category": self.category.value if self.category else None,
            "tags": self.tags,
            "variables": self.variables,
            "version": self.version,
            "parent_id": self.parent_id,
            "is_latest": self.is_latest,
            "status": self.status.value if self.status else None,
            "avg_score": self.avg_score,
            "avg_rating": self.avg_rating,
            "usage_count": self.usage_count,
            "success_rate": self.success_rate,
            "optimization_history": self.optimization_history,
            "agent_id": self.agent_id,
            "created_by": self.created_by,
            "owner_id": self.owner_id,
            "is_public": self.is_public,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class PromptTestCase(BaseModel):
    """提示词测试用例"""
    
    __tablename__ = "prompt_test_cases"
    
    name = Column(String(100), nullable=False, comment="用例名称")
    description = Column(Text, nullable=True, comment="用例描述")
    
    # 输入变量值
    input_variables = Column(JSON, nullable=False, default={}, comment="输入变量")
    
    # 期望输出
    expected_output = Column(Text, nullable=True, comment="期望输出")
    expected_keywords = Column(JSON, default=[], comment="期望关键词")
    
    # 评估标准
    evaluation_criteria = Column(JSON, default={}, comment="评估标准")
    
    # 分组
    group = Column(String(50), nullable=True, comment="用例分组")
    
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="所有者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "input_variables": self.input_variables,
            "expected_output": self.expected_output,
            "expected_keywords": self.expected_keywords,
            "evaluation_criteria": self.evaluation_criteria,
            "group": self.group,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class PromptVersion(BaseModel):
    """提示词版本历史"""
    
    __tablename__ = "prompt_versions"
    
    prompt_id = Column(Integer, ForeignKey("prompt_templates_extended.id"), nullable=False, comment="提示词ID")
    version = Column(Integer, nullable=False, comment="版本号")
    content = Column(Text, nullable=False, comment="版本内容")
    variables = Column(JSON, nullable=True, comment="版本变量配置")
    
    # 变更说明
    change_log = Column(Text, nullable=True, comment="变更说明")
    
    # 创建者
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="创建者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "prompt_id": self.prompt_id,
            "version": self.version,
            "content": self.content,
            "variables": self.variables,
            "change_log": self.change_log,
            "created_by": self.created_by,
            "created_at": self.created_at
        }


class PromptOptimizationHistory(BaseModel):
    """提示词优化记录"""
    
    __tablename__ = "prompt_optimization_history"
    
    prompt_id = Column(Integer, ForeignKey("prompt_templates_extended.id"), nullable=False, comment="提示词ID")
    
    # 优化前后的内容
    old_content = Column(Text, nullable=False, comment="优化前内容")
    new_content = Column(Text, nullable=False, comment="优化后内容")
    
    # 优化方法和反馈
    method = Column(String(50), nullable=True, comment="优化方法")
    feedback = Column(Text, nullable=True, comment="用户反馈/自动反馈")
    
    # 变化指标
    score_change = Column(Float, default=0.0, comment="评分变化")
    
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, comment="创建者ID")
    
    def to_dict(self):
        return {
            "id": self.id,
            "prompt_id": self.prompt_id,
            "old_content": self.old_content,
            "new_content": self.new_content,
            "method": self.method,
            "feedback": self.feedback,
            "score_change": self.score_change,
            "created_by": self.created_by,
            "created_at": self.created_at
        }
