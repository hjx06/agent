"""Workflow Execution API Endpoints."""

from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import asyncio
import json

from ...services.auth import AuthService
from ...db.database import get_db
from ...models.user import User
from ...models.workflow import Workflow, WorkflowExecution, NodeExecution
from ...skills.langgraph import WorkflowGraph, WorkflowMemory
from ...utils.logger import get_logger

router = APIRouter(prefix="/workflows", tags=["Workflow Execution"])
logger = get_logger("workflow_execution_api")


# Pydantic models
class WorkflowRunInput(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    config: Optional[Dict[str, Any]] = None
    checkpoint_id: Optional[str] = None
    stream: bool = False


class WorkflowRunOutput(BaseModel):
    execution_id: str
    status: str
    outputs: Optional[Dict[str, Any]] = None
    node_states: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


class WorkflowResumeInput(BaseModel):
    user_input: Optional[Any] = None


class NodeDebugInput(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


# In-memory execution store (replace with Redis in production)
active_executions: Dict[str, Dict[str, Any]] = {}


@router.post("/{workflow_id}/run", response_model=WorkflowRunOutput)
async def run_workflow(
    workflow_id: int,
    run_input: WorkflowRunInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """运行工作流"""
    from sqlalchemy import select
    
    # 获取工作流定义
    result = db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")
    
    if workflow.status != "PUBLISHED":
        raise HTTPException(status_code=400, detail="只能运行已发布的工作流")
    
    try:
        # 创建执行记录
        execution = WorkflowExecution(
            workflow_id=workflow_id,
            status="running",
            inputs=run_input.inputs,
            created_by=current_user.id
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
        
        # 构建工作流图
        workflow_graph = WorkflowGraph(
            workflow_id=workflow_id,
            nodes=workflow.nodes,
            edges=workflow.edges,
            config=workflow.config or {}
        )
        
        # 构建执行图
        graph = workflow_graph.build_graph()
        
        # 初始化状态
        initial_state = {
            "messages": [],
            "variables": run_input.inputs,
            "current_node": "start",
            "history": [],
            "status": "running",
            "memory": {},
            "debug_info": [],
            "iteration_data": {},
            "waiting_for_input": False,
            "input_request": None
        }
        
        # 执行工作流
        if run_input.stream:
            # 流式执行
            result_state = None
            async for state in workflow_graph.run_stream(initial_state):
                result_state = state
            final_state = result_state
        else:
            # 普通执行
            final_state = await workflow_graph.run(initial_state)
        
        # 更新执行记录
        execution.status = "completed" if final_state.get("status") == "completed" else "failed"
        execution.outputs = final_state.get("variables", {})
        execution.error = final_state.get("error")
        db.commit()
        
        return WorkflowRunOutput(
            execution_id=str(execution.id),
            status=execution.status,
            outputs=execution.outputs,
            node_states={},
            error=execution.error
        )
        
    except Exception as e:
        logger.error(f"Workflow execution failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{workflow_id}/run/stream")
async def run_workflow_stream(
    workflow_id: int,
    inputs: str = "{}",
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """流式运行工作流 (SSE)"""
    from sqlalchemy import select
    
    # 获取工作流定义
    result = db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")
    
    input_data = json.loads(inputs)
    
    async def event_generator():
        try:
            # 构建工作流图
            workflow_graph = WorkflowGraph(
                workflow_id=workflow_id,
                nodes=workflow.nodes,
                edges=workflow.edges,
                config=workflow.config or {}
            )
            
            # 初始化状态
            initial_state = {
                "messages": [],
                "variables": input_data,
                "current_node": "start",
                "history": [],
                "status": "running",
                "memory": {},
                "debug_info": [],
                "iteration_data": {},
                "waiting_for_input": False,
                "input_request": None
            }
            
            # 流式执行
            async for state in workflow_graph.run_stream(initial_state):
                event_data = {
                    "type": "node_update",
                    "node_id": state.get("current_node"),
                    "status": state.get("status"),
                    "data": state.get("variables", {})
                }
                yield f"data: {json.dumps(event_data)}\n\n"
                
            # 发送完成事件
            yield f"data: {json.dumps({'type': 'workflow_complete', 'status': 'completed'})}\n\n"
            
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.post("/{workflow_id}/executions/{execution_id}/stop")
async def stop_execution(
    workflow_id: int,
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """停止工作流执行"""
    from sqlalchemy import select
    
    result = db.execute(
        select(WorkflowExecution).where(
            WorkflowExecution.id == int(execution_id),
            WorkflowExecution.workflow_id == workflow_id
        )
    )
    execution = result.scalar_one_or_none()
    
    if not execution:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    
    if execution.status not in ["running", "paused"]:
        raise HTTPException(status_code=400, detail="只能停止运行中或暂停的执行")
    
    execution.status = "stopped"
    db.commit()
    
    return {"message": "执行已停止"}


@router.post("/{workflow_id}/executions/{execution_id}/pause")
async def pause_execution(
    workflow_id: int,
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """暂停工作流执行"""
    from sqlalchemy import select
    
    result = db.execute(
        select(WorkflowExecution).where(
            WorkflowExecution.id == int(execution_id),
            WorkflowExecution.workflow_id == workflow_id
        )
    )
    execution = result.scalar_one_or_none()
    
    if not execution:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    
    if execution.status != "running":
        raise HTTPException(status_code=400, detail="只能暂停运行中的执行")
    
    execution.status = "paused"
    db.commit()
    
    return {"message": "执行已暂停"}


@router.post("/{workflow_id}/executions/{execution_id}/resume", response_model=WorkflowRunOutput)
async def resume_execution(
    workflow_id: int,
    execution_id: str,
    resume_input: WorkflowResumeInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """恢复工作流执行"""
    from sqlalchemy import select
    
    result = db.execute(
        select(WorkflowExecution).where(
            WorkflowExecution.id == int(execution_id),
            WorkflowExecution.workflow_id == workflow_id
        )
    )
    execution = result.scalar_one_or_none()
    
    if not execution:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    
    if execution.status != "paused":
        raise HTTPException(status_code=400, detail="只能恢复暂停的执行")
    
    # 获取工作流定义
    wf_result = db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = wf_result.scalar_one_or_none()
    
    try:
        # 从检查点恢复
        workflow_graph = WorkflowGraph(
            workflow_id=workflow_id,
            nodes=workflow.nodes,
            edges=workflow.edges,
            config=workflow.config or {}
        )
        
        # 恢复执行
        checkpoint_id = execution.outputs.get("checkpoint_id") if execution.outputs else None
        final_state = await workflow_graph.resume(
            checkpoint_id=checkpoint_id,
            user_input=resume_input.user_input
        )
        
        execution.status = "completed" if final_state.get("status") == "completed" else "failed"
        execution.outputs = final_state.get("variables", {})
        db.commit()
        
        return WorkflowRunOutput(
            execution_id=str(execution.id),
            status=execution.status,
            outputs=execution.outputs,
            node_states={}
        )
        
    except Exception as e:
        logger.error(f"Resume execution failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{workflow_id}/executions")
async def list_executions(
    workflow_id: int,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取工作流执行历史"""
    from sqlalchemy import select, func
    
    query = select(WorkflowExecution).where(
        WorkflowExecution.workflow_id == workflow_id
    )
    
    if status:
        query = query.where(WorkflowExecution.status == status)
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = db.execute(count_query)
    total = total_result.scalar()
    
    # Paginate
    query = query.order_by(WorkflowExecution.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = db.execute(query)
    executions = result.scalars().all()
    
    return {
        "items": [
            {
                "id": str(e.id),
                "status": e.status,
                "inputs": e.inputs,
                "outputs": e.outputs,
                "error": e.error,
                "created_at": e.created_at.isoformat() if e.created_at else None,
                "completed_at": e.updated_at.isoformat() if e.updated_at else None
            }
            for e in executions
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/{workflow_id}/executions/{execution_id}")
async def get_execution(
    workflow_id: int,
    execution_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取执行详情"""
    from sqlalchemy import select
    
    result = db.execute(
        select(WorkflowExecution).where(
            WorkflowExecution.id == int(execution_id),
            WorkflowExecution.workflow_id == workflow_id
        )
    )
    execution = result.scalar_one_or_none()
    
    if not execution:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    
    # 获取节点执行记录
    node_result = db.execute(
        select(NodeExecution).where(
            NodeExecution.execution_id == execution.id
        ).order_by(NodeExecution.started_at)
    )
    node_executions = node_result.scalars().all()
    
    return {
        "id": str(execution.id),
        "workflow_id": execution.workflow_id,
        "status": execution.status,
        "inputs": execution.inputs,
        "outputs": execution.outputs,
        "error": execution.error,
        "created_at": execution.created_at.isoformat() if execution.created_at else None,
        "completed_at": execution.updated_at.isoformat() if execution.updated_at else None,
        "node_states": {
            str(ne.node_id): {
                "status": ne.status,
                "inputs": ne.inputs,
                "outputs": ne.outputs,
                "error": ne.error,
                "started_at": ne.started_at.isoformat() if ne.started_at else None,
                "completed_at": ne.completed_at.isoformat() if ne.completed_at else None,
                "duration_ms": ne.duration_ms
            }
            for ne in node_executions
        }
    }


@router.post("/{workflow_id}/nodes/{node_id}/debug")
async def debug_node(
    workflow_id: int,
    node_id: str,
    debug_input: NodeDebugInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """调试单个节点"""
    from sqlalchemy import select
    
    # 获取工作流定义
    result = db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")
    
    # 查找节点配置
    node_config = None
    for node in workflow.nodes:
        if node.get("id") == node_id:
            node_config = node
            break
    
    if not node_config:
        raise HTTPException(status_code=404, detail="节点不存在")
    
    try:
        # 构建工作流图
        workflow_graph = WorkflowGraph(
            workflow_id=workflow_id,
            nodes=workflow.nodes,
            edges=workflow.edges,
            config=workflow.config or {}
        )
        
        # 调试单个节点
        result = await workflow_graph.debug_node(
            node_id=node_id,
            inputs=debug_input.inputs
        )
        
        return {
            "node_id": node_id,
            "status": "completed" if result.success else "failed",
            "inputs": debug_input.inputs,
            "outputs": result.output,
            "error": result.error
        }
        
    except Exception as e:
        logger.error(f"Node debug failed: {str(e)}")
        return {
            "node_id": node_id,
            "status": "failed",
            "inputs": debug_input.inputs,
            "outputs": {},
            "error": str(e)
        }


@router.post("/{workflow_id}/validate")
async def validate_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """验证工作流配置"""
    from sqlalchemy import select
    
    result = db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    
    if not workflow:
        raise HTTPException(status_code=404, detail="工作流不存在")
    
    errors = []
    warnings = []
    
    nodes = workflow.nodes or []
    edges = workflow.edges or []
    
    # 检查是否有开始节点
    start_nodes = [n for n in nodes if n.get("type") == "start"]
    if not start_nodes:
        errors.append({"node_id": None, "message": "工作流缺少开始节点"})
    elif len(start_nodes) > 1:
        errors.append({"node_id": None, "message": "工作流只能有一个开始节点"})
    
    # 检查是否有结束节点
    end_nodes = [n for n in nodes if n.get("type") == "end"]
    if not end_nodes:
        warnings.append({"node_id": None, "message": "工作流没有结束节点"})
    
    # 检查孤立节点
    connected_nodes = set()
    for edge in edges:
        connected_nodes.add(edge.get("source") or edge.get("sourceNodeId"))
        connected_nodes.add(edge.get("target") or edge.get("targetNodeId"))
    
    for node in nodes:
        node_id = node.get("id")
        if node_id not in connected_nodes and node.get("type") not in ["start", "end"]:
            warnings.append({"node_id": node_id, "message": f"节点 {node_id} 未连接到任何其他节点"})
    
    # 检查节点配置
    for node in nodes:
        node_type = node.get("type")
        config = node.get("config", {})
        node_id = node.get("id")
        
        if node_type == "llm" and not config.get("prompt_template"):
            errors.append({"node_id": node_id, "message": "LLM节点缺少提示词模板"})
        
        if node_type == "http" and not config.get("url"):
            errors.append({"node_id": node_id, "message": "HTTP节点缺少URL"})
        
        if node_type == "mcp" and not config.get("tool_name"):
            errors.append({"node_id": node_id, "message": "MCP节点缺少工具名称"})
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings
    }


@router.get("/{workflow_id}/stats")
async def get_workflow_stats(
    workflow_id: int,
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取工作流统计信息"""
    from sqlalchemy import select, func
    from datetime import datetime, timedelta
    
    start_date = datetime.now() - timedelta(days=days)
    
    # 总执行次数
    total_result = db.execute(
        select(func.count()).select_from(WorkflowExecution).where(
            WorkflowExecution.workflow_id == workflow_id,
            WorkflowExecution.created_at >= start_date
        )
    )
    total_executions = total_result.scalar() or 0
    
    # 成功率
    success_result = db.execute(
        select(func.count()).select_from(WorkflowExecution).where(
            WorkflowExecution.workflow_id == workflow_id,
            WorkflowExecution.status == "completed",
            WorkflowExecution.created_at >= start_date
        )
    )
    success_count = success_result.scalar() or 0
    success_rate = (success_count / total_executions * 100) if total_executions > 0 else 0
    
    return {
        "total_executions": total_executions,
        "success_rate": round(success_rate, 2),
        "avg_duration_ms": 0,  # TODO: Calculate from node executions
        "node_stats": [],
        "daily_stats": []
    }



