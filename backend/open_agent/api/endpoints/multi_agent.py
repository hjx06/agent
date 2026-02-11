"""Multi-Agent Orchestration API Endpoints.

多智能体编排 API，支持：
1. Supervisor 模式 - 中央协调，任务分发
2. Swarm 模式 - 分布式协作，动态切换

基于 LangGraph 的多智能体协作系统。
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import json
import asyncio

from ...db.database import get_db
from ...services.auth import AuthService
from ...services.enhanced_multi_agent_service import (
    EnhancedMultiAgentOrchestrator,
    EnhancedMultiAgentService,
    AgentDescriptor,
    MultiAgentState
)
from ...models.user import User
from ...utils.logger import get_logger

logger = get_logger("multi_agent_api")

router = APIRouter(prefix="/multi-agent", tags=["multi-agent"])


# ==================== Request/Response Models ====================

class AgentNodeConfig(BaseModel):
    """智能体节点配置"""
    id: str
    name: str
    description: Optional[str] = None
    type: str = "worker"  # worker, supervisor, router
    config: Dict[str, Any] = Field(default_factory=dict)
    position: Optional[Dict[str, float]] = None


class AgentConnection(BaseModel):
    """智能体连接"""
    id: str
    source: str
    target: str
    type: str = "handoff"  # handoff, delegation, broadcast
    condition: Optional[str] = None


class OrchestrationConfig(BaseModel):
    """编排配置"""
    max_rounds: int = 10
    timeout: int = 300
    error_handling: str = "stop"  # stop, skip, retry
    retry_count: int = 3
    memory_enabled: bool = True
    memory_type: str = "conversation"
    entry_agent_id: Optional[str] = None
    supervisor_agent_id: Optional[str] = None


class CreateOrchestrationRequest(BaseModel):
    """创建编排请求"""
    name: str
    description: Optional[str] = None
    mode: str = "supervisor"  # supervisor, swarm
    nodes: List[AgentNodeConfig] = Field(default_factory=list)
    connections: List[AgentConnection] = Field(default_factory=list)
    config: OrchestrationConfig = Field(default_factory=OrchestrationConfig)


class UpdateOrchestrationRequest(BaseModel):
    """更新编排请求"""
    name: Optional[str] = None
    description: Optional[str] = None
    mode: Optional[str] = None
    nodes: Optional[List[AgentNodeConfig]] = None
    connections: Optional[List[AgentConnection]] = None
    config: Optional[OrchestrationConfig] = None
    status: Optional[str] = None


class ExecuteRequest(BaseModel):
    """执行请求"""
    input: str
    context: Optional[Dict[str, Any]] = None
    stream: bool = False


class HandoffRule(BaseModel):
    """切换规则"""
    from_agent: str
    to_agent: str
    condition: str
    priority: int = 0


# ==================== Orchestration CRUD ====================

@router.get("/orchestrations")
async def list_orchestrations(
    mode: Optional[str] = Query(None, description="过滤模式"),
    status: Optional[str] = Query(None, description="过滤状态"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取编排列表"""
    service = EnhancedMultiAgentService(db)
    
    result = await service.list_orchestrations(
        user_id=current_user.id,
        mode=mode,
        status=status,
        page=page,
        page_size=page_size
    )
    
    return result


