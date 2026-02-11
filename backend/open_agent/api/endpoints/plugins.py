"""Plugin API Endpoints - Plugin lifecycle management."""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from ...services.enhanced_plugin_service import EnhancedPluginService, get_enhanced_plugin_service
from ...db.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/plugins", tags=["Plugins"])


# ========== 请求/响应模型 ==========

class PluginCreate(BaseModel):
    name: str
    description: str
    category: str
    config: Dict[str, Any] = {}
    tools: List[Dict[str, Any]] = []
    auth_type: str = "none"
    auth_config: Optional[Dict[str, Any]] = None
    rate_limit: Optional[Dict[str, Any]] = None


class PluginUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    tools: Optional[List[Dict[str, Any]]] = None
    auth_type: Optional[str] = None
    auth_config: Optional[Dict[str, Any]] = None
    rate_limit: Optional[Dict[str, Any]] = None


class PluginTestRequest(BaseModel):
    tool_name: str
    test_input: Dict[str, Any]


class PluginResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    status: str
    version: str
    execution_count: int
    success_count: int
    avg_latency_ms: float
    created_at: datetime
    
    class Config:
        from_attributes = True


class PluginListResponse(BaseModel):
    items: List[PluginResponse]
    total: int
    page: int
    page_size: int


# ========== API端点 ==========

@router.post("", response_model=PluginResponse)
async def create_plugin(
    data: PluginCreate,
    db: Session = Depends(get_db)
):
    """创建插件"""
    service = EnhancedPluginService(db)
    
    plugin = service.create_plugin(
        name=data.name,
        description=data.description,
        category=data.category,
        config=data.config,
        tools=data.tools,
        auth_type=data.auth_type,
        auth_config=data.auth_config,
        rate_limit=data.rate_limit
    )
    
    return PluginResponse(
        id=str(plugin.id),
        name=plugin.name,
        description=plugin.description,
        category=plugin.category,
        status=plugin.status,
        version=plugin.version,
        execution_count=plugin.execution_count,
        success_count=plugin.success_count,
        avg_latency_ms=plugin.avg_latency_ms,
        created_at=plugin.created_at
    )


