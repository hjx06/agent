"""Version Management Service for Agent Configurations.

多版本管理与回溯服务：支持多版本配置与管理，可在不同版本之间快速切换与还原。
便于 Agent 的升级与回退，确保配置变更的可控与安全。
"""

import json
import copy
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc

from ..models.agent_config import AgentConfig
from ..core.config import get_settings
from ..utils.logger import get_logger

logger = get_logger("version_manager")


# ==================== 枚举定义 ====================

class VersionStatus(str, Enum):
    """版本状态"""
    DRAFT = "draft"  # 草稿
    TESTING = "testing"  # 测试中
    PUBLISHED = "published"  # 已发布
    DEPRECATED = "deprecated"  # 已废弃
    ARCHIVED = "archived"  # 已归档


class ChangeType(str, Enum):
    """变更类型"""
    CREATE = "create"
    UPDATE = "update"
    ROLLBACK = "rollback"
    PUBLISH = "publish"
    DEPRECATE = "deprecate"


# ==================== Pydantic 模型 ====================

class VersionInfo(BaseModel):
    """版本信息"""
    id: int
    version: int
    version_label: str
    status: VersionStatus
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    is_current: bool = False
    change_summary: Optional[str] = None


class VersionDiff(BaseModel):
    """版本差异"""
    field: str
    old_value: Any
    new_value: Any
    change_type: str  # added, removed, modified


class VersionComparison(BaseModel):
    """版本比较结果"""
    version_a: int
    version_b: int
    differences: List[VersionDiff]
    similarity_score: float  # 0-1


class CreateVersionRequest(BaseModel):
    """创建新版本请求"""
    version_label: Optional[str] = None
    description: Optional[str] = None
    changes: Dict[str, Any] = Field(default_factory=dict)
    auto_increment: bool = True


class RollbackRequest(BaseModel):
    """回滚请求"""
    target_version: int
    create_backup: bool = True
    reason: Optional[str] = None


class VersionHistory(BaseModel):
    """版本历史记录"""
    id: int
    agent_config_id: int
    version: int
    action: ChangeType
    actor: Optional[str] = None
    timestamp: datetime
    details: Dict[str, Any] = Field(default_factory=dict)


# ==================== 服务实现 ====================

