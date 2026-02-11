"""Version Management API Endpoints.

版本管理 API，支持：
1. 实体版本的创建、列表、详情
2. 版本比较和差异查看
3. 版本回滚
4. 版本发布
5. 自动保存和恢复
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from datetime import datetime

from ...db.database import get_db
from ...services.auth import AuthService
from ...services.version_management_service import VersionManagerService
from ...models.user import User
from ...utils.logger import get_logger

logger = get_logger("version_api")

router = APIRouter(prefix="/versions", tags=["versions"])


# ==================== Request Models ====================

class CreateVersionRequest(BaseModel):
    """创建版本请求"""
    entity_type: str  # agent, workflow, prompt, plugin, orchestration
    entity_id: int
    name: Optional[str] = None
    description: Optional[str] = None
    change_summary: Optional[str] = None
    auto_increment: bool = True


class UpdateVersionRequest(BaseModel):
    """更新版本请求"""
    name: Optional[str] = None
    description: Optional[str] = None
    change_summary: Optional[str] = None


class RollbackRequest(BaseModel):
    """回滚请求"""
    entity_type: str
    entity_id: int
    target_version_id: int
    create_backup: bool = True


class PublishRequest(BaseModel):
    """发布请求"""
    entity_type: str
    entity_id: int
    version_id: int
    publish_notes: Optional[str] = None


class AutoSaveRequest(BaseModel):
    """自动保存请求"""
    content: Dict[str, Any]


# ==================== Version CRUD ====================

@router.get("/{entity_type}/{entity_id}")
async def list_versions(
    entity_type: str,
    entity_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    include_content: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取实体的版本列表"""
    service = VersionManagerService(db)
    
    result = await service.list_versions(
        entity_type=entity_type,
        entity_id=entity_id,
        page=page,
        page_size=page_size,
        include_content=include_content
    )
    
    return result


@router.get("/{version_id:int}")
async def get_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取版本详情"""
    service = VersionManagerService(db)
    
    version = await service.get_version(version_id)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return version


@router.post("")
async def create_version(
    request: CreateVersionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建新版本"""
    service = VersionManagerService(db)
    
    version = await service.create_version(
        entity_type=request.entity_type,
        entity_id=request.entity_id,
        name=request.name,
        description=request.description,
        change_summary=request.change_summary,
        user_id=current_user.id,
        auto_increment=request.auto_increment
    )
    
    return {
        "success": True,
        "version": version
    }


@router.put("/{version_id}")
async def update_version(
    version_id: int,
    request: UpdateVersionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """更新版本信息"""
    service = VersionManagerService(db)
    
    update_data = {k: v for k, v in request.dict().items() if v is not None}
    
    version = await service.update_version(version_id, **update_data)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": version
    }


@router.delete("/{version_id}")
async def delete_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """删除版本"""
    service = VersionManagerService(db)
    
    success = await service.delete_version(version_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found or is current version"
        )
    
    return {"success": True}


# ==================== Rollback ====================

@router.post("/rollback")
async def rollback_version(
    request: RollbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """回滚到指定版本"""
    service = VersionManagerService(db)
    
    result = await service.rollback(
        entity_type=request.entity_type,
        entity_id=request.entity_id,
        target_version_id=request.target_version_id,
        create_backup=request.create_backup,
        user_id=current_user.id
    )
    
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Rollback failed")
        )
    
    return result


# ==================== Publish ====================

@router.post("/publish")
async def publish_version(
    request: PublishRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """发布版本"""
    service = VersionManagerService(db)
    
    version = await service.publish_version(
        entity_type=request.entity_type,
        entity_id=request.entity_id,
        version_id=request.version_id,
        publish_notes=request.publish_notes,
        user_id=current_user.id
    )
    
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": version
    }


@router.post("/{version_id}/unpublish")
async def unpublish_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """取消发布版本"""
    service = VersionManagerService(db)
    
    version = await service.unpublish_version(version_id)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": version
    }


# ==================== Compare ====================

@router.get("/compare")
async def compare_versions(
    version_a: int = Query(..., description="第一个版本ID"),
    version_b: int = Query(..., description="第二个版本ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """比较两个版本"""
    service = VersionManagerService(db)
    
    result = await service.compare_versions(version_a, version_b)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both versions not found"
        )
    
    return result


@router.get("/{version_id}/diff")
async def get_version_diff(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取版本与当前版本的差异"""
    service = VersionManagerService(db)
    
    result = await service.get_diff_from_current(version_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return result


# ==================== Preview ====================

@router.get("/{version_id}/preview")
async def preview_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """预览版本内容"""
    service = VersionManagerService(db)
    
    result = await service.preview_version(version_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return result


# ==================== Branch ====================

@router.post("/{version_id}/branch")
async def branch_from_version(
    version_id: int,
    name: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """从版本创建分支"""
    service = VersionManagerService(db)
    
    new_version = await service.create_branch(
        version_id=version_id,
        name=name,
        user_id=current_user.id
    )
    
    if not new_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": new_version
    }


# ==================== Version Tree ====================

@router.get("/{entity_type}/{entity_id}/tree")
async def get_version_tree(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取版本历史树"""
    service = VersionManagerService(db)
    
    tree = await service.get_version_tree(entity_type, entity_id)
    
    return tree


# ==================== Published Versions ====================

@router.get("/{entity_type}/{entity_id}/published")
async def get_published_versions(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取已发布版本列表"""
    service = VersionManagerService(db)
    
    versions = await service.get_published_versions(entity_type, entity_id)
    
    return versions


# ==================== Auto Save ====================

@router.post("/{entity_type}/{entity_id}/autosave")
async def auto_save(
    entity_type: str,
    entity_id: int,
    request: AutoSaveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """自动保存（创建快照）"""
    service = VersionManagerService(db)
    
    result = await service.auto_save(
        entity_type=entity_type,
        entity_id=entity_id,
        content=request.content,
        user_id=current_user.id
    )
    
    return result


@router.get("/{entity_type}/{entity_id}/autosaves")
async def list_auto_saves(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取自动保存列表"""
    service = VersionManagerService(db)
    
    snapshots = await service.list_auto_saves(entity_type, entity_id)
    
    return {"snapshots": snapshots}


@router.post("/{entity_type}/{entity_id}/autosave/{snapshot_id}/restore")
async def restore_auto_save(
    entity_type: str,
    entity_id: int,
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """恢复自动保存"""
    service = VersionManagerService(db)
    
    result = await service.restore_auto_save(
        entity_type=entity_type,
        entity_id=entity_id,
        snapshot_id=snapshot_id
    )
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snapshot not found"
        )
    
    return result


@router.delete("/{entity_type}/{entity_id}/autosaves")
async def clear_auto_saves(
    entity_type: str,
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """清除自动保存"""
    service = VersionManagerService(db)
    
    await service.clear_auto_saves(entity_type, entity_id)
    
    return {"success": True}


# ==================== Tags ====================

@router.post("/{version_id}/tag")
async def tag_version(
    version_id: int,
    tag: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """标记版本"""
    service = VersionManagerService(db)
    
    version = await service.add_tag(version_id, tag)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": version
    }


@router.delete("/{version_id}/tag")
async def untag_version(
    version_id: int,
    tag: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """移除版本标签"""
    service = VersionManagerService(db)
    
    version = await service.remove_tag(version_id, tag)
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    return {
        "success": True,
        "version": version
    }
