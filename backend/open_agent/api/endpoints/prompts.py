"""Prompt API Endpoints - Prompt management with versioning."""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from ...services.enhanced_prompt_service import EnhancedPromptService, get_enhanced_prompt_service
from ...db.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/prompts", tags=["Prompts"])


# ========== 请求/响应模型 ==========

class PromptCreate(BaseModel):
    name: str
    content: str
    description: str = ""
    category: str = "general"
    variables: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None
    agent_id: Optional[str] = None


class PromptUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    variables: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None


class PromptRenderRequest(BaseModel):
    variables: Dict[str, Any]


class TestCaseCreate(BaseModel):
    name: str
    input_variables: Dict[str, Any]
    expected_output: Optional[str] = None
    expected_patterns: Optional[List[str]] = None


class PromptResponse(BaseModel):
    id: str
    name: str
    content: str
    description: str
    category: str
    variables: List[Dict[str, Any]]
    tags: List[str]
    status: str
    version: int
    usage_count: int
    avg_rating: float
    created_at: datetime
    
    class Config:
        from_attributes = True


class PromptListResponse(BaseModel):
    items: List[PromptResponse]
    total: int
    page: int
    page_size: int


# ========== API端点 ==========

@router.post("", response_model=PromptResponse)
async def create_prompt(
    data: PromptCreate,
    db: Session = Depends(get_db)
):
    """创建提示词"""
    service = EnhancedPromptService(db)
    
    prompt = service.create_prompt(
        name=data.name,
        content=data.content,
        description=data.description,
        category=data.category,
        variables=data.variables,
        tags=data.tags,
        agent_id=data.agent_id
    )
    
    return PromptResponse(
        id=str(prompt.id),
        name=prompt.name,
        content=prompt.content,
        description=prompt.description,
        category=prompt.category,
        variables=prompt.variables or [],
        tags=prompt.tags or [],
        status=prompt.status,
        version=prompt.version,
        usage_count=prompt.usage_count,
        avg_rating=prompt.avg_rating,
        created_at=prompt.created_at
    )