class VersionManagerService:
    """版本管理服务
    
    功能：
    1. 版本创建与标记
    2. 版本切换
    3. 版本回滚
    4. 版本比较
    5. 变更历史追踪
    6. 快照管理
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
    
    # ==================== 版本列表 ====================
    
    def get_versions(self, agent_id: int) -> List[VersionInfo]:
        """获取 Agent 的所有版本"""
        # 获取根配置
        root = self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if not root:
            return []
        
        # 获取所有相关版本
        versions = self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).order_by(desc(AgentConfig.version)).all()
        
        # 找出当前发布的版本
        current_id = next(
            (v.id for v in versions if v.is_published),
            root.id
        )
        
        return [
            VersionInfo(
                id=v.id,
                version=v.version,
                version_label=v.version_label or f"v{v.version}.0.0",
                status=self._get_version_status(v),
                description=v.description,
                created_at=v.created_at,
                updated_at=v.updated_at,
                is_current=(v.id == current_id)
            )
            for v in versions
        ]
    
    def _get_version_status(self, config: AgentConfig) -> VersionStatus:
        """获取版本状态"""
        if config.is_published:
            return VersionStatus.PUBLISHED
        if not config.is_active:
            return VersionStatus.ARCHIVED
        return VersionStatus.DRAFT
    
    def get_version(self, version_id: int) -> Optional[AgentConfig]:
        """获取指定版本"""
        return self.db.query(AgentConfig).filter(AgentConfig.id == version_id).first()
    
    def get_current_version(self, agent_id: int) -> Optional[AgentConfig]:
        """获取当前激活/发布的版本"""
        # 优先返回已发布版本
        published = self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            ),
            AgentConfig.is_published == True
        ).first()
        
        if published:
            return published
        
        # 否则返回根配置
        return self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
    
    # ==================== 版本创建 ====================
    
    def create_version(
        self,
        agent_id: int,
        request: CreateVersionRequest
    ) -> AgentConfig:
        """创建新版本
        
        Args:
            agent_id: Agent ID
            request: 创建版本请求
            
        Returns:
            新创建的版本
        """
        # 获取根配置
        root = self.db.query(AgentConfig).filter(AgentConfig.id == agent_id).first()
        if not root:
            raise ValueError(f"Agent {agent_id} not found")
        
        # 计算新版本号
        max_version = self.db.query(func.max(AgentConfig.version)).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).scalar() or 0
        
        new_version = max_version + 1 if request.auto_increment else max_version
        
        # 创建新版本（基于当前激活版本）
        current = self.get_current_version(agent_id)
        
        new_config = AgentConfig(
            name=current.name,
            description=request.description or current.description,
            version=new_version,
            version_label=request.version_label or f"v{new_version}.0.0",
            parent_id=agent_id,
            is_published=False,
            enabled_tools=request.changes.get("enabled_tools", current.enabled_tools),
            max_iterations=request.changes.get("max_iterations", current.max_iterations),
            temperature=request.changes.get("temperature", current.temperature),
            top_p=request.changes.get("top_p", current.top_p),
            presence_penalty=request.changes.get("presence_penalty", current.presence_penalty),
            frequency_penalty=request.changes.get("frequency_penalty", current.frequency_penalty),
            system_message=request.changes.get("system_message", current.system_message),
            optimized_prompt=request.changes.get("optimized_prompt", current.optimized_prompt),
            verbose=request.changes.get("verbose", current.verbose),
            model_config_id=request.changes.get("model_config_id", current.model_config_id),
            model_name=request.changes.get("model_name", current.model_name),
            max_tokens=request.changes.get("max_tokens", current.max_tokens),
            opening_remarks=request.changes.get("opening_remarks", current.opening_remarks),
            suggested_questions=request.changes.get("suggested_questions", current.suggested_questions),
            agent_type=request.changes.get("agent_type", current.agent_type),
            sub_agents=request.changes.get("sub_agents", current.sub_agents),
            is_active=True,
            is_default=False
        )
        
        self.db.add(new_config)
        self.db.commit()
        self.db.refresh(new_config)
        
        logger.info(f"Created version {new_version} for agent {agent_id}")
        return new_config
    
    # ==================== 版本切换 ====================
    
    def switch_version(self, agent_id: int, version_id: int) -> AgentConfig:
        """切换到指定版本
        
        Args:
            agent_id: Agent ID
            version_id: 目标版本 ID
            
        Returns:
            切换后的版本
        """
        target = self.get_version(version_id)
        if not target:
            raise ValueError(f"Version {version_id} not found")
        
        # 验证版本属于该 Agent
        if target.id != agent_id and target.parent_id != agent_id:
            raise ValueError("Version does not belong to this agent")
        
        # 取消当前发布状态
        self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).update({"is_published": False})
        
        # 设置新版本为发布状态
        target.is_published = True
        self.db.commit()
        
        logger.info(f"Switched agent {agent_id} to version {target.version}")
        return target
    
    # ==================== 版本回滚 ====================
    
    def rollback(self, agent_id: int, request: RollbackRequest) -> AgentConfig:
        """回滚到指定版本
        
        Args:
            agent_id: Agent ID
            request: 回滚请求
            
        Returns:
            回滚后创建的新版本
        """
        # 找到目标版本
        target = self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            ),
            AgentConfig.version == request.target_version
        ).first()
        
        if not target:
            raise ValueError(f"Version {request.target_version} not found")
        
        # 如果需要创建备份，先创建当前版本的备份
        if request.create_backup:
            current = self.get_current_version(agent_id)
            if current:
                backup_request = CreateVersionRequest(
                    version_label=f"{current.version_label}-backup",
                    description=f"Backup before rollback to v{request.target_version}"
                )
                self.create_version(agent_id, backup_request)
        
        # 创建新版本（基于目标版本的内容）
        rollback_request = CreateVersionRequest(
            version_label=f"rollback-from-v{request.target_version}",
            description=request.reason or f"Rollback to version {request.target_version}",
            changes=target.to_dict()
        )
        
        new_version = self.create_version(agent_id, rollback_request)
        
        # 立即发布回滚版本
        return self.switch_version(agent_id, new_version.id)
    
    # ==================== 版本比较 ====================
    
    def compare_versions(
        self,
        version_a_id: int,
        version_b_id: int
    ) -> VersionComparison:
        """比较两个版本的差异
        
        Args:
            version_a_id: 版本 A 的 ID
            version_b_id: 版本 B 的 ID
            
        Returns:
            版本比较结果
        """
        version_a = self.get_version(version_a_id)
        version_b = self.get_version(version_b_id)
        
        if not version_a or not version_b:
            raise ValueError("One or both versions not found")
        
        dict_a = version_a.to_dict()
        dict_b = version_b.to_dict()
        
        # 排除不需要比较的字段
        exclude_fields = {"id", "created_at", "updated_at", "parent_id"}
        
        differences = []
        all_keys = set(dict_a.keys()) | set(dict_b.keys())
        matching_fields = 0
        
        for key in all_keys:
            if key in exclude_fields:
                continue
            
            val_a = dict_a.get(key)
            val_b = dict_b.get(key)
            
            if val_a != val_b:
                if val_a is None:
                    change_type = "added"
                elif val_b is None:
                    change_type = "removed"
                else:
                    change_type = "modified"
                
                differences.append(VersionDiff(
                    field=key,
                    old_value=val_a,
                    new_value=val_b,
                    change_type=change_type
                ))
            else:
                matching_fields += 1
        
        total_fields = len(all_keys - exclude_fields)
        similarity = matching_fields / total_fields if total_fields > 0 else 1.0
        
        return VersionComparison(
            version_a=version_a.version,
            version_b=version_b.version,
            differences=differences,
            similarity_score=round(similarity, 4)
        )
    
    def get_version_diff_summary(
        self,
        version_a_id: int,
        version_b_id: int
    ) -> Dict[str, Any]:
        """获取版本差异摘要（人类可读）"""
        comparison = self.compare_versions(version_a_id, version_b_id)
        
        summary = {
            "total_changes": len(comparison.differences),
            "similarity": f"{comparison.similarity_score * 100:.1f}%",
            "changes_by_type": {
                "added": len([d for d in comparison.differences if d.change_type == "added"]),
                "removed": len([d for d in comparison.differences if d.change_type == "removed"]),
                "modified": len([d for d in comparison.differences if d.change_type == "modified"])
            },
            "changed_fields": [d.field for d in comparison.differences],
            "details": [
                {
                    "field": d.field,
                    "type": d.change_type,
                    "old": self._truncate_value(d.old_value),
                    "new": self._truncate_value(d.new_value)
                }
                for d in comparison.differences
            ]
        }
        
        return summary
    
    def _truncate_value(self, value: Any, max_length: int = 100) -> str:
        """截断长值用于显示"""
        if value is None:
            return "null"
        
        str_value = str(value)
        if len(str_value) > max_length:
            return str_value[:max_length] + "..."
        return str_value
    
    # ==================== 快照管理 ====================
    
    def create_snapshot(self, agent_id: int, label: str = None) -> Dict[str, Any]:
        """创建配置快照
        
        Args:
            agent_id: Agent ID
            label: 快照标签
            
        Returns:
            快照数据
        """
        current = self.get_current_version(agent_id)
        if not current:
            raise ValueError(f"Agent {agent_id} not found")
        
        snapshot = {
            "snapshot_id": f"snap_{agent_id}_{int(datetime.now().timestamp())}",
            "agent_id": agent_id,
            "label": label or f"Snapshot at {datetime.now().isoformat()}",
            "created_at": datetime.now().isoformat(),
            "version": current.version,
            "config": current.to_dict()
        }
        
        # 存储快照（这里简化处理，实际可以存储到数据库或文件）
        logger.info(f"Created snapshot for agent {agent_id}: {snapshot['snapshot_id']}")
        
        return snapshot
    
    def restore_from_snapshot(self, agent_id: int, snapshot: Dict[str, Any]) -> AgentConfig:
        """从快照恢复
        
        Args:
            agent_id: Agent ID
            snapshot: 快照数据
            
        Returns:
            恢复后的版本
        """
        config_data = snapshot.get("config", {})
        
        request = CreateVersionRequest(
            version_label=f"restored-from-{snapshot.get('snapshot_id', 'unknown')}",
            description=f"Restored from snapshot: {snapshot.get('label', '')}",
            changes=config_data
        )
        
        new_version = self.create_version(agent_id, request)
        return self.switch_version(agent_id, new_version.id)
    
    # ==================== 版本发布 ====================
    
    def publish_version(self, version_id: int) -> AgentConfig:
        """发布版本"""
        version = self.get_version(version_id)
        if not version:
            raise ValueError(f"Version {version_id} not found")
        
        # 确定 agent_id
        agent_id = version.parent_id or version.id
        
        # 取消其他版本的发布状态
        self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).update({"is_published": False})
        
        # 发布当前版本
        version.is_published = True
        version.is_active = True
        self.db.commit()
        
        logger.info(f"Published version {version.version}")
        return version
    
    def deprecate_version(self, version_id: int, reason: str = None) -> AgentConfig:
        """废弃版本"""
        version = self.get_version(version_id)
        if not version:
            raise ValueError(f"Version {version_id} not found")
        
        if version.is_published:
            raise ValueError("Cannot deprecate a published version. Please switch to another version first.")
        
        version.is_active = False
        if reason:
            version.description = f"{version.description or ''}\n[Deprecated: {reason}]"
        
        self.db.commit()
        
        logger.info(f"Deprecated version {version.version}")
        return version
    
    # ==================== 版本统计 ====================
    
    def get_version_statistics(self, agent_id: int) -> Dict[str, Any]:
        """获取版本统计信息"""
        versions = self.db.query(AgentConfig).filter(
            or_(
                AgentConfig.id == agent_id,
                AgentConfig.parent_id == agent_id
            )
        ).all()
        
        return {
            "total_versions": len(versions),
            "active_versions": len([v for v in versions if v.is_active]),
            "published_version": next(
                (v.version for v in versions if v.is_published),
                None
            ),
            "latest_version": max(v.version for v in versions) if versions else 0,
            "oldest_version": min(v.version for v in versions) if versions else 0,
            "version_history": [
                {
                    "version": v.version,
                    "label": v.version_label,
                    "status": self._get_version_status(v).value,
                    "created_at": v.created_at.isoformat() if v.created_at else None
                }
                for v in sorted(versions, key=lambda x: x.version, reverse=True)
            ]
        }


def get_version_manager(db: Session) -> VersionManagerService:
    """获取版本管理服务实例"""
    return VersionManagerService(db)
