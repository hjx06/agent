"""Enhanced Workflow API Endpoints - 基于 LangGraph 的工作流管理接口"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import asyncio

from ...db.database import get_db
from ...services.langgraph_workflow_service import LangGraphWorkflowService
from ...services.multi_agent_orchestrator import MultiAgentOrchestrator
from ...models.workflow import Workflow, WorkflowExecution
from ...services.auth import AuthService
from ...utils.logger import get_logger

logger = get_logger("workflow_api")

router = APIRouter(prefix="/workflows", tags=["workflows"])


# ==================== 工作流执行接口 ====================

@router.post("/{workflow_id}/execute")
async def execute_workflow(
    workflow_id: int,
    input_data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """执行工作流 - 支持异步执行和实时流
    
    使用 LangGraph 的最佳实践：
    - 状态管理和 Reducer
    - 条件分支路由
    - 防止无限循环
    - 执行历史追踪
    """
    try:
        service = LangGraphWorkflowService(db)
        
        # 配置运行参数
        run_config = {
            "max_iterations": input_data.pop("max_iterations", 10)
        }
        
        # 异步执行工作流
        final_state = await service.run(
            workflow_id=workflow_id,
            input_data=input_data,
            user_id=current_user.id,
            config=run_config
        )
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "status": final_state.get("status", "completed"),
            "output_variables": final_state.get("variables", {}),
            "messages": [msg.content if hasattr(msg, 'content') else str(msg) for msg in final_state.get("messages", [])],
            "execution_history": final_state.get("history", []),
            "iterations": final_state.get("iteration_count", 0),
            "error_message": final_state.get("error_message")
        }
    except Exception as e:
        logger.error(f"Workflow execution failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Workflow execution failed: {str(e)}"
        )


@router.get("/{workflow_id}/executions")
def list_workflow_executions(
    workflow_id: int,
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """获取工作流执行历史
    
    支持分页和筛选
    """
    executions = db.query(WorkflowExecution)\
        .filter(WorkflowExecution.workflow_id == workflow_id)\
        .order_by(WorkflowExecution.created_at.desc())\
        .limit(limit)\
        .offset(offset)\
        .all()
    
    total = db.query(WorkflowExecution)\
        .filter(WorkflowExecution.workflow_id == workflow_id)\
        .count()
    
    return {
        "total": total,
        "executions": [
            {
                "id": ex.id,
                "status": ex.status.value if hasattr(ex.status, 'value') else ex.status,
                "created_at": ex.created_at.isoformat(),
                "duration_ms": (ex.updated_at - ex.created_at).total_seconds() * 1000 if ex.updated_at else 0,
                "input_summary": str(ex.input_data)[:100] if ex.input_data else None,
                "error_message": ex.error_message
            }
            for ex in executions
        ]
    }


@router.get("/{workflow_id}/executions/{execution_id}")
def get_workflow_execution_details(
    workflow_id: int,
    execution_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """获取工作流执行详情"""
    execution = db.query(WorkflowExecution)\
        .filter(
            WorkflowExecution.workflow_id == workflow_id,
            WorkflowExecution.id == execution_id
        ).first()
    
    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found"
        )
    
    return {
        "id": execution.id,
        "workflow_id": execution.workflow_id,
        "status": execution.status.value if hasattr(execution.status, 'value') else execution.status,
        "created_at": execution.created_at.isoformat(),
        "updated_at": execution.updated_at.isoformat() if execution.updated_at else None,
        "input_data": execution.input_data,
        "output_data": execution.output_data,
        "execution_history": execution.execution_history,
        "error_message": execution.error_message,
        "duration_ms": (execution.updated_at - execution.created_at).total_seconds() * 1000 if execution.updated_at else 0
    }


# ==================== 多智能体协调接口 ====================

@router.post("/multi-agent/run")
async def run_multi_agent_workflow(
    agents: List[int],
    query: str,
    max_iterations: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """运行多智能体协调工作流
    
    使用 LangGraph Supervisor 模式进行智能体路由
    """
    try:
        from ...services.agent.langgraph_agent_service import LangGraphAgentService
        
        # 加载 Agent 配置
        agent_configs = []
        for agent_id in agents:
            # 这里需要从数据库加载 Agent 配置
            # agent_configs.append(...)
            pass
        
        if not agent_configs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid agents specified"
            )
        
        # 创建 MultiAgentOrchestrator
        from ...services.multi_agent_orchestrator import Agent
        
        orchestrator_agents = [
            Agent(
                agent_id=config.id,
                name=config.name,
                description=config.description,
                service=LangGraphAgentService(db)
            )
            for config in agent_configs
        ]
        
        orchestrator = MultiAgentOrchestrator(orchestrator_agents)
        
        # 运行多智能体工作流
        result = await orchestrator.run(
            user_input=query,
            user_id=current_user.id,
            max_iterations=max_iterations
        )
        
        return {
            "success": True,
            "final_answer": result["final_answer"],
            "agent_outputs": result["agent_outputs"],
            "routing_decisions": result["routing_history"],
            "total_iterations": result["iteration_count"],
            "messages": result["messages"]
        }
    except Exception as e:
        logger.error(f"Multi-agent workflow failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Multi-agent workflow failed: {str(e)}"
        )


# ==================== 工作流管理接口 ====================

@router.get("/")
def list_workflows(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """列出所有工作流"""
    query = db.query(Workflow).filter(Workflow.owner_id == current_user.id)
    
    if search:
        query = query.filter(Workflow.name.ilike(f"%{search}%"))
    
    total = query.count()
    workflows = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "workflows": [
            {
                "id": wf.id,
                "name": wf.name,
                "description": wf.description,
                "status": wf.status.value if hasattr(wf.status, 'value') else wf.status,
                "created_at": wf.created_at.isoformat(),
                "updated_at": wf.updated_at.isoformat() if wf.updated_at else None,
                "nodes_count": len(wf.definition.get("nodes", [])) if wf.definition else 0
            }
            for wf in workflows
        ]
    }


@router.post("/")
def create_workflow(
    name: str,
    description: str,
    definition: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """创建新工作流"""
    from ...models.workflow import WorkflowStatus
    
    workflow = Workflow(
        name=name,
        description=description,
        definition=definition,
        status=WorkflowStatus.DRAFT,
        owner_id=current_user.id
    )
    
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    
    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "status": workflow.status.value,
        "created_at": workflow.created_at.isoformat()
    }


@router.get("/{workflow_id}")
def get_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """获取工作流详情"""
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "definition": workflow.definition,
        "status": workflow.status.value if hasattr(workflow.status, 'value') else workflow.status,
        "created_at": workflow.created_at.isoformat(),
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None
    }


@router.put("/{workflow_id}")
def update_workflow(
    workflow_id: int,
    name: Optional[str] = None,
    description: Optional[str] = None,
    definition: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """更新工作流"""
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    if name:
        workflow.name = name
    if description:
        workflow.description = description
    if definition:
        workflow.definition = definition
    
    db.commit()
    db.refresh(workflow)
    
    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "status": workflow.status.value if hasattr(workflow.status, 'value') else workflow.status,
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None
    }


@router.delete("/{workflow_id}")
def delete_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(AuthService.get_current_user)
):
    """删除工作流"""
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found"
        )
    
    db.delete(workflow)
    db.commit()
    
    return {"message": "Workflow deleted successfully"}
