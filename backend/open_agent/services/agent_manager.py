"""Agent Application Management Service.

应用列表管理服务：支持展示、删除、复制、搜索等多维度管理操作。
确保 Agent 应用在全生命周期内的灵活运维。
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc

from ..models.agent_config import AgentConfig
from ..models.knowledge_base import KnowledgeBase
from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("agent_manager")


class AgentStatus(str, Enum):
    """Agent 状态"""
    DRAFT = "draft"
    ACTIVE = "active"
    PUBLISHED = "published"
    ARCHIVED = "archived"
    DEPRECATED = "deprecated"


class SortField(str, Enum):
    """排序字段"""
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    NAME = "name"
    VERSION = "version"


class SortOrder(str, Enum):
    """排序顺序"""
    ASC = "asc"
    DESC = "desc"


class AgentFilter(BaseModel):
    """Agent 筛选条件"""
    search: Optional[str] = None
    status: Optional[AgentStatus] = None
    agent_type: Optional[str] = None
    is_published: Optional[bool] = None
    is_active: Optional[bool] = None
    model_name: Optional[str] = None
    tags: Optional[List[str]] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


class PaginationParams(BaseModel):
    """分页参数"""
    page: int = 1
    page_size: int = 20
    sort_by: SortField = SortField.UPDATED_AT
    sort_order: SortOrder = SortOrder.DESC


class AgentListItem(BaseModel):
    """Agent 列表项"""
    id: int
    name: str
    description: Optional[str] = None
    version: int
    version_label: Optional[str] = None
    agent_type: str
    category: str  # 前端映射
    status: str    # 前端映射
    model_name: str
    is_active: bool
    is_published: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime
    # 扩展字段
    system_prompt: Optional[str] = None
    user_prompt: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2048
    opening_remarks: Optional[str] = None
    # 统计信息
    version_count: int = 1
    tool_count: int = 0
    knowledge_bases: List[Dict[str, Any]] = []
    conversation_count: int = 0
    satisfaction_rate: float = 0.0
    avg_response_time: float = 0.0
    active_users: int = 0


class AgentListResponse(BaseModel):
    """Agent 列表响应"""
    items: List[AgentListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool


class AgentManagementService:
    """Agent 应用管理服务
    
    功能：
    1. 列表展示（分页、排序）
    2. 搜索过滤
    3. 批量操作
    4. 复制/克隆
    5. 软删除/归档
    6. 导入/导出
    7. 统计信息
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
    
    # ==================== 列表与搜索 ====================
    
    def list_agents(
        self,
        filter_params: AgentFilter = None,
        pagination: PaginationParams = None
    ) -> AgentListResponse:
        """获取 Agent 列表（支持筛选、分页、排序）"""
        filter_params = filter_params or AgentFilter()
        pagination = pagination or PaginationParams()
        
        # 基础查询 - 只获取根配置（parent_id 为空）
        query = self.db.query(AgentConfig).filter(AgentConfig.parent_id == None)
        
        # 应用筛选条件
        query = self._apply_filters(query, filter_params)
        
        # 获取总数
        total = query.count()
        
        # 应用排序
        query = self._apply_sorting(query, pagination.sort_by, pagination.sort_order)
        
        # 应用分页
        offset = (pagination.page - 1) * pagination.page_size
        agents = query.offset(offset).limit(pagination.page_size).all()
        
        # 转换为列表项
        items = []
        for agent in agents:
            kb_ids = agent.knowledge_base_ids or []
            kb_list = []
            if kb_ids:
                kb_list = [
                    {
                        "id": kb.id,
                        "name": kb.name,
                        "description": kb.description
                    }
                    for kb in self.db.query(KnowledgeBase).filter(KnowledgeBase.id.in_(kb_ids)).all()
                ]
            # 计算版本数
            version_count = self.db.query(AgentConfig).filter(
                or_(
                    AgentConfig.id == agent.id,
                    AgentConfig.parent_id == agent.id
                )
            ).count()
            
            items.append(AgentListItem(
                id=agent.id,
                name=agent.name,
                description=agent.description,
                version=agent.version,
                version_label=agent.version_label,
                agent_type=agent.agent_type or "single",
                category=agent.agent_type or "customer_service",
                status="active" if agent.is_active else "inactive",
                model_name=agent.model_name or "gpt-3.5-turbo",
                is_active=agent.is_active,
                is_published=agent.is_published,
                is_default=agent.is_default,
                created_at=agent.created_at,
                updated_at=agent.updated_at,
                system_prompt=agent.system_message,
                user_prompt=agent.user_prompt or "",
                temperature=agent.temperature,
                max_tokens=agent.max_tokens,
                opening_remarks=agent.opening_remarks,
                version_count=version_count,
                tool_count=len(agent.enabled_tools or []),
                knowledge_bases=kb_list,
                conversation_count=0,
                satisfaction_rate=0.0,
                avg_response_time=0.0,
                active_users=0
            ))
        
        total_pages = (total + pagination.page_size - 1) // pagination.page_size
        
        return AgentListResponse(
            items=items,
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=total_pages,
            has_next=pagination.page < total_pages,
            has_prev=pagination.page > 1
        )
    
    def _apply_filters(self, query, filter_params: AgentFilter):
        """应用筛选条件"""
        if filter_params.search:
            search_term = f"%{filter_params.search}%"
            query = query.filter(
                or_(
                    AgentConfig.name.ilike(search_term),
                    AgentConfig.description.ilike(search_term),
                    AgentConfig.system_message.ilike(search_term)
                )
            )
        
        if filter_params.agent_type:
            query = query.filter(AgentConfig.agent_type == filter_params.agent_type)
        
        if filter_params.is_published is not None:
            query = query.filter(AgentConfig.is_published == filter_params.is_published)
        
        if filter_params.is_active is not None:
            query = query.filter(AgentConfig.is_active == filter_params.is_active)
        
        if filter_params.model_name:
            query = query.filter(AgentConfig.model_name == filter_params.model_name)
        
        if filter_params.created_after:
            query = query.filter(AgentConfig.created_at >= filter_params.created_after)
        
        if filter_params.created_before:
            query = query.filter(AgentConfig.created_at <= filter_params.created_before)
        
        return query
    
    def _apply_sorting(self, query, sort_by: SortField, sort_order: SortOrder):
        """应用排序"""
        sort_column = {
            SortField.CREATED_AT: AgentConfig.created_at,
            SortField.UPDATED_AT: AgentConfig.updated_at,
            SortField.NAME: AgentConfig.name,
            SortField.VERSION: AgentConfig.version
        }.get(sort_by, AgentConfig.updated_at)
        
        if sort_order == SortOrder.DESC:
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(sort_column)
        
        return query
    
    def search_agents(self, keyword: str, limit: int = 10) -> List[Dict[str, Any]]:
        """快速搜索 Agent"""
        search_term = f"%{keyword}%"
        
        agents = self.db.query(AgentConfig).filter(
            and_(
                AgentConfig.parent_id == None,
                or_(
                    AgentConfig.name.ilike(search_term),
                    AgentConfig.description.ilike(search_term)
                )
            )
        ).limit(limit).all()
        
        return [
            {
                "id": a.id,
                "name": a.name,
                "description": a.description[:100] if a.description else "",
                "is_active": a.is_active
            }
            for a in agents
        ]
    
    # ==================== CRUD 操作 ====================
    
    def create_agent(self, agent_data: Dict[str, Any]) -> AgentConfig:
        """创建基础 Agent"""
        # 移除前端特有及内部字段
        for field in ["id", "created_at", "updated_at", "category", "status", "avatar", 
                      "conversation_count", "satisfaction_rate", "avg_response_time", 
                      "active_users", "knowledge_bases", "version_count", "tool_count"]:
            agent_data.pop(field, None)

        kb_ids = agent_data.pop("knowledge_base_ids", None)
        if kb_ids is None and isinstance(agent_data.get("knowledge_bases"), list):
            kb_ids = [kb.get("id") for kb in agent_data.get("knowledge_bases", []) if kb.get("id") is not None]
        if kb_ids is not None:
            agent_data["knowledge_base_ids"] = kb_ids
            
        # 设置默认值
        if "version" not in agent_data:
            agent_data["version"] = 1
        if "version_label" not in agent_data:
            agent_data["version_label"] = "v1.0.0"
        
        # 字段名转换
        if "system_prompt" in agent_data:
            agent_data["system_message"] = agent_data.pop("system_prompt")
            
        new_agent = AgentConfig(**agent_data)
        self.db.add(new_agent)
        self.db.commit()
        self.db.refresh(new_agent)
        
        logger.info(f"New agent created: {new_agent.name} (ID: {new_agent.id})")
        return new_agent

    def update_agent(self, agent_id: int, agent_data: Dict[str, Any]) -> AgentConfig:
        """更新 Agent 基础信息"""
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
            
        # 移除前端特有及内部字段
        for field in ["id", "created_at", "updated_at", "category", "status", "avatar", 
                      "conversation_count", "satisfaction_rate", "avg_response_time", 
                      "active_users", "knowledge_bases", "version_count", "tool_count", "version"]:
            agent_data.pop(field, None)

        kb_ids = agent_data.pop("knowledge_base_ids", None)
        if kb_ids is None and isinstance(agent_data.get("knowledge_bases"), list):
            kb_ids = [kb.get("id") for kb in agent_data.get("knowledge_bases", []) if kb.get("id") is not None]
        if kb_ids is not None:
            agent_data["knowledge_base_ids"] = kb_ids
            
        # 字段名转换
        if "system_prompt" in agent_data:
            agent_data["system_message"] = agent_data.pop("system_prompt")

        # 更新字段
        for key, value in agent_data.items():
            if hasattr(agent, key):
                setattr(agent, key, value)
        
        agent.updated_at = datetime.now()
        self.db.commit()
        self.db.refresh(agent)
        
        logger.info(f"Agent {agent_id} updated")
        return agent

    def get_agent(self, agent_id: int) -> Optional[AgentConfig]:
        """获取单个 Agent"""
        return self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
    
    def get_agent_detail(self, agent_id: int) -> Dict[str, Any]:
        """获取 Agent 详细信息"""
        agent = self.get_agent(agent_id)
        if not agent:
            return {"error": "Agent not found"}
        
        # 获取所有版本
        versions = self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).order_by(desc(AgentConfig.version)).all()
        
        return {
            "agent": agent.to_dict(),
            "versions": [
                {
                    "id": v.id,
                    "version": v.version,
                    "version_label": v.version_label,
                    "is_published": v.is_published,
                    "created_at": v.created_at.isoformat() if v.created_at else None
                }
                for v in versions
            ],
            "statistics": self._get_agent_statistics(agent_id)
        }
    
    def _get_agent_statistics(self, agent_id: int) -> Dict[str, Any]:
        """获取 Agent 统计信息"""
        agent = self.get_agent(agent_id)
        if not agent:
            return {}
        
        return {
            "version_count": self.db.query(AgentConfig).filter(
                or_(AgentConfig.id == agent_id, AgentConfig.parent_id == agent_id)
            ).count(),
            "tool_count": len(agent.enabled_tools or []),
            "days_since_creation": (datetime.now() - agent.created_at).days if agent.created_at else 0,
            "last_updated": agent.updated_at.isoformat() if agent.updated_at else None
        }
    
    def delete_agent(self, agent_id: int, soft_delete: bool = True) -> bool:
        """删除 Agent
        
        Args:
            agent_id: Agent ID
            soft_delete: 是否软删除（归档）
            
        Returns:
            是否成功
        """
        agent = self.get_agent(agent_id)
        if not agent:
            return False
        
        if soft_delete:
            # 软删除：标记为非活跃
            agent.is_active = False
            # 也标记所有版本
            self.db.query(AgentConfig).filter(
                AgentConfig.parent_id == agent_id
            ).update({"is_active": False})
            self.db.commit()
        else:
            # 硬删除：删除所有版本
            self.db.query(AgentConfig).filter(
                AgentConfig.parent_id == agent_id
            ).delete()
            self.db.delete(agent)
            self.db.commit()
        
        logger.info(f"Agent {agent_id} deleted (soft={soft_delete})")
        return True
    
    def batch_delete(self, agent_ids: List[int], soft_delete: bool = True) -> Dict[str, Any]:
        """批量删除 Agent"""
        success = []
        failed = []
        
        for agent_id in agent_ids:
            try:
                if self.delete_agent(agent_id, soft_delete):
                    success.append(agent_id)
                else:
                    failed.append({"id": agent_id, "reason": "Not found"})
            except Exception as e:
                failed.append({"id": agent_id, "reason": str(e)})
        
        return {
            "success": success,
            "failed": failed,
            "total": len(agent_ids),
            "success_count": len(success),
            "failed_count": len(failed)
        }
    
    def duplicate_agent(
        self,
        agent_id: int,
        new_name: Optional[str] = None,
        include_versions: bool = False
    ) -> AgentConfig:
        """复制 Agent
        
        Args:
            agent_id: 源 Agent ID
            new_name: 新名称（可选）
            include_versions: 是否复制所有版本
            
        Returns:
            新创建的 Agent
        """
        source = self.get_agent(agent_id)
        if not source:
            raise ValueError(f"Agent {agent_id} not found")
        
        # 创建副本
        data = source.to_dict()
        data.pop("id")
        data.pop("created_at", None)
        data.pop("updated_at", None)
        data["name"] = new_name or f"{source.name} (副本)"
        data["is_default"] = False
        data["is_published"] = False
        data["version"] = 1
        data["version_label"] = "v1.0.0"
        data["parent_id"] = None
        
        new_agent = AgentConfig(**data)
        self.db.add(new_agent)
        self.db.commit()
        self.db.refresh(new_agent)
        
        logger.info(f"Agent {agent_id} duplicated to {new_agent.id}")
        return new_agent
    
    def archive_agent(self, agent_id: int) -> AgentConfig:
        """归档 Agent"""
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        agent.is_active = False
        agent.is_published = False
        self.db.commit()
        
        return agent
    
    def restore_agent(self, agent_id: int) -> AgentConfig:
        """恢复归档的 Agent"""
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        agent.is_active = True
        self.db.commit()
        
        return agent
    
    # ==================== 导入导出 ====================
    
    def export_agent(self, agent_id: int, include_versions: bool = False) -> Dict[str, Any]:
        """导出 Agent 配置"""
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")
        
        export_data = {
            "export_version": "1.0",
            "exported_at": datetime.now().isoformat(),
            "agent": agent.to_dict()
        }
        
        # 移除 ID 等内部字段
        export_data["agent"].pop("id", None)
        export_data["agent"].pop("created_at", None)
        export_data["agent"].pop("updated_at", None)
        export_data["agent"].pop("parent_id", None)
        
        if include_versions:
            versions = self.db.query(AgentConfig).filter(
                AgentConfig.parent_id == agent_id
            ).all()
            export_data["versions"] = [
                {k: v for k, v in ver.to_dict().items() 
                 if k not in ["id", "created_at", "updated_at", "parent_id"]}
                for ver in versions
            ]
        
        return export_data
    
    def import_agent(self, import_data: Dict[str, Any]) -> AgentConfig:
        """导入 Agent 配置"""
        if import_data.get("export_version") != "1.0":
            raise ValueError("Unsupported export version")
        
        agent_data = import_data.get("agent", {})
        
        # 检查名称冲突
        existing = self.db.query(AgentConfig).filter(
            AgentConfig.name == agent_data.get("name")
        ).first()
        
        if existing:
            agent_data["name"] = f"{agent_data.get('name')} (导入)"
        
        # 创建 Agent
        agent = AgentConfig(**agent_data)
        self.db.add(agent)
        self.db.commit()
        self.db.refresh(agent)
        
        # 导入版本（如果有）
        for version_data in import_data.get("versions", []):
            version_data["parent_id"] = agent.id
            version = AgentConfig(**version_data)
            self.db.add(version)
        
        self.db.commit()
        
        logger.info(f"Agent imported: {agent.name}")
        return agent
    
    # ==================== 统计与分析 ====================
    
    def get_dashboard_stats(self) -> Dict[str, Any]:
        """获取仪表盘统计数据"""
        total_agents = self.db.query(AgentConfig).filter(
            AgentConfig.parent_id == None
        ).count()
        
        active_agents = self.db.query(AgentConfig).filter(
            and_(AgentConfig.parent_id == None, AgentConfig.is_active == True)
        ).count()
        
        published_agents = self.db.query(AgentConfig).filter(
            and_(AgentConfig.parent_id == None, AgentConfig.is_published == True)
        ).count()
        
        # 按类型统计
        type_stats = self.db.query(
            AgentConfig.agent_type,
            func.count(AgentConfig.id)
        ).filter(
            AgentConfig.parent_id == None
        ).group_by(AgentConfig.agent_type).all()
        
        # 按模型统计
        model_stats = self.db.query(
            AgentConfig.model_name,
            func.count(AgentConfig.id)
        ).filter(
            AgentConfig.parent_id == None
        ).group_by(AgentConfig.model_name).all()
        
        # 最近创建
        recent_agents = self.db.query(AgentConfig).filter(
            AgentConfig.parent_id == None
        ).order_by(desc(AgentConfig.created_at)).limit(5).all()
        
        return {
            "total_agents": total_agents,
            "active_agents": active_agents,
            "published_agents": published_agents,
            "archived_agents": total_agents - active_agents,
            "by_type": {t[0] or "unknown": t[1] for t in type_stats},
            "by_model": {m[0] or "unknown": m[1] for m in model_stats},
            "recent_agents": [
                {"id": a.id, "name": a.name, "created_at": a.created_at.isoformat()}
                for a in recent_agents
            ]
        }
    
    def get_model_usage(self) -> List[Dict[str, Any]]:
        """获取模型使用统计"""
        stats = self.db.query(
            AgentConfig.model_name,
            func.count(AgentConfig.id).label("count")
        ).filter(
            AgentConfig.parent_id == None
        ).group_by(AgentConfig.model_name).all()
        
        return [
            {"model": s[0] or "unknown", "count": s[1]}
            for s in stats
        ]


def get_agent_manager(db: Session) -> AgentManagementService:
    """获取 Agent 管理服务实例"""
    return AgentManagementService(db)
