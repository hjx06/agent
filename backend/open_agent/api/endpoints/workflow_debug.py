"""Workflow Debug API Endpoints - Node-level debugging and breakpoint execution.

提供工作流调试功能的API接口：
1. 创建调试会话
2. 管理断点
3. 单步执行
4. 变量监视
5. 状态快照
"""

from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import json

from ...db.database import get_db
from ...services.workflow_debug_service import (
    get_workflow_debug_service, 
    BreakpointType, 
    DebugAction
)
from ...services.auth import AuthService
from ...models.user import User
from ...utils.logger import get_logger

logger = get_logger("workflow_debug_api")

router = APIRouter(prefix="/workflows/debug", tags=["workflow-debug"])


# ==================== Request Models ====================

class CreateSessionRequest(BaseModel):
    """创建调试会话请求"""
    workflow_id: int


class AddBreakpointRequest(BaseModel):
    """添加断点请求"""
    node_id: str
    breakpoint_type: str = "before_node"
    condition: Optional[str] = None


class DebugActionRequest(BaseModel):
    """调试操作请求"""
    action: str  # continue, step_into, step_over, step_out, pause, stop


class SetVariableRequest(BaseModel):
    """设置变量请求"""
    variable_name: str
    value: Any


class RunDebugRequest(BaseModel):
    """运行调试请求"""
    input_data: Dict[str, Any] = Field(default_factory=dict)


# ==================== API Endpoints ====================

@router.post("/sessions")
async def create_debug_session(
    request: CreateSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(AuthService.get_current_user)
):
    """创建新的调试会话"""
    debug_service = get_workflow_debug_service()
    
    session = debug_service.create_session(
        workflow_id=request.workflow_id,
        user_id=current_user.id
    )
    
    return {
        "success": True,
        "session_id": session.session_id,
        "workflow_id": session.workflow_id,
        "created_at": session.started_at.isoformat()
    }


