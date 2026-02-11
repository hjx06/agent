"""Industry Template Service - Pre-built templates for different industries."""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from sqlalchemy import select, update, func, and_, or_
from sqlalchemy.orm import Session
import json

from ..db.database import get_db
from ..models.industry_template import (
    IndustryTemplate, UserTemplateInstance,
    TemplateCategory, TemplateType, TemplateStatus
)
from ..utils.logger import get_logger

logger = get_logger("industry_template_service")


class IndustryTemplateService:
    """行业模板服务 - 管理预置行业模板"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========== 模板管理 ==========
    
    def create_template(
        self,
        name: str,
        description: str,
        industry: str,
        template_type: str = "agent",
        config: Dict[str, Any] = None,
        prompts: List[Dict[str, Any]] = None,
        workflows: List[Dict[str, Any]] = None,
        plugins: List[str] = None,
        sample_dialogues: List[Dict[str, Any]] = None,
        tags: List[str] = None,
        metadata: Dict[str, Any] = None,
        created_by: Optional[str] = None
    ) -> IndustryTemplate:
        """创建行业模板"""
        
        template = IndustryTemplate(
            name=name,
            description=description,
            industry=industry,
            template_type=template_type,
            config=config or {},
            prompts=prompts or [],
            workflows=workflows or [],
            plugins=plugins or [],
            sample_dialogues=sample_dialogues or [],
            tags=tags or [],
            metadata=metadata or {},
            status=TemplateStatus.DRAFT.value,
            version="1.0.0",
            usage_count=0,
            avg_rating=0,
            created_by=created_by
        )
        
        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)
        
        logger.info(f"Industry template created: {name}")
        return template
    
    def get_template(self, template_id: str) -> Optional[IndustryTemplate]:
        """获取模板详情"""
        result = self.db.execute(
            select(IndustryTemplate).where(IndustryTemplate.id == template_id)
        )
        return result.scalar_one_or_none()
    
    def list_templates(
        self,
        industry: Optional[str] = None,
        template_type: Optional[str] = None,
        status: Optional[str] = None,
        tags: Optional[List[str]] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[IndustryTemplate], int]:
        """列出模板"""
        
        query = select(IndustryTemplate)
        
        conditions = []
        if industry:
            conditions.append(IndustryTemplate.industry == industry)
        if template_type:
            conditions.append(IndustryTemplate.template_type == template_type)
        if status:
            conditions.append(IndustryTemplate.status == status)
        if search:
            conditions.append(
                or_(
                    IndustryTemplate.name.ilike(f"%{search}%"),
                    IndustryTemplate.description.ilike(f"%{search}%")
                )
            )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        count_query = select(func.count()).select_from(query.subquery())
        total = self.db.scalar(count_query)
        
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(IndustryTemplate.usage_count.desc())
        
        result = self.db.execute(query)
        templates = result.scalars().all()
        
        return list(templates), total or 0
    
    def update_template(
        self,
        template_id: str,
        updates: Dict[str, Any]
    ) -> Optional[IndustryTemplate]:
        """更新模板"""
        
        template = self.get_template(template_id)
        if not template:
            return None
        
        for key, value in updates.items():
            if hasattr(template, key):
                setattr(template, key, value)
        
        template.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(template)
        
        return template
    
    def delete_template(self, template_id: str) -> bool:
        """删除模板"""
        
        template = self.get_template(template_id)
        if not template:
            return False
        
        self.db.delete(template)
        self.db.commit()
        
        return True
    
    def publish_template(
        self,
        template_id: str,
        published_by: Optional[str] = None
    ) -> Optional[IndustryTemplate]:
        """发布模板"""
        
        template = self.get_template(template_id)
        if not template:
            return None
        
        # 验证模板
        validation = self.validate_template(template)
        if not validation["valid"]:
            raise ValueError(f"Template validation failed: {validation['errors']}")
        
        template.status = TemplateStatus.ACTIVE.value
        template.is_active = True
        
        self.db.commit()
        self.db.refresh(template)
        
        return template
    
    # ========== 模板应用 ==========
    
    def apply_template(
        self,
        template_id: str,
        user_id: str,
        customizations: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None
    ) -> Dict[str, Any]:
        """应用模板创建实例"""
        
        template = self.get_template(template_id)
        if not template:
            return {"error": "Template not found"}
        
        # 合并自定义配置
        config = self._merge_config(template.config, customizations)
        
        # 创建Agent配置
        from .agent_config import AgentConfigService
        agent_service = AgentConfigService(self.db)
        
        agent_config = agent_service.create_agent(
            name=name or f"{template.name} - {user_id[:8]}",
            description=template.description,
            config=config,
            created_by=user_id
        )
        
        # 创建用户模板实例
        instance = UserTemplateInstance(
            template_id=template_id,
            user_id=user_id,
            agent_id=str(agent_config.id),
            customizations=customizations or {},
            status="active"
        )
        
        self.db.add(instance)
        
        # 更新使用次数
        template.usage_count += 1
        
        self.db.commit()
        self.db.refresh(instance)
        
        # 应用提示词
        created_prompts = self._apply_prompts(
            template.prompts,
            str(agent_config.id),
            user_id
        )
        
        # 应用工作流
        created_workflows = self._apply_workflows(
            template.workflows,
            str(agent_config.id),
            user_id
        )
        
        return {
            "success": True,
            "agent_id": str(agent_config.id),
            "instance_id": str(instance.id),
            "prompts_created": len(created_prompts),
            "workflows_created": len(created_workflows),
            "plugins_enabled": len(template.plugins or [])
        }
    
    def _apply_prompts(
        self,
        prompts: List[Dict[str, Any]],
        agent_id: str,
        user_id: str
    ) -> List[str]:
        """应用提示词模板"""
        
        from .enhanced_prompt_service import EnhancedPromptService
        prompt_service = EnhancedPromptService(self.db)
        
        created_ids = []
        
        for prompt_data in prompts:
            prompt = prompt_service.create_prompt(
                name=prompt_data.get("name", "Untitled"),
                content=prompt_data.get("content", ""),
                description=prompt_data.get("description", ""),
                category=prompt_data.get("category", "general"),
                variables=prompt_data.get("variables"),
                agent_id=agent_id,
                created_by=user_id
            )
            created_ids.append(str(prompt.id))
        
        return created_ids
    
    def _apply_workflows(
        self,
        workflows: List[Dict[str, Any]],
        agent_id: str,
        user_id: str
    ) -> List[str]:
        """应用工作流模板"""
        
        from ..models.workflow import Workflow
        
        created_ids = []
        
        for workflow_data in workflows:
            workflow = Workflow(
                name=workflow_data.get("name", "Untitled"),
                description=workflow_data.get("description", ""),
                workflow_data={
                    "nodes": workflow_data.get("nodes", []),
                    "edges": workflow_data.get("edges", [])
                },
                agent_id=int(agent_id) if agent_id else None,
                created_by=int(user_id) if user_id else None,
                is_active=True
            )
            self.db.add(workflow)
            self.db.commit()
            self.db.refresh(workflow)
            created_ids.append(str(workflow.id))
        
        return created_ids
    
    def _merge_config(
        self,
        base_config: Dict[str, Any],
        customizations: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """合并配置"""
        
        if not customizations:
            return base_config.copy()
        
        result = base_config.copy()
        
        for key, value in customizations.items():
            if isinstance(value, dict) and key in result and isinstance(result[key], dict):
                result[key] = {**result[key], **value}
            else:
                result[key] = value
        
        return result
    
    # ========== 模板验证 ==========
    
    def validate_template(
        self,
        template: IndustryTemplate
    ) -> Dict[str, Any]:
        """验证模板"""
        
        errors = []
        warnings = []
        
        # 基础验证
        if not template.name:
            errors.append("Template name is required")
        
        if not template.industry:
            errors.append("Industry is required")
        
        if not template.config:
            warnings.append("Template has no configuration")
        
        # 验证提示词
        for i, prompt in enumerate(template.prompts or []):
            if not prompt.get("content"):
                errors.append(f"Prompt {i} has no content")
        
        # 验证工作流
        for i, workflow in enumerate(template.workflows or []):
            if not workflow.get("nodes"):
                warnings.append(f"Workflow {i} has no nodes")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    # ========== 模板推荐 ==========
    
    def get_recommended_templates(
        self,
        user_id: Optional[str] = None,
        industry: Optional[str] = None,
        limit: int = 10
    ) -> List[IndustryTemplate]:
        """获取推荐模板"""
        
        query = select(IndustryTemplate).where(
            IndustryTemplate.is_active == True
        )
        
        if industry:
            query = query.where(IndustryTemplate.industry == industry)
        
        # 按使用次数和评分排序
        query = query.order_by(
            IndustryTemplate.usage_count.desc(),
            IndustryTemplate.avg_rating.desc()
        ).limit(limit)
        
        result = self.db.execute(query)
        return list(result.scalars().all())
    
    def get_templates_by_industry(
        self,
        industry: str
    ) -> List[IndustryTemplate]:
        """按行业获取模板"""
        
        result = self.db.execute(
            select(IndustryTemplate).where(
                and_(
                    IndustryTemplate.industry == industry,
                    IndustryTemplate.is_active == True
                )
            ).order_by(IndustryTemplate.usage_count.desc())
        )
        
        return list(result.scalars().all())
    
    def get_industry_categories(self) -> List[Dict[str, Any]]:
        """获取行业分类"""
        
        categories = [
            {
                "id": "customer_service",
                "name": "客户服务",
                "description": "智能客服、FAQ问答、投诉处理",
                "icon": "headset"
            },
            {
                "id": "sales",
                "name": "销售助手",
                "description": "产品推荐、销售咨询、订单处理",
                "icon": "shopping-cart"
            },
            {
                "id": "education",
                "name": "教育培训",
                "description": "知识问答、学习辅导、考试练习",
                "icon": "book"
            },
            {
                "id": "healthcare",
                "name": "医疗健康",
                "description": "健康咨询、症状分析、用药指导",
                "icon": "heart"
            },
            {
                "id": "finance",
                "name": "金融服务",
                "description": "理财咨询、风险评估、账户查询",
                "icon": "dollar-sign"
            },
            {
                "id": "legal",
                "name": "法律咨询",
                "description": "法律问答、合同审核、案例分析",
                "icon": "scale"
            },
            {
                "id": "hr",
                "name": "人力资源",
                "description": "招聘助手、员工服务、培训管理",
                "icon": "users"
            },
            {
                "id": "it_support",
                "name": "IT支持",
                "description": "技术支持、故障排查、软件咨询",
                "icon": "monitor"
            },
            {
                "id": "marketing",
                "name": "营销推广",
                "description": "内容创作、广告文案、市场分析",
                "icon": "megaphone"
            },
            {
                "id": "general",
                "name": "通用助手",
                "description": "通用对话、任务助手、信息查询",
                "icon": "message-circle"
            }
        ]
        
        # 统计每个分类的模板数量
        for category in categories:
            count = self.db.scalar(
                select(func.count()).where(
                    and_(
                        IndustryTemplate.industry == category["id"],
                        IndustryTemplate.is_active == True
                    )
                )
            )
            category["template_count"] = count or 0
        
        return categories
    
    # ========== 用户实例管理 ==========
    
    def get_user_instances(
        self,
        user_id: str,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[UserTemplateInstance], int]:
        """获取用户的模板实例"""
        
        query = select(UserTemplateInstance).where(
            UserTemplateInstance.user_id == user_id
        )
        
        count_query = select(func.count()).select_from(query.subquery())
        total = self.db.scalar(count_query)
        
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(UserTemplateInstance.created_at.desc())
        
        result = self.db.execute(query)
        instances = result.scalars().all()
        
        return list(instances), total or 0
    
    def rate_template(
        self,
        template_id: str,
        user_id: str,
        rating: float,
        comment: Optional[str] = None
    ) -> Optional[IndustryTemplate]:
        """评价模板"""
        
        template = self.get_template(template_id)
        if not template:
            return None
        
        # 更新平均评分
        total_rating = template.avg_rating * template.usage_count + rating
        template.avg_rating = total_rating / (template.usage_count + 1)
        
        self.db.commit()
        self.db.refresh(template)
        
        return template
    
    # ========== 模板导入导出 ==========
    
    def export_template(
        self,
        template_id: str
    ) -> Optional[Dict[str, Any]]:
        """导出模板"""
        
        template = self.get_template(template_id)
        if not template:
            return None
        
        return {
            "version": "1.0",
            "exported_at": datetime.utcnow().isoformat(),
            "template": {
                "name": template.name,
                "description": template.description,
                "industry": template.industry,
                "template_type": template.template_type,
                "config": template.config,
                "prompts": template.prompts,
                "workflows": template.workflows,
                "plugins": template.plugins,
                "sample_dialogues": template.sample_dialogues,
                "tags": template.tags,
                "metadata": template.metadata
            }
        }
    
    def import_template(
        self,
        data: Dict[str, Any],
        created_by: Optional[str] = None
    ) -> IndustryTemplate:
        """导入模板"""
        
        template_data = data.get("template", {})
        
        return self.create_template(
            name=template_data.get("name", "Imported Template"),
            description=template_data.get("description", ""),
            industry=template_data.get("industry", "general"),
            template_type=template_data.get("template_type", "agent"),
            config=template_data.get("config"),
            prompts=template_data.get("prompts"),
            workflows=template_data.get("workflows"),
            plugins=template_data.get("plugins"),
            sample_dialogues=template_data.get("sample_dialogues"),
            tags=template_data.get("tags"),
            metadata=template_data.get("metadata"),
            created_by=created_by
        )


# 服务实例获取函数
def get_industry_template_service() -> IndustryTemplateService:
    """获取行业模板服务实例"""
    for db in get_db():
        return IndustryTemplateService(db)