@router.get("", response_model=PluginListResponse)
async def list_plugins(
    category: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出插件"""
    service = EnhancedPluginService(db)
    
    plugins, total = service.list_plugins(
        category=category,
        status=status,
        search=search,
        page=page,
        page_size=page_size
    )
    
    return PluginListResponse(
        items=[
            PluginResponse(
                id=str(p.id),
                name=p.name,
                description=p.description,
                category=p.category,
                status=p.status,
                version=p.version,
                execution_count=p.execution_count,
                success_count=p.success_count,
                avg_latency_ms=p.avg_latency_ms,
                created_at=p.created_at
            ) for p in plugins
        ],
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{plugin_id}", response_model=PluginResponse)
async def get_plugin(
    plugin_id: str,
    db: Session = Depends(get_db)
):
    """获取插件详情"""
    service = EnhancedPluginService(db)
    
    plugin = service.get_plugin(plugin_id)
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return PluginResponse(
        id=str(plugin.id),
        name=plugin.name,
        description=plugin.description,
        category=plugin.category,
        status=plugin.status,
        version=plugin.version,
        execution_count=plugin.execution_count,
        success_count=plugin.success_count,
        avg_latency_ms=plugin.avg_latency_ms,
        created_at=plugin.created_at
    )


@router.put("/{plugin_id}", response_model=PluginResponse)
async def update_plugin(
    plugin_id: str,
    data: PluginUpdate,
    db: Session = Depends(get_db)
):
    """更新插件"""
    service = EnhancedPluginService(db)
    
    updates = data.model_dump(exclude_unset=True)
    plugin = service.update_plugin(plugin_id, updates)
    
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return PluginResponse(
        id=str(plugin.id),
        name=plugin.name,
        description=plugin.description,
        category=plugin.category,
        status=plugin.status,
        version=plugin.version,
        execution_count=plugin.execution_count,
        success_count=plugin.success_count,
        avg_latency_ms=plugin.avg_latency_ms,
        created_at=plugin.created_at
    )


@router.delete("/{plugin_id}")
async def delete_plugin(
    plugin_id: str,
    db: Session = Depends(get_db)
):
    """删除插件"""
    service = EnhancedPluginService(db)
    
    success = service.delete_plugin(plugin_id)
    if not success:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return {"success": True, "message": "Plugin deleted"}


@router.post("/{plugin_id}/publish")
async def publish_plugin(
    plugin_id: str,
    release_notes: str = "",
    db: Session = Depends(get_db)
):
    """发布插件"""
    service = EnhancedPluginService(db)
    
    try:
        plugin = service.publish_plugin(plugin_id, release_notes)
        if not plugin:
            raise HTTPException(status_code=404, detail="Plugin not found")
        
        return {"success": True, "message": "Plugin published"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{plugin_id}/deprecate")
async def deprecate_plugin(
    plugin_id: str,
    reason: str = "",
    db: Session = Depends(get_db)
):
    """废弃插件"""
    service = EnhancedPluginService(db)
    
    plugin = service.deprecate_plugin(plugin_id, reason)
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return {"success": True, "message": "Plugin deprecated"}


@router.post("/{plugin_id}/enable")
async def enable_plugin(
    plugin_id: str,
    db: Session = Depends(get_db)
):
    """启用插件"""
    service = EnhancedPluginService(db)
    
    plugin = service.enable_plugin(plugin_id)
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return {"success": True, "message": "Plugin enabled"}


@router.post("/{plugin_id}/disable")
async def disable_plugin(
    plugin_id: str,
    db: Session = Depends(get_db)
):
    """禁用插件"""
    service = EnhancedPluginService(db)
    
    plugin = service.disable_plugin(plugin_id)
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin not found")
    
    return {"success": True, "message": "Plugin disabled"}


@router.post("/{plugin_id}/test")
async def test_plugin(
    plugin_id: str,
    data: PluginTestRequest,
    db: Session = Depends(get_db)
):
    """测试插件工具"""
    service = EnhancedPluginService(db)
    
    result = service.test_plugin(
        plugin_id,
        data.tool_name,
        data.test_input
    )
    
    return result


@router.get("/{plugin_id}/stats")
async def get_plugin_stats(
    plugin_id: str,
    db: Session = Depends(get_db)
):
    """获取插件执行统计"""
    service = EnhancedPluginService(db)
    
    stats = service.get_execution_stats(plugin_id)
    return stats


@router.get("/{plugin_id}/versions")
async def list_plugin_versions(
    plugin_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出插件版本"""
    service = EnhancedPluginService(db)
    
    versions = service.list_versions(plugin_id, page, page_size)
    
    return {
        "items": [
            {
                "id": str(v.id),
                "version": v.version,
                "notes": v.notes,
                "created_at": v.created_at
            } for v in versions
        ]
    }


@router.post("/{plugin_id}/rollback/{version_id}")
async def rollback_plugin(
    plugin_id: str,
    version_id: str,
    db: Session = Depends(get_db)
):
    """回滚到指定版本"""
    service = EnhancedPluginService(db)
    
    plugin = service.rollback_to_version(plugin_id, version_id)
    if not plugin:
        raise HTTPException(status_code=404, detail="Plugin or version not found")
    
    return {"success": True, "message": "Plugin rolled back"}


@router.get("/featured")
async def get_featured_plugins(
    category: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """获取推荐插件"""
    service = EnhancedPluginService(db)
    
    plugins = service.get_featured_plugins(category, limit)
    
    return {
        "items": [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "category": p.category,
                "execution_count": p.execution_count
            } for p in plugins
        ]
    }


@router.get("/search")
async def search_plugins(
    q: str,
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """搜索插件"""
    service = EnhancedPluginService(db)
    
    filters = {}
    if category:
        filters["category"] = category
    
    plugins = service.search_plugins(q, filters)
    
    return {
        "items": [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "category": p.category
            } for p in plugins
        ]
    }


