"""Enhanced Plugin Service - Plugin lifecycle management."""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.orm import Session
import json
import asyncio
from enum import Enum

from ..db.database import get_db
from ..models.plugin import Plugin
from ..models.plugin_extended import (
    PluginExtended, PluginExecution, PluginVersion,
    PluginStatus, AuthType, PluginCategory
)
from ..utils.logger import get_logger

logger = get_logger("enhanced_plugin_service")


class PluginLifecycleState(str, Enum):
    """插件生命周期状态"""
    DRAFT = "draft"
    TESTING = "testing"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    DISABLED = "disabled"


class EnhancedPluginService:
    """增强的插件服务 - 管理插件全生命周期"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ========== 插件CRUD ==========
    
    def create_plugin(
        self,
        name: str,
        description: str,
        category: str,
        config: Dict[str, Any],
        tools: List[Dict[str, Any]],
        auth_type: str = "none",
        auth_config: Optional[Dict[str, Any]] = None,
        rate_limit: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> PluginExtended:
        """创建插件"""

        existing = self.db.execute(
            select(PluginExtended).where(PluginExtended.name == name)
        ).scalar_one_or_none()
        if existing:
            logger.info(f"Plugin already exists: {name}")
            return existing

        plugin = PluginExtended(
            name=name,
            description=description,
            category=category,
            config=config,
            tools=tools,
            auth_type=auth_type,
            auth_config=auth_config or {},
            rate_limit=rate_limit or {"requests_per_minute": 60},
            status=PluginStatus.DRAFT.value,
            version="1.0.0",
            created_by=created_by,
            execution_count=0,
            success_count=0,
            avg_latency_ms=0
        )
        
        self.db.add(plugin)
        self.db.commit()
        self.db.refresh(plugin)
        
        # 创建版本记录
        self._create_version(plugin, "初始版本", created_by)
        
        logger.info(f"Plugin created: {name}")
        return plugin
    
    def get_plugin(self, plugin_id: str) -> Optional[PluginExtended]:
        """获取插件详情"""
        result = self.db.execute(
            select(PluginExtended).where(PluginExtended.id == plugin_id)
        )
        return result.scalar_one_or_none()
    
    def list_plugins(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[PluginExtended], int]:
        """列出插件"""
        
        query = select(PluginExtended)
        
        # 过滤条件
        conditions = []
        if category:
            conditions.append(PluginExtended.category == category)
        if status:
            conditions.append(PluginExtended.status == status)
        if search:
            conditions.append(
                or_(
                    PluginExtended.name.ilike(f"%{search}%"),
                    PluginExtended.description.ilike(f"%{search}%")
                )
            )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # 获取总数
        count_query = select(func.count()).select_from(
            query.subquery()
        )
        total = self.db.scalar(count_query)
        
        # 分页
        query = query.offset((page - 1) * page_size).limit(page_size)
        query = query.order_by(PluginExtended.created_at.desc())
        
        result = self.db.execute(query)
        plugins = result.scalars().all()
        
        return list(plugins), total or 0
    
    def update_plugin(
        self,
        plugin_id: str,
        updates: Dict[str, Any],
        updated_by: Optional[str] = None
    ) -> Optional[PluginExtended]:
        """更新插件"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return None
        
        # 更新字段
        for key, value in updates.items():
            if hasattr(plugin, key):
                setattr(plugin, key, value)
        
        plugin.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(plugin)
        
        logger.info(f"Plugin updated: {plugin_id}")
        return plugin
    
    def delete_plugin(self, plugin_id: str) -> bool:
        """删除插件"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return False
        
        self.db.delete(plugin)
        self.db.commit()
        
        logger.info(f"Plugin deleted: {plugin_id}")
        return True
    
    # ========== 生命周期管理 ==========
    
    def publish_plugin(
        self,
        plugin_id: str,
        release_notes: str = "",
        published_by: Optional[str] = None
    ) -> Optional[PluginExtended]:
        """发布插件"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return None
        
        # 验证插件配置
        validation = self.validate_plugin(plugin)
        if not validation["valid"]:
            raise ValueError(f"Plugin validation failed: {validation['errors']}")
        
        # 更新状态
        plugin.status = PluginStatus.PUBLISHED.value
        plugin.published_at = datetime.utcnow()
        
        # 创建版本
        self._create_version(plugin, release_notes, published_by)
        
        self.db.commit()
        self.db.refresh(plugin)
        
        logger.info(f"Plugin published: {plugin_id}")
        return plugin
    
    def deprecate_plugin(
        self,
        plugin_id: str,
        reason: str = "",
        deprecated_by: Optional[str] = None
    ) -> Optional[PluginExtended]:
        """废弃插件"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return None
        
        plugin.status = PluginStatus.DEPRECATED.value
        plugin.deprecated_at = datetime.utcnow()
        plugin.deprecated_reason = reason
        
        self.db.commit()
        self.db.refresh(plugin)
        
        logger.info(f"Plugin deprecated: {plugin_id}")
        return plugin
    
    def disable_plugin(self, plugin_id: str) -> Optional[PluginExtended]:
        """禁用插件"""
        
        return self.update_plugin(plugin_id, {
            "status": PluginStatus.DISABLED.value,
            "is_active": False
        })
    
    def enable_plugin(self, plugin_id: str) -> Optional[PluginExtended]:
        """启用插件"""
        
        return self.update_plugin(plugin_id, {
            "status": PluginStatus.PUBLISHED.value,
            "is_active": True
        })
    
    # ========== 版本管理 ==========
    
    def _create_version(
        self,
        plugin: PluginExtended,
        notes: str,
        created_by: Optional[str]
    ) -> PluginVersion:
        """创建版本记录"""
        
        version = PluginVersion(
            plugin_id=str(plugin.id),
            version=plugin.version,
            config_snapshot=plugin.config,
            tools_snapshot=plugin.tools,
            notes=notes,
            created_by=created_by
        )
        
        self.db.add(version)
        self.db.commit()
        
        return version
    
    def list_versions(
        self,
        plugin_id: str,
        page: int = 1,
        page_size: int = 20
    ) -> List[PluginVersion]:
        """列出插件版本"""
        
        result = self.db.execute(
            select(PluginVersion)
            .where(PluginVersion.plugin_id == plugin_id)
            .order_by(PluginVersion.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        
        return list(result.scalars().all())
    
    def rollback_to_version(
        self,
        plugin_id: str,
        version_id: str
    ) -> Optional[PluginExtended]:
        """回滚到指定版本"""
        
        # 获取版本
        result = self.db.execute(
            select(PluginVersion).where(PluginVersion.id == version_id)
        )
        version = result.scalar_one_or_none()
        
        if not version:
            return None
        
        # 更新插件
        return self.update_plugin(plugin_id, {
            "config": version.config_snapshot,
            "tools": version.tools_snapshot,
            "version": version.version
        })
    
    # ========== 执行监控 ==========
    
    def record_execution(
        self,
        plugin_id: str,
        tool_name: str,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        success: bool,
        latency_ms: float,
        error: Optional[str] = None,
        agent_id: Optional[str] = None
    ) -> PluginExecution:
        """记录执行日志"""
        
        execution = PluginExecution(
            plugin_id=plugin_id,
            tool_name=tool_name,
            input_data=input_data,
            output_data=output_data,
            success=success,
            latency_ms=latency_ms,
            error=error,
            agent_id=agent_id
        )
        
        self.db.add(execution)
        
        # 更新插件统计
        plugin = self.get_plugin(plugin_id)
        if plugin:
            plugin.execution_count += 1
            if success:
                plugin.success_count += 1
            
            # 更新平均延迟
            total_latency = plugin.avg_latency_ms * (plugin.execution_count - 1) + latency_ms
            plugin.avg_latency_ms = total_latency / plugin.execution_count
        
        self.db.commit()
        
        return execution
    
    def get_execution_stats(
        self,
        plugin_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """获取执行统计"""
        
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=30)
        if not end_date:
            end_date = datetime.utcnow()
        
        query = select(PluginExecution).where(
            and_(
                PluginExecution.plugin_id == plugin_id,
                PluginExecution.created_at >= start_date,
                PluginExecution.created_at <= end_date
            )
        )
        
        result = self.db.execute(query)
        executions = list(result.scalars().all())
        
        if not executions:
            return {
                "total_executions": 0,
                "success_rate": 0,
                "avg_latency_ms": 0,
                "tool_breakdown": {}
            }
        
        success_count = sum(1 for e in executions if e.success)
        total_latency = sum(e.latency_ms for e in executions)
        
        # 按工具分组
        tool_breakdown = {}
        for execution in executions:
            tool_name = execution.tool_name
            if tool_name not in tool_breakdown:
                tool_breakdown[tool_name] = {
                    "count": 0,
                    "success": 0,
                    "total_latency": 0
                }
            
            tool_breakdown[tool_name]["count"] += 1
            if execution.success:
                tool_breakdown[tool_name]["success"] += 1
            tool_breakdown[tool_name]["total_latency"] += execution.latency_ms
        
        # 计算每个工具的统计
        for tool_name in tool_breakdown:
            stats = tool_breakdown[tool_name]
            stats["success_rate"] = stats["success"] / stats["count"] if stats["count"] > 0 else 0
            stats["avg_latency_ms"] = stats["total_latency"] / stats["count"] if stats["count"] > 0 else 0
        
        return {
            "total_executions": len(executions),
            "success_rate": success_count / len(executions),
            "avg_latency_ms": total_latency / len(executions),
            "tool_breakdown": tool_breakdown
        }
    
    # ========== 验证 ==========
    
    def validate_plugin(
        self,
        plugin: PluginExtended
    ) -> Dict[str, Any]:
        """验证插件配置"""
        
        errors = []
        warnings = []
        
        # 基础验证
        if not plugin.name:
            errors.append("Plugin name is required")
        
        if not plugin.tools:
            errors.append("At least one tool is required")
        
        # 验证每个工具
        for i, tool in enumerate(plugin.tools or []):
            if not tool.get("name"):
                errors.append(f"Tool {i} missing name")
            
            if not tool.get("description"):
                warnings.append(f"Tool {tool.get('name', i)} missing description")
            
            # 验证参数schema
            if "parameters" in tool:
                params = tool["parameters"]
                if not isinstance(params, dict):
                    errors.append(f"Tool {tool.get('name', i)} parameters should be a dict")
        
        # 验证认证配置
        if plugin.auth_type != "none":
            if not plugin.auth_config:
                errors.append(f"Auth config required for auth_type: {plugin.auth_type}")
        
        # 验证速率限制
        if plugin.rate_limit:
            rpm = plugin.rate_limit.get("requests_per_minute", 0)
            if rpm < 1:
                warnings.append("Rate limit should be at least 1 request per minute")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def test_plugin(
        self,
        plugin_id: str,
        tool_name: str,
        test_input: Dict[str, Any]
    ) -> Dict[str, Any]:
        """测试插件工具"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return {"success": False, "error": "Plugin not found"}
        
        # 查找工具
        tool = None
        for t in plugin.tools or []:
            if t.get("name") == tool_name:
                tool = t
                break
        
        if not tool:
            return {"success": False, "error": f"Tool {tool_name} not found"}
        
        # TODO: 实际调用工具
        # 这里返回模拟结果
        return {
            "success": True,
            "output": {"message": "Test execution completed"},
            "latency_ms": 50
        }
    
    # ========== 权限检查 ==========
    
    def check_rate_limit(
        self,
        plugin_id: str,
        agent_id: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """检查速率限制"""
        
        plugin = self.get_plugin(plugin_id)
        if not plugin:
            return False, "Plugin not found"
        
        if not plugin.rate_limit:
            return True, None
        
        rpm_limit = plugin.rate_limit.get("requests_per_minute", 60)
        
        # 统计最近一分钟的请求
        one_minute_ago = datetime.utcnow() - timedelta(minutes=1)
        
        query = select(func.count()).where(
            and_(
                PluginExecution.plugin_id == plugin_id,
                PluginExecution.created_at >= one_minute_ago
            )
        )
        
        if agent_id:
            query = query.where(PluginExecution.agent_id == agent_id)
        
        count = self.db.scalar(query) or 0
        
        if count >= rpm_limit:
            return False, f"Rate limit exceeded: {count}/{rpm_limit} requests per minute"
        
        return True, None
    
    # ========== 市场功能 ==========
    
    def get_featured_plugins(
        self,
        category: Optional[str] = None,
        limit: int = 10
    ) -> List[PluginExtended]:
        """获取推荐插件"""
        
        query = select(PluginExtended).where(
            PluginExtended.status == PluginStatus.PUBLISHED.value
        )
        
        if category:
            query = query.where(PluginExtended.category == category)
        
        # 按执行次数和成功率排序
        query = query.order_by(
            PluginExtended.execution_count.desc(),
            (PluginExtended.success_count / func.nullif(PluginExtended.execution_count, 0)).desc()
        ).limit(limit)
        
        result = self.db.execute(query)
        return list(result.scalars().all())
    
    def search_plugins(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[PluginExtended]:
        """搜索插件"""
        
        sql_query = select(PluginExtended).where(
            and_(
                PluginExtended.status == PluginStatus.PUBLISHED.value,
                or_(
                    PluginExtended.name.ilike(f"%{query}%"),
                    PluginExtended.description.ilike(f"%{query}%")
                )
            )
        )
        
        if filters:
            if filters.get("category"):
                sql_query = sql_query.where(
                    PluginExtended.category == filters["category"]
                )
        
        result = self.db.execute(sql_query.limit(50))
        return list(result.scalars().all())


# 服务实例获取函数
def get_enhanced_plugin_service() -> EnhancedPluginService:
    """获取增强插件服务实例"""
    for db in get_db():
        return EnhancedPluginService(db)