@router.get("/orchestrations/{orchestration_id}")
async def get_orchestration(
    orchestration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取编排详情"""
    service = EnhancedMultiAgentService(db)
    
    orchestration = await service.get_orchestration(orchestration_id)
    if not orchestration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return orchestration


@router.post("/orchestrations")
async def create_orchestration(
    request: CreateOrchestrationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建新编排"""
    service = EnhancedMultiAgentService(db)
    
    orchestration = await service.create_orchestration(
        name=request.name,
        description=request.description,
        mode=request.mode,
        nodes=[n.dict() for n in request.nodes],
        connections=[c.dict() for c in request.connections],
        config=request.config.dict(),
        user_id=current_user.id
    )
    
    return {
        "success": True,
        "orchestration": orchestration
    }


@router.put("/orchestrations/{orchestration_id}")
async def update_orchestration(
    orchestration_id: int,
    request: UpdateOrchestrationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """更新编排"""
    service = EnhancedMultiAgentService(db)
    
    update_data = {k: v for k, v in request.dict().items() if v is not None}
    
    orchestration = await service.update_orchestration(
        orchestration_id=orchestration_id,
        **update_data
    )
    
    if not orchestration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return {
        "success": True,
        "orchestration": orchestration
    }


@router.delete("/orchestrations/{orchestration_id}")
async def delete_orchestration(
    orchestration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """删除编排"""
    service = EnhancedMultiAgentService(db)
    
    success = await service.delete_orchestration(orchestration_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return {"success": True}


@router.post("/orchestrations/{orchestration_id}/copy")
async def copy_orchestration(
    orchestration_id: int,
    name: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """复制编排"""
    service = EnhancedMultiAgentService(db)
    
    new_orchestration = await service.copy_orchestration(
        orchestration_id=orchestration_id,
        new_name=name,
        user_id=current_user.id
    )
    
    if not new_orchestration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return {
        "success": True,
        "orchestration": new_orchestration
    }


# ==================== Execution ====================

@router.post("/execute")
async def execute_orchestration(
    orchestration_id: int = Body(...),
    request: ExecuteRequest = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """执行多智能体编排"""
    service = EnhancedMultiAgentService(db)
    
    if request.stream:
        # 流式执行
        async def stream_generator():
            async for event in service.stream_execute(
                orchestration_id=orchestration_id,
                input_data=request.input,
                context=request.context,
                user_id=current_user.id
            ):
                yield f"data: {json.dumps(event)}\n\n"
        
        return StreamingResponse(
            stream_generator(),
            media_type="text/event-stream"
        )
    else:
        # 同步执行
        result = await service.execute(
            orchestration_id=orchestration_id,
            input_data=request.input,
            context=request.context,
            user_id=current_user.id
        )
        
        return result


@router.post("/executions/{execution_id}/stop")
async def stop_execution(
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """停止执行"""
    service = EnhancedMultiAgentService(db)
    
    success = await service.stop_execution(execution_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found or already completed"
        )
    
    return {"success": True}


@router.get("/orchestrations/{orchestration_id}/executions")
async def list_executions(
    orchestration_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取执行历史"""
    service = EnhancedMultiAgentService(db)
    
    result = await service.list_executions(
        orchestration_id=orchestration_id,
        page=page,
        page_size=page_size
    )
    
    return result


@router.get("/executions/{execution_id}")
async def get_execution_detail(
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取执行详情"""
    service = EnhancedMultiAgentService(db)
    
    detail = await service.get_execution_detail(execution_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found"
        )
    
    return detail


# ==================== Available Agents ====================

@router.get("/available-agents")
async def list_available_agents(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取可用智能体列表"""
    service = EnhancedMultiAgentService(db)
    
    agents = await service.get_available_agents(current_user.id)
    
    return {"items": agents}


# ==================== Templates ====================

@router.get("/templates")
async def list_orchestration_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取编排模板列表"""
    templates = [
        {
            "id": "supervisor_basic",
            "name": "基础监督者模式",
            "description": "一个监督者协调多个工作智能体",
            "mode": "supervisor",
            "preview_nodes": [
                {"id": "supervisor", "name": "监督者", "type": "supervisor"},
                {"id": "worker1", "name": "研究员", "type": "worker"},
                {"id": "worker2", "name": "写作者", "type": "worker"}
            ]
        },
        {
            "id": "swarm_collaboration",
            "name": "群体协作模式",
            "description": "智能体之间动态切换协作",
            "mode": "swarm",
            "preview_nodes": [
                {"id": "agent1", "name": "对话管理", "type": "worker"},
                {"id": "agent2", "name": "信息检索", "type": "worker"},
                {"id": "agent3", "name": "任务执行", "type": "worker"}
            ]
        },
        {
            "id": "hierarchical",
            "name": "层级管理模式",
            "description": "多层级的智能体管理结构",
            "mode": "supervisor",
            "preview_nodes": [
                {"id": "top_supervisor", "name": "总监", "type": "supervisor"},
                {"id": "team_lead1", "name": "团队A负责人", "type": "supervisor"},
                {"id": "team_lead2", "name": "团队B负责人", "type": "supervisor"},
                {"id": "worker1", "name": "成员A1", "type": "worker"},
                {"id": "worker2", "name": "成员B1", "type": "worker"}
            ]
        },
        {
            "id": "customer_service",
            "name": "客服系统模板",
            "description": "多专家协作的客服系统",
            "mode": "swarm",
            "preview_nodes": [
                {"id": "router", "name": "问题路由", "type": "router"},
                {"id": "general", "name": "通用客服", "type": "worker"},
                {"id": "technical", "name": "技术支持", "type": "worker"},
                {"id": "billing", "name": "账单专员", "type": "worker"}
            ]
        }
    ]
    
    return {"items": templates}


@router.post("/templates/{template_id}/instantiate")
async def instantiate_template(
    template_id: str,
    name: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """从模板创建编排"""
    service = EnhancedMultiAgentService(db)
    
    orchestration = await service.create_from_template(
        template_id=template_id,
        name=name,
        user_id=current_user.id
    )
    
    if not orchestration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    return {
        "success": True,
        "orchestration": orchestration
    }


# ==================== Validation ====================

@router.post("/validate")
async def validate_orchestration(
    request: CreateOrchestrationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """验证编排配置"""
    service = EnhancedMultiAgentService(db)
    
    result = await service.validate_orchestration(
        mode=request.mode,
        nodes=[n.dict() for n in request.nodes],
        connections=[c.dict() for c in request.connections],
        config=request.config.dict()
    )
    
    return result


# ==================== Export/Import ====================

@router.get("/orchestrations/{orchestration_id}/export")
async def export_orchestration(
    orchestration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """导出编排配置"""
    service = EnhancedMultiAgentService(db)
    
    export_data = await service.export_orchestration(orchestration_id)
    if not export_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return StreamingResponse(
        iter([json.dumps(export_data, indent=2, ensure_ascii=False)]),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=orchestration_{orchestration_id}.json"
        }
    )


@router.post("/orchestrations/import")
async def import_orchestration(
    file_content: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """导入编排配置"""
    service = EnhancedMultiAgentService(db)
    
    orchestration = await service.import_orchestration(
        data=file_content,
        user_id=current_user.id
    )
    
    return {
        "success": True,
        "orchestration": orchestration
    }


# ==================== Statistics ====================

@router.get("/orchestrations/{orchestration_id}/stats")
async def get_orchestration_stats(
    orchestration_id: int,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取编排统计信息"""
    service = EnhancedMultiAgentService(db)
    
    stats = await service.get_orchestration_stats(
        orchestration_id=orchestration_id,
        start_date=start_date,
        end_date=end_date
    )
    
    if not stats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orchestration not found"
        )
    
    return stats