@router.get("", response_model=PromptListResponse)
async def list_prompts(
    category: Optional[str] = None,
    status: Optional[str] = None,
    agent_id: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出提示词"""
    service = EnhancedPromptService(db)
    
    prompts, total = service.list_prompts(
        category=category,
        status=status,
        agent_id=agent_id,
        search=search,
        page=page,
        page_size=page_size
    )
    
    return PromptListResponse(
        items=[
            PromptResponse(
                id=str(p.id),
                name=p.name,
                content=p.content,
                description=p.description,
                category=p.category,
                variables=p.variables or [],
                tags=p.tags or [],
                status=p.status,
                version=p.version,
                usage_count=p.usage_count,
                avg_rating=p.avg_rating,
                created_at=p.created_at
            ) for p in prompts
        ],
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{prompt_id}", response_model=PromptResponse)
async def get_prompt(
    prompt_id: str,
    db: Session = Depends(get_db)
):
    """获取提示词详情"""
    service = EnhancedPromptService(db)
    
    prompt = service.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return PromptResponse(
        id=str(prompt.id),
        name=prompt.name,
        content=prompt.content,
        description=prompt.description,
        category=prompt.category,
        variables=prompt.variables or [],
        tags=prompt.tags or [],
        status=prompt.status,
        version=prompt.version,
        usage_count=prompt.usage_count,
        avg_rating=prompt.avg_rating,
        created_at=prompt.created_at
    )


@router.put("/{prompt_id}", response_model=PromptResponse)
async def update_prompt(
    prompt_id: str,
    data: PromptUpdate,
    db: Session = Depends(get_db)
):
    """更新提示词"""
    service = EnhancedPromptService(db)
    
    updates = data.model_dump(exclude_unset=True)
    prompt = service.update_prompt(prompt_id, updates)
    
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return PromptResponse(
        id=str(prompt.id),
        name=prompt.name,
        content=prompt.content,
        description=prompt.description,
        category=prompt.category,
        variables=prompt.variables or [],
        tags=prompt.tags or [],
        status=prompt.status,
        version=prompt.version,
        usage_count=prompt.usage_count,
        avg_rating=prompt.avg_rating,
        created_at=prompt.created_at
    )


@router.delete("/{prompt_id}")
async def delete_prompt(
    prompt_id: str,
    db: Session = Depends(get_db)
):
    """删除提示词"""
    service = EnhancedPromptService(db)
    
    success = service.delete_prompt(prompt_id)
    if not success:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return {"success": True, "message": "Prompt deleted"}


@router.post("/{prompt_id}/render")
async def render_prompt(
    prompt_id: str,
    data: PromptRenderRequest,
    db: Session = Depends(get_db)
):
    """渲染提示词"""
    service = EnhancedPromptService(db)
    
    prompt = service.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    rendered = service.render_prompt(prompt.content, data.variables)
    
    return {
        "success": True,
        "rendered": rendered
    }


@router.post("/{prompt_id}/validate")
async def validate_variables(
    prompt_id: str,
    data: PromptRenderRequest,
    db: Session = Depends(get_db)
):
    """验证变量"""
    service = EnhancedPromptService(db)
    
    result = service.validate_variables(prompt_id, data.variables)
    return result


@router.get("/{prompt_id}/versions")
async def list_versions(
    prompt_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """列出版本历史"""
    service = EnhancedPromptService(db)
    
    versions = service.list_versions(prompt_id, page, page_size)
    
    return [
        {
            "id": v.id,
            "version": v.version,
            "content": v.content,
            "variables": v.variables or [],
            "changelog": v.change_log,
            "created_at": v.created_at
        } for v in versions
    ]


@router.get("/{prompt_id}/versions/{version}")
async def get_version(
    prompt_id: str,
    version: int,
    db: Session = Depends(get_db)
):
    """获取指定版本"""
    service = EnhancedPromptService(db)
    
    version_record = service.get_version(prompt_id, version)
    if not version_record:
        raise HTTPException(status_code=404, detail="Version not found")
    
    return {
        "id": version_record.id,
        "version": version_record.version,
        "content": version_record.content,
        "variables": version_record.variables or [],
        "changelog": version_record.change_log,
        "created_at": version_record.created_at
    }


@router.post("/{prompt_id}/rollback/{version}")
async def rollback_to_version(
    prompt_id: str,
    version: int,
    db: Session = Depends(get_db)
):
    """回滚到指定版本"""
    service = EnhancedPromptService(db)
    
    prompt = service.rollback_to_version(prompt_id, version)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt or version not found")
    
    return {"success": True, "message": f"Rolled back to version {version}"}


@router.get("/{prompt_id}/compare")
async def compare_versions(
    prompt_id: str,
    version1: int,
    version2: int,
    db: Session = Depends(get_db)
):
    """比较两个版本"""
    service = EnhancedPromptService(db)
    
    result = service.compare_versions(prompt_id, version1, version2)
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result


@router.post("/{prompt_id}/test-cases")
async def create_test_case(
    prompt_id: str,
    data: TestCaseCreate,
    db: Session = Depends(get_db)
):
    """创建测试用例"""
    service = EnhancedPromptService(db)
    
    test_case = service.create_test_case(
        prompt_id=prompt_id,
        name=data.name,
        input_variables=data.input_variables,
        expected_output=data.expected_output,
        expected_patterns=data.expected_patterns
    )
    
    return {
        "id": str(test_case.id),
        "name": test_case.name,
        "created_at": test_case.created_at
    }


@router.get("/{prompt_id}/test-cases")
async def list_test_cases(
    prompt_id: str,
    db: Session = Depends(get_db)
):
    """列出测试用例"""
    service = EnhancedPromptService(db)
    
    test_cases = service.list_test_cases(prompt_id)
    
    return {
        "items": [
            {
                "id": str(tc.id),
                "name": tc.name,
                "input_variables": tc.input_variables,
                "expected_output": tc.expected_output,
                "last_run_at": tc.last_run_at,
                "last_run_passed": tc.last_run_passed
            } for tc in test_cases
        ]
    }


@router.post("/{prompt_id}/test-cases/{test_case_id}/run")
async def run_test_case(
    prompt_id: str,
    test_case_id: str,
    db: Session = Depends(get_db)
):
    """运行测试用例"""
    service = EnhancedPromptService(db)
    
    result = service.run_test_case(test_case_id)
    return result


@router.get("/{prompt_id}/stats")
async def get_prompt_stats(
    prompt_id: str,
    db: Session = Depends(get_db)
):
    """获取使用统计"""
    service = EnhancedPromptService(db)
    
    stats = service.get_usage_stats(prompt_id)
    
    if not stats:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return stats


@router.post("/{prompt_id}/optimize")
async def suggest_optimization(
    prompt_id: str,
    goal: str = "clarity",
    db: Session = Depends(get_db)
):
    """建议优化"""
    service = EnhancedPromptService(db)
    
    result = await service.suggest_optimization_async(prompt_id, goal)
    
    if "error" in result and result.get("success") is False:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.get("/{prompt_id}/optimization-history")
async def get_optimization_history(
    prompt_id: str,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    """获取优化历史"""
    service = EnhancedPromptService(db)
    
    history = service.get_optimization_history(prompt_id, limit)
    
    return {
        "items": [
            {
                "id": str(h.id),
                "optimization_type": h.optimization_type,
                "improvements": h.improvements,
                "created_at": h.created_at
            } for h in history
        ]
    }


@router.get("/templates/library")
async def get_template_library(
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取模板库"""
    service = EnhancedPromptService(db)
    
    templates = service.get_template_library(category)
    
    return {
        "items": [
            {
                "id": str(t.id),
                "name": t.name,
                "description": t.description,
                "category": t.category,
                "usage_count": t.usage_count,
                "avg_rating": t.avg_rating
            } for t in templates
        ]
    }


@router.post("/templates/{template_id}/create")
async def create_from_template(
    template_id: str,
    name: str,
    customizations: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db)
):
    """从模板创建"""
    service = EnhancedPromptService(db)
    
    prompt = service.create_from_template(
        template_id=template_id,
        name=name,
        customizations=customizations
    )
    
    if not prompt:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return {
        "success": True,
        "prompt_id": str(prompt.id)
    }