@router.get("/sessions/{session_id}")
async def get_session_state(
    session_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取调试会话状态"""
    debug_service = get_workflow_debug_service()
    
    state = debug_service.get_session_state(session_id)
    if not state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return state


@router.delete("/sessions/{session_id}")
async def end_debug_session(
    session_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """结束调试会话"""
    debug_service = get_workflow_debug_service()
    
    summary = debug_service.end_session(session_id)
    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return summary


# ==================== Breakpoint Management ====================

@router.post("/sessions/{session_id}/breakpoints")
async def add_breakpoint(
    session_id: str,
    request: AddBreakpointRequest,
    current_user: User = Depends(AuthService.get_current_user)
):
    """添加断点"""
    debug_service = get_workflow_debug_service()
    
    try:
        bp_type = BreakpointType(request.breakpoint_type)
    except ValueError:
        bp_type = BreakpointType.BEFORE_NODE
    
    try:
        breakpoint = debug_service.add_breakpoint(
            session_id=session_id,
            node_id=request.node_id,
            breakpoint_type=bp_type,
            condition=request.condition
        )
        
        return {
            "success": True,
            "breakpoint_id": breakpoint.id,
            "node_id": breakpoint.node_id,
            "type": breakpoint.breakpoint_type.value
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.delete("/sessions/{session_id}/breakpoints/{breakpoint_id}")
async def remove_breakpoint(
    session_id: str,
    breakpoint_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """移除断点"""
    debug_service = get_workflow_debug_service()
    
    success = debug_service.remove_breakpoint(session_id, breakpoint_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Breakpoint not found"
        )
    
    return {"success": True}


@router.post("/sessions/{session_id}/breakpoints/{breakpoint_id}/toggle")
async def toggle_breakpoint(
    session_id: str,
    breakpoint_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """切换断点启用状态"""
    debug_service = get_workflow_debug_service()
    
    enabled = debug_service.toggle_breakpoint(session_id, breakpoint_id)
    
    return {"success": True, "enabled": enabled}


# ==================== Debug Control ====================

@router.post("/sessions/{session_id}/action")
async def send_debug_action(
    session_id: str,
    request: DebugActionRequest,
    current_user: User = Depends(AuthService.get_current_user)
):
    """发送调试控制命令"""
    debug_service = get_workflow_debug_service()
    
    try:
        action = DebugAction(request.action)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid action: {request.action}"
        )
    
    success = debug_service.send_action(session_id, action)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return {"success": True, "action": request.action}


# ==================== Variable Inspection ====================

@router.get("/sessions/{session_id}/variables")
async def get_variables(
    session_id: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取所有变量"""
    debug_service = get_workflow_debug_service()
    
    state = debug_service.get_session_state(session_id)
    if not state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return {"variables": state.get("variables", {})}


@router.get("/sessions/{session_id}/variables/{variable_name}")
async def get_variable(
    session_id: str,
    variable_name: str,
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取单个变量值"""
    debug_service = get_workflow_debug_service()
    
    value = debug_service.get_variable(session_id, variable_name)
    
    return {"variable": variable_name, "value": value}


@router.put("/sessions/{session_id}/variables")
async def set_variable(
    session_id: str,
    request: SetVariableRequest,
    current_user: User = Depends(AuthService.get_current_user)
):
    """设置变量值（调试时修改）"""
    debug_service = get_workflow_debug_service()
    
    success = debug_service.set_variable(
        session_id=session_id,
        variable_name=request.variable_name,
        value=request.value
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return {"success": True}


# ==================== State Snapshots ====================

@router.get("/sessions/{session_id}/snapshots")
async def get_snapshots(
    session_id: str,
    start: int = 0,
    count: int = 10,
    current_user: User = Depends(AuthService.get_current_user)
):
    """获取状态快照列表"""
    debug_service = get_workflow_debug_service()
    
    snapshots = debug_service.get_snapshots(session_id, start, count)
    
    return {
        "snapshots": snapshots,
        "start": start,
        "count": len(snapshots)
    }


# ==================== WebSocket for Real-time Debug ====================

@router.websocket("/sessions/{session_id}/ws")
async def debug_websocket(
    websocket: WebSocket,
    session_id: str,
    db: Session = Depends(get_db)
):
    """WebSocket连接用于实时调试通信"""
    await websocket.accept()
    
    debug_service = get_workflow_debug_service()
    
    state = debug_service.get_session_state(session_id)
    if not state:
        await websocket.send_json({
            "type": "error",
            "message": f"Session {session_id} not found"
        })
        await websocket.close()
        return
    
    try:
        # Send initial state
        await websocket.send_json({
            "type": "session_state",
            "data": state
        })
        
        while True:
            # Receive commands from client
            data = await websocket.receive_json()
            command = data.get("command")
            
            if command == "action":
                action_str = data.get("action", "continue")
                try:
                    action = DebugAction(action_str)
                    debug_service.send_action(session_id, action)
                    await websocket.send_json({
                        "type": "action_sent",
                        "action": action_str
                    })
                except ValueError:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"Invalid action: {action_str}"
                    })
            
            elif command == "add_breakpoint":
                node_id = data.get("node_id")
                bp_type = data.get("type", "before_node")
                condition = data.get("condition")
                
                try:
                    bp = debug_service.add_breakpoint(
                        session_id, node_id,
                        BreakpointType(bp_type), condition
                    )
                    await websocket.send_json({
                        "type": "breakpoint_added",
                        "breakpoint_id": bp.id,
                        "node_id": node_id
                    })
                except Exception as e:
                    await websocket.send_json({
                        "type": "error",
                        "message": str(e)
                    })
            
            elif command == "remove_breakpoint":
                bp_id = data.get("breakpoint_id")
                debug_service.remove_breakpoint(session_id, bp_id)
                await websocket.send_json({
                    "type": "breakpoint_removed",
                    "breakpoint_id": bp_id
                })
            
            elif command == "set_variable":
                var_name = data.get("name")
                var_value = data.get("value")
                debug_service.set_variable(session_id, var_name, var_value)
                await websocket.send_json({
                    "type": "variable_set",
                    "name": var_name,
                    "value": var_value
                })
            
            elif command == "get_state":
                state = debug_service.get_session_state(session_id)
                await websocket.send_json({
                    "type": "session_state",
                    "data": state
                })
            
            elif command == "close":
                break
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.send_json({
            "type": "error",
            "message": str(e)
        })
    finally:
        await websocket.close()
