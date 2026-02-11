"""Industry template models for pre-built agent applications."""

from sqlalchemy import Column, String, Text, Integer, JSON, Boolean, Enum, Float
import enum

from ..db.base import BaseModel


class TemplateCategory(enum.Enum):
    """模板分类"""
    CUSTOMER_SERVICE = "customer_service"      # 客服
    SALES = "sales"                            # 销售
    EDUCATION = "education"                    # 教育
    HEALTHCARE = "healthcare"                  # 医疗健康
    FINANCE = "finance"                        # 金融
    LEGAL = "legal"                            # 法律
    HR = "hr"                                  # 人力资源
    IT_SUPPORT = "it_support"                  # IT支持
    MARKETING = "marketing"                    # 营销
    RESEARCH = "research"                      # 研究
    GENERAL = "general"                        # 通用


class TemplateType(enum.Enum):
    """模板类型"""
    AGENT = "agent"                # Agent应用模板
    WORKFLOW = "workflow"          # 工作流模板
    PROMPT = "prompt"              # 提示词模板
    PLUGIN_COMBO = "plugin_combo"  # 插件组合模板


class TemplateStatus(enum.Enum):
    """模板状态"""
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"
    FEATURED = "featured"


class IndustryTemplate(BaseModel):
    """行业模板模型"""
    
    __tablename__ = "industry_templates"
    
    name = Column(String(100), nullable=False, index=True, comment="模板名称")
    display_name = Column(String(100), nullable=False, comment="显示名称")
    description = Column(Text, nullable=True, comment="模板描述")
    
    # 模板分类
    category = Column(Enum(TemplateCategory), default=TemplateCategory.GENERAL, comment="行业分类")
    industry = Column(String(50), nullable=True, index=True, comment="行业标识")
    template_type = Column(Enum(TemplateType), default=TemplateType.AGENT, comment="模板类型")
    status = Column(String(20), default="published", comment="模板状态")
    
    # 模板内容
    content = Column(JSON, nullable=False, default={}, comment="模板内容")
    
    # 预览和示例
    preview_config = Column(JSON, default={}, comment="预览配置")
    example_conversations = Column(JSON, default=[], comment="示例对话")
    
    # 标签和搜索
    tags = Column(JSON, default=[], comment="标签列表")
    keywords = Column(JSON, default=[], comment="搜索关键词")
    
    # 使用统计
    usage_count = Column(Integer, default=0, comment="使用次数")
    rating = Column(Integer, default=0, comment="评分")
    avg_rating = Column(Float, default=0.0, comment="平均评分")
    
    # 状态
    is_active = Column(Boolean, default=True, comment="是否激活")
    is_featured = Column(Boolean, default=False, comment="是否推荐")
    
    # 版本
    version = Column(String(20), default="1.0.0", comment="版本号")
    
    # 图标和封面
    icon = Column(String(255), nullable=True, comment="图标")
    cover_image = Column(String(255), nullable=True, comment="封面图")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "category": self.category.value if self.category else None,
            "industry": self.industry,
            "status": self.status,
            "template_type": self.template_type.value if self.template_type else None,
            "content": self.content,
            "preview_config": self.preview_config,
            "example_conversations": self.example_conversations,
            "tags": self.tags,
            "keywords": self.keywords,
            "usage_count": self.usage_count,
            "rating": self.rating,
            "avg_rating": self.avg_rating,
            "is_active": self.is_active,
            "is_featured": self.is_featured,
            "version": self.version,
            "icon": self.icon,
            "cover_image": self.cover_image,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


class UserTemplateInstance(BaseModel):
    """用户基于模板创建的实例"""
    
    __tablename__ = "user_template_instances"
    
    template_id = Column(Integer, nullable=False, comment="源模板ID")
    user_id = Column(Integer, nullable=False, comment="用户ID")
    
    # 实例化后的资源ID
    agent_id = Column(Integer, nullable=True, comment="生成的Agent ID")
    workflow_id = Column(Integer, nullable=True, comment="生成的工作流ID")
    
    # 用户自定义配置
    custom_config = Column(JSON, default={}, comment="自定义配置")
    
    def to_dict(self):
        return {
            "id": self.id,
            "template_id": self.template_id,
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "workflow_id": self.workflow_id,
            "custom_config": self.custom_config,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
