"""Industry Template API Endpoints - Pre-built templates for industries."""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from ...services.industry_template_service import (
    IndustryTemplateService, 
    get_industry_template_service
)
from ...db.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/templates", tags=["Industry Templates"])


# ========== 请求/响应模型 ==========

class TemplateCreate(BaseModel):
    name: str
    description: str
    industry: str
    template_type: str = "agent"
    config: Dict[str, Any] = {}
    prompts: List[Dict[str, Any]] = []
    workflows: List[Dict[str, Any]] = []
    plugins: List[str] = []
    sample_dialogues: List[Dict[str, Any]] = []
    tags: List[str] = []
    metadata: Optional[Dict[str, Any]] = None


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    prompts: Optional[List[Dict[str, Any]]] = None
    workflows: Optional[List[Dict[str, Any]]] = None
    plugins: Optional[List[str]] = None
    sample_dialogues: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class TemplateApplyRequest(BaseModel):
    name: Optional[str] = None
    customizations: Optional[Dict[str, Any]] = None


class TemplateRateRequest(BaseModel):
    rating: float
    comment: Optional[str] = None


class TemplateResponse(BaseModel):
    id: str
    name: str
    description: str
    industry: str
    template_type: str
    status: str
    version: str
    usage_count: int
    avg_rating: float
    tags: List[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class TemplateListResponse(BaseModel):
    items: List[TemplateResponse]
    total: int
    page: int
    page_size: int


# ========== API端点 ==========

@router.post("", response_model=TemplateResponse)
async def create_template(
    data: TemplateCreate,
    db: Session = Depends(get_db)
):
    """创建行业模板"""
    service = IndustryTemplateService(db)
    
    template = service.create_template(
        name=data.name,
        description=data.description,
        industry=data.industry,
        template_type=data.template_type,
        config=data.config,
        prompts=data.prompts,
        workflows=data.workflows,
        plugins=data.plugins,
        sample_dialogues=data.sample_dialogues,
        tags=data.tags,
        metadata=data.metadata
    )
    
    return TemplateResponse(
        id=str(template.id),
        name=template.name,
        description=template.description,
        industry=template.industry,
        template_type=template.template_type,
        status=template.status,
        version=template.version,
        usage_count=template.usage_count,
        avg_rating=template.avg_rating,
        tags=template.tags or [],
        created_at=template.created_at
    )


@router.get("", response_model=TemplateListResponse)
async def list_templates(
    industry: Optional[str] = None,
    template_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出模板"""
    service = IndustryTemplateService(db)
    
    templates, total = service.list_templates(
        industry=industry,
        template_type=template_type,
        status=status,
        search=search,
        page=page,
        page_size=page_size
    )
    
    return TemplateListResponse(
        items=[
            TemplateResponse(
                id=str(t.id),
                name=t.name,
                description=t.description,
                industry=t.industry,
                template_type=t.template_type,
                status=t.status,
                version=t.version,
                usage_count=t.usage_count,
                avg_rating=t.avg_rating,
                tags=t.tags or [],
                created_at=t.created_at
            ) for t in templates
        ],
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/industries")
async def get_industry_categories(
    db: Session = Depends(get_db)
):
    """获取行业分类"""
    service = IndustryTemplateService(db)
    
    categories = service.get_industry_categories()
    return categories


@router.get("/recommended")
async def get_recommended_templates(
    industry: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """获取推荐模板"""
    service = IndustryTemplateService(db)
    
    templates = service.get_recommended_templates(
        industry=industry,
        limit=limit
    )
    
    return {
        "items": [
            {
                "id": str(t.id),
                "name": t.name,
                "description": t.description,
                "industry": t.industry,
                "usage_count": t.usage_count,
                "avg_rating": t.avg_rating
            } for t in templates
        ]
    }


@router.get("/industry/{industry}")
async def get_templates_by_industry(
    industry: str,
    db: Session = Depends(get_db)
):
    """按行业获取模板"""
    service = IndustryTemplateService(db)
    
    templates = service.get_templates_by_industry(industry)
    
    return {
        "items": [
            {
                "id": str(t.id),
                "name": t.name,
                "description": t.description,
                "template_type": t.template_type,
                "usage_count": t.usage_count,
                "avg_rating": t.avg_rating
            } for t in templates
        ]
    }


@router.get("/{template_id}")
async def get_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """获取模板详情"""
    service = IndustryTemplateService(db)
    
    template = service.get_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return {
        "id": str(template.id),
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
        "metadata": template.metadata,
        "status": template.status,
        "version": template.version,
        "usage_count": template.usage_count,
        "avg_rating": template.avg_rating,
        "created_at": template.created_at
    }


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: str,
    data: TemplateUpdate,
    db: Session = Depends(get_db)
):
    """更新模板"""
    service = IndustryTemplateService(db)
    
    updates = data.model_dump(exclude_unset=True)
    template = service.update_template(template_id, updates)
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return TemplateResponse(
        id=str(template.id),
        name=template.name,
        description=template.description,
        industry=template.industry,
        template_type=template.template_type,
        status=template.status,
        version=template.version,
        usage_count=template.usage_count,
        avg_rating=template.avg_rating,
        tags=template.tags or [],
        created_at=template.created_at
    )


@router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """删除模板"""
    service = IndustryTemplateService(db)
    
    success = service.delete_template(template_id)
    if not success:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return {"success": True, "message": "Template deleted"}


@router.post("/{template_id}/publish")
async def publish_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """发布模板"""
    service = IndustryTemplateService(db)
    
    try:
        template = service.publish_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        
        return {"success": True, "message": "Template published"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{template_id}/apply")
async def apply_template(
    template_id: str,
    data: TemplateApplyRequest,
    user_id: str = "default_user",  # 应该从认证获取
    db: Session = Depends(get_db)
):
    """应用模板创建Agent"""
    service = IndustryTemplateService(db)
    
    result = service.apply_template(
        template_id=template_id,
        user_id=user_id,
        customizations=data.customizations,
        name=data.name
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/{template_id}/rate")
async def rate_template(
    template_id: str,
    data: TemplateRateRequest,
    user_id: str = "default_user",
    db: Session = Depends(get_db)
):
    """评价模板"""
    service = IndustryTemplateService(db)
    
    template = service.rate_template(
        template_id=template_id,
        user_id=user_id,
        rating=data.rating,
        comment=data.comment
    )
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return {
        "success": True,
        "new_avg_rating": template.avg_rating
    }


@router.get("/{template_id}/export")
async def export_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """导出模板"""
    service = IndustryTemplateService(db)
    
    export_data = service.export_template(template_id)
    if not export_data:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return export_data


@router.post("/import")
async def import_template(
    data: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """导入模板"""
    service = IndustryTemplateService(db)
    
    template = service.import_template(data)
    
    return {
        "success": True,
        "template_id": str(template.id)
    }


@router.get("/user/instances")
async def get_user_instances(
    user_id: str = "default_user",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取用户的模板实例"""
    service = IndustryTemplateService(db)
    
    instances, total = service.get_user_instances(
        user_id=user_id,
        page=page,
        page_size=page_size
    )
    
    return {
        "items": [
            {
                "id": str(i.id),
                "template_id": i.template_id,
                "agent_id": i.agent_id,
                "status": i.status,
                "created_at": i.created_at
            } for i in instances
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }


